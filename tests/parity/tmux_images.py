"""Check automatic and forced graphics inside a disposable tmux split."""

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


def viewer(base, env, home, name, term):
    master, slave = pty.openpty()
    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 26, 96, 960, 520))
    try:
        proc = subprocess.Popen([*base, "attach", "-t", name], env={**env, "TERM": term}, cwd=home,
                                stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
    finally:
        os.close(slave)
    return proc, master


def close_viewer(proc, master):
    deadline = time.monotonic() + 5
    while proc.poll() is None and time.monotonic() < deadline:
        if select.select([master], [], [], .05)[0]:
            try:
                os.read(master, 65536)
            except OSError:
                break
    os.close(master)
    if proc.poll() is None:
        proc.terminate()
    proc.wait(timeout=5)


# A minimal Debian install may ship the entry without the compiler.
XTERM = Path("/lib/terminfo/x/xterm-256color")


def terminal_names(home, env):
    # Simulate the advertised names with the host's own xterm definition.
    # These are PTY clients, not evidence about a physical emulator.
    dest = home / "terminfo"
    env["TERMINFO"] = str(dest)
    if not shutil.which("tic"):
        (dest / "x").mkdir(parents=True)
        for name in ("xterm-kitty", "xterm-ghostty"):
            shutil.copyfile(XTERM, dest / "x" / name)
        return
    source = home / "viewer.ti"
    source.write_text("xterm-kitty|local Kitty test,\n\tuse=xterm-256color,\n\n"
                      "xterm-ghostty|local Ghostty test,\n\tuse=xterm-256color,\n")
    subprocess.run([shutil.which("tic"), "-x", "-o", env["TERMINFO"], source], cwd=home, env=env,
                   timeout=6, check=True, capture_output=True)


def check_redraws(stream, number):
    # Detaching a peer can make tmux redraw the pane again after the
    # placement. Check every row of each redraw, including its image ID.
    placement = b"_Ga=p,U=1,i=%d,c=16,r=8,q=2" % number
    assert stream.count(placement) == 1
    before, after = stream.split(placement)
    assert PLACEHOLDER not in before
    overtyped = PLACEHOLDER + b"\b" in after
    cells = overtyped_row if overtyped else row
    copies, extra = divmod(after.count(PLACEHOLDER), 128 * (3 if overtyped else 1))
    assert not extra and copies in (1, 2), (copies, extra)
    start = 0
    for _ in range(copies):
        for y in range(8):
            text = cells(y, 16)
            at = after.index(text, start)
            assert b"38;2;" + color(number) in after[start:at]
            start = at + len(text)


def change_viewers(run, base, env, home, master, pane, images, number):
    run("new-session", "-d", "-s", "linked", "-t", "fixture")
    for term in ("xterm-ghostty", "xterm-256color", None):
        run("select-pane", "-t", "fixture:0.0")
        away = capture(master, b"_Ga=d," if term else b"")
        if term:
            removed = [body for _, body in packets(away) if body.startswith(b"a=d,")]
            assert removed == [b"a=d,d=I,i=%d,q=2" % number], removed
        unfocused = run("capture-pane", "-p", "-e", "-t", pane)
        assert PLACEHOLDER not in unfocused and "▀".encode() in unfocused
        peer = None
        if term:
            peer = viewer(base, env, home, "linked", term)
            assert PLACEHOLDER not in capture(peer[1])
            row = run("list-clients", "-t", "linked", "-F", "#{client_tty} #{client_termname}")
            tty, name = row.decode().strip().split()
            assert term == name
        try:
            run("select-pane", "-t", pane)
            mixed = term == "xterm-256color"
            event = b"" if mixed else b"_Ga=p,U=1,"
            stream = capture(master, event)
            if mixed:
                # Observe beyond the coalescing interval and query deadline.
                time.sleep(1.1)
                stream += capture(master)
            items = packets(stream)
            grid = run("capture-pane", "-p", "-e", "-t", pane)
            if mixed:
                assert not uploads(items) and PLACEHOLDER not in grid and PLACEHOLDER not in stream
                assert "▀".encode() in grid
            else:
                assert uploads(items) == images
                number = placement_id(items[-1], 16, 8)
                check_redraws(stream, number)
                check_view(grid, number, 0, outer=False)
            if peer:
                other = capture(peer[1])
                if mixed:
                    assert not uploads(packets(other)) and PLACEHOLDER not in other
                else:
                    assert uploads(packets(other)) == images
                    check_redraws(other, number)
        finally:
            if peer:
                run("detach-client", "-t", tty)
                close_viewer(*peer)
    return number


def join_focused(run, base, env, home, master, pane, images, number):
    # A same-size attachment can replay the grid without sending the
    # editor a focus or size event. Recheck on the next interaction.
    peer = viewer(base, env, home, "linked", "xterm-256color")
    try:
        initial = capture(peer[1])
        assert not uploads(packets(initial))
        run("send-keys", "-t", pane, "l")
        stream = capture(master, b"_Ga=d,")
        # tmux may position its cursor just before forwarding the delete.
        assert [body for _, body in packets(stream)] == [b"a=d,d=I,i=%d,q=2" % number]
        grid = run("capture-pane", "-p", "-e", "-t", pane)
        assert PLACEHOLDER not in grid and "▀".encode() in grid
        assert not uploads(packets(capture(peer[1])))
    finally:
        run("detach-client", "-s", "linked")
        close_viewer(*peer)
    run("send-keys", "-t", pane, "h")
    items = packets(capture(master, b"_Ga=p,U=1,"))
    assert uploads(items) == images
    number = placement_id(items[-1], 16, 8)
    check_view(run("capture-pane", "-p", "-e", "-t", pane), number, 0, outer=False)
    return number


def trial(tmux, binary, reference, auto=False):
    with tempfile.TemporaryDirectory(prefix="red-mux-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        cfg = home / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(mode=0o700, parents=True)
        mode = "auto" if auto else "kitty"
        (cfg / "config.toml").write_text(f'markdown_images="{mode}"\nkey_hints.enabled=false\n' + CONFIG)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        path = home / "photo.md"
        path.write_text(SOURCE)
        shutil.copyfile(HERE.parents[1] / "packaging/icons/red-k1-16.png", home / "photo-16.png")
        env = dict(HOME=str(home), PATH="/usr/bin:/bin", SHELL="/bin/sh", TERM="xterm-256color",
                   XDG_CONFIG_HOME=str(home / "config"), XDG_CACHE_HOME=str(home / "cache"),
                   XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"))
        if auto:
            env["PATH"] = f"{Path(tmux).parent}:/usr/bin:/bin"
            terminal_names(home, env)
        socket = home / "tmux.sock"
        base = [tmux, "-u", "-f", "/dev/null", "-S", str(socket)]

        def run(*args):
            return subprocess.check_output([*base, *args], cwd=home, env=env, timeout=6, stderr=subprocess.PIPE)

        client = None
        try:
            run("new-session", "-d", "-s", "fixture", "-x", "96", "-y", "26", "/bin/sleep", "60")
            run("set", "-g", "status", "off")
            run("set", "-g", "allow-passthrough", "on")
            run("set", "-g", "focus-events", "on")
            names = ",xterm-kitty:RGB,xterm-ghostty:RGB" if auto else ",xterm-256color:RGB"
            run("set", "-as", "terminal-features", names)
            client, master = viewer(base, env, home, "fixture", "xterm-kitty" if auto else "xterm-256color")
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
            if auto:
                number = change_viewers(run, base, env, home, master, pane, images, number)
                number = join_focused(run, base, env, home, master, pane, images, number)
            elif not reference:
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
                close_viewer(client, master)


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
    if shutil.which("tic") or XTERM.is_file():
        assert trial(tmux, BINARY, False, auto=True) == (actual, start, counts)
        print("Auto mode checked with one, two and mixed viewers, including a same-size attachment.")
    else:
        print("Skipped automatic viewer changes because neither tic nor a local xterm entry is available.")
