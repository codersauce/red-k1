"""Shell work remains interactive and cancellable across surface changes."""

import json
from pathlib import Path
import tempfile
import unittest

from terminal_test import Editor


class JobsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-tasks-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "original.txt"
        self.file.write_text("project text\n")
        self.e = Editor(self.root, ["original.txt"])
        self.addCleanup(self.e.close)
        self.e.sees("project text")

    def close_panel(self):
        self.e.send("\x1b")
        self.e.wait(lambda: " · all · " not in self.e.screen)
        self.e.sees("project text")

    def test_separate_commands_stream_and_cancel_independently(self):
        e = self.e
        (self.root / "first.sh").write_text(
            "echo FIRST_READY\n"
            "while [ ! -e go ]; do sleep .1; done\n"
            "echo FIRST_FINISHED\n"
        )
        (self.root / "second.sh").write_text(
            "echo SECOND_READY\nsleep 30\ntouch should-not-run\n"
        )
        e.send(":!sh first.sh\r")
        e.sees("Jobs · all")
        e.sees("FIRST_READY")
        self.close_panel()
        e.send(":!sh second.sh\r")
        e.sees("SECOND_READY")
        e.sees("2 active · 2 retained")
        e.send("\x03")
        e.sees("Shell cancelled")
        e.send("d")
        e.sees("Acknowledged")
        e.send("D")
        e.sees("1 retained")
        e.sees("FIRST_READY")
        (self.root / "go").touch()
        e.sees("FIRST_FINISHED")
        e.sees("Shell finished")
        self.close_panel()
        e.send(":jobs\r")
        e.sees("FIRST_FINISHED")
        e.send("dD")
        e.sees("0 retained")
        self.close_panel()
        e.quit()
        self.assertFalse((self.root / "should-not-run").exists())
        self.assertEqual(self.file.read_bytes(), b"project text\n")

    def test_terminal_controls_stripped_and_errors_remain_searchable(self):
        (self.root / "report.sh").write_text(
            "printf '\\033[31mRed text\\033[0m\\r\\n'\n"
            "printf '\\033]52;c;DO_NOT_EMIT\\007after\\n'\n"
            "echo 'stderr example' >&2\nexit 7\n"
        )
        e = self.e
        e.send(":!sh report.sh\r")
        e.sees("Shell failed")
        e.sees("Red text")
        e.sees("stderr example")
        e.sees("after")
        self.assertNotIn(b"DO_NOT_EMIT", e.raw)
        e.send("/absent")
        e.sees("No matching messages")
        e.send("\x1b\x7fstderr\r")
        e.sees("stderr example")
        e.send("fff")
        e.sees("warnings/errors")
        e.send("q")
        e.sees("project text")
        e.send(":messages\r")
        e.sees("No matching messages")
        self.assertNotIn("stderr example", e.screen)
        self.close_panel()
        e.quit()

    def test_command_errors_are_transient_and_issues_can_be_filtered_and_dismissed(self):
        self.e.quit()
        script = self.root / "sample.lua"
        script.write_text("""
local red = require("red")
red.on("editor:ready", function(ctx) ctx.ui.message("Issue publisher ready") end)
red.command{name="Problem", run=function(ctx)
    ctx.ui.publish_issue("build", "Build failed", "See the compiler output")
end}
""")
        e = Editor(self.root, ["-c", f'plugins.sample="{script}"', "original.txt"])
        self.addCleanup(e.close)
        e.sees("Issue publisher ready")
        e.send(":UnknownThing\r")
        e.sees('× unknown command "UnknownThing"')
        e.send(":messages\r")
        e.sees("No matching messages")
        self.assertNotIn("UnknownThing", e.screen)
        e.send("q")
        e.send(":Problem\r")
        e.sees("Build failed")
        e.send(":messages\r")
        e.sees("See the compiler output")
        e.send("/absent")
        e.sees("No matching messages")
        e.send("\x1b\x7fcompiler\r")
        e.sees("Build failed")
        e.send("d")
        e.sees("No matching messages")
        e.send("q")
        e.sees("project text")
        e.quit()

    def test_early_stdin_close_uses_the_process_exit_status(self):
        path = self.root / "long.txt"
        original = b"value\n" * 80000
        path.write_bytes(original)
        e = self.e
        e.send(":edit long.txt\r")
        e.sees("long.txt")
        # A pipe cannot hold the whole buffer. Neither command reads
        # any input, so a closed reader is guaranteed before completion.
        e.send(":%!printf rejected; exit 7\r", frame=False)
        e.sees("Shell failed (exit status: 7)")
        e.send("\x1b")
        e.wait(lambda: "Jobs ·" not in e.screen and "value" in e.screen)
        e.send(":%!printf replacement\r", frame=False)
        e.wait(lambda: "✓ Shell finished: printf replac" in e.screen and "$ printf replacement" in e.screen)
        e.send("\x1b")
        e.wait(lambda: "Jobs ·" not in e.screen and "1 replacement" in e.screen)
        self.assertEqual(path.read_bytes(), original)
        e.send("u", frame=False)
        e.wait(lambda: "1 value" in e.screen)
        e.quit(":wq\r")
        self.assertEqual(path.read_bytes(), original)

    def test_expanded_paths_remain_literal_arguments_and_repeat_the_same_job(self):
        path = self.root / "a file's $NAME.txt"
        path.write_bytes(b"names\n")
        (self.root / "capture.py").write_text(
            "import json,sys\n"
            "with open('arguments', 'a') as f: print(json.dumps(sys.argv[1:]),file=f)\n"
        )
        ed = Editor(self.root, [path.name], {"SHELL": "/bin/sh", "NAME": "wrong"})
        self.addCleanup(ed.close)
        ed.sees("1 names")
        command = """:!python3 capture.py % '%' "%" """
        ed.send(command.rstrip() + "\r", frame=False)
        ed.sees("Shell finished")
        ed.send("\x1b")
        ed.wait(lambda: "Jobs ·" not in ed.screen)
        ed.send(":edit original.txt\r")
        ed.sees("project text")
        ed.send(":!!\r", frame=False)
        ed.wait(lambda: "2 retained" in ed.screen and "Shell finished" in ed.lines.get(ed.rows, ""))
        ed.send("\x1b")
        ed.wait(lambda: "Jobs ·" not in ed.screen)
        ed.send(":!python3 capture.py # %\r", frame=False)
        ed.wait(lambda: "3 retained" in ed.screen and "Shell finished" in ed.lines.get(ed.rows, ""))
        records = [json.loads(line) for line in (self.root / "arguments").read_text().splitlines()]
        expected = [str(path.resolve())] * 3
        self.assertEqual(records, [expected, expected, [str(path.resolve()), str(self.file.resolve())]])
        self.assertEqual(path.read_bytes(), b"names\n")
        self.assertEqual(self.file.read_bytes(), b"project text\n")

    def test_missing_visual_marks_never_filter_another_document(self):
        ed = self.e
        ed.send("V")
        ed.sees("V-LINE")
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        (self.root / "sibling.txt").write_text("other\n")
        ed.send(":edit sibling.txt\r")
        ed.sees("1 other")
        ed.send(":'<,'>!printf changed\r", frame=False)
        ed.sees("last visual range is not set")
        ed.quit(":wq\r")
        self.assertEqual((self.root / "sibling.txt").read_bytes(), b"other\n")

    def test_legacy_dot_and_dollar_ranges_require_the_extension(self):
        path = self.root / "extension.txt"
        path.write_text("one\ntwo\n")
        ed = Editor(self.root, ["-c", "k1_filter_addresses=true", path.name])
        self.addCleanup(ed.close)
        ed.sees("1 one")
        for command, text in ((".!printf start", "1 start"), ("$!printf end", "2 end")):
            ed.send(":" + command + "\r", frame=False)
            ed.wait(lambda: "Shell finished: printf" in ed.screen and command[2:] in ed.screen)
            ed.send("\x1b")
            ed.wait(lambda: "Jobs ·" not in ed.screen and text in ed.screen)
        ed.quit(":wq\r")
        self.assertEqual(path.read_bytes(), b"start\nend")

    def test_only_display_output_is_stripped_from_filters(self):
        path = self.root / "windows.txt"
        path.write_bytes(b"original\r\n")
        payload = b"first \x1b[31mword\x1b[0m\r\nnext \x1b]0;hidden\x07line\r\n"
        (self.root / "payload").write_bytes(payload)
        ed = Editor(self.root, [path.name])
        self.addCleanup(ed.close)
        ed.sees("original")
        ed.send(":%!cat payload\r", frame=False)
        ed.sees("Shell finished")
        # Only the Jobs view joins words separated by terminal controls.
        ed.sees("first word")
        ed.sees("next line")
        self.assertNotIn(b"\x1b]0;hidden", ed.raw)
        self.assertEqual(path.read_bytes(), b"original\r\n")
        self.close_filter(ed)
        ed.quit(":wq\r")
        self.assertEqual(path.read_bytes(), payload)

    def test_filter_uses_the_document_line_ending(self):
        e = self.e
        e.send(":%!printf 'first\\r\\nnext\\r\\n'\r")
        e.sees("Shell finished")
        self.close_filter(e)
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"first\nnext\n")

    def close_filter(self, editor):
        editor.send("\x1b")
        editor.wait(lambda: "Jobs · all" not in editor.screen)
        editor.sees("next")

    def test_truncated_output_keeps_the_end_and_can_be_paged(self):
        (self.root / "long.sh").write_text(
            "printf head; head -c 100000 /dev/zero | tr '\\000' a; printf '\\nlast-line\\n'\n"
        )
        e = self.e
        e.send(":!sh long.sh\r")
        e.sees("Shell finished")
        e.sees("Earlier output truncated")
        # PageDown advances five detail rows. At 54 columns, the
        # retained 60 KiB tail takes over 1,100 rows to display.
        e.send("\x1b[6~" * 240)
        e.sees("last-line")
        self.close_panel()
        e.quit()

    def test_manual_update_in_a_source_checkout_reports_the_unmanaged_install(self):
        e = self.e
        e.send("idraft ")
        e.send("\x1b")
        e.send(":update\r")
        e.sees("not managed by the standalone updater")
        e.send(":jobs\r")
        e.sees("failed")
        self.close_panel()
        e.sees("draft project text")
        e.quit()
        self.assertEqual(self.file.read_bytes(), b"project text\n")
