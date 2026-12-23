"""Exercise standalone image protocols without writing graphics to the real terminal."""

import argparse
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import pty
import re
import select
import struct
import subprocess
import sys
import tempfile
import termios
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from replay import CONFIG
from terminal_test import BINARY

SOURCE = "above\n![demo](photo-16.png)\nbelow\n"
QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\"
CELL_QUERY = b"\x1b[16t"
KITTY = b"\x1b_Gi=31;OK\x1b\\"
REPLY = KITTY + b"\x1b[?1;2;4c\x1b[6;20;10t"
ATTRIBUTES = b"\x1b[?1;2c"


class Screen:
    def __init__(self, master, proc, path):
        self.master = master
        self.proc = proc
        self.path = path
        self.keyboard = False
        self.shutdown = b""

    def send(self, data):
        assert os.write(self.master, data) == len(data)

    def receive(self, *, reply=b"", start=False, timeout=5):
        # Wait for a complete frame and drain delayed placement changes.
        # Answer keyboard discovery independently of the image probe.
        data = bytearray()
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if not select.select([self.master], [], [], 0.12)[0]:
                if self.proc.poll() is not None:
                    break
                if not start or b"NORMAL" in data or b"INSERT" in data:
                    break
                continue
            data.extend(os.read(self.master, 65536))
            if not self.keyboard and b"\x1b[?u" in data:
                self.send(ATTRIBUTES)
                self.keyboard = True
            if reply and CELL_QUERY in data:
                self.send(reply)
                reply = b""
        assert not reply, "No cell-size query"
        if start:
            assert b"NORMAL" in data or b"INSERT" in data, "Missing first editing frame"
        return bytes(data)

    def step(self, keys):
        self.send(keys)
        return self.receive()


@contextmanager
def terminal(exe, reference, mode, text=SOURCE, env=None, pixels=(0, 0)):
    with tempfile.TemporaryDirectory(prefix="red-pixels-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        cfg = home / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True, mode=0o700)
        settings = f'markdown_images="{mode}"\nkey_hints.enabled=false\n' + CONFIG
        (cfg / "config.toml").write_text(settings)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        path = home / "photo.md"
        path.write_text(text)
        for n in (16, 32, 128, 256):
            image = HERE.parents[1] / f"packaging/icons/red-k1-{n}.png"
            (home / f"photo-{n}.png").write_bytes(image.read_bytes())
        environment = dict(HOME=str(home), TERM="xterm-256color", PATH="/usr/bin:/bin",
                           XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"),
                           XDG_CACHE_HOME=str(home / "cache"), XDG_DATA_HOME=str(home / "data"))
        environment.update(env or {})
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        proc = None
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 60, *pixels))
            proc = subprocess.Popen([exe, path.name], env=environment, cwd=home, stdin=slave, stdout=slave,
                                    stderr=slave, start_new_session=True)
            screen = Screen(master, proc, path)
            yield screen
            screen.send(b":qa!\r")
            screen.shutdown = screen.receive()
            assert proc.wait(timeout=5) == 0
            assert path.read_bytes() == text.encode()
            select.select([slave], [], [], 0)
            assert termios.tcgetattr(slave) == before
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
            os.close(master)
            os.close(slave)


def measure(exe, reference, pixels, answer):
    document = "above\n<img src=photo-128.png width=40 height=80>\nbelow\n"
    with terminal(exe, reference, "halfblocks", document, pixels=pixels) as screen:
        data = screen.receive(reply=answer, start=True)
        assert QUERY in data and CELL_QUERY in data
        assert data.count(b"below") == 1, "Image jumped after first paint"
        preceding = data[:data.index(b"below")]
        positions = re.findall(rb"\x1b\[(\d+);(\d+)H", preceding)
        return int(positions[-1][0])


def compare_cells(red):
    for pixels, reply, row in (
        ((0, 0), b"", 6), ((0, 0), b"\x1b[6;10;8t", 10),
        ((480, 180), b"", 10), ((480, 180), b"\x1b[6;8;20t", 12),
    ):
        assert measure(red, True, pixels, reply) == measure(BINARY, False, pixels, reply) == row
    print("Four cell-size cases matched, including the first draw and ioctl fallback.")


def input_trial(exe, reference, timing):
    answer = {"before": b"i" + REPLY, "during": REPLY + b"i", "after": REPLY}[timing]
    with terminal(exe, reference, "auto") as screen:
        first = screen.receive(reply=answer, start=True)
        if timing == "after":
            screen.step(b"i")
        screen.step(b"dd")
        screen.step(b"\x1b")
        screen.step(b":w!\r")
        saved = screen.path.read_bytes()
        screen.step(b"u")
        screen.step(b":w!\r")
        assert screen.path.read_bytes() == SOURCE.encode()
        if reference and timing != "after" and b"INSERT" not in first:
            assert saved == SOURCE.removeprefix("above\n").encode(), saved
            return False
        assert saved == ("dd" + SOURCE).encode(), saved
    return True


def compare_input(red, strict):
    corrected = 0
    for timing in ("before", "during", "after"):
        observed = input_trial(red, True, timing)
        assert input_trial(BINARY, False, timing)
        corrected += not observed
    print(f"Three startup input trials, {corrected} checked corrections, six saves and six exact undos.")
    if strict and corrected:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true", help="Include lost Insert keys in the direct comparison.")
    args = parser.parse_args()
    compare_input(args.red.resolve(), args.strict)
    compare_cells(args.red.resolve())
