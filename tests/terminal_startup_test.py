"""Keep early keystrokes, paste and shutdown in private PTYs."""

import json
import signal
import unittest

from parity.terminal_startup import (
    BINARY,
    END,
    SOURCE,
    START,
    before_queries,
    editor,
    interrupt,
    input_during_query,
)


class TerminalStartupTest(unittest.TestCase):
    def test_editor_sets_paste_mode_before_input_queries(self):
        for mode, expected in [("typing", b"textone\n"), ("paste", b"ddone\n"), ("split", b":q!\none\n")]:
            with self.subTest(mode=mode):
                self.assertEqual(input_during_query(BINARY, False, mode), expected)

    def test_a_paste_across_the_first_frame_cannot_become_commands(self):
        with editor(BINARY, False, "md") as (e, path):
            self.assertTrue(before_queries(e))
            e.send(START + b"dd" + END + b"i" + START + b":q", frame=False)
            e.sees("INSERT")
            e.send(b"!\r" + END, frame=False)
            e.sees("d:q!")
            self.assertEqual(path.read_bytes(), SOURCE)
            e.send("\x1b", frame=False)
            e.sees("NORMAL")
            previous = SOURCE
            for i, expected in enumerate((b"d:q!\ndone\n", b"ddone\n", SOURCE)):
                if i:
                    e.send("u", frame=False)
                    e.sees("[+]")
                frame = e.frames
                e.send(":w!\r", frame=False)
                e.wait_for_write(path, after=frame, previous=previous)
                self.assertEqual(path.read_bytes(), expected)
                previous = expected
            e.quit()

    def test_stop_does_not_need_a_terminal_reader(self):
        with editor(BINARY, False) as (e, path):
            e.sees("NORMAL")
            e.send("i", frame=False)
            e.sees("INSERT")
            e.send("Z", frame=False)
            e.sees("Zone")
            e.stall_output("\x1b")
            e.proc.send_signal(signal.SIGTERM)
            self.assertEqual(e.proc.wait(timeout=5), -signal.SIGTERM)
            e.check_modes()
            self.assertEqual(path.read_bytes(), SOURCE)
            self.assertTrue(any(
                b.get("contents") == "Zone\n" and b.get("dirty")
                for snapshot in path.parent.rglob("latest.json")
                for b in json.loads(snapshot.read_text())["buffers"]
            ))

    def test_repeated_shutdown_requests_preserve_the_first_signal_and_draft(self):
        for first, more in (
            (signal.SIGHUP, (signal.SIGHUP,) * 3),
            (signal.SIGTERM, (signal.SIGTERM,) * 3),
            (signal.SIGHUP, (signal.SIGTERM,)),
            (signal.SIGTERM, (signal.SIGHUP,)),
        ):
            with self.subTest(first=first, more=more):
                self.assertEqual(interrupt(BINARY, False, first, "dirty", followups=more), (True, True, True))

    def test_each_signal_returns_the_terminal_and_preserves_dirty_text(self):
        for sig in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            for phase in ("query", "dirty"):
                with self.subTest(signal=sig, phase=phase):
                    self.assertEqual(interrupt(BINARY, False, sig, phase, "md"), (True, True, phase == "dirty"))
