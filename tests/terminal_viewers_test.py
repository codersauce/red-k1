"""Exercise auto graphics on a private PTY with a disposable tmux stand-in."""

import os
from pathlib import Path
import tempfile
import time
import unittest

from parity.kitty_cells import PLACEHOLDER, placement_id, verify_cells
from parity.terminal_graphics import BINARY, REPLY, SOURCE, packets, terminal, uploads

REPORT = b"""pane %3 $1 on
client $1 /dev/pts/4 xterm-kitty
Terminal 0: xterm-kitty for /dev/pts/4, flags=0x20:
 209: setrgbb: (string) rgb
 210: setrgbf: (string) rgb
end
"""


@unittest.skipUnless(os.name == "posix", "tmux uses a Unix socket")
class ViewerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="rk-viewer-", dir="/tmp")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.socket = self.root / "tmux.sock"
        self.env = dict(PATH=str(self.root), TMUX=f"{self.socket},123,1", TMUX_PANE="%3")
        self.log = self.root / "args"
        self.answer = self.root / "answer"
        self.answer.write_bytes(REPORT)

    def helper(self, action='exec /bin/cat "$dir/answer"'):
        path = self.root / "tmux"
        path.write_text('#!/bin/sh\ndir=${0%/*}\nprintf "%s\\n" "$@" >> "$dir/args"\n'
                        'echo $$ > "$dir/pid"\n' + action + "\n")
        path.chmod(0o700)

    def test_only_visible_auto_images_can_ask(self):
        self.helper()
        for mode, text, extra in [
            ("off", SOURCE, {}), ("halfblocks", SOURCE, {}), ("kitty", SOURCE, {}),
            ("auto", "no images\n", {}), ("auto", SOURCE, {"TMUX": "unknown"}),
            ("auto", SOURCE, {"TMUX_PANE": "%1;display"}), ("auto", SOURCE, {"PATH": "."}),
        ]:
            with self.subTest(mode=mode, extra=extra):
                with terminal(BINARY, False, mode, text, self.env | extra) as ed:
                    ed.receive(start=True)
                    # Stay open for the full query deadline. A child can take
                    # longer to reach its first write than the initial paint.
                    time.sleep(.55)
                self.assertFalse(self.log.exists())

    def wait_for_helper(self, ed):
        pid = self.root / "pid"
        deadline = time.monotonic() + 4
        frames = b""
        while time.monotonic() < deadline:
            frames += ed.receive()
            if pid.exists() and pid.read_text().strip():
                return int(pid.read_text()), frames
        self.fail("tmux did not receive the query")

    def test_fallback_does_not_trust_a_single_reply_or_incomplete_description(self):
        self.helper()
        for value in (b"", REPORT[:-4], REPORT.replace(b"xterm-kitty", b"vt100"),
                      REPORT.replace(b" on\n", b" off\n"), REPORT.replace(b" on\n", b" 0\n"),
                      REPORT.replace(b" on\n", b" 01\n"), REPORT.replace(b"setrgbb", b"missing"),
                      REPORT.replace(b"rgb\nend\n", b"rgb\n" + b" " * (256 * 1024) + b"\nend\n")):
            with self.subTest(size=len(value)):
                self.answer.write_bytes(value)
                (self.root / "pid").unlink(missing_ok=True)
                with terminal(BINARY, False, "auto", env=self.env) as ed:
                    frame = ed.receive(reply=REPLY, start=True)
                    _, more = self.wait_for_helper(ed)
                    self.assertIn("▀".encode(), frame)
                    self.assertFalse(uploads(packets(frame + more + ed.step(b"j"))))
                self.assertTrue(self.log.exists())

    def test_upload_and_virtual_placement_reach_tmux_before_their_cells(self):
        self.helper()
        for mode in ("kitty", "auto"):
            with self.subTest(mode=mode), terminal(BINARY, False, mode, env=self.env) as ed:
                data = ed.receive(start=True, until=b"a=p,U=1")
                records = packets(data)
                self.assertEqual(len(uploads(records)), 1)
                number = placement_id(records[-1], 16, 8)
                upload = data.index(b"_Ga=t,f=32,s=16,v=16,i=%d," % number)
                placed = data.index(b"_G" + records[-1][1])
                self.assertLess(upload, placed)
                self.assertLess(placed, data.index(PLACEHOLDER))
                self.assertEqual(data.count(PLACEHOLDER), 128)
                verify_cells(data, number, 16, 0, 8)
                # Use one synchronized update even when auto first drew blocks.
                start = data.rindex(b"\x1b[?2026h", 0, upload)
                end = data.index(b"\x1b[?2026l", start)
                self.assertLess(data.rindex(PLACEHOLDER), end)

    def test_numeric_passthrough_still_requires_a_complete_terminal_description(self):
        self.helper()
        numeric = REPORT.replace(b" on\n", b" 1\n")
        self.answer.write_bytes(numeric)
        with terminal(BINARY, False, "auto", env=self.env) as ed:
            data = ed.receive(start=True, until=b"a=p,U=1")
            self.assertEqual(len(uploads(packets(data))), 1)
            self.answer.write_bytes(numeric.replace(b"setrgbb", b"missing"))
            changed = ed.step(b"\x1b[O\x1b[I", until=b"a=d,d=I")
            self.assertIn("▀".encode(), changed)
            self.assertFalse(uploads(packets(changed)))

    def test_only_the_expected_read_only_requests_and_only_one_until_focus_changes(self):
        self.helper()
        with terminal(BINARY, False, "auto", env=self.env) as ed:
            frame = ed.receive(start=True, until=b"a=p,U=1")
            self.assertEqual(len(uploads(packets(frame))), 1)
            ed.step(b"jjk")
            self.assertEqual(self.log.read_text().splitlines(), [
                "-N", "-S", str(self.socket), "-f", "/dev/null",
                "list-panes", "-a", "-f", "#{==:#{pane_id},%3}", "-F",
                "pane #{pane_id} #{session_id} #{allow-passthrough}", ";",
                "list-clients", "-F", "client #{session_id} #{client_tty} #{client_termname}", ";",
                "show-messages", "-T", ";", "display-message", "-p", "end",
            ])
            self.answer.write_bytes(REPORT.replace(b"setrgbf", b"missing"))
            data = ed.step(b"\x1b[O\x1b[I", until=b"a=d,d=I")
            self.assertIn("▀".encode(), data)
            self.assertFalse(uploads(packets(data)))
            deadline = time.monotonic() + 3
            while self.log.read_text().count("list-clients") < 2 and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertEqual(self.log.read_text().count("list-clients"), 2)
            self.assertFalse(uploads(packets(ed.step(b"k"))))

    def test_an_idle_pane_does_not_poll_and_a_failed_recheck_retires_the_image(self):
        self.helper()
        with terminal(BINARY, False, "auto", env=self.env) as ed:
            first = ed.receive(start=True, until=b"a=p,U=1")
            self.assertEqual(len(uploads(packets(first))), 1)
            time.sleep(2.2)
            self.assertEqual(self.log.read_text().count("list-panes"), 1)
            self.helper('/bin/cat "$dir/answer"\nexit 1')
            changed = ed.step(b"l", until=b"a=d,d=I")
            self.assertIn("▀".encode(), changed)
            self.assertFalse(uploads(packets(changed)))
            self.assertEqual(self.log.read_text().count("list-panes"), 2)

    def test_resizing_retires_only_the_live_placement_and_rechecks_the_viewers(self):
        self.helper()
        with terminal(BINARY, False, "auto", env=self.env) as ed:
            first = packets(ed.receive(start=True, until=b"a=p,U=1"))
            number = first[-1][1].split(b"i=")[1].split(b",")[0]
            self.assertTrue(number.isdigit())
            self.answer.write_bytes(REPORT.replace(b"xterm-kitty", b"vt100"))
            changed = ed.step((58, 20), until=b"a=d,d=I,")
            self.assertIn("▀".encode(), changed)
            self.assertEqual([body for _, body in packets(changed)], [b"a=d,d=I,i=" + number + b",q=2"])
            deadline = time.monotonic() + 3
            while self.log.read_text().count("list-clients") < 2 and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertEqual(self.log.read_text().count("list-clients"), 2)
            self.assertFalse(uploads(packets(ed.receive())))
            self.answer.write_bytes(REPORT)
            restored = ed.step((60, 18), until=b"a=p,U=1")
            self.assertEqual(uploads(packets(restored)), uploads(first))

    def test_slow_inspection_cannot_hold_input_or_outlive_its_deadline(self):
        self.helper("exec /bin/sleep 30")
        with terminal(BINARY, False, "auto", env=self.env) as ed:
            frame = ed.receive(start=True)
            self.assertIn("▀".encode(), frame)
            self.assertFalse(uploads(packets(frame)))
            pid, _ = self.wait_for_helper(ed)
            data = ed.step(b"iHello", until=b"INSERT")
            self.assertFalse(uploads(packets(data)))
            ed.step(b"\x1b")
            for command, expected in ((b":w!\r", b"Hello" + SOURCE.encode()), (b"u:w!\r", SOURCE.encode())):
                ed.step(command)
                deadline = time.monotonic() + 4
                while ed.path.read_bytes() != expected and time.monotonic() < deadline:
                    ed.receive()
                self.assertEqual(ed.path.read_bytes(), expected)
            end = time.monotonic() + 3
            while time.monotonic() < end:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(.01)
            else:
                self.fail("tmux query still running")
            self.assertEqual(self.log.read_text().count("list-panes"), 1)
