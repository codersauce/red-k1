"""Exercise two checkpoint rotations after an abrupt detached-owner exit."""

import argparse
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import pty
import signal
import subprocess
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parity.ownership import BINARY, Editor, configure
from parity.rpc_clipboard import Client

ORIGINAL = b"on disk\n"
LOST = "lost on disk\n"


@contextmanager
def session(root, exe, endpoint):
    env = dict(PATH="/usr/bin:/bin", HOME=str(root), TERM="xterm-256color",
               XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"),
               XDG_DATA_HOME=str(root / "data"), XDG_CACHE_HOME=str(root / "cache"))
    # Give both owners a private output terminal for the initial size.
    # The protocol client supplies all keys. Never read the caller's TTY.
    master, slave = pty.openpty()
    with os.fdopen(master, "rb"), os.fdopen(slave, "wb") as output:
        termios.tcsetwinsize(output, (20, 96))
        proc = subprocess.Popen(
            [exe, "--core-session", "clip", "demo.txt"], env=env, cwd=root, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=output,
        )
        try:
            deadline = time.monotonic() + 15
            pid = endpoint / "clip.pid"
            # After a crash the old listener can leave a PID file behind.
            while True:
                try:
                    if int(pid.read_bytes()) == proc.pid:
                        break
                except (OSError, ValueError):
                    pass
                if proc.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError(f"Session owner failed to start: {proc.poll()}")
                time.sleep(.02)
            client = Client(endpoint)
            with closing(client.stream):
                yield proc, client
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=6)


def contents(path):
    return [(item["contents"], item["dirty"]) for item in json.loads(path.read_bytes())["buffers"]]


def checkpoint(store, client, text):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        for file in store.glob("*/latest.json"):
            if (text, True) in contents(file):
                return file
        client.exchange({"type": "heartbeat"})
        time.sleep(.1)
    raise AssertionError(f"Missing automatic checkpoint for {text!r}")


def test_restart(exe, *, rust, expect_rotation):
    with tempfile.TemporaryDirectory(prefix="rk-resume-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        base = configure(root, rust)
        store = base / "sessions"
        endpoint = base / "run"
        file = root / "demo.txt"
        file.write_bytes(ORIGINAL)
        with session(root, exe, endpoint) as (first, client):
            client.keys("ilost \x1b")
            prior = checkpoint(store, client, LOST)
            before = prior.read_bytes()
            # Only interrupt the process started by this fixture, after its
            # first edit is durable and without allowing a shutdown write.
            first.kill()
            assert first.wait(timeout=6) == -signal.SIGKILL

        with session(root, exe, endpoint) as (second, client):
            warning = "--resume" in "".join(client.rows.values())
            client.keys("ifirst \x1b")
            current = checkpoint(store, client, "first on disk\n")
            client.keys("asecond \x1b")
            assert checkpoint(store, client, "first second on disk\n") == current
            assert ("first on disk\n", True) in contents(current.with_name("previous.json"))
            assert file.read_bytes() == ORIGINAL
            if expect_rotation:
                assert rust and current == prior and not warning
                assert all((LOST, True) not in contents(p) for p in store.glob("*/*.json")
                           if p.name in ("latest.json", "previous.json"))
            else:
                assert current != prior and prior.read_bytes() == before
                assert warning, "The replacement owner did not show the recovery command"
                with closing(Editor(root, ["--resume"], fresh=True, binary=exe)) as restored:
                    restored.sees("lost on disk")
                    restored.send("u")
                    restored.wait(lambda: "lost on disk" not in restored.screen)
                    restored.send("\x12")
                    restored.sees("lost on disk")
                    assert file.read_bytes() == ORIGINAL
                    restored.quit(":wq recovered.txt\r")
                assert (root / "recovered.txt").read_bytes() == LOST.encode()
                assert ("first second on disk\n", True) in contents(current)
            client.close("stop")
            assert second.wait(timeout=6) == 0
        assert file.read_bytes() == ORIGINAL
        label = "before the upstream fix" if expect_rotation else "recovered with undo, redo and explicit Save As"
        print(exe.name, "two rotations, original file unchanged,", label, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path, nargs="?")
    parser.add_argument("--expect-rotation", action="store_true", help="Compare a Rust build predating #577")
    args = parser.parse_args()
    if args.red:
        test_restart(args.red.resolve(), rust=True, expect_rotation=args.expect_rotation)
    test_restart(BINARY, rust=False, expect_rotation=False)
