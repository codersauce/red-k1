"""Assert context disclosure, review, save, cancellation and stale-edit checks."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from terminal_test import Editor

HERE = Path(__file__).resolve().parent


class AssistTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-k1-assist-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "file.txt"
        self.file.write_text("first\nsecond\n")
        self.provider = self.root / "provider"
        shutil.copyfile(HERE / "agent_fixture.py", self.provider)
        self.provider.chmod(0o755)
        self.log = self.root / "provider.events"

    def start(self, backend="codex", path="file.txt", options=(), *, preview=True, review=False):
        option = "command" if backend == "codex" else "claude_command"
        e = Editor(
            self.root,
            [
                "-c",
                f"agent.{option}={json.dumps(str(self.provider))}",
                "-c",
                f"agent.backend={backend}",
                *(("-c", "inline_context_preview=true") if preview else ()),
                *(("-c", "agent.auto_apply_inline_edits=false") if review else ()),
                *options,
                path,
            ],
        )
        self.addCleanup(e.close)
        e.sees("NORMAL")
        return e

    def history(self, e, name):
        e.send(f":InlineHistoryExport {name}.json\r")
        e.sees(f"exported inline history to {name}.json")
        return json.loads((self.root / f"{name}.json").read_text())["conversations"]

    def check_origin(self, name, turn):
        path = self.root / f"state/red-k1/workspace-{name}.json"
        saved = json.loads(path.read_text())
        nodes = saved["buffers"][0]["undo_history"]["nodes"]
        edits = [node["transaction"] for node in nodes]
        tx = next(edit for edit in edits if edit["id"] == turn["transaction_id"])
        self.assertEqual(tx["origin"], {
            "kind": "agent", "session_id": turn["session_id"], "turn_id": turn["request_id"],
        })
        self.assertEqual(tx["label"], "inline assist")
        self.assertEqual(edits[-1]["origin"], {"kind": "user"})

    def test_unsent_draft_tracks_edits_and_stays_out_of_exports_and_snapshots(self):
        e = self.start(preview=False)
        e.send("j irewrite later")
        e.sees("> rewrite later")
        e.send("\x1b")
        e.sees("Unsent inline prompt")
        e.send("s")
        e.sees("Draft · rewrite later")
        e.send("ggOnew line")
        e.send("\x1b")
        e.sees("new line")
        self.assertEqual(self.history(e, "unsent"), [])
        e.send(":SessionSave drafts\r")
        e.sees("Saved workspace")
        saved = (self.root / "state/red-k1/workspace-drafts.json").read_text()
        self.assertNotIn("rewrite later", saved)
        e.sees("1:8")
        e.send(" H")
        e.sees("file.txt:3")
        e.send("q")
        e.sees("1:8")
        e.send(" H\r")
        e.sees("> rewrite later")
        e.send("\x1b")
        e.sees("Unsent inline prompt")
        e.send("d")
        e.wait(lambda: "Unsent inline prompt" not in e.screen and "  3 second" in e.screen)
        self.assertNotIn("1 new line", e.screen)
        e.send("k")
        e.sees("1 new line")
        self.assertFalse(self.log.exists())
        self.assertNotIn("Draft ·", e.screen)
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "new line\nfirst\nsecond\n")

    def test_inline_enter_sends_once_after_trimming_and_only_with_a_prompt(self):
        e = self.start(preview=False, options=("-c", "agent.auto_apply_inline_edits=false"))
        e.send("jvll i")
        e.sees("Inline assist · line 2 selection")
        e.send("\r", frame=False)
        e.send("   rephrase   \x13", frame=False)
        e.sees("rephrase")
        self.assertFalse(self.log.exists())
        e.send("\r")
        e.sees("Result ready · not applied")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        events = [json.loads(entry) for entry in self.log.read_text().splitlines()]
        turns = [entry for entry in events if entry["method"] == "turn/start"]
        self.assertEqual(len(turns), 1)
        payload = json.loads(turns[0]["params"]["input"][0]["text"])
        self.assertEqual(payload["source"], "sec")
        self.assertEqual(payload["instruction"], "rephrase")
        e.send("d")
        e.sees("declined")
        e.quit()
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")

    def test_changed_source_does_not_retarget_a_saved_draft(self):
        e = self.start(preview=False)
        e.send(" itask")
        e.sees("> task")
        e.send("\x1b")
        e.sees("Unsent inline prompt")
        e.send("s")
        e.sees("Draft · task")
        e.send("liX")
        e.send("\x1b")
        e.sees("fXirst")
        e.send(" H")
        e.sees("Draft · source changed")
        e.send("\r")
        e.sees("draft target changed")
        e.sees("[draft] task")
        self.assertFalse(self.log.exists())
        e.send("Dyq")
        e.sees("fXirst")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "fXirst\nsecond\n")

    def test_auto_apply_is_a_single_unsaved_edit_and_keeps_its_review(self):
        e = self.start(preview=False)
        e.send(" iautomatic\r")
        e.sees("Applied to buffer (unsaved)")
        self.assertNotIn("PROPOSED", e.screen)
        self.assertIn("Edited", e.screen)
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        e.send("v")
        e.sees("Inline changes")
        self.assertIn("undo edit", e.screen)
        e.send("u")
        e.sees("Historical diff")
        e.send("\x1b")
        e.sees("Inline edit undone")
        turn = self.history(e, "automatic")[0]["turns"][0]
        self.assertEqual(turn["state"], "completed")
        self.assertEqual(turn["disposition"], "undone")
        self.assertTrue(turn["transaction_id"])
        self.assertEqual(turn["before"], "first\n")
        self.assertEqual(turn["result"]["replacement"], "Edited\n")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")

    def test_auto_apply_selected_bytes_then_explicit_save_and_undo(self):
        e = self.start(preview=False)
        e.send("jvll ishorter\r")
        e.sees("Applied to buffer (unsaved)")
        self.assertIn("Editedond", e.screen)
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        e.send("\x1b")
        e.wait(lambda: "Applied to buffer" not in e.screen)
        e.send(":w\r")
        e.saved(self.file)
        self.assertEqual(self.file.read_bytes(), b"first\nEditedond\n")
        e.send("u")
        e.sees("second")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")

    def test_auto_apply_undo_shortcut_leaves_no_pending_proposal(self):
        e = self.start(preview=False)
        e.send(" iautomatic\r")
        e.sees("Applied to buffer (unsaved)")
        e.send("u")
        e.sees("Inline edit undone")
        self.assertNotIn("Edited", e.screen)
        self.assertIn("first", e.screen)
        e.quit(":q\r")

    def test_auto_apply_rejects_provider_chosen_files_and_identical_text(self):
        e = self.start(preview=False)
        e.send(" iwrong destination\r")
        e.sees("Unexpected inline result field")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send(" isame text\r")
        e.sees("Test proposal")
        self.assertNotIn("PROPOSED", e.screen)
        e.send("\x1b")
        e.sees("NORMAL")
        e.quit(":q\r")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        self.assertFalse((self.root / "other.txt").exists())

    def test_wider_edit_requires_review_then_one_unsaved_transaction(self):
        e = self.start(preview=False)
        e.send(" iwider\r")
        e.sees("Wider edit")
        self.assertIn("lines 1–2", e.screen)
        self.assertIn("Keep both lines together", e.screen)
        self.assertIn("Review required", e.screen)
        e.send("as", frame=False)
        e.pump_for(0.15)
        self.assertIn("Review required", e.screen)
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        e.send("\r")
        e.sees("Wider edit proposed · not applied")
        for line in ("-first", "-second", "+red", "+blue"):
            self.assertIn(line, e.screen)
        e.send("a")
        e.sees("Applied to buffer (unsaved)")
        self.assertIn("red", e.screen)
        self.assertIn("blue", e.screen)
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        e.send("\x1b")
        e.wait(lambda: "Applied to buffer" not in e.screen)
        t = self.history(e, "wider")[0]["turns"][0]
        self.assertEqual(t["before"], "first\nsecond\n")
        self.assertEqual(t["result"]["expanded_scope"]["before"], t["before"])
        self.assertEqual(t["location"]["end_char"], 9)
        self.assertTrue(t["allow_expansion"])
        self.assertTrue(t["transaction_id"])
        e.send("u")
        e.sees("second")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")

    def test_wider_edit_rechecks_the_revision_after_review(self):
        e = self.start(preview=False)
        e.send(" iwider\r")
        e.sees("Wider edit")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("jA!\x1b")
        e.sees("second!")
        e.send(":AgentResult\r")
        e.sees("Source changed · review only")
        e.send("v")
        e.sees("Wider edit proposed")
        self.assertNotIn("apply wider edit", e.screen)
        e.send("a")
        e.sees("Target changed")
        e.send("d")
        e.sees("declined")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond!\n")

    def test_expansion_cannot_change_files_or_widen_an_explicit_selection(self):
        for prompt, failure in (
            ("viw iwider", "Cannot expand an explicit selection"),
            (" iwider other", "Unexpected field in wider edit"),
            (" iwider stale", "different revision"),
            (" iwider disjoint", "must contain and extend"),
            (" iwider mismatch", "must contain and extend"),
            (" iwider same", "must contain and extend"),
            (" iwider outside", "must contain and extend"),
        ):
            with self.subTest(prompt=prompt):
                e = self.start(preview=False)
                e.send(prompt + "\r", frame=False)
                e.sees(failure)
                self.assertNotIn("PROPOSED", e.screen)
                e.send("\x1b")
                e.sees("NORMAL")
                e.quit(":q\r")
                self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
                self.assertFalse((self.root / "other.txt").exists())

    def test_history_tracks_approval_undo_and_scalar_offsets(self):
        e = self.start(review=True)
        e.send("j irewrite this\x13")
        e.sees("PROPOSED")
        e.send("\x1b")
        e.sees("NORMAL")
        proposal = self.history(e, "proposal")[0]["turns"][0]
        self.assertEqual(proposal["prompt"], "rewrite this")
        self.assertEqual(proposal["before"], "second")
        self.assertEqual(proposal["state"], "ready")
        self.assertEqual(proposal["result"]["replacement"], "Edited")
        self.assertIsNone(proposal["transaction_id"])
        e.send(":AgentResult\ra")
        e.sees("Applied without saving")
        kept = self.history(e, "kept")[0]["turns"][0]
        self.assertEqual(kept["state"], "completed")
        self.assertEqual(kept["disposition"], "kept")
        self.assertTrue(kept["transaction_id"])
        self.assertEqual(kept["session_id"], "test")
        self.assertNotIn(kept["request_id"], ("turn", kept["transaction_id"]))
        self.assertEqual(kept["change_summary"]["hunks"], [{"start_char": 0, "end_char": 6}])
        e.send("u")
        e.sees("second")
        undone = self.history(e, "undone")[0]["turns"][0]
        self.assertEqual(undone["disposition"], "undone")
        e.send("\x12")
        e.sees("Edited")
        e.send("ggI雪👋")
        e.sees("雪👋first")
        e.send("\x1b")
        e.sees("NORMAL")
        shifted = self.history(e, "shifted")[0]["turns"][0]
        self.assertEqual(shifted["transaction_id"], kept["transaction_id"])
        self.assertEqual(shifted["disposition"], "kept")
        self.assertEqual(shifted["location"]["start_char"], 8)
        self.assertEqual(shifted["location"]["end_char"], 14)
        e.send(" H")
        e.sees("✓ Applied")
        e.sees("Unsaved")
        e.send("g")
        e.sees("2:1")
        e.send(":SessionSave records\r")
        e.sees("Saved workspace")
        e.quit()
        self.assertEqual(self.file.read_text(), "first\nsecond\n")
        self.check_origin("records", kept)
        events = self.log.read_bytes()
        again = Editor(self.root, ["--session", "records"])
        self.addCleanup(again.close)
        again.sees("Edited")
        again.send(" H")
        again.sees("rewrite this")
        again.sees("✓ Applied")
        again.send("q:SessionSave restored\r")
        again.sees("Saved workspace")
        again.quit()
        self.check_origin("restored", kept)
        self.assertEqual(self.log.read_bytes(), events)

    def test_stepping_away_from_a_request_and_declining_leave_history(self):
        e = self.start()
        e.send(" islow\x13")
        e.sees("Waiting")
        e.send("\x1b")
        e.sees("Agent result ready")
        e.send(" N")
        e.sees("PROPOSED")
        e.sees("Test proposal")
        e.send("d")
        e.sees("Proposal declined")
        e.send(" islow\x13")
        e.sees("Waiting")
        e.send("\x03")
        e.sees("stopped")
        groups = self.history(e, "cancelled")
        self.assertEqual([g["turns"][0]["state"] for g in groups], ["declined", "cancelled"])
        e.quit()
        self.assertEqual(self.file.read_text(), "first\nsecond\n")

    def test_opt_out_preserves_live_history_only(self):
        e = self.start(options=("-c", "persist_inline_history=false"), review=True)
        e.send(" iremember in memory\x13")
        e.sees("PROPOSED")
        e.send("d")
        e.sees("declined")
        e.send(" H")
        e.sees("remember in memory")
        e.send("q:SessionSave ephemeral\r")
        e.sees("Saved workspace")
        e.quit()
        data = (self.root / "state/red-k1/workspace-ephemeral.json").read_text()
        self.assertEqual(json.loads(data)["inline_history"]["conversations"], [])
        self.assertNotIn("remember in memory", data)
        self.assertNotIn("Test proposal", data)

    def test_continue_previews_previous_turns_before_explicit_send(self):
        e = self.start(review=True)
        e.send("jvll ireword\x13")
        e.sees("PROPOSED")
        e.send("d")
        e.sees("declined")
        old = self.log.read_bytes()
        e.send(" Hr")
        e.sees("EARLIER DISCUSSION")
        e.sees("reword")
        self.assertEqual(self.log.read_bytes(), old)
        e.send("second request\x13")
        e.sees("PROPOSED")
        e.send("d")
        e.sees("declined")
        messages = [json.loads(line) for line in self.log.read_text().splitlines()]
        requests = [m for m in messages if m.get("method") == "turn/start"]
        self.assertEqual(len(requests), 2)
        payload = json.loads(requests[-1]["params"]["input"][0]["text"])
        self.assertEqual(payload["source"], "sec")
        self.assertIn("Outcome: declined", payload["earlier_discussion"])
        groups = self.history(e, "discussion")
        self.assertEqual(len(groups), 1)
        self.assertEqual([t["prompt"] for t in groups[0]["turns"]], ["reword", "second request"])
        e.send(" HR")
        e.sees("Recheck this earlier request")
        e.send("\x1b")
        e.sees("NORMAL")
        e.quit()

    def test_context_apply_and_undo(self):
        e = self.start(review=True)
        e.send("jvll i")
        e.sees("CONTEXT TO SEND")
        e.sees("3 bytes")
        e.send("rewrite")
        self.assertFalse(self.log.exists())
        e.send("\x13")
        e.sees("PROPOSED")
        sent = [json.loads(line) for line in self.log.read_text().splitlines()]
        turn = next(x for x in sent if x.get("method") == "turn/start")
        self.assertEqual(
            json.loads(turn["params"]["input"][0]["text"])["source"], "sec"
        )
        e.send("a")
        e.sees("Editedond")
        self.assertEqual(self.file.read_text(), "first\nsecond\n")
        e.send("u")
        e.sees("second")
        e.quit(":q\r")

    def test_decline_and_save(self):
        e = self.start("claude", review=True)
        e.send(" ireplace\x13")
        e.sees("PROPOSED")
        e.send("d")
        e.sees("declined")
        e.send(" ireplace\x13")
        e.sees("Claude fixture")
        e.send("s")
        e.saved(self.file)
        self.assertEqual(self.file.read_text(), "Edited\nsecond\n")
        e.quit(":q\r")

    def test_only_the_acknowledged_provider_turn_can_supply_a_replacement(self):
        e = self.start(review=True)
        for prompt in ("late", "reordered"):
            e.send(f" i{prompt}\x13")
            e.sees("PROPOSED")
            e.sees("Test proposal")
            self.assertNotIn("Stale reply", e.screen)
            e.send("a")
            e.sees("Edited")
            e.send("u")
            e.sees("first")
        e.send(" imissing turn\x13")
        e.sees("Missing turn identifier")
        e.send("\x1b")
        e.quit(":q\r")
        self.assertEqual(self.file.read_text(), "first\nsecond\n")

    def test_same_buffer_in_another_split_cannot_accept_the_proposal(self):
        e = self.start(review=True)
        e.send(" irewrite\x13")
        e.sees("PROPOSED")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("\x17v")
        e.sees("│")
        e.send(":AgentResult\ra")
        e.sees("Target changed")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("\x17h")
        e.send(":AgentResult\ra")
        e.sees("Applied without saving")
        e.sees("Edited")
        e.send("u")
        e.sees("first")
        e.quit()
        self.assertEqual(self.file.read_text(), "first\nsecond\n")

    def test_background_edit_invalidates_proposal(self):
        e = self.start()
        e.send(" islow\x13")
        e.sees("Waiting")
        e.send("\x1b")
        e.send("iX")
        e.send("\x1b")
        e.sees("Agent result ready")
        e.send(":AgentResult\ra")
        e.sees("Target changed")
        e.send("d")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "Xfirst\nsecond\n")

    def test_stop_and_read_only_chat(self):
        e = self.start()
        e.send(" islow\x13")
        e.sees("Waiting")
        e.send("\x03")
        e.sees("stopped")
        e.send(":Ask ask\r\x13")
        e.sees("Test proposal")
        self.assertNotIn("PROPOSED", e.screen)
        e.send("\x1b")
        e.quit(":q\r")

    def test_refuse_tool_requirement_and_sensitive_paths(self):
        e = self.start()
        (self.root / "hooks").touch()
        e.send(" itest\x13")
        e.sees("Managed tool")
        self.assertNotIn("thread/start", self.log.read_text())
        e.send("\x1b")
        secret = self.root / ".env"
        secret.write_bytes(b"first\nsecond\n")
        e.send(":e .env\r i")
        e.sees("Sensitive path")
        e.send("dd")
        e.sees("Esc to resume")
        e.send("\x1b")
        e.send(":w!\r")
        e.saved(secret)
        self.assertEqual(secret.read_bytes(), b"first\nsecond\n")
        e.quit()

    def test_disabled_inline_keeps_draft_keys_local(self):
        for backend in ("codex", "claude"):
            with self.subTest(backend=backend):
                e = self.start(backend, preview=False, options=("-c", "disable_ai=true"))
                e.send(" idd\r", frame=False)
                e.sees("Inline assist failed")
                e.sees("agent support is disabled")
                e.send("\x1b")
                e.sees("Stopped · dd")
                e.send(":w!\r")
                e.saved(self.file)
                self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
                e.quit()
                self.assertFalse(self.log.exists())

    def test_disabled_context_preview_requires_escape_before_editing(self):
        e = self.start(options=("-c", "disable_ai=true"))
        for key in (" i", ":Ask\r"):
            e.send(key + "dd", frame=False)
            e.sees("Esc to resume")
            e.send("\x1b")
            e.send(":w!\r")
            e.saved(self.file)
            self.assertEqual(self.file.read_bytes(), b"first\nsecond\n")
        e.quit()
        self.assertFalse(self.log.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
