"""Check unsolicited workspace edits independently of Rust's results."""

from pathlib import Path
import tempfile
import unittest

from parity.workspace_requests import (
    BINARY,
    ORIGINAL,
    START,
    document,
    edit,
    opened,
    response,
    run,
    wait_for,
)


class WorkspaceRequestsTest(unittest.TestCase):
    def test_fresh_updates_advance_the_origin_version_before_the_next_request(self):
        def requests(home):
            uri = (home / "project" / START).as_uri()
            return [
                dict(id=serial, params=dict(edit=dict(documentChanges=[document(uri, change, version=version)])))
                for serial, change, version in (
                    ("one", edit("first"), 1),
                    (0, edit("stale"), 1),
                    ("three", edit("last", 0, 5), "live"),
                )
            ]

        data = run(BINARY, False, "successive", requests=requests)
        self.assertEqual([item["applied"] for item in data["replies"]], [True, False, True])
        self.assertIn("version is stale", data["replies"][1]["failureReason"])
        self.assertEqual(
            [(m[0], m[2]) for m in data["messages"]], [("didOpen", 1), ("didChange", 2), ("didChange", 3)]
        )
        self.assertEqual(
            [state[START] for state in data["files"]],
            [
                ORIGINAL.encode(),
                ORIGINAL.replace("abc", "last").encode(),
                ORIGINAL.replace("abc", "first").encode(),
            ],
        )

    def test_user_input_on_both_sides_of_a_reply_keeps_separate_undo_steps(self):
        data = run(BINARY, False, "typed-resume")
        changed = ORIGINAL.replace("🌊", "🌊tail")
        self.assertEqual(
            [state[START].decode() for state in data["files"]],
            [
                ORIGINAL,
                "XY" + changed,
                "X" + changed,
                "X" + ORIGINAL,
                ORIGINAL,
            ],
        )

    def test_open_rename_rebinds_the_server_and_undo_only_changes_text(self):
        name = START + "-new.wsreq"
        data = run(BINARY, False, "renamed-ext")
        self.assertEqual([m[0] for m in data["messages"]], ["didOpen", "didClose", "didOpen", "didChange"])
        self.assertEqual([m[2] for m in data["messages"]], [1, None, 1, 2])
        edited = ORIGINAL.replace("abc", "edit")
        self.assertEqual(data["messages"][2][3], edited)
        self.assertEqual(data["messages"][3][4], [dict(text=edited)])
        self.assertTrue(all(START not in state for state in data["files"]))
        self.assertEqual([state[name].decode() for state in data["files"]], [ORIGINAL, edited, ORIGINAL])

    def test_ordered_edits_use_the_virtual_document_and_keep_the_old_disk_bytes(self):
        for case, name, original, edited in [
            ("open-edit-rename", "new.txt", ORIGINAL, "edit wave xyz\nsecond\n"),
            ("dirty-create", "new.txt", "", "aandb"),
            ("many-fold", START, ORIGINAL, "A\r\nB\rQ 🌊 xyz\nsecond\n"),
            ("switch", START, "", "start"),
        ]:
            with self.subTest(case=case):
                data = run(BINARY, False, case)
                self.assertEqual([state[name].decode() for state in data["files"]], [original, edited, original])
                if case == "switch":
                    self.assertTrue(all(state["last.txt"] == ORIGINAL.encode() for state in data["files"]))

    def test_every_invalid_batch_leaves_text_and_the_original_files_untouched(self):
        for case in (
            "reject-create-before-change",
            "reject-delete-before-change",
            "reject-rename-before-change",
            "stale-rename",
            "mixed-failure",
            "confirm-file",
            "open-overwrite",
            "split-surrogate",
            "check-revision",
            "overlap",
            "bad-protected",
            "encoded-parent",
        ):
            with self.subTest(case=case):
                data = run(BINARY, False, case)
                self.assertFalse(data["replies"][0]["applied"])
                self.assertEqual([m[0] for m in data["messages"]], ["didOpen"])
                self.assertEqual(data["files"][0], data["files"][1])
                self.assertEqual(set(data["files"][0]), {START, "other.txt"})

    def test_failed_file_operations_identify_the_rejected_component(self):
        from parity.workspace_files import trial

        for name, reason in [
            ("ancestor", "contains a symlink: ~/project/nested/inside"),
            ("symlink", "contains a symlink: ~/project/new.txt"),
            ("fifo", "not a regular file: ~/project/new.txt"),
            ("directory", "not a regular file: ~/project/new.txt"),
            ("large", "exceeds 16777216 bytes: ~/project/new.txt"),
        ]:
            with self.subTest(case=name):
                applied, message = trial(BINARY, False, name)
                self.assertFalse(applied)
                self.assertIn(reason, message)

    def test_protocol_rejects_links_and_protected_names_before_mutating_a_batch(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            home = Path(tmp).resolve()
            root = home / "project"
            outside = home / "outside.txt"

            def setup(folder):
                (folder / "alias").symlink_to(outside)
                (folder / "link").symlink_to(home, target_is_directory=True)
                (folder / ".git").mkdir()
                (folder / ".git/config").write_bytes(b"protected\n")

            targets = ["alias", "link/outside.txt", ".git/config", ".env.prod", "red.toml", ".ssh", "creds.pem"]
            requests = []
            for i, target in enumerate(targets):
                ops = [
                    dict(kind="delete", uri=(root / "other.txt").as_uri()),
                    dict(kind="create", uri=(root / target).as_uri(), options=dict(overwrite=True)),
                ]
                requests.append(dict(id=i, params=dict(edit=dict(documentChanges=ops))))
            with opened(BINARY, False, home, requests, prepare=setup) as (client, project, log):
                rows = wait_for(client, log, lambda r: len(response(r)) == len(requests))
                self.assertTrue(all(not ans["result"]["applied"] for ans in response(rows)))
                self.assertEqual(outside.read_bytes(), b"untouched\n")
                self.assertEqual((project / ".git/config").read_bytes(), b"protected\n")
                self.assertTrue((project / "alias").is_symlink())
                self.assertTrue((project / "link").is_symlink())
                self.assertEqual((project / "other.txt").read_text(), "uno 東京\n")
                self.assertEqual(
                    {p.name for p in project.iterdir()}, {START, "other.txt", "marker", "alias", "link", ".git"}
                )

    def test_the_highlight_marks_the_character_removed_even_when_text_returns_to_the_original(self):
        data = run(BINARY, False, "same-repeated")
        rows, cursor, _ = data["frames"][0]
        self.assertEqual(cursor[0], [7, 0])
        self.assertEqual(rows[0][1][3]["text"], " ")
        self.assertEqual(rows[0][1][3]["style"]["bg"]["Rgb"], dict(r=229, g=72, b=77))
        self.assertEqual(
            [state[START].decode() for state in data["files"]],
            [
                ORIGINAL,
                ORIGINAL.replace("abc ", "abc"),
                ORIGINAL,
            ],
        )
