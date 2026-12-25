"""Exercise real startup, bracketed paste boundaries and POSIX shutdown inside private terminals."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import select
import signal
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from replay import CONFIG
from terminal_test import BINARY, Editor

QUERY = b"\x1b[c"
ENABLE = b"\x1b[?2004h"
START = b"\x1b[200~"
END = b"\x1b[201~"
SOURCE = b"one\n"
SIGNALS = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)


@contextmanager
def editor(exe, rust, ext="txt"):
    with tempfile.TemporaryDirectory(prefix="rk-input-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        directory = home / ("config/red" if rust else "config/red-k1")
        directory.mkdir(parents=True)
        (directory / "config.toml").write_text(CONFIG)
        (directory / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        path = home / ("demo." + ext)
        path.write_bytes(SOURCE)
        env = dict(
            XDG_DATA_HOME=str(home / "data"),
            XDG_CACHE_HOME=str(home / "cache"),
            RED_PLUGIN_CATALOG_URL="file:///no-catalog",
        )
        terminal = Editor(home, [path.name], env=env, binary=exe, fresh=True)
        try:
            terminal.wait(lambda: QUERY in terminal.raw, timeout=7)
            assert not termios.tcgetattr(terminal.slave)[3] & (termios.ICANON | termios.ECHO)
            yield terminal, path
        finally:
            terminal.close()


def before_queries(terminal):
    first = min(
        terminal.raw.index(marker) for marker in (b"\x1b[?u", QUERY, b"\x1b_Gi=") if marker in terminal.raw
    )
    return ENABLE in terminal.raw and terminal.raw.index(ENABLE) < first


def interrupt(exe, rust, sig, phase, ext="txt", *, followups=()):
    with editor(exe, rust, ext) as (terminal, path):
        if phase != "query":
            terminal.sees("NORMAL")
        if phase == "dirty":
            marker = len(terminal.raw)
            terminal.send("i", frame=False)
            terminal.wait(lambda: b"INSERT" in terminal.raw[marker:])
            before = terminal.frames
            terminal.send(START + b"unsaved " + END, frame=False)
            terminal.wait(
                lambda: terminal.frames > before and b"[+]" in terminal.raw and b"[1;13H" in terminal.raw
            )
            marker = len(terminal.raw)
            terminal.send("\x1b", frame=False)
            terminal.wait(lambda: b"NORMAL" in terminal.raw[marker:])
        terminal.proc.send_signal(sig)
        for other in followups:
            time.sleep(0.005)
            if terminal.proc.poll() is not None:
                break
            terminal.proc.send_signal(other)
        terminal.wait(lambda: terminal.proc.poll() is not None, timeout=8)
        terminal.pump(0)
        # A readiness poll clears the kernel's transient PENDIN flag on macOS.
        select.select([terminal.slave], [], [], 0)
        restored = termios.tcgetattr(terminal.slave) == terminal.before
        left = all(part in terminal.raw for part in (b"\x1b[?1049l", b"\x1b[?25h", b"\x1b[?2004l"))
        assert path.read_bytes() == SOURCE
        assert terminal.proc.returncode == -sig, (sig, terminal.proc.returncode)
        recovered = any(
            any(
                b.get("contents") == "unsaved one\n" and b.get("dirty")
                for b in json.loads(p.read_text()).get("buffers", [])
            )
            for p in path.parent.rglob("latest.json")
        )
        return restored, left, recovered


def input_during_query(exe, rust, mode, ext="txt"):
    with editor(exe, rust, ext) as (terminal, path):
        bracketed = before_queries(terminal)
        if mode == "paste":
            terminal.send(START + b"dd" + END if bracketed else b"dd", frame=False)
        elif mode == "typing":
            terminal.send("itext", frame=False)
        elif mode == "split":
            terminal.send(b"i" + START + b":q", frame=False)
            terminal.wait(lambda: b"\x1b[?1049h" in terminal.raw)
            terminal.pump_for(0.1)
            terminal.send(b"!\r" + END, frame=False)
        else:
            raise AssertionError(mode)
        terminal.wait(lambda: terminal.frames > 0)
        if not rust:
            assert bracketed
            terminal.wait(lambda: b"[+]" in terminal.raw)
        terminal.pump_for(0.12)
        marker = len(terminal.raw)
        terminal.send("\x1b", frame=False)
        if b"INSERT" in terminal.raw:
            terminal.wait(lambda: b"NORMAL" in terminal.raw[marker:])
        else:
            terminal.pump_for(0.1)
        marker = len(terminal.raw)
        terminal.send(":w!\r", frame=False)
        terminal.wait(lambda: b"written" in terminal.raw[marker:])
        saved = path.read_bytes()
        if saved != SOURCE:
            marker = len(terminal.raw)
            terminal.send("u", frame=False)
            terminal.wait(lambda: b"[+]" in terminal.raw[marker:])
            terminal.send(":w!\r", frame=False)
            terminal.wait(lambda: path.read_bytes() == SOURCE)
        assert path.read_bytes() == SOURCE
        terminal.quit()
        return saved


def check(red, strict):
    different = []
    for phase in ("query", "clean", "dirty"):
        for sig in SIGNALS:
            original = interrupt(red, True, sig, phase)
            result = interrupt(BINARY, False, sig, phase)
            assert result == (True, True, phase == "dirty"), (sig, phase, result)
            if result != original:
                assert original[:2] == (False, False), (sig, phase, original)
                different.append((phase, sig.name))
    for mode, wanted in (("typing", b"textone\n"), ("paste", b"ddone\n"), ("split", b":q!\none\n")):
        original = input_during_query(red, True, mode)
        actual = input_during_query(BINARY, False, mode)
        assert actual == wanted, (mode, actual)
        if original != actual:
            assert original == SOURCE, (mode, original)
            different.append(mode)
    print(f"9 signal checks, 3 input histories, {len(different)} separately checked differences.")
    if strict and different:
        raise SystemExit(str(different))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    check(args.red.resolve(), args.strict)
