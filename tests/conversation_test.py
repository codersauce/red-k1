"""Drive the bundled Agent with only an isolated project and local stdio fixture."""

import json
from pathlib import Path
import shutil
import tempfile
import time
import unittest

from terminal_test import Editor, existing_user


class ConversationTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="rk-conversation-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "demo.txt"
        self.file.write_bytes("first\nsecond\nthird\n".encode())
        self.events = self.root / "conversation.events"
        self.provider = self.root / "provider"
        shutil.copyfile(Path(__file__).with_name("conversation_fixture.py"), self.provider)
        self.provider.chmod(0o700)
        existing_user(self.root)
        self.prefs = self.root / "config/red-k1/preferences.json"
        prior = json.loads(self.prefs.read_text())
        self.prefs.write_text(json.dumps({**prior, "unrelated": "preserved"}))

    def start(self, file="demo.txt", *, native=False, plugin_commands=False):
        ed = Editor(self.root, [
            *(["-c", "k1_plugin_commands=true"] if plugin_commands else []),
            "-c", f'agent.command="{self.provider}"',
            "-c", f"agent.native_codex={str(native).lower()}",
            "-c", "lsp.enabled=false", "-c", "updates.mode=off",
            "-c", "clipboard.enabled=false", file,
        ])
        self.addCleanup(ed.close)
        ed.sees("NORMAL")
        return ed

    def records(self):
        if not self.events.exists():
            return []
        return [json.loads(line) for line in self.events.read_bytes().split(b"\n")[:-1]]

    def calls(self, method="turn/start"):
        return [m["params"] for m in self.records() if m.get("method") == method]

    def begin(self, ed, prompt):
        ed.send(" A", frame=False)
        ed.sees("Agent prompt")
        ed.send(prompt + "\r", frame=False)

    def test_block_selection_matches_the_two_contexts_and_the_next_edit(self):
        from parity.agent_selection import run
        from terminal_test import BINARY

        for case in ("indent", "inside-wide", "reverse-indent", "full-tab"):
            with self.subTest(case=case):
                run(BINARY, False, self.root / case, case)

    def test_clearing_visual_comments_leaves_only_the_caret_as_an_edit_target(self):
        from parity.sample_comments import CLEAR, trial
        from terminal_test import BINARY

        for case in CLEAR:
            with self.subTest(case=case):
                trial(BINARY, False, case)

    def test_only_configured_features_and_exact_mcp_names_are_enabled(self):
        self.prefs.with_name("config.toml").write_text("""
[agent]
args = ["--fixture-arg", "one two"]
env = { RED_FIXTURE_LABEL = "explicit" }
enabled_mcp_servers = ["asset", "not-installed"]
enabled_codex_features = ["apps", "orchestrator_mcp"]
""")
        (self.root / "runtime-policy.json").write_text(json.dumps({
            "servers": {"asset": {"secret": "omit-me"}, "asset-other": {"enabled": True}},
            "requirements": {"featureRequirements": {"hooks": True, "apps": True}},
        }))
        ed = self.start()
        self.begin(ed, "policy check")
        ed.sees("Fixture answer")
        launch, = self.calls("fixture/launch")
        self.assertEqual(launch["args"][:4], ["app-server", "--stdio", "--fixture-arg", "one two"])
        self.assertIn("features.apps=true", launch["args"])
        self.assertIn("features.plugins=false", launch["args"])
        self.assertEqual(launch["tag"], "explicit")
        start, = self.calls("thread/start")
        config = start["config"]
        self.assertEqual(config["mcp_servers"], {"asset": {"enabled": True}, "asset-other": {"enabled": False}})
        self.assertTrue(config["orchestrator"]["mcp"]["enabled"])
        self.assertTrue(config["features"]["hooks"])
        self.assertFalse(config["features"]["plugins"])
        self.assertNotIn("omit-me", json.dumps(start))
        self.assertNotIn("web_search", config)
        self.assertIn("apply_edits", start["baseInstructions"])
        self.assertEqual(len(start["dynamicTools"]), 20)

    def test_ungranted_required_extension_prevents_the_thread_and_turn(self):
        (self.root / "runtime-policy.json").write_text(json.dumps({
            "requirements": {"featureRequirements": {"plugins": True}},
        }))
        ed = self.start()
        self.begin(ed, "do not send")
        ed.sees("Managed Codex requirements")
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls())

    def test_direct_enter_sends_exact_text_and_editor_only_policy(self):
        ed = self.start()
        ed.send(" A")
        ed.sees("Agent prompt")
        ed.send("\r")
        ed.sees("Prompt is empty")
        ed.send("\x1b[200~one\r\n二 é\x1b[201~")
        ed.sees("二 é")
        ed.send("\x13", frame=False)
        self.assertFalse(self.events.exists())
        ed.send("\r", frame=False)
        ed.sees("Fixture answer 1.")
        ed.sees("Worked for")
        self.assertEqual(len(self.calls("thread/start")), 1)
        thread, = self.calls("thread/start")
        self.assertEqual(thread["sandbox"], "read-only")
        self.assertEqual(thread["environments"], [])
        self.assertEqual(thread["approvalPolicy"], "never")
        self.assertFalse(thread["config"]["features"]["hooks"])
        call, = self.calls()
        self.assertEqual(call["input"][0], {"type": "text", "text": "one\n二 é"})
        self.assertEqual(call["sandboxPolicy"], {"type": "readOnly"})
        self.assertIn("first\nsecond\nthird\n", call["input"][1]["text"])
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def test_turn_reuse_is_an_undoable_draft_until_the_user_sends_it(self):
        ed = self.start()
        self.begin(ed, "test this prompt")
        ed.sees("Fixture answer 1.")
        ed.sees("Ask a follow-up")
        ed.send("draft 👋")
        ed.send("\tm")
        ed.sees("Turn actions")
        ed.send("reu\r")
        ed.sees("Replace unsent draft?")
        ed.send("y")
        ed.sees("Prompt loaded, nothing sent")
        # A resize can repaint the composer before Escape leaves Insert.
        # Wait for the cursor on the last letter so u cannot become Alt-u.
        x, y = ed.native_cursor
        ed.send("\x1b")
        ed.wait(lambda: ed.native_cursor == (x - 1, y))
        ed.send("u")
        ed.sees("draft 👋")
        self.assertEqual(len(self.calls()), 1)
        ed.send("\x12")
        ed.send("A again\r", frame=False)
        ed.sees("Fixture answer 2.")
        self.assertEqual([m["input"][0]["text"] for m in self.calls()],
                         ["test this prompt", "test this prompt again"])
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def test_queued_approval_cannot_outlast_the_delay_while_terminal_output_blocks(self):
        ed = self.start(native=True)
        self.begin(ed, "queued keys")
        ed.sees("Trust this workspace?")
        ed.send("\x1b[C\r", frame=False)
        # Stop reading to let a repaint fill the PTY. Whether or not the
        # write blocks, these early keys must never select Trust.
        time.sleep(0.43)
        ed.send("\x1b", frame=False)
        ed.sees("Retry the saved prompt")
        ed.sees("queued keys")
        self.assertFalse(self.events.exists())
        self.assertNotIn("native_codex_workspaces", json.loads(self.prefs.read_text()))

    def test_decline_then_retry_requires_fresh_consent_and_keeps_the_draft(self):
        ed = self.start(native=True)
        self.begin(ed, "save this prompt")
        ed.sees("Trust this workspace?")
        # Typeahead during setup and bracketed paste cannot approve.
        ed.send("\x1b[C\r", frame=False)
        ed.pump_for(0.42)
        ed.send("\x1b[200~l\r\x1b[201~y", frame=False)
        ed.send("\r", frame=False)
        ed.sees("Retry the saved prompt")
        ed.sees("save this prompt")
        self.assertFalse(self.events.exists())
        self.assertNotIn("native_codex_workspaces", json.loads(self.prefs.read_text()))
        ed.send("\r", frame=False)
        ed.sees("Trust this workspace?")
        self.assertFalse(self.events.exists())
        ed.pump_for(0.42)
        ed.send("\x1b[C\x1b[C\r", frame=False)
        ed.sees("Fixture answer 1.")
        prefs = json.loads(self.prefs.read_text())
        self.assertEqual(prefs["native_codex_workspaces"], [str(self.root)])
        self.assertEqual(prefs["unrelated"], "preserved")
        call, = self.calls()
        self.assertEqual(call["input"][0]["text"], "save this prompt")
        self.assertNotIn("sandboxPolicy", call)
        self.assertNotIn("needs attention", ed.screen)

    def test_hidden_time_cannot_arm_restored_workspace_buttons(self):
        ed = self.start(native=True)
        self.begin(ed, "keep this local")
        ed.sees("Trust this workspace?")
        ed.resize(90, 5)
        ed.sees("Resize or Esc to cancel")
        time.sleep(0.42)
        ed.resize(96, 26)
        ed.sees("Trust this workspace?")
        # A queued arrow and Enter must not approve a newly visible dialog.
        ed.send("\x1b[C\r", frame=False)
        ed.send("\x1b", frame=False)
        ed.sees("Retry the saved prompt")
        ed.sees("keep this local")
        self.assertFalse(self.events.exists())
        self.assertNotIn("native_codex_workspaces", json.loads(self.prefs.read_text()))

    def pending_workspace(self, *, gate=None, native=True):
        # Keep the helper, its log and the profile independent of the
        # directory under review. The two copies have identical content.
        work = self.root / "project"
        other = self.root / "other"
        for folder in (work, other):
            folder.mkdir()
            shutil.copyfile(self.file, folder / "demo.txt")
        if gate:
            (self.root / "runtime-policy.json").write_text(json.dumps({"wait_for_release_at": gate}))
        env = {"HOME": str(self.root), "XDG_CONFIG_HOME": str(self.root / "config"),
               "XDG_STATE_HOME": str(self.root / "state"), "XDG_CACHE_HOME": str(self.root / "cache"),
               "XDG_DATA_HOME": str(self.root / "data")}
        ed = Editor(work, [
            "-c", f'agent.command="{self.provider}"', "-c", f"agent.native_codex={str(native).lower()}",
            "-c", "lsp.enabled=false", "-c", "updates.mode=off", "-c", "clipboard.enabled=false", "demo.txt",
        ], env=env, fresh=True)
        self.addCleanup(ed.close)
        ed.sees("NORMAL")
        if native:
            self.begin(ed, "check local draft")
            ed.sees("Trust this workspace?")
            self.assertFalse(self.events.exists())
            ed.pump_for(0.48)
        return ed, work, other

    def stale_consent(self, replacement):
        ed, work, other = self.pending_workspace()
        work.rename(self.root / "previous")
        if replacement == "new":
            other.rename(work)
        elif replacement == "link":
            work.symlink_to(other, target_is_directory=True)
        ed.send("\x1b[C\r", frame=False)
        ed.sees("Retry the saved prompt")
        ed.sees("check local draft")
        self.assertNotIn("native_codex_workspaces", json.loads(self.prefs.read_text()))
        self.assertFalse(self.events.exists())
        self.assertEqual(json.loads(self.prefs.read_text())["unrelated"], "preserved")

    def test_directory_replacement_expires_workspace_consent(self):
        self.stale_consent("new")

    def test_missing_directory_expires_workspace_consent(self):
        self.stale_consent("gone")

    def test_redirected_directory_expires_workspace_consent(self):
        self.stale_consent("link")

    def check_replacement_during_startup(self, gate):
        ed, work, other = self.pending_workspace(gate=gate)
        ed.send("\x1b[C\r", frame=False)
        ed.wait(lambda: self.calls(gate))
        self.assertEqual(json.loads(self.prefs.read_text())["native_codex_workspaces"], [str(work)])
        work.rename(self.root / "previous")
        other.rename(work)
        (self.root / "release").touch()
        ed.sees("Retry the saved prompt")
        ed.sees("check local draft")
        self.assertEqual(len(self.calls("thread/start")), int(gate == "thread/start"))
        self.assertFalse(self.calls())

    def test_confirmation_cannot_start_a_thread_after_directory_replacement(self):
        self.check_replacement_during_startup("configRequirements/read")

    def test_confirmation_cannot_send_a_turn_after_directory_replacement(self):
        self.check_replacement_during_startup("thread/start")

    def revoke_workspace(self, work):
        values = json.loads(self.prefs.read_text())
        self.assertEqual(values["native_codex_workspaces"], [str(work)])
        values["native_codex_workspaces"] = []
        self.prefs.write_text(json.dumps(values))

    def test_revoke_trust_before_thread_start(self):
        gate = "configRequirements/read"
        ed, work, _ = self.pending_workspace(gate=gate)
        ed.send("\x1b[C\r", frame=False)
        ed.wait(lambda: self.calls(gate))
        self.revoke_workspace(work)
        (self.root / "release").touch()
        ed.sees("Retry the saved prompt")
        ed.sees("check local draft")
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls())
        self.assertEqual(json.loads(self.prefs.read_text())["native_codex_workspaces"], [])

    def test_revoke_trust_between_turns(self):
        ed, work, _ = self.pending_workspace()
        ed.send("\x1b[C\r", frame=False)
        ed.sees("Fixture answer 1.")
        self.revoke_workspace(work)
        ed.send("second prompt\r", frame=False)
        ed.sees("Retry the saved prompt")
        ed.sees("second prompt")
        self.assertEqual([call["input"][0]["text"] for call in self.calls()], ["check local draft"])
        self.assertEqual(json.loads(self.prefs.read_text())["native_codex_workspaces"], [])
        ed.send("\r", frame=False)
        ed.sees("Trust this workspace?")
        self.assertEqual(len(self.calls()), 1)
        ed.pump_for(0.48)
        ed.send("\x1b[C\r", frame=False)
        ed.wait(lambda: len(self.calls()) == 2)
        self.assertEqual(self.calls()[-1]["input"][0]["text"], "second prompt")
        self.assertEqual(json.loads(self.prefs.read_text())["native_codex_workspaces"], [str(work)])

    def check_native_tools(self, change):
        from agent_tools_test import replies, request

        ed, work, other = self.pending_workspace(gate="turn/start")
        for folder, marker in ((work, "original"), (other, "replacement")):
            (folder / "unopened.txt").write_text(marker)
        tools = [request("read_file", path="unopened.txt"), request("create_directory", path="from-agent")]
        (self.root / "tool-calls.json").write_text(json.dumps(tools))
        ed.send("\x1b[C\r", frame=False)
        ed.wait(lambda: self.calls())
        previous = self.root / "previous"
        if change == "revoke":
            self.revoke_workspace(work)
        elif change == "move":
            work.rename(previous)
            other.rename(work)
        (self.root / "release").touch()
        ed.sees("Fixture answer 1.")
        results = [msg["result"] for msg in replies(self.root)]
        self.assertEqual(len(results), 2)
        self.assertFalse((previous / "from-agent").exists())
        if change is None:
            self.assertTrue(all(result["success"] for result in results))
            self.assertEqual(results[0]["contentItems"][0]["text"]["content"], "original")
            self.assertTrue((work / "from-agent").is_dir())
            return
        self.assertFalse((work / "from-agent").exists())
        reason = "Workspace is not trusted" if change == "revoke" else "Agent workspace or permissions changed"
        for result in results:
            self.assertFalse(result["success"])
            self.assertEqual(result["contentItems"][0]["text"]["error"]["message"], reason)

    def test_native_tools_use_the_approved_workspace(self):
        self.check_native_tools(None)

    def test_revoked_workspace_cannot_answer_new_tools_on_a_running_turn(self):
        self.check_native_tools("revoke")

    def test_replaced_workspace_cannot_answer_new_tools_on_a_running_turn(self):
        self.check_native_tools("move")

    def test_revoke_trust_before_transferring_session_history(self):
        gate = "thread/start"
        (self.root / "runtime-policy.json").write_text(json.dumps({"wait_for_release_at": gate}))
        ed = self.start(native=True)
        ed.send(":AgentSessions\r", frame=False)
        ed.sees("Cafe notes")
        ed.send("\r", frame=False)
        ed.sees("Trust this workspace?")
        ed.pump_for(0.48)
        ed.send("\x1b[C\r", frame=False)
        ed.wait(lambda: self.calls(gate))
        self.revoke_workspace(self.root)
        (self.root / "release").touch()
        ed.sees("Could not switch Agent sessions")
        ed.sees("Workspace is not trusted")
        self.assertFalse(self.calls("thread/inject_items"))
        self.assertFalse(self.calls())

    def test_queued_followup_stays_local_if_the_workspace_changes(self):
        ed, work, other = self.pending_workspace(native=False)
        self.begin(ed, "hold")
        ed.sees("Thinking")
        ed.send("second prompt\r", frame=False)
        ed.sees("1 queued")
        work.rename(self.root / "previous")
        other.rename(work)
        (self.root / "release").touch()
        ed.sees("Retry the saved prompt")
        ed.sees("second prompt")
        self.assertEqual([call["input"][0]["text"] for call in self.calls()], ["hold"])

    def test_pending_prompt_loses_access_when_ignored_before_dispatch(self):
        ed = self.start()
        self.begin(ed, "hold")
        ed.sees("Thinking")
        ed.send("second prompt\r", frame=False)
        ed.sees("1 queued")
        self.assertEqual(len(self.calls()), 1)
        (self.root / ".gitignore").write_text("demo.txt\n")
        (self.root / "release").touch()
        ed.sees("Fixture answer 2.")
        first, second = self.calls()
        self.assertIn("first\nsecond\nthird", first["input"][1]["text"])
        self.assertEqual(second["input"][0]["text"], "second prompt")
        self.assertIn("an ignored file", second["input"][1]["text"])
        self.assertNotIn("demo.txt", str(second))
        self.assertNotIn("third", str(second))

    def test_stop_holds_the_queue_and_rejects_late_events(self):
        ed = self.start()
        self.begin(ed, "await interrupt")
        ed.sees("Partial answer")
        ed.send("ask later\r", frame=False)
        ed.sees("1 queued")
        ed.send("\x03", frame=False)
        ed.sees("1 held")
        self.assertEqual(self.calls("turn/interrupt"), [{"threadId": "local-session", "turnId": "turn-1"}])
        self.assertEqual(len(self.calls()), 1)
        self.assertNotIn("late after stop", ed.screen)
        ed.send("\x17l", frame=False)
        ed.sees("NAV · a edit")
        ed.send(":AgentSendQueued\r", frame=False)
        ed.sees("Fixture answer 2.")
        self.assertEqual([m["input"][0]["text"] for m in self.calls()], ["await interrupt", "ask later"])
        self.assertNotIn("late after stop", ed.screen)

    def test_sensitive_nested_ignored_and_excluded_sources_stay_local(self):
        for path, rule in ((".env.local", None), ("sub/note.txt", "sub/.ignore"),
                           ("other.txt", ".git/info/exclude"), ("id_ed25519", None)):
            with self.subTest(path=path):
                document = self.root / path
                document.parent.mkdir(exist_ok=True)
                document.write_text("must never reach provider\n")
                if rule:
                    ignore = self.root / rule
                    ignore.parent.mkdir(parents=True, exist_ok=True)
                    ignore.write_text(document.name + "\n")
                ed = self.start(path)
                count = len(self.calls())
                self.begin(ed, "summarize")
                ed.wait(lambda: len(self.calls()) > count)
                call = self.calls()[-1]
                self.assertIn("red-buffer://omitted", str(call))
                self.assertNotIn("must never", str(call))
                self.assertNotIn(document.name, str(call))
                ed.sees("Fixture answer 1.")
                ed.send("\x17l", frame=False)
                ed.sees("NAV · a edit")
                ed.quit()

    def test_mismatched_identifiers_and_unknown_tool_requests_are_not_accepted(self):
        ed = self.start()
        self.begin(ed, "stale")
        ed.sees("Fixture answer 1.")
        ed.sees("Worked for")
        ed.wait(lambda: any(m.get("id") == "request-1" for m in self.records()))
        reply, = [m for m in self.records() if m.get("id") == "request-1"]
        self.assertEqual(reply["error"]["code"], -32601)
        self.assertNotIn("wrong response", ed.screen)
        self.assertNotIn("wrong response", ed.raw.decode())

    def test_plugin_cannot_submit_in_the_name_of_the_user(self):
        (self.root / "other.lua").write_text("""
local red = require("red")
red.command { name = "InjectPrompt", run = function()
    red.agent.submit("not from user", "")
end }
""")
        ed = self.start(plugin_commands=True)
        ed.send(":PluginLoad other.lua\r")
        ed.sees("Loaded other")
        ed.send(":InjectPrompt\r", frame=False)
        ed.sees("Agent submission needs a user prompt")
        self.assertFalse(self.events.exists())
        self.begin(ed, "my prompt")
        ed.sees("Fixture answer 1.")
        sent, = self.calls()
        self.assertEqual(sent["input"][0]["text"], "my prompt")

    def test_rapid_followups_are_bound_to_individual_callbacks(self):
        ed = self.start()
        self.begin(ed, "hold")
        ed.sees("Thinking")
        ed.send("first follow-up\r二\rthird follow-up\r", frame=False)
        ed.sees("3 queued")
        self.assertEqual(len(self.calls()), 1)
        (self.root / "release").touch()
        ed.sees("Fixture answer 4.")
        self.assertEqual(
            [call["input"][0]["text"] for call in self.calls()],
            ["hold", "first follow-up", "二", "third follow-up"],
        )
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def test_consent_is_scoped_to_exact_directory(self):
        prefs = json.loads(self.prefs.read_text())
        prefs["native_codex_workspaces"] = [str(self.root.parent), str(self.root / "nested")]
        self.prefs.write_text(json.dumps(prefs))
        ed = self.start(native=True)
        self.begin(ed, "only this workspace")
        ed.sees("Trust this workspace?")
        ed.send("\x03", frame=False)
        ed.sees("Retry the saved prompt")
        self.assertFalse(self.events.exists())
        saved = json.loads(self.prefs.read_text())
        self.assertEqual(saved["native_codex_workspaces"], prefs["native_codex_workspaces"])

    def test_model_metadata_stays_separate_from_workspace_trust(self):
        (self.root / "models").touch()
        ed = self.start(native=True)
        ed.send(":AgentModel\r", frame=False)
        ed.sees("Default choice")
        self.assertNotIn("Duplicate", ed.screen)
        self.assertNotIn("secret", ed.screen)
        ed.send("\x1b[B\r", frame=False)
        ed.sees("Reasoning effort")
        ed.send("\x1b[A\r", frame=False)
        ed.sees("Agent model selected: second · low")
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls())
        self.begin(ed, "check the file")
        ed.sees("Trust this workspace?")
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls())
        ed.send("\x03", frame=False)
        ed.sees("Retry the saved prompt")
        self.assertNotIn("check the file", self.events.read_text())
        self.assertNotIn("demo.txt", self.events.read_text())

    def test_cancelled_catalog_does_not_reopen_or_create_a_thread(self):
        (self.root / "models").touch()
        pause = self.root / "model-wait"
        pause.touch()
        ed = self.start()
        ed.send(":AgentModel\r", frame=False)
        ed.sees("Loading models")
        ed.wait(lambda: bool(self.calls("model/list")))
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "Agent model" not in ed.screen)
        pause.unlink()
        ed.wait(lambda: len(self.calls("model/list")) == 2)
        ed.send("ihello")
        ed.sees("hellofirst")
        self.assertNotIn("Agent model", ed.screen)
        self.assertNotIn("Default choice", ed.screen)
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls())
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def test_model_failure_and_retry_leave_the_document_unchanged(self):
        (self.root / "models").touch()
        fail = self.root / "model-error"
        fail.touch()
        ed = self.start()
        ed.send(":AgentModel\r", frame=False)
        ed.sees("Could not load models: try again")
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "Agent model" not in ed.screen)
        fail.unlink()
        ed.send(":AgentModel\r", frame=False)
        ed.sees("Default choice")
        ed.sees("Another option")
        self.assertEqual([p["cursor"] for p in self.calls("model/list")], [None, None, "page-2"])
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls("thread/settings/update"))
        self.assertNotIn("[+]", ed.screen)

    def test_only_the_active_turn_can_change_the_temporary_model_label(self):
        (self.root / "models").touch()
        ed = self.start()
        self.begin(ed, "reroute")
        ed.sees("Partial answer")
        ed.sees("Agent · routed")
        self.assertNotIn("wrong", ed.raw.decode())
        ed.send("\x03", frame=False)
        ed.sees("Agent stopped")
        ed.sees("Agent · first · high")
        self.assertFalse(self.calls("thread/settings/update"))

    def test_reset_while_streaming_forgets_the_old_turn_and_queue(self):
        ed = self.start()
        self.begin(ed, "await interrupt")
        ed.sees("Partial answer")
        ed.send("never send this\r", frame=False)
        ed.sees("1 queued")
        ed.send("\x1bc", frame=False)
        ed.sees("Conversation view cle")
        ed.sees("never send this")
        self.assertNotIn("Partial answer", ed.screen)
        self.assertFalse(self.calls("turn/interrupt"))
        ed.send("\x1bn", frame=False)
        ed.sees("Agent session started")
        ed.sees("Ask about this workspace")
        self.assertNotIn("never send this", ed.screen)
        ed.send("fresh\r", frame=False)
        ed.sees("Fixture answer 2.")
        self.assertNotIn("late after stop", ed.screen)
        self.assertEqual(self.calls("turn/interrupt"), [{"threadId": "local-session", "turnId": "turn-1"}])
        self.assertEqual([(m["threadId"], m["input"][0]["text"]) for m in self.calls()],
                         [("local-session", "await interrupt"), ("local-2", "fresh")])
        self.assertEqual(len(self.calls("initialize")), 1)

    def test_start_without_a_prompt_and_restore_the_draft_on_reopen(self):
        ed = self.start()
        ed.send(":AgentStart\r", frame=False)
        ed.sees("Agent session started")
        self.assertEqual(len(self.calls("thread/start")), 1)
        self.assertFalse(self.calls())
        ed.send("draft for later")
        ed.sees("draft for later")
        ed.send("\x1bw", frame=False)
        ed.wait(lambda: "draft for later" not in ed.screen)
        ed.send(" A!", frame=False)
        ed.sees("draft for later!")
        self.assertNotIn("[+]", ed.screen)
        ed.send("\r", frame=False)
        ed.sees("Fixture answer 1.")
        sent, = self.calls()
        self.assertEqual(sent["input"][0]["text"], "draft for later!")
        self.assertEqual(len(self.calls("thread/start")), 1)
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def switch_failure(self, reason, expected):
        (self.root / reason).touch()
        ed = self.start()
        self.begin(ed, "original thread")
        ed.sees("Fixture answer 1.")
        ed.sees("Worked for")
        ed.send("unsent draft")
        ed.send("\x1bs", frame=False)
        ed.sees("Cafe notes")
        self.assertNotIn("Former draft", ed.screen)
        ed.send("\r", frame=False)
        ed.sees("Could not switch Agent sessions")
        ed.sees(expected)
        ed.sees("unsent draft")
        self.assertNotIn("Question about cafe", ed.screen)
        ed.send("\r", frame=False)
        ed.sees("Fixture answer 2.")
        self.assertEqual([call["threadId"] for call in self.calls()], ["local-session", "local-session"])
        self.assertEqual(self.calls()[-1]["input"][0]["text"], "unsent draft")
        self.assertEqual(self.file.read_bytes(), b"first\nsecond\nthird\n")

    def test_rejected_history_read_keeps_previous_thread_and_draft(self):
        self.switch_failure("read-error", "read declined")
        self.assertEqual(len(self.calls("thread/start")), 1)

    def test_rejected_history_transfer_keeps_previous_thread_and_draft(self):
        self.switch_failure("inject-error", "transfer declined")
        self.assertEqual(len(self.calls("thread/start")), 2)

    def test_legacy_read_rejects_history_from_another_thread(self):
        (self.root / "legacy").touch()
        self.switch_failure("mismatch", "another session")
        self.assertEqual(self.calls("thread/read"), [{"threadId": "cafe", "includeTurns": True}])
        self.assertFalse(self.calls("thread/inject_items"))

    def test_paged_history_replays_messages_in_chronological_order(self):
        (self.root / "paged").touch()
        (self.root / "small-pages").touch()
        ed = self.start()
        ed.send(":AgentSessions\r", frame=False)
        ed.sees("Cafe notes")
        self.assertEqual([v["limit"] for v in self.calls("thread/list")], [100, 50, 50])
        self.assertNotIn("Temporary chat", ed.screen)
        ed.send("\r", frame=False)
        ed.sees("Agent session restored")
        self.assertFalse(self.calls())
        self.assertNotIn("OMIT THIS", ed.screen)
        batch, = self.calls("thread/inject_items")
        self.assertEqual([v["role"] for v in batch["items"]], ["user", "assistant"] * 2)
        self.assertEqual([v["content"][0]["text"] for v in batch["items"]], [
            "Question about older", "Earlier answer for older.",
            "Question about cafe", "Earlier answer for cafe.",
        ])

    def test_preview_is_read_only_and_late_answer_cannot_replace_the_selection(self):
        (self.root / "delay-preview").touch()
        ed = self.start()
        ed.send(":AgentSessions\r", frame=False)
        ed.sees("Cafe notes")
        ed.send("\x1bp", frame=False)
        ed.wait(lambda: bool(self.calls("thread/turns/list")))
        ed.send("\x1b[B", frame=False)
        ed.sees("Question about trail")
        self.assertNotIn("Question about cafe", ed.raw.decode())
        self.assertNotIn("OMIT THIS", ed.raw.decode())
        self.assertFalse(self.calls("thread/start"))
        self.assertFalse(self.calls("thread/inject_items"))
        self.assertFalse(self.calls())

    def test_failed_startup_cannot_send_before_manual_retry(self):
        (self.root / "signed-out").touch()
        ed = self.start()
        self.begin(ed, "held for sign in")
        ed.sees("Retry the saved prompt")
        self.assertFalse(self.calls())
        (self.root / "signed-out").unlink()
        ed.send("\r", frame=False)
        ed.sees("Fixture answer 1.")
        sent, = self.calls()
        self.assertEqual(sent["input"][0]["text"], "held for sign in")


if __name__ == "__main__":
    unittest.main()
