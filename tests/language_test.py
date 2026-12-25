"""Drive Red's LSP fixture through real key events and nonblocking pipes."""

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

from terminal_test import BINARY, Editor

SERVER = Path(__file__).with_name("lsp_server.py").resolve()


@unittest.skipIf(sys.platform == "win32", "Unix process sessions")
class ServerLifetimeTest(unittest.TestCase):
    def test_only_an_unresponsive_server_takes_its_helper_with_it(self):
        from parity.lsp_processes import CASES, run

        for mode in CASES:
            with self.subTest(mode=mode):
                self.assertEqual(run(BINARY, False, mode), (True, mode == "normal"))


class MatchingServersTest(unittest.TestCase):
    def test_exact_names_pack_defaults_and_disabled_servers(self):
        from parity.multi_servers import trial

        for case, opens in (("exact-first", 1), ("pack", 2), ("disabled", 0)):
            with self.subTest(case=case):
                self.assertEqual(trial(BINARY, False, case), (opens, opens * 6, 0))

    def test_dirty_reload_preserves_the_running_server(self):
        from parity.multi_servers import trial

        self.assertEqual(trial(BINARY, False, "add-first"), (2, 11, 0))

    def test_save_as_uses_the_ready_formatter_and_keeps_both_documents_open(self):
        from parity.multi_servers import trial

        self.assertEqual(trial(BINARY, False, "save-second"), (4, 16, 1))


class FormatRetryTest(unittest.TestCase):
    def test_preserve_the_newer_edit_and_ignore_retired_request_ids(self):
        from parity.format_retry import run

        for case in ("change", "late", "force", "quit-file"):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="rk-retry-") as root:
                run(BINARY, False, Path(root).resolve(), case)

    def test_one_retry_before_write_or_cancel(self):
        from parity.format_save import run

        for case in ("retry-range", "retry-twice", "retry-insert", "broken-batch", "completion-shape"):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="rk-format-") as root:
                run(BINARY, False, Path(root).resolve() / "test", case)


class LanguageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-k1-lsp-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "file #é.rs"
        self.state = self.root / "lsp-state.json"

    def start(self, text, mode, *extra):
        self.file.write_bytes(text.encode("utf-8"))
        argv = [str(SERVER), "--mode", mode, "--state", str(self.state), *extra]
        cfg = self.root / "config/red-k1/config.toml"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(
            "[lsp.servers.rust]\nlanguage_id='rust'\nfile_extensions=['rs']\n"
            f"command={json.dumps(sys.executable)}\nargs={json.dumps(argv)}\n"
        )
        editor = Editor(self.root, [self.file.name])
        self.addCleanup(editor.close)
        self.synced(editor, text)
        return editor

    def synced(self, e, text):
        expected = hashlib.sha256(text.encode("utf-8")).hexdigest()

        def ready():
            if not self.state.exists():
                return False
            state = json.loads(self.state.read_text())
            self.assertNotIn("error", state)
            return state["sha256"] == expected

        e.wait(ready)
        return json.loads(self.state.read_text())

    def exercise(self, mode):
        text = "fn f() { /* 👋 */ }\r\n"
        e = self.start(text, mode)
        e.send("A💡")
        e.send("\x1b")
        first = self.synced(e, text[:-2] + "💡\r\n")
        self.assertGreater(first[mode], 0)
        e.send("u")
        second = self.synced(e, text)
        self.assertGreater(second["version"], first["version"])
        e.send("\x12")
        self.synced(e, text[:-2] + "💡\r\n")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), (text[:-2] + "💡\r\n").encode())

    def fixture(self, *options, text="👋xyz\r\n"):
        self.file.write_bytes(text.encode())
        log = self.root / "events"
        args = [str(SERVER.with_name("service_fixture.py")), str(log)]
        cfg = self.root / "config/red-k1/config.toml"
        cfg.parent.mkdir(parents=True)
        cfg.write_text(
            "[lsp.servers.rust]\nlanguage_id='rust'\nfile_extensions=['rs']\n"
            f"command={json.dumps(sys.executable)}\nargs={json.dumps(args)}\n"
        )
        e = Editor(self.root, [*options, self.file.name])
        self.addCleanup(e.close)
        e.wait(lambda: log.exists() and "didOpen" in log.read_text())
        return e, log

    def test_echo_filter_keeps_mixed_separators_and_only_publishes_real_edits(self):
        source = "head\none\r\ntwo\ntail"
        ed, log = self.fixture("-c", "formatting.on_save=false", text=source)
        ed.send("iZ", frame=False)
        ed.sees("Zhead")
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "NORMAL" in ed.screen and "textDocument/didChange" in log.read_text())
        ed.send(":2,3!tee received\r", frame=False)
        ed.sees("Shell finished")
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "Jobs ·" not in ed.screen)
        self.assertEqual((self.root / "received").read_bytes(), b"one\r\ntwo\n")
        ed.send(":w!\r", frame=False)
        ed.saved(self.file)
        self.assertEqual(self.file.read_bytes(), ("Z" + source).encode())
        ed.send("u", frame=False)
        ed.wait(lambda: "Zhead" not in ed.screen and "head" in ed.screen)
        ed.quit(":wq!\r")
        self.assertEqual(self.file.read_bytes(), source.encode())
        records = [json.loads(line) for line in log.read_text().splitlines()]
        change, save = "textDocument/didChange", "textDocument/didSave"
        events = [msg.get("method") for msg in records]
        self.assertEqual([m for m in events if m in (change, save)], [change, save] * 2)
        saved = [msg["params"]["text"] for msg in records if msg.get("method") == save]
        self.assertEqual(saved, ["Z" + source, source])

    def test_unmarked_subdirectory_uses_the_existing_workspace_server(self):
        editor, log = self.fixture("-c", 'lsp.servers.rust.root_markers=["project.cfg"]')
        nested = self.root / "src/extra.rs"
        nested.parent.mkdir()
        nested.write_text("fn target() {}\n")
        editor.send(":e src/extra.rs\r")
        editor.sees("fn target()")
        editor.wait(lambda: log.read_text().count("didOpen") == 2)
        records = [json.loads(line) for line in log.read_text().splitlines()]
        roots = [msg["params"]["rootUri"] for msg in records if msg.get("method") == "initialize"]
        self.assertEqual(roots, [self.root.as_uri()])
        opened = [
            msg["params"]["textDocument"]["uri"] for msg in records
            if msg.get("method") == "textDocument/didOpen"
        ]
        self.assertEqual(opened, [self.file.as_uri(), nested.as_uri()])

    def test_reload_reuses_unchanged_server_and_moves_every_open_buffer(self):
        editor, first = self.fixture("-c", "k1_lsp_commands=true")
        config = self.root / "config/red-k1/config.toml"
        original = config.read_text()
        other = self.root / "other.rs"
        other.write_text("fn other() {}\n")
        editor.send(":e other.rs\r")
        editor.sees("fn other()")
        editor.wait(lambda: first.read_text().count("didOpen") == 2)
        editor.send("A // unsaved")
        editor.sees("// unsaved")
        editor.send("\x1b")
        editor.sees("NORMAL")
        editor.send(":languages reload\r")
        editor.sees("reloaded 0 configured languages")
        # A new grammar can fail to load even if the TOML itself is valid.
        config.write_text(original + '\n[languages.invalid.grammar]\nbuiltin="does-not-exist"\n')
        editor.send(":languages reload\r")
        editor.sees("Language reload failed")
        editor.send("A!")
        editor.sees("unsaved!")
        editor.send("\x1b")
        editor.wait(lambda: first.read_text().count("didChange") >= 2)
        self.assertEqual(first.read_text().count('"method": "initialize"'), 1)
        self.assertNotIn("didClose", first.read_text())
        config.write_text(
            "[lsp.servers.rust]\nlanguage_id='rust'\nfile_extensions=['rs']\n"
            "command='/nonexistent/test-language-server'\n"
        )
        editor.send(":languages reload\r")
        editor.sees("Language reload failed")
        editor.send(":LspInfo\r")
        editor.sees("ready")
        self.assertNotIn("shutdown", first.read_text())
        second = self.root / "new-events"
        config.write_text(original.replace(str(first), str(second)))
        editor.send(":languages reload\r")
        editor.sees("reloaded 0 configured languages")
        editor.wait(lambda: second.exists() and second.read_text().count("didOpen") == 2)
        events = [json.loads(line) for line in second.read_text().splitlines()]
        opened = [m["params"]["textDocument"] for m in events if m.get("method") == "textDocument/didOpen"]
        self.assertCountEqual([doc["text"] for doc in opened], ["👋xyz\r\n", "fn other() {} // unsaved!\n"])
        editor.wait(lambda: "shutdown" in first.read_text())
        config.write_text("[lsp]\nenabled=false\n")
        editor.send(":languages reload\r")
        editor.sees("reloaded 0 configured languages")
        editor.wait(lambda: "shutdown" in second.read_text())
        editor.send(":LspInfo\r")
        editor.sees("No server attached")
        editor.quit()
        self.assertEqual(other.read_text(), "fn other() {}\n")

    def test_shared_server_routes_document_ids_and_replies_to_settings(self):
        project = self.root / "one"
        folder = project / "src"
        folder.mkdir(parents=True)
        (project / "project.cfg").write_text("marker\n")
        (folder / "first.js").write_text("function test() {}\n")
        (folder / "second.tsx").write_text("const x = <Test/>\n")
        cfg = self.root / "config/red-k1/config.toml"
        cfg.parent.mkdir(parents=True)
        # A relative server argument uses the editor working directory.
        log = self.root / "events.jsonl"
        argv = [str(SERVER.with_name("service_fixture.py")), "events.jsonl"]
        cfg.write_text(
            "[lsp.servers.shared]\n"
            f"command={json.dumps(sys.executable)}\nargs={json.dumps(argv)}\n"
            'env={RED_TEST_SETTINGS="yes"}\nworkspace_name="Example"\n'
            'root_markers=["project.cfg"]\ninitialization_options={mode="demo"}\n'
            'settings={demo={nested=12}, "demo.flat"=true}\n'
            'documents=[{language_id="javascript",file_extensions=["js"]},'
            '{language_id="typescriptreact",file_extensions=["tsx"]}]\n'
        )
        e = Editor(self.root, ["-c", "k1_lsp_commands=true", "one/src/first.js", "one/src/second.tsx"])
        self.addCleanup(e.close)

        def ready():
            if not log.exists():
                return False
            data = log.read_text()
            return data.count("didOpen") >= 2 and "config-test" in data

        e.wait(ready)
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        init = [m["params"] for m in rows if m.get("method") == "initialize"]
        self.assertEqual(len(init), 1)
        self.assertFalse((project / "events.jsonl").exists())
        self.assertEqual(init[0]["rootUri"], project.as_uri())
        self.assertEqual(init[0]["workspaceFolders"][0]["name"], "Example")
        self.assertEqual(init[0]["initializationOptions"], {"mode": "demo"})
        self.assertEqual(
            [
                m["params"]["textDocument"]["languageId"]
                for m in rows
                if m.get("method") == "textDocument/didOpen"
            ],
            ["javascript", "typescriptreact"],
        )
        reply = next(m for m in rows if m.get("id") == "config-test")
        self.assertEqual(
            reply["result"],
            [12, True, None, {"demo": {"nested": 12}, "demo.flat": True}],
        )
        e.send(":LspRestart\r")
        e.wait(lambda: log.read_text().count("didOpen") == 4)
        e.quit()

    def test_format_on_save_and_wait_before_quit(self):
        e, log = self.fixture()
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), "👋abc\r\n".encode())
        messages = [json.loads(s) for s in log.read_text().splitlines()]
        saved = [m for m in messages if m.get("method") == "textDocument/didSave"]
        self.assertEqual([m["params"]["text"] for m in saved], ["👋abc\r\n"])

    def test_format_on_save_in_a_split_finishes_before_editor_quit(self):
        e, log = self.fixture()
        e.send(":vsplit\r")
        e.sees("[2/2]")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), "👋abc\r\n".encode())
        rows = [json.loads(s) for s in log.read_text().splitlines()]
        self.assertEqual(sum(m.get("method") == "textDocument/didSave" for m in rows), 1)

    def test_forced_save_bypasses_automatic_formatting(self):
        editor, log = self.fixture()
        editor.quit(":wq!\r")
        self.assertNotIn("textDocument/formatting", log.read_text())
        self.assertEqual(self.file.read_bytes(), "👋xyz\r\n".encode())

    def test_format_on_save_never_writes_a_stale_result(self):
        e, log = self.fixture("-c", "formatting.on_save=true")
        e.send(":wq\r")
        e.wait(lambda: "formatting" in log.read_text())
        e.send("iZ")
        e.sees("Save cancelled")
        self.assertEqual(self.file.read_bytes(), "👋xyz\r\n".encode())
        self.assertFalse(
            any(
                json.loads(s).get("method") == "textDocument/didSave"
                for s in log.read_text().splitlines()
            )
        )
        e.send("\x1b")
        e.quit()

    def test_rename_open_files_is_unsaved_and_independently_undoable(self):
        second = self.root / "second.rs"
        second.write_text("old\n")
        e, _ = self.fixture("-c", "k1_lsp_commands=true")
        e.send(":e second.rs\r:bp\r:rename group\r")
        e.sees("2 edits in 2 buffers")
        e.sees("👋z")
        self.assertEqual(second.read_text(), "old\n")
        self.assertEqual(self.file.read_bytes(), "👋xyz\r\n".encode())
        e.send("u:bn\r")
        e.sees("xld")
        e.send("u")
        e.quit(":qa\r")

    def test_jump_keys_wait_for_the_request_and_recover_after_a_failure(self):
        from parity.definition_history import trial

        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-gd-") as tmp:
            for case in ("mapped-twice", "mapped-return", "mapped-empty", "error-waiting"):
                with self.subTest(case=case):
                    trial(BINARY, False, case, Path(tmp).resolve() / case)

    def test_language_errors_keep_details_and_offer_the_matching_tool(self):
        from parity.definition_messages import trial

        for case in ("repeat", "details", "tools", "cancel"):
            with self.subTest(case=case):
                trial(BINARY, False, case, self.root / case)

    def test_a_failed_jump_stops_only_the_outstanding_commands(self):
        from parity.jump_failures import trial

        for case in ("nested", "partial", "reached", "manual"):
            with self.subTest(case=case):
                trial(BINARY, False, case, self.root / case)

    def test_queued_edits_wait_for_the_actual_definition(self):
        from parity.definition_replay import CASES, GUARDS, trial

        for case in (*CASES, *GUARDS):
            with self.subTest(case=case):
                trial(BINARY, False, case, self.root / case)

    def test_vim_definition_uses_the_first_result_and_helix_keeps_the_picker(self):
        from parity.helix_language import trial

        for case in ("definition-many-vim", "definition-empty-vim", "choices"):
            with self.subTest(case=case):
                frames, _, calls = trial(BINARY, False, case)
                self.assertEqual([method for method, _ in calls], ["textDocument/definition"])
                self.assertEqual("LSP destinations" in "\n".join(frames[1][1][0]), case == "choices")

    @unittest.skipIf(sys.platform == "win32", "Uses temporary POSIX server launchers")
    def test_startup_failures_leave_edits_and_recovery_available(self):
        from parity.lsp_startup import trial

        for case in ("repair", "denied", "session-exit", "session-reject"):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="rk-lsp-", dir="/tmp") as home:
                trial(BINARY, False, Path(home).resolve() / "project", case)

    @unittest.skipIf(sys.platform == "win32", "Uses temporary POSIX server launchers")
    def test_navigation_capability_depends_on_the_server_executable(self):
        from parity.hover_initialize import trial

        for name in ("direct", "wrapper", "run", "indirect"):
            with self.subTest(name=name):
                trial(BINARY, False, name)

    def test_hover_returns_to_the_exact_source_position(self):
        from parity.hover_locations import run

        for case in ("vim-link-new", "vim-type-dirty", "helix-link-dirty"):
            with self.subTest(case=case), tempfile.TemporaryDirectory(prefix="rk-hover-") as home:
                run(BINARY, False, Path(home).resolve() / "project", case)

    def test_hover_actions_keep_their_arguments_and_explicit_selection(self):
        from parity.helix_language import trial

        for case in ("enter", "direct-vim", "cancel", "args-vim"):
            with self.subTest(case=case):
                trial(BINARY, False, "hover-command-" + case)

    def test_diagnostics_hover_and_definition(self):
        e, _ = self.fixture()
        e.wait(lambda: e.lines.get(2, "").startswith(""))
        self.assertIn("■ fixture diagnostic", e.lines[2])
        e.send("D")
        e.sees("fixture diagnostic")
        e.send("\x1b")
        e.send("K")
        e.sees("example function")
        e.send("\x1b")
        e.send("gd")
        e.sees("1:2")
        self.assertEqual(e.cursor, (7, 2))
        e.quit()

    def test_formatting_is_undoable_and_saves_publish_only_on_success(self):
        e, log = self.fixture()
        e.send(" f")
        e.sees("👋abc")
        e.send("u")
        e.sees("👋xyz")
        e.send("\x12")
        e.sees("👋abc")
        self.file.write_bytes(b"changed\n")
        e.send(":w\r")
        e.sees("changed on disk")
        e.send(":w!\r")
        e.saved(self.file)
        e.quit()
        events = [json.loads(line) for line in log.read_text().splitlines()]
        saves = [ev for ev in events if ev.get("method") == "textDocument/didSave"]
        self.assertEqual(len(saves), 1)
        self.assertEqual(saves[0]["params"]["text"], "👋abc\r\n")

    def test_reject_stale_and_cross_file_edits(self):
        # Only the explicit :format request should run in the stale-response test.
        e, log = self.fixture("-c", "formatting.on_save=false", "-c", "k1_lsp_commands=true")
        e.send(":rename z\r")
        e.sees("crosses documents")
        e.send(":format\r")
        e.wait(lambda: "formatting" in log.read_text())
        e.send("iX")
        e.sees("X👋xyz")
        e.sees("stale")
        e.send("\x1b")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), "X👋xyz\r\n".encode())

    def test_copilot_requires_explicit_opt_in_and_acceptance(self):
        self.file.write_text("text\n")
        log = self.root / "events"
        args = [str(SERVER.with_name("service_fixture.py")), str(log)]
        e = Editor(
            self.root,
            [
                "-c",
                f"copilot.command={json.dumps(sys.executable)}",
                "-c",
                f"copilot.args={json.dumps(args)}",
                self.file.name,
            ],
        )
        self.addCleanup(e.close)
        e.sees("NORMAL")
        e.send(":Copilot request\r")
        e.sees("Usage: Copilot")
        e.send(":Copilot complete\r")
        e.sees("Copilot is disabled")
        e.send("\x1b")
        e.sees("NORMAL")
        self.assertFalse(log.exists())
        e.send(":Copilot enable\r")
        e.wait(lambda: log.exists() and "initialized" in log.read_text())
        self.assertNotIn("didOpen", log.read_text())
        e.send("i\x1b\\")
        e.sees("suggestedtext")
        self.assertEqual(self.file.read_text(), "text\n")
        e.send("\x0c")
        e.sees("suggestedtext")
        e.send("\x1b")
        e.send("u")
        self.assertNotIn("suggestedtext", e.screen)
        e.quit(":q\r")

    def test_incremental(self):
        self.exercise("incremental")

    def test_full(self):
        self.exercise("full")

    def test_completion_rebases_the_prefix_and_following_edit_after_typing(self):
        release = self.root / "release"
        e = self.start("Glass Glasses\n👋  tail\n", "incremental", "--completion", "--release", str(release))
        e.send("jlaG")
        e.sees("buffer│")
        e.wait(lambda: json.loads(self.state.read_text())["completion_requests"] == 1)
        e.send("l")
        e.sees("👋 Gl tail")
        release.touch()
        e.sees("Globe()")
        e.send("\t")
        e.sees("👋 Globe next")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("u")
        e.sees("👋 Gl tail")
        e.send("\x12")
        e.sees("👋 Globe next")
        state = self.synced(e, "Glass Glasses\n👋 Globe next\n")
        self.assertEqual(state["completion_requests"], 1)
        self.assertEqual(state["position"], {"line": 1, "character": 4})
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "Glass Glasses\n👋 Globe next\n")

    def test_dismissal_rejects_the_pending_update_even_at_the_same_cursor(self):
        release = self.root / "release"
        e = self.start("Fellow\n", "incremental", "--completion", "--release", str(release))
        e.send("oF")
        e.sees("buffer│")
        e.wait(lambda: json.loads(self.state.read_text())["completion_requests"] == 1)
        e.send("\x05")
        e.wait(lambda: "buffer│" not in e.screen)
        release.touch()
        e.wait(lambda: json.loads(self.state.read_text()).get("answered") == 1)
        e.send("!")
        e.sees("F!")
        self.assertNotIn("FelixCandidate", e.screen)
        e.send("\x1b")
        e.sees("NORMAL")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "Fellow\nF!\n")

    def test_completion_trigger_and_commit_characters(self):
        e = self.start("obj", "incremental", "--completion")
        e.send("A.")
        e.sees("FelixCandidate")
        self.assertEqual(json.loads(self.state.read_text())["context"],
                         {"triggerKind": 2, "triggerCharacter": "."})
        e.send("\x05")
        e.wait(lambda: "FelixCandidate" not in e.screen)
        e.send("Z")
        e.sees("Zebra")
        e.send(";")
        e.sees("obj.Zebra;")
        e.send("\x1b")
        e.sees("NORMAL")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "obj.Zebra;")

    def test_mirrored_snippet_fields(self):
        e = self.start("", "incremental", "--completion")
        e.send("iM\x00")
        e.sees("MirrorCandidate")
        e.send("\r")
        e.sees("one=one two")
        e.send("abc\t👋\t!")
        e.sees("abc=abc 👋!")
        e.send("\x1b")
        self.synced(e, "abc=abc 👋!")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "abc=abc 👋!")

    def test_replacing_outer_field_skips_removed_nested_stop(self):
        e = self.start("", "incremental", "--completion")
        e.send("iN\x00")
        e.sees("NestedCandidate")
        e.send("\r")
        e.sees("outer inner:end")
        e.send("word\tlast\t")
        e.send("\x1b")
        self.synced(e, "word:last")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "word:last")

    def test_completion(self):
        e = self.start("", "incremental", "--completion")
        e.send("iF\x00")
        e.sees("FelixCandidate")
        e.sees("FelixOther")
        e.send("\r")
        e.sees("INSERT")
        e.send("\x1b")
        self.synced(e, "FelixCandidate")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "FelixCandidate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
