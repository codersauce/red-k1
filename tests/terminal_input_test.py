"""Exercise a foreground terminal without ever redirecting the caller's terminal."""

from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import pty
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest

from replay import CONFIG
from terminal_test import BINARY, SGR


# Keep the session leader alive until we inspect the terminal. Once the
# leader exits, macOS may revoke the slave before the parent can check it.
LEADER = """
import fcntl, os, select, subprocess, sys, termios
from pathlib import Path
fd = int(sys.argv[1])
fcntl.ioctl(fd, termios.TIOCSCTTY, 0)
assert os.tcgetpgrp(fd) == os.getpgrp()
before = termios.tcgetattr(fd)
background = sys.argv[2] == "background"
child = subprocess.Popen(sys.argv[3:], preexec_fn=os.setpgrp if background else None)
Path("editor.pid").write_text(str(child.pid))
try:
    status = child.wait(timeout=20)
finally:
    if child.poll() is None:
        child.kill()
        child.wait()
# Darwin sets the transient PENDIN bit when switching back to canonical
# mode. Poll like a shell before comparing all flags. Do not read or flush.
select.select([fd], [], [], 0)
if termios.tcgetattr(fd) != before:
    sys.exit("terminal modes not restored")
Path("restored").touch()
sys.exit(status)
"""
PIPE_BYTES = b"piped source bytes\n"
ORIGINAL = b"first\nnext\n"
INPUTS = (("tty", "both"), ("pipe", "both"), ("pipe", "write"), ("null", "write"), ("file", "write"))


def run(exe, *, source="pipe", output="write", args=None, resume=False, background=False):
    with ExitStack() as stack:
        root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-input-"))).resolve()
        env = dict(HOME=str(root), TMPDIR=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
                   LANG="en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8")
        for folder in ("config", "state", "cache", "data"):
            env[f"XDG_{folder.upper()}_HOME"] = str(root / folder)
        for app in ("red", "red-k1"):
            cfg = root / "config" / app
            cfg.mkdir(parents=True)
            (cfg / "config.toml").write_text(CONFIG)
            (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        target = root / "notes.txt"
        target.write_bytes(ORIGINAL)

        def terminal():
            master, slave = pty.openpty()
            stack.callback(os.close, master)
            stack.callback(os.close, slave)
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 26, 96, 0, 0))
            return master, slave

        master, slave = terminal()
        before = termios.tcgetattr(slave)
        stdin, stdout = slave, slave
        if source == "pipe":
            stdin, writer = os.pipe()
            stack.callback(os.close, stdin)
            with os.fdopen(writer, "wb") as stream:
                stream.write(PIPE_BYTES)
        elif source == "null":
            stdin = subprocess.DEVNULL
        elif source == "file":
            path = root / "data.txt"
            path.write_bytes(PIPE_BYTES)
            stdin = stack.enter_context(path.open("rb")).fileno()
        if output == "write":
            stdout = os.open(os.ttyname(slave), os.O_WRONLY | os.O_NOCTTY)
            stack.callback(os.close, stdout)
        elif output == "other":
            _, stdout = terminal()
        elif output == "file":
            stdout = stack.enter_context((root / "output.txt").open("wb")).fileno()
        err = stack.enter_context(tempfile.TemporaryFile())
        command = args if args is not None else [target.name]
        group = "background" if background else "foreground"
        proc = subprocess.Popen(
            [sys.executable, "-I", "-c", LEADER, str(slave), group, exe, *command],
            stdin=stdin, stdout=stdout, stderr=err, cwd=root, env=env,
            pass_fds=(slave,), start_new_session=True,
        )
        data = bytearray()

        def wait_for(predicate):
            end = time.monotonic() + 10
            while not predicate() and proc.poll() is None:
                if time.monotonic() >= end:
                    raise AssertionError((source, output, command, SGR.sub(b"", data)[:170]))
                if select.select([master], [], [], .02)[0]:
                    data.extend(os.read(master, 65536))

        try:
            if args is None:
                # The block cursor gives the first character its own style.
                wait_for(lambda: b"\x1b[?1049h" in data and b"next" in data and b"first" in SGR.sub(b"", data))
                if proc.poll() is None:
                    assert not termios.tcgetattr(slave)[3] & (termios.ECHO | termios.ICANON)
                    if resume:
                        os.write(master, b"\x1a")
                        def restored():
                            select.select([slave], [], [], 0)
                            return b"\x1b[?1049l" in data and termios.tcgetattr(slave) == before

                        wait_for(restored)
                        os.kill(int((root / "editor.pid").read_text()), signal.SIGCONT)
                        wait_for(lambda: data.count(b"\x1b[?1049h") == 2)
                    os.write(master, b"A!")
                    wait_for(lambda: b"INSERT" in data and b"!" in data)
                    start = len(data)
                    os.write(master, b"\x1b")
                    wait_for(lambda: b"NORMAL" in data[start:])
                    os.write(master, b":wq\r")
            wait_for(lambda: False)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGCONT)
                os.killpg(proc.pid, signal.SIGTERM)
            proc.wait()
        err.seek(0)
        diagnostic = err.read()
        assert (root / "restored").exists(), diagnostic
        if source in ("pipe", "file"):
            assert os.read(stdin, len(PIPE_BYTES)) == PIPE_BYTES
        return proc.returncode, target.read_bytes(), diagnostic


@unittest.skipUnless(sys.platform == "darwin", "macOS terminal fallback")
class ForegroundInput(unittest.TestCase):
    def test_use_the_foreground_terminal_without_reading_redirected_input(self):
        for source, output in INPUTS:
            with self.subTest(source=source, output=output):
                code, contents, diagnostic = run(BINARY, source=source, output=output)
                self.assertEqual(code, 0, diagnostic)
                self.assertEqual(contents, b"first!\nnext\n")

    def test_suspend_restores_the_output_terminal(self):
        code, contents, diagnostic = run(BINARY, resume=True)
        self.assertEqual(code, 0, diagnostic)
        self.assertEqual(contents, b"first!\nnext\n")

    def test_refuse_a_different_terminal_and_redirected_output(self):
        for output in ("other", "file"):
            with self.subTest(output=output):
                code, contents, diagnostic = run(BINARY, output=output, args=["notes.txt"])
                self.assertEqual(code, 2, diagnostic)
                self.assertIn(b"needs a terminal", diagnostic)
                self.assertEqual(contents, ORIGINAL)

    def test_refuse_a_background_reader_on_the_same_terminal(self):
        code, contents, diagnostic = run(BINARY, args=["notes.txt"], background=True)
        self.assertEqual(code, 2, diagnostic)
        self.assertIn(b"needs a terminal", diagnostic)
        self.assertEqual(contents, ORIGINAL)

    def test_no_terminal_fallback_for_diagnostics_or_detach(self):
        for args, expected in ((["keys"], b"key inspection requires a terminal"),
                               (["--detach", "sample"], b"--detach requires a terminal")):
            with self.subTest(args=args):
                code, contents, diagnostic = run(BINARY, args=args)
                self.assertNotEqual(code, 0, diagnostic)
                self.assertIn(expected, diagnostic)
                self.assertEqual(contents, ORIGINAL)
        code, contents, diagnostic = run(BINARY, args=["--check-config"])
        self.assertEqual(code, 0, diagnostic)
        self.assertEqual(contents, ORIGINAL)
