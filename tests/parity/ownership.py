"""Prevent one editor from opening another editor's live recovery store."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parent))
from replay import CONFIG
from terminal_test import BINARY, Editor
from parity.wire import owner

BUSY = b"this session is already open in another Red window; close that window before resuming it"


def configure(root, rust):
    cfg = root / "config" / ("red" if rust else "red-k1")
    cfg.mkdir(mode=0o700, parents=True)
    (cfg / "config.toml").write_text(CONFIG)
    (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
    if rust:
        return cfg
    state = root / "state/red-k1"
    state.mkdir(mode=0o700, parents=True)
    return state


def checkpoint(root, base, name, stamp, *, dirty=True):
    sessions = base / "sessions"
    sessions.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = sessions / f"editor-{name}"
    folder.mkdir(mode=0o700, exist_ok=True)
    source = root / f"{name}.txt"
    source.write_bytes(b"red\n")
    doc = json.loads((HERE.parent / "schema2.json").read_bytes())
    doc.update(cwd=str(root), saved_at_ms=stamp)
    doc["buffers"][0].update(path=str(source), dirty=dirty, contents=f"{name} draft\n" if dirty else "red\n")
    path = folder / "latest.json"
    path.write_text(json.dumps(doc))
    path.chmod(0o600)
    return path


def rejected(root, exe):
    with closing(Editor(root, ["--resume"], fresh=True, binary=exe)) as ed:
        ed.wait(lambda: ed.proc.poll() is not None or ed.frames > 0)
        ed.pump(0)
        assert ed.proc.poll() == 1 and ed.frames == 0, (ed.raw[:100], ed.screen[:130])
        assert ed.raw.rstrip() == b"\x1b[1;31mError:\x1b[0m " + BUSY, ed.raw


def resume(root, exe, rust):
    base = configure(root, rust)
    path = checkpoint(root, base, "live", 20)
    other = checkpoint(root, base, "other", 10, dirty=False)
    original = path.read_bytes()
    clean = other.read_bytes()
    with closing(Editor(root, ["--resume"], fresh=True, binary=exe)) as live:
        live.sees("live draft")
        rejected(root, exe)
        assert path.read_bytes() == original and other.read_bytes() == clean
        # An older unsaved file can still be recovered. Neither owner may
        # lose its claim while a third process looks for a snapshot.
        checkpoint(root, base, "other", 10)
        with closing(Editor(root, ["--resume"], fresh=True, binary=exe)) as fallback:
            fallback.sees("other draft")
            rejected(root, exe)
            fallback.quit(":wqa\r")
        assert (root / "other.txt").read_bytes() == b"other draft\n"
        assert (root / "live.txt").read_bytes() == b"red\n" and path.read_bytes() == original
        rejected(root, exe)
        live.quit(":wqa\r")
    assert (root / "live.txt").read_bytes() == b"live draft\n"
    with closing(Editor(root, ["--resume"], fresh=True, binary=exe)) as again:
        again.sees("live draft")
        again.quit()


def cross_import(root, red):
    base = configure(root, True)
    configure(root, False)
    path = checkpoint(root, base, "shared", 30)
    with closing(Editor(root, ["--resume"], fresh=True, binary=red)) as first:
        first.sees("shared draft")
        rejected(root, BINARY)
        first.quit(":wqa\r")
    assert (root / "shared.txt").read_bytes() == b"shared draft\n"
    original = {p: p.read_bytes() for p in path.parent.iterdir()}
    with closing(Editor(root, ["--resume"], fresh=True)) as reader:
        reader.sees("shared draft")
        rejected(root, red)
        reader.quit()
    assert {p: p.read_bytes() for p in path.parent.iterdir()} == original
    with closing(Editor(root, ["--resume"], fresh=True, binary=red)) as last:
        last.sees("shared draft")
        last.quit()


def rendezvous(root, exe, rust):
    base = configure(root, rust)
    (root / "demo.txt").write_text("still available\n")
    env = dict(
        HOME=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
        XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"),
    )
    endpoint = base / "run"
    with owner(exe, root, env, "same", endpoint):
        pid = endpoint / "same.pid"
        token = endpoint / "same.token"
        before = token.read_bytes()
        # Model the gap before PID publication while the real owner holds the lock.
        contents = pid.read_bytes()
        pid.unlink()
        try:
            second = subprocess.run(
                [exe, "--core-session", "same", "demo.txt"], cwd=root, env=env,
                stdin=subprocess.DEVNULL, capture_output=True, timeout=8,
            )
            assert second.returncode == 1 and second.stdout == b""
            assert second.stderr == b"Error: detach session `same` is already running\n", second.stderr
            assert not pid.exists() and token.read_bytes() == before
        finally:
            pid.write_bytes(contents)
            pid.chmod(0o600)
        with closing(Editor(root, ["--attach", "same"], env, fresh=True, binary=exe)) as ed:
            ed.sees("still available")
            ed.send("\x1c", frame=False)
            ed.wait(lambda: ed.proc.poll() is not None)
            assert ed.proc.returncode == 0
        subprocess.run(
            [exe, "--stop", "same"], cwd=root, env=env, stdin=subprocess.DEVNULL,
            check=True, capture_output=True, timeout=8,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-owner-", dir="/tmp") as tmp:
        for name, exe in (("rust", args.red.resolve()), ("k1", BINARY)):
            for check in (resume, rendezvous):
                check(Path(tmp).resolve() / name / check.__name__, exe, name == "rust")
                print(name, check.__name__, "passed")
        cross_import(Path(tmp).resolve() / "shared", args.red.resolve())
        print("Both editors respected the live claim. The imported Rust store was unchanged.")
