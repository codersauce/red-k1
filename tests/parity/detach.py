"""Compare interactive session startup, terminal ownership and reconnection."""

import argparse
from contextlib import closing
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli_report import capture
from parity.ownership import configure
from parity.terminal_views import difference, grid, tmux_rows
from terminal_test import BINARY, Editor, visible_columns

CASES = {
    "default": ("default", "\x1c"),
    "named": ("paper-2.a_b", "\x1b[52;5u"),
    "repeat": ("key-repeat", "\x1b[52;5:2u"),
    "modified": ("alt-control", "\x1b[52;7u"),
    "slash": ("backslash", "\x1b[92;5u"),
    "errors": None,
}
ORIGINAL = b"hello\nworld\n"
UPDATED = "👋 hello\nworld\n".encode()


# Rust selects a background before clearing a row and may omit the blank
# suffix. K1 paints spaces through the last column. Compare both as seen.
SGR = rb"\x1b\[[\d;]*m"
PATCH = re.compile(rb"((?:" + SGR + rb")*)\x1b\[(\d+);1H((?:" + SGR + rb")*)\x1b\[2K")
RUN = re.compile(rb"(?:[^\x1b]|" + SGR + rb")*")


def screen(ed):
    rows, cursor, native = grid(ed)
    # These short sessions fit in Editor.raw, including the initial frame.
    assert len(ed.raw) < 131072
    updates = {int(m[2]): m for m in PATCH.finditer(ed.raw)}
    cells = []
    for y, expected in enumerate(rows, 1):
        m = updates[y]
        # The first space carries the erase color across the clear command.
        text, styles = next(tmux_rows((m[1] + m[3] + b" " + RUN.match(ed.raw, m.end())[0]).decode()))
        text = text[1:]
        assert text.rstrip() == expected, (y, text, expected)
        width = ed.cols - visible_columns(text)
        assert width >= 0
        for x, (ch, style) in enumerate(zip(text + " " * width, styles[1:] + [styles[0]] * width, strict=True)):
            if ch == " ":
                style = tuple(s for s in style if s[0] in (48, 4))
            cells.append((y, x, ch, style))
    return rows, cursor, native, cells


def errors(exe, root, env):
    results = []
    for option in ("--stop", "--attach", "--detach"):
        names = ["", "two words", "one+two", "naïve"]
        if option != "--detach":
            names += ["not-present.5", "x" * 99]
        for name in names:
            for streams in ((), (1,), (2,), (1, 2)):
                # --detach takes the name only after an equals sign.
                result = capture([exe, f"{option}={name}"], root, env, streams)
                status, out, err = result
                assert status == 1 and not out and err, (option, name, result)
                assert (b"\x1b[1;31m" in err) == (2 in streams), (option, name, result)
                results.append(result)
    return results


def rejected(client, *args):
    with client(*args) as other:
        other.wait(lambda: other.proc.poll() is not None, timeout=10)
        other.pump(0)
        other.check_modes()
        assert other.proc.returncode == 1, args
        assert not other.frames and b"\x1b[?1049h" not in other.raw, args
        assert other.raw.startswith(b"\x1b[1;31mError:\x1b[0m "), args
        return other.raw.replace(b"use `red-k1 --attach ", b"use `red --attach ")


def trial(exe, root, case):
    root.mkdir()
    endpoint = configure(root, exe != BINARY) / "run"
    env = dict(HOME=str(root), TERM="xterm-256color", PATH="/usr/bin:/bin")
    for kind in ("CONFIG", "STATE", "CACHE", "DATA"):
        env[f"XDG_{kind}_HOME"] = str(root / kind.lower())
    if case == "errors":
        return [], errors(exe, root, env)

    name, leave = CASES[case]
    source = root / "demo.txt"
    source.write_bytes(ORIGINAL)
    outputs = [endpoint / (name + "." + ext) for ext in ("pid", "token", "sock")]
    launch = ["--detach" if name == "default" else f"--detach={name}", source.name]
    frames = []
    diagnostics = []

    def client(*args):
        return closing(Editor(root, args, env, fresh=True, binary=exe))

    def stop():
        return subprocess.run([exe, "--stop", name], env=env, cwd=root, stdin=subprocess.DEVNULL,
                              capture_output=True, check=True, timeout=10)

    def stopped():
        deadline = time.monotonic() + 8
        while any(p.exists() for p in outputs) and time.monotonic() < deadline:
            time.sleep(0.02)
        assert not any(p.exists() for p in outputs), name

    def record(ed):
        assert ed.proc.poll() is None and ed.cursor
        frames.append(screen(ed))

    try:
        with client(*launch) as first:
            first.sees("hello")
            record(first)
            pid = outputs[0].read_bytes()
            assert pid.strip().isdigit() and all(p.exists() for p in outputs)
            diagnostics.append(rejected(client, "--attach", name))
            diagnostics.append(rejected(client, *launch))
            assert outputs[0].read_bytes() == pid
            first.send("\x1aj", frame=False)
            first.wait(lambda: first.cursor == (5, 2))
            record(first)
            first.send("ki👋 ", frame=False)
            first.sees("👋 hello")
            record(first)
            first.send("\x1b", frame=False)
            first.sees("NORMAL")
            record(first)
            first.quit(leave)
        assert source.read_bytes() == ORIGINAL
        with client(f"--attach={name}") as second:
            second.sees("👋 hello")
            second.sees("[+]")
            assert outputs[0].read_bytes() == pid
            record(second)
            second.send("u")
            second.wait(lambda: "👋" not in second.screen)
            record(second)
            second.send("\x12")
            second.sees("👋 hello")
            record(second)
            second.send(":w\r", frame=False)
            second.saved(source)
            record(second)
            assert source.read_bytes() == UPDATED
            second.quit("\x1c")
        result = stop()
        assert not result.stdout and not result.stderr
        stopped()
        assert source.read_bytes() == UPDATED
        return frames, diagnostics
    finally:
        # Never remove a live owner's private endpoint.
        if any(p.exists() for p in outputs):
            stop()
            stopped()


def compare(red, names):
    total = messages = saves = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-ss-", dir="/tmp") as directory:
            root = Path(directory).resolve() / "work"
            expected, old = trial(red, root, name)
            root.rename(root.with_name("rust"))
            actual, new = trial(BINARY, root, name)
        for i, (before, after) in enumerate(zip(old, new, strict=True)):
            assert before == after, (name, i, before, after)
            messages += 1
        for i, (before, after) in enumerate(zip(expected, actual, strict=True)):
            assert before == after, (name, i, difference(before, after))
            total += 1
        saves += bool(expected)
    print(f"Matched {total} styled attachment screens, {messages} diagnostics and {saves} saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
