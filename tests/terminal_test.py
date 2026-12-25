"""Integration tests for the editor process. Uses only temporary files and PTYs."""

import fcntl
import json
import os
import pty
import re
import select
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = Path(os.getenv("RED_K1_BINARY", ROOT / "bin/red-k1")).resolve()
FRAME = b"\x1b[?2026l"
SGR = re.compile(rb"\x1b\[[\d;]*m")
POSITION = re.compile(rb"\x1b\[(\d+);(\d+)H")


# The default editor palette draws its Normal-mode caret in the text grid.
# The second pair includes contrast-adjusted carets over the active match.
CURSOR_PAPER = re.compile(
    rb"\x1b\[[\d;]*48;2;(?:229;72;77|217;58;64|230;83;87|215;58;64)m"
)


def visible_columns(text):
    width = 0
    joining = False
    for ch in text:
        if ch == "\u200d":
            joining = True
            continue
        if unicodedata.combining(ch) or ch == "\ufe0f" or "🏻" <= ch <= "🏿":
            continue
        if not joining:
            width += 2 if unicodedata.east_asian_width(ch) in "FW" else 1
        joining = False
    return width


def existing_user(root):
    # Most fixtures start at the editing surface. First-run tests exercise
    # both panels and the actual persistence of a fresh user's decisions.
    cfg = root / "config/red-k1"
    cfg.mkdir(parents=True, exist_ok=True)
    prefs = cfg / "preferences.json"
    if not prefs.exists():
        prefs.write_text('{"welcome_completed":true,"last_seen_version":"0.1.0"}\n')


class Editor:
    """Read successive frames and retain rows that did not change."""

    def __init__(self, root, args, env=None, *, fresh=False, binary=BINARY, pass_fds=(), stalled=False):
        if not fresh and "--attach" not in args:
            existing_user(root)
        self.master, self.slave = pty.openpty()
        self.before = termios.tcgetattr(self.slave)
        self.resize(96, 26)
        if stalled:
            self.fill_output()
        self.env = {
            "HOME": str(root),
            "XDG_CONFIG_HOME": str(root / "config"),
            "XDG_STATE_HOME": str(root / "state"),
            "TERM": "xterm-256color",
            "COLORTERM": "truecolor",
            # Keep automatic clipboard writes inside this private PTY.
            # The in-memory session client tests clipboard reads separately.
            "SSH_TTY": os.ttyname(self.slave),
            "PATH": "/usr/bin:/bin",
            **(env or {}),
        }
        self.proc = subprocess.Popen(
            [str(binary), *args],
            stdin=self.slave,
            stdout=self.slave,
            stderr=self.slave,
            cwd=root,
            env=self.env,
            pass_fds=pass_fds,
            start_new_session=True,
        )
        self.pending = b""
        self.raw = b""
        self.lines = {}
        self.ansi_rows = {}
        self.cursor = None
        self.native_cursor = None
        self.blocks = {}
        self.frames = 0

    def resize(self, cols, rows):
        fcntl.ioctl(
            self.slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0)
        )
        self.cols, self.rows = cols, rows
        if hasattr(self, "proc"):
            self.proc.send_signal(signal.SIGWINCH)

    def pump(self, duration=0.015, *, observe=None):
        if not select.select([self.master], [], [], duration)[0]:
            return
        data = os.read(self.master, 65536)
        self.raw = (self.raw + data)[-131072:]
        self.pending += data
        while FRAME in self.pending:
            frame, self.pending = self.pending.split(FRAME, 1)
            self.frames += 1
            self.native_cursor = None
            positions = list(POSITION.finditer(frame))
            for i, m in enumerate(positions):
                y, x = map(int, m.groups())
                stop = positions[i + 1].start() if i + 1 < len(positions) else len(frame)
                rest = frame[m.end() : stop]
                if rest.startswith(b"\x1b[?25h"):
                    self.native_cursor = (x, y)
                elif x == 1:
                    self.ansi_rows[y] = rest
                    self.blocks.pop(y, None)
                    for block in CURSOR_PAPER.finditer(rest):
                        # Markdown keyboard labels can share the caret paper.
                        # A cursor covers exactly one grapheme, never a word.
                        glyph = rest[block.end():].split(b"\x1b", 1)[0].decode()
                        if len(glyph) > 1 and glyph.isascii():
                            continue
                        prefix = SGR.sub(b"", rest[:block.start()]).removeprefix(b"\x1b[2K")
                        self.blocks[y] = 1 + visible_columns(prefix.decode())
                    line = (
                        SGR.sub(b"", rest).removeprefix(b"\x1b[2K").split(b"\x1b", 1)[0]
                    )
                    self.lines[y] = line.decode("utf-8", errors="strict").rstrip()
            cells = [(x, y) for y, x in self.blocks.items() if y <= self.rows]
            self.cursor = self.native_cursor or (cells[-1] if cells else None)
            # A PTY read can contain multiple complete frames.
            if observe is not None:
                observe()

    @property
    def screen(self):
        return "\n".join(self.lines.get(i, "") for i in range(1, self.rows + 1))

    def pump_for(self, duration):
        """Keep reading complete frames while a real-time UI delay elapses."""
        end = time.monotonic() + duration
        while (remaining := end - time.monotonic()) > 0:
            self.pump(remaining)

    def wait(self, condition, timeout=4, *, observe=None):
        stop = time.monotonic() + timeout
        while not condition():
            if time.monotonic() > stop:
                raise AssertionError(
                    f"Timed out (exit {self.proc.poll()})\n{self.screen}\n{self.raw[-200:]!r}"
                )
            self.pump(observe=observe)

    def send(self, data, *, frame=True):
        count = self.frames
        os.write(self.master, data.encode() if isinstance(data, str) else data)
        if frame:
            self.wait(lambda: self.frames > count or self.proc.poll() is not None)

    def fill_output(self):
        """Fill the PTY without changing the editor's blocking descriptor."""
        fd = os.open(os.ttyname(self.slave), os.O_WRONLY | os.O_NONBLOCK | os.O_NOCTTY)
        try:
            total = 0
            # The kernel can move queued output after the first EAGAIN,
            # even with no reader. Fill again if the slave becomes writable.
            for _ in range(8):
                for size in (4096, 16, 1):
                    while total < 4 << 20:
                        try:
                            total += os.write(fd, b"X" * size)
                        except BlockingIOError:
                            break
                assert total < 4 << 20, f"PTY accepted {total} bytes with no reader"
                if not select.select([], [fd], [], 0.05)[1]:
                    return
            raise AssertionError(f"PTY still writable after {total} bytes")
        finally:
            os.close(fd)

    def stall_output(self, key):
        self.pump_for(0.05)
        self.fill_output()
        # An idle redraw may block before the next key is consumed.
        # Either way, keep the reader stopped until the test resumes it.
        self.send(key, frame=False)
        assert not select.select([], [self.slave], [], 0.05)[1]
        assert self.proc.poll() is None

    def sees(self, s):
        self.wait(lambda: s in self.screen)

    def wait_for_write(self, path, *, after, previous):
        """Ignore redraws still showing a previous write's notice after undo."""
        self.wait(lambda: self.frames > after and self.lines.get(self.rows, "").startswith("✓ ")
                  and path.read_bytes() != previous)

    def saved(self, path, *, badge=""):
        """Check the whole file notice, including its clipped form on a narrow screen."""
        self.wait(lambda: self.lines.get(self.rows, "").startswith('✓ "'))
        data = path.read_bytes()
        # Count one row per LF plus any final unterminated text. A lone
        # CR is content, including when it is the last byte.
        count = data.count(b"\n") + int(bool(data) and not data.endswith(b"\n"))
        name = json.dumps(str(path.resolve()), ensure_ascii=False)
        expected = f"✓ {name} {count}L, {len(data)}B written"
        room = self.cols - visible_columns(badge) - 1 if badge else self.cols
        assert room > 0
        if visible_columns(expected) > room:
            while visible_columns(expected) >= room:
                expected = expected[:-1]
            expected += "…"
        if badge:
            expected += " " * (room + 1 - visible_columns(expected)) + badge
        assert self.lines[self.rows] == expected, (self.lines[self.rows], expected)

    def focused_panel_text(self, text):
        # The first selectable character follows the Markdown marker.
        # Content and focus can arrive in different frames.
        def on_text():
            if self.native_cursor is None:
                return False
            x, y = self.native_cursor
            row = self.lines.get(y, "")
            return text in row and x == visible_columns(row[:row.index(text)]) + 1

        self.wait(on_text)

    def dismiss_panel(self, title):
        self.focused_panel_text(title)
        self.send("q", frame=False)
        self.wait(lambda: title not in self.screen and self.cursor is not None)

    def quit(self, command=":qa!\r"):
        self.send(command, frame=False)
        self.wait(lambda: self.proc.poll() is not None)
        self.pump(0)
        assert self.proc.returncode == 0, self.proc.returncode
        assert b"\x1b[?1049l" in self.raw
        self.check_modes()

    def check_modes(self):
        select.select([self.slave], [], [], 0)
        assert termios.tcgetattr(self.slave) == self.before

    def close(self):
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=3)
        os.close(self.master)
        os.close(self.slave)


class EditorTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-k1-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.file = self.root / "sample.txt"
        self.file.write_bytes(b"initial\n")

    def start(self, *args, env=None):
        e = Editor(self.root, args or ["sample.txt"], env)
        self.addCleanup(e.close)
        e.wait(lambda: e.frames > 0)
        return e

    def test_helix_tab_above_the_syntax_limit_preserves_the_insert_and_undo(self):
        from parity.helix_limits import insert_tab

        self.assertEqual(insert_tab(BINARY, edited=True), 0)

    def test_location_that_no_longer_lands_on_a_utf8_boundary_preserves_the_edit(self):
        self.file.write_bytes(b"abc\n")
        location = "{path='sample.txt',line=0,column=1}"
        binding = f"keys.normal.F6={{OpenLocation=[{location},'current']}}"
        e = self.start("-c", binding, "-c", "formatting.on_save=false", "sample.txt")

        def on_letter(letter):
            if not e.cursor:
                return False
            x, y = e.cursor
            return e.lines.get(y, "")[x - 1:x] == letter

        e.send("$")
        e.send("\x1b[17~")
        e.wait(lambda: on_letter("b"))
        e.send("0iπ")
        e.sees("πabc")
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("$")
        e.wait(lambda: on_letter("c"))
        e.send("\x1b[17~")
        e.sees("Location splits a UTF-8 character")
        self.assertTrue(on_letter("c"))
        self.assertIn("πabc", e.screen)
        self.assertEqual(self.file.read_bytes(), b"abc\n")
        e.send(":w\r")
        e.saved(self.file)
        self.assertEqual(self.file.read_bytes(), "πabc\n".encode())
        e.send("u")
        e.wait(lambda: "πabc" not in e.screen and "abc" in e.screen)
        e.send(":w\r")
        e.saved(self.file)
        self.assertEqual(self.file.read_bytes(), b"abc\n")

    def test_insert_switch_has_independent_undo_in_each_file(self):
        dest = self.root / "target.txt"
        dest.write_bytes(b"target\n")
        e = self.start("-c", "keys.insert.F6={OpenFile='target.txt'}",
                       "-c", "formatting.on_save=false", "sample.txt")
        e.send("2liX")
        e.sees("inXitial")
        e.send("\x1b[17~")
        e.wait(lambda: "target.txt" in e.screen and "INSERT" in e.screen)
        e.send("Y")
        e.sees("Ytarget")
        e.send("\x1b")
        e.sees("NORMAL")

        def write(path, expected):
            e.send(":w!\r")
            e.saved(path)
            self.assertEqual(path.read_bytes(), expected)

        write(dest, b"Ytarget\n")
        self.assertEqual(self.file.read_bytes(), b"initial\n")
        e.send("u")
        e.wait(lambda: "Ytarget" not in e.screen)
        write(dest, b"target\n")
        e.send(":b#\r")
        e.sees("inXitial")
        e.send("u")
        e.wait(lambda: "initial" in e.screen and "inXitial" not in e.screen)
        write(self.file, b"initial\n")
        e.send("\x12")
        e.sees("inXitial")
        write(self.file, b"inXitial\n")
        self.assertEqual(dest.read_bytes(), b"target\n")

    def test_escape_after_a_visual_switch_clears_the_destination_selection(self):
        self.file.write_bytes(b"first buffer\nfrom this word\nlast\n")
        dest = self.root / "dest.txt"
        content = "target file\nπ🌊é雪word\n  final line\n".encode()
        dest.write_bytes(content)
        e = self.start("-c", "keys.visual.F6={OpenFile='dest.txt'}",
                       "-c", "formatting.on_save=false", "sample.txt")
        e.send("j2lvw")
        e.sees("VISUAL")
        e.send("\x1b[17~")
        e.wait(lambda: "target file" in e.screen and "VISUAL" in e.screen)
        e.send("\x1b")
        e.sees("NORMAL")
        e.send("x")
        e.wait(lambda: "arget file" in e.screen and "target file" not in e.screen)
        e.send(":w!\r")
        e.saved(dest)
        self.assertEqual(dest.read_bytes(), content[1:])
        e.send("u")
        e.sees("target file")
        e.send(":w!\r")
        e.saved(dest)
        self.assertEqual(dest.read_bytes(), content)
        self.assertEqual(self.file.read_bytes(), b"first buffer\nfrom this word\nlast\n")

    def test_mapped_save_keeps_insert_and_separates_undo_without_repeating_the_write(self):
        ed = self.start("-c", "keys.insert.F6=Save", "-c", "formatting.on_save=false", "sample.txt")
        ed.send("iX")
        ed.sees("Xinitial")
        ed.send("\x1b[17~")
        ed.saved(self.file)
        self.assertIn("INSERT", ed.screen)
        self.assertEqual(self.file.read_bytes(), b"Xinitial\n")
        ed.send("Y")
        ed.sees("XYinitial")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send("u")
        ed.sees("Xinitial")
        self.assertNotIn("[+]", ed.screen)
        ed.send("u")
        ed.wait(lambda: "Xinitial" not in ed.screen and "initial" in ed.screen)
        ed.send("0l.")
        ed.sees("iXYnitial")
        self.assertNotIn("INSERT", ed.screen)
        self.assertNotIn("written", ed.screen)
        self.assertEqual(self.file.read_bytes(), b"Xinitial\n")

    def test_dot_cannot_retry_a_refused_overwrite_after_the_other_buffer_closes(self):
        dest = self.root / "dest.txt"
        dest.write_bytes(b"existing\n")
        binding = "keys.insert.F6.F7={ForceSaveAs='dest.txt'}"
        ed = self.start("-c", binding, "-c", "formatting.on_save=false", "sample.txt", "dest.txt")
        ed.send("iX")
        ed.sees("Xinitial")
        ed.send("\x1b[17~\x1b[18~")
        ed.sees("destination is already open")
        ed.send("Y")
        ed.sees("XYinitial")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":bn\r")
        ed.sees("existing")
        ed.send(":bd!\r")
        ed.sees("XYinitial")
        ed.send("0.")
        ed.sees("XYXYinitial")
        self.assertIn("sample.txt", ed.lines[ed.rows - 1])
        self.assertEqual(dest.read_bytes(), b"existing\n")
        ed.send("u")
        ed.wait(lambda: any(row.strip() == "1 XYinitial" for row in ed.lines.values()))
        self.assertEqual(self.file.read_bytes(), b"initial\n")
        self.assertEqual(dest.read_bytes(), b"existing\n")

    def test_rejected_reload_preserves_live_insert_and_the_damaged_disk_file(self):
        ed = self.start("-c", "keys.insert.F6={ReloadFile=true}", "sample.txt")
        ed.send("iX")
        ed.sees("Xinitial")
        damaged = b"not text \xff\n"
        self.file.write_bytes(damaged)
        ed.send("\x1b[17~")
        ed.sees("Invalid UTF-8")
        self.assertIn("INSERT", ed.screen)
        ed.send("Y")
        ed.sees("XYinitial")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send("0.")
        ed.sees("XYXYinitial")
        for expected in ("XYinitial", "initial"):
            ed.send("u")
            ed.wait(lambda: any(row.strip() == "1 " + expected for row in ed.lines.values()))
        self.assertEqual(self.file.read_bytes(), damaged)

    def test_forced_reload_during_insert_has_its_own_undo_record(self):
        self.file.write_bytes(b"alpha\n")
        ed = self.start("-c", "keys.insert.F6={ReloadFile=true}",
                        "-c", "formatting.on_save=false", "sample.txt")
        ed.send("iX")
        ed.sees("Xalpha")
        ed.send("\x1b[17~")
        ed.wait(lambda: any(row.strip() == "1 alpha" for row in ed.lines.values()))
        self.assertIn("INSERT", ed.screen)
        ed.send("Y")
        ed.sees("aYlpha")
        ed.send("\x1b")
        ed.sees("NORMAL")
        for key, text in (("u", "alpha"), ("u", "Xalpha"), ("u", "alpha"),
                          ("\x12", "Xalpha"), ("\x12", "alpha"), ("\x12", "aYlpha")):
            ed.send(key, frame=False)
            ed.wait(lambda: any(row.strip() == "1 " + text for row in ed.lines.values()))
            ed.send(":w!\r")
            ed.saved(self.file)
            self.assertEqual(self.file.read_bytes(), (text + "\n").encode())

    def test_locked_and_existing_files(self):
        e = self.start()
        e.send("iK1 ")
        e.send("\x1b")
        with self.file.open("r+") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            e.send(":wq\r")
            e.sees("locked")
            self.assertEqual(self.file.read_bytes(), b"initial\n")
        other = self.root / "other"
        other.write_bytes(b"untouched")
        e.send(":w other\r")
        e.sees("Refusing to overwrite existing file")
        e.sees("needs attention")
        self.assertEqual(other.read_bytes(), b"untouched")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"K1 initial\n")

    def test_links_and_permissions(self):
        self.file.chmod(0o640)
        os.link(self.file, self.root / "hard")
        (self.root / "sym").symlink_to(self.file)
        e = self.start("sym")
        e.send("iK1 ")
        e.send("\x1b")
        e.quit(":wq\r")
        self.assertTrue((self.root / "sym").is_symlink())
        self.assertEqual((self.root / "hard").read_bytes(), b"K1 initial\n")
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o640)

    def test_reload_undo_and_deletion(self):
        e = self.start()
        self.file.write_bytes(b"external\n")
        e.sees("external")
        self.assertNotIn("Reloaded", e.screen)
        e.send("u")
        e.sees("initial")
        e.sees("[+]")
        e.send("\x12")
        self.file.unlink()
        e.sees("[DELETED]")
        e.sees("external")
        e.send(":w\r")
        e.sees("changed on disk")
        self.assertFalse(self.file.exists())
        e.quit()

    def test_read_only_state_dir_blocks_destructive_write(self):
        (self.root / "state").write_text("directory unavailable")
        e = self.start()
        e.send("iK1 ")
        e.send("\x1b")
        e.send(":wq\r")
        e.sees("Recovery")
        self.assertEqual(self.file.read_bytes(), b"initial\n")
        self.assertIsNone(e.proc.poll())
        e.quit()

    def test_crash_recovery_and_diverged_disk(self):
        e = self.start()
        e.send("i🟢 ")
        e.send("\x1b")

        def records():
            return list((self.root / "state/red-k1").glob("*.rk"))

        e.wait(records)
        checkpoint = records()[0]
        self.assertEqual(checkpoint.stat().st_mode & 0o777, 0o600)
        e.proc.kill()
        e.proc.wait(timeout=2)
        self.file.write_bytes(b"external\n")
        second = self.start("--recover", checkpoint.name)
        second.sees("🟢 initial")
        second.sees("[No Name]")
        second.send(":w\r")
        second.sees("No file name")
        second.quit(":wq restored.txt\r")
        self.assertEqual(self.file.read_bytes(), b"external\n")
        self.assertEqual((self.root / "restored.txt").read_text(), "🟢 initial\n")
        self.assertFalse(checkpoint.exists())

    def test_tty_mode_does_not_wait_for_a_reader_at_startup(self):
        e = Editor(self.root, ["sample.txt"], stalled=True)
        self.addCleanup(e.close)
        deadline = time.monotonic() + 5
        while termios.tcgetattr(e.slave)[3] & (termios.ICANON | termios.ECHO):
            self.assertIsNone(e.proc.poll())
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        e.proc.terminate()
        self.assertEqual(e.proc.wait(timeout=5), -signal.SIGTERM)
        e.check_modes()
        self.assertEqual(self.file.read_bytes(), b"initial\n")

    def test_termination_during_a_large_redraw_needs_no_reader(self):
        e = self.start()
        e.sees("NORMAL")
        e.resize(640, 420)
        e.proc.terminate()
        self.assertEqual(e.proc.wait(timeout=5), -signal.SIGTERM)
        e.check_modes()
        self.assertEqual(self.file.read_bytes(), b"initial\n")

    def test_a_slow_reader_can_resume_without_losing_the_edit(self):
        e = self.start()
        e.sees("NORMAL")
        e.stall_output("i")
        e.sees("INSERT")
        e.send("Z")
        e.sees("Zinitial")
        e.send("\x1b", frame=False)
        e.sees("NORMAL")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"Zinitial\n")

    def test_termination_recovers_last_keystroke(self):
        e = self.start()
        e.send("iwork ")
        e.proc.terminate()
        e.wait(lambda: e.proc.poll() is not None)
        self.assertEqual(e.proc.returncode, -signal.SIGTERM)
        e.check_modes()
        records = (
            subprocess.check_output([BINARY, "--list-recovery"], env=e.env)
            .decode()
            .splitlines()
        )
        self.assertEqual(len(records), 1)
        e = self.start("--recover", records[0])
        e.sees("work initial")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "work initial\n")

    def test_suspend_and_resume(self):
        e = self.start()
        e.send("\x1a", frame=False)
        e.wait(lambda: b"\x1b[?1049l" in e.raw)
        deadline = time.monotonic() + 5
        while True:
            pid, status = os.waitpid(e.proc.pid, os.WUNTRACED | os.WNOHANG)
            if pid:
                self.assertTrue(os.WIFSTOPPED(status))
                break
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.01)
        e.check_modes()
        # A shell can change its settings while the editor is stopped.
        # On exit restore the mode in effect at resume.
        e.before[3] ^= termios.ECHONL
        termios.tcsetattr(e.slave, termios.TCSANOW, e.before)
        e.proc.send_signal(signal.SIGCONT)
        e.wait(lambda: e.raw.count(b"\x1b[?1049h") == 2)
        e.quit()

    def test_block_cursor_and_hardware_cursor_switch_with_focus_and_mode(self):
        self.file.write_text("alpha\n")
        e = self.start()
        self.assertIsNone(e.native_cursor)
        self.assertEqual(e.cursor, (5, 2))
        e.send("\x17")
        self.assertEqual(e.native_cursor, (5, 2))
        self.assertIn(b"\x1b[4 q", e.raw)
        e.send("v")
        self.assertIsNone(e.native_cursor)
        self.assertEqual(e.cursor, (53, 2))
        e.send("i")
        self.assertEqual(e.native_cursor, (53, 2))
        self.assertIn(b"\x1b]12;#e5484d\x1b\\", e.raw)
        self.assertIn(b"\x1b[6 q", e.raw)
        e.send("\x1b[O")
        self.assertIsNone(e.native_cursor)
        e.send("\x1b[I")
        self.assertEqual(e.native_cursor, (53, 2))
        e.send("\x1b")
        e.quit()
        self.assertIn(b"\x1b]112\x1b\\", e.raw)

    def test_shortcuts_keep_shift_without_losing_the_inserted_character(self):
        from parity.shifted_shortcuts import ALTERNATE, STANDARD, TYPING, TYPED

        e = self.start("-c", "completion.auto_trigger=false", "-c", "formatting.on_save=false", "sample.txt")
        e.sees("NORMAL")
        for chord, picker in (("\x10", "Find Files"), (STANDARD, "Commands"), (ALTERNATE, "Commands")):
            e.send(chord, frame=False)
            e.sees("╭ " + picker)
            e.send("\x1b", frame=False)
            e.wait(lambda: "╭ " + picker not in e.screen and "NORMAL" in e.screen)
        e.send("i" + TYPING + "!", frame=False)
        e.sees(TYPED + "!initial")
        e.send("\x1b", frame=False)
        e.sees("NORMAL")
        e.send(":w\r")
        e.saved(self.file)
        self.assertEqual(self.file.read_bytes(), (TYPED + "!initial\n").encode())
        e.send("u")
        e.wait(lambda: TYPED not in e.screen and "initial" in e.screen)
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"initial\n")

    def test_escape_sequences_and_resize(self):
        self.file.write_text("界xx\né🧑🏽‍💻y\n")
        e = self.start()
        self.assertIn(b"38;2;", e.raw)
        e.send(b"\x1b[", frame=False)
        e.send(b"B")
        e.send("l")
        e.sees("2:2")
        for cols, rows in ((21, 4), (130, 35)):
            prev = e.frames
            e.resize(cols, rows)
            e.wait(lambda: e.frames > prev)
            self.assertTrue(1 <= e.cursor[0] <= cols and 1 <= e.cursor[1] <= rows)
        e.send("x")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_text(), "界xx\néy\n")

    def test_quit_bang_keeps_hidden_unsaved_buffers(self):
        e = self.start()
        e.send("iother ")
        e.send("\x1b")
        e.send(":enew\r:q!\r")
        e.sees("Other buffers have unsaved")
        e.send(":bp\r")
        e.sees("other initial")
        e.quit(":wq\r")
        self.assertEqual(self.file.read_bytes(), b"other initial\n")

    def test_failed_macro_pane_move_keeps_edits_in_the_requested_window(self):
        other = self.root / "two.txt"
        other.write_bytes(b"top\nbottom\n")
        ed = self.start("-c", "clipboard.enabled=false", "sample.txt")
        ed.send(":register a <C-w>jdd\r")
        ed.send("@a")
        ed.sees("! no window below")
        ed.sees("initial")
        ed.send(":split two.txt\r")
        ed.sees("[2/2]")
        ed.send("\x17k")
        ed.sees("[1/2]")
        ed.send("@a")
        ed.sees("[2/2]")
        ed.wait(lambda: "bottom" in ed.screen and "top" not in ed.screen)
        ed.quit(":wqa!\r")
        self.assertEqual(self.file.read_bytes(), b"initial\n")
        self.assertEqual(other.read_bytes(), b"bottom\n")

    def test_close_keeps_a_dirty_document_and_quit_checks_it(self):
        other = self.root / "second.txt"
        other.write_bytes(b"second\n")
        ed = self.start()
        ed.send(":close\r")
        ed.sees("initial")
        ed.send(":vsplit second.txt\r")
        ed.sees("[2/2]")
        ed.send("iDraft ")
        ed.sees("Draft second")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send("\x17c")
        ed.wait(lambda: "initial" in ed.screen and "[2/2]" not in ed.screen)
        ed.send(":q\r")
        ed.sees("The following buffers have unwritten changes")
        self.assertEqual(other.read_bytes(), b"second\n")
        ed.send(":b#\r")
        ed.sees("Draft second")
        ed.send("u")
        ed.wait(lambda: "Draft" not in ed.screen and "second" in ed.screen)
        ed.quit(":q\r")

    def test_write_quit_bang_preserves_the_dirty_sibling(self):
        other = self.root / "second.txt"
        other.write_bytes(b"second\n")
        ed = self.start()
        ed.send("iX")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":vsplit second.txt\r")
        ed.sees("[2/2]")
        ed.send("iY")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":wq!\r")
        ed.sees("The following buffers have unwritten changes")
        ed.sees("[2/2]")
        self.assertEqual(self.file.read_bytes(), b"initial\n")
        self.assertEqual(other.read_bytes(), b"Ysecond\n")
        ed.send(":q!\r")
        ed.sees("Other buffers have unsaved")
        ed.quit(":wqa!\r")
        self.assertEqual(self.file.read_bytes(), b"Xinitial\n")
        self.assertEqual(other.read_bytes(), b"Ysecond\n")

    def test_malformed_utf8_is_not_opened(self):
        self.file.write_bytes(b"\xff\xff")
        result = subprocess.run([BINARY, self.file], capture_output=True, timeout=3)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"UTF-8", result.stderr)
        self.assertEqual(self.file.read_bytes(), b"\xff\xff")


if __name__ == "__main__":
    unittest.main(verbosity=2)
