"""Check forced Kitty graphics inside an actual, disposable tmux split."""

import argparse
import fcntl
import os
from pathlib import Path
import pty
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kitty_cells import MARKS, PLACEHOLDER, color, placement_id, row
from terminal_graphics import BINARY, CONFIG, HERE, SOURCE, packets, uploads


def capture(fd, until=b""):
    out = bytearray()
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        if select.select([fd], [], [], 0.18)[0]:
            out.extend(os.read(fd, 65536))
        elif until in out:
            return bytes(out)
    raise AssertionError(("tmux output did not settle", until, bytes(out[-120:])))


def overtyped_row(y, width):
    # tmux 3.3a prints the base, then backs up and redraws the cell
    # after each of Kitty's two combining marks.
    first = PLACEHOLDER + chr(MARKS[y]).encode()
    return b"".join(PLACEHOLDER + b"\b" + first + b"\b" + first + chr(MARKS[x]).encode()
                    for x in range(width))


def check_view(stream, number, top, *, outer):
    repaint = outer and PLACEHOLDER + b"\b" in stream
    expected = (8 - top) * 16 * (3 if repaint else 1)
    actual = stream.count(PLACEHOLDER)
    assert actual == expected, (outer, top, actual, expected)
    assert b"38;2;" + color(number) in stream
    cells = overtyped_row if repaint else row
    for y in range(top, 8):
        assert stream.count(cells(y, 16)) == 1, (outer, top, y)


def trial(tmux, binary, reference):
    with tempfile.TemporaryDirectory(prefix="red-mux-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        cfg = home / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(mode=0o700, parents=True)
        (cfg / "config.toml").write_text('markdown_images="kitty"\nkey_hints.enabled=false\n' + CONFIG)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        path = home / "photo.md"
        path.write_text(SOURCE)
        shutil.copyfile(HERE.parents[1] / "packaging/icons/red-k1-16.png", home / "photo-16.png")
        env = dict(HOME=str(home), PATH="/usr/bin:/bin", SHELL="/bin/sh", TERM="xterm-256color",
                   XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
                   XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"))
        socket = home / "tmux.sock"
        base = [tmux, "-u", "-f", "/dev/null", "-S", str(socket)]

        def run(*args):
            return subprocess.check_output([*base, *args], cwd=home, env=env, timeout=6, stderr=subprocess.PIPE)

        master, slave = pty.openpty()
        client = None
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 26, 96, 960, 520))
            run("new-session", "-d", "-s", "fixture", "-x", "96", "-y", "26", "/bin/sleep", "60")
            run("set", "-g", "status", "off")
            run("set", "-g", "allow-passthrough", "on")
            run("set", "-g", "focus-events", "on")
            run("set", "-as", "terminal-features", ",xterm-256color:RGB")
            client = subprocess.Popen([*base, "attach", "-t", "fixture"], env=env, cwd=home,
                                      stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
            capture(master)
            pane = run("split-window", "-h", "-P", "-F", "#{pane_id}", "-t", "fixture", "-c",
                       str(home), str(binary), path.name).decode().strip()
            assert re.fullmatch(r"%[0-9]+", pane)
            left = int(run("display", "-p", "-t", pane, "#{pane_left}"))
            assert left >= 40
            first = capture(master, b"_Ga=p,")
            commands = packets(first)
            images = uploads(commands)
            assert len(images) == 1 and images[0][:2] == (16, 16)
            number = None if reference else placement_id(commands[-1], 16, 8)
            results = []
            for key, top in ((b"", 0), (b"j", 1), (b"j", 0), (b"k", 1), (b"gg", 0)):
                data = first
                if key:
                    assert os.write(master, key) == len(key)
                    data = capture(master, b"_Ga=p," if reference else PLACEHOLDER)
                    assert not uploads(packets(data))
                grid = run("capture-pane", "-p", "-e", "-t", pane)
                if reference:
                    assert PLACEHOLDER not in grid and PLACEHOLDER not in data
                    assert b"_Ga=p,i=" in data
                    continue
                if key:
                    assert not packets(data)
                check_view(grid, number, top, outer=False)
                check_view(data, number, top, outer=True)
                results.append((8 - top) * 16)
            if not reference:
                run("select-pane", "-t", "fixture:0.0")
                away = capture(master)
                assert not uploads(packets(away))
                run("select-pane", "-t", pane)
                focused = capture(master, b"_Ga=p,U=1,")
                resent = packets(focused)
                assert uploads(resent) == images and placement_id(resent[-1], 16, 8) == number
            assert os.write(master, b":qa!\r") == 5
            cleanup = capture(master, b"_Ga=d,")
            deleted = [cmd for _, cmd in packets(cleanup) if cmd.startswith(b"a=d,")]
            expected = b"a=d,d=A,q=2" if reference else b"a=d,d=I,i=%d,q=2" % number
            assert deleted == [expected]
            assert path.read_bytes() == SOURCE.encode()
            return images, left, results
        finally:
            if socket.exists():
                run("kill-server")
            if client is not None:
                client.wait(timeout=6)
            os.close(master)
            os.close(slave)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    tmux = shutil.which("tmux")
    if not tmux:
        raise SystemExit("This test needs tmux with allow-passthrough and true color.")
    original, offset, _ = trial(tmux, args.red.resolve(), True)
    actual, start, counts = trial(tmux, BINARY, False)
    assert actual == original and offset == start
    print(f"Same 16×16 RGBA upload. Right pane starts at column {start + 1}.")
    print(f"{counts} cells verified in the pane and outer stream. Refocus and both cleanup commands checked.")
