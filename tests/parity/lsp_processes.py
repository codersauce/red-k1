"""Check Unix language-server sessions and what survives a normal or forced exit."""

import argparse
import fcntl
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import BINARY, Editor, OFFLINE

SERVER = Path(__file__).resolve().parents[1] / "lsp_process_fixture.py"
CASES = ("normal", "initializing", "blocked")


def alive(record):
    if not record.exists():
        return False
    with record.open() as marker:
        try:
            fcntl.flock(marker, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def wait_for(done):
    end = time.monotonic() + 5
    while not done():
        assert time.monotonic() < end, "Helper or server did not reach the expected state"
        time.sleep(.01)


def run(exe, reference, mode, *, legacy=False):
    with tempfile.TemporaryDirectory(prefix="rk-lsp-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        args = json.dumps(["-B", str(SERVER), mode])
        (cfg / "config.toml").write_text(
            f'[lsp.servers.rust]\ncommand={json.dumps(sys.executable)}\nargs={args}\n'
            'file_extensions=["rs"]\nlanguage_id="rust"\n'
        )
        path = root / "sample.rs"
        path.write_text("one\ntwo\n")
        flags = [*OFFLINE, "lsp.enabled=true", "formatting.on_save=false", "completion.auto_trigger=false"]
        ed = Editor(root, [*[arg for setting in flags for arg in ("-c", setting)], path.name], fresh=True, binary=exe)
        server, helper = root / "server", root / "helper"
        try:
            ed.wait(lambda: (root / "ready").exists() and " NORMAL " in ed.screen, timeout=12)
            assert "WELCOME TO RED" not in ed.screen
            pid, group, session = map(int, server.read_text().split())
            child, child_group, child_session = map(int, helper.read_text().split())
            assert child != pid and (group, session) == (child_group, child_session)
            assert alive(server) and alive(helper)
            assert (pid == group == session) == (not legacy)
            ed.quit()
            wait_for(lambda: not alive(server))
            normal = mode == "normal"
            assert (root / "shutdown").exists() == normal
            assert (root / "exit").exists() == normal
            if normal or legacy:
                (root / "ping").touch()
                wait_for(lambda: (root / "pong").exists())
                assert alive(helper)
            else:
                wait_for(lambda: not alive(helper))
            assert path.read_text() == "one\ntwo\n"
            return pid == session, alive(helper)
        finally:
            (root / "stop").touch()
            ed.close()
            wait_for(lambda: not alive(server) and not alive(helper))


def compare(red, cases, updated, strict):
    differences = 0
    for mode in cases:
        expected = run(red, True, mode, legacy=not updated)
        actual = run(BINARY, False, mode)
        if expected != actual:
            differences += 1
        print(mode, "own session, surviving helper", expected, actual, flush=True)
    assert differences == (0 if updated else len(cases))
    if strict and differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--updated", action="store_true", help="Use the isolated #612 client")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.updated, args.strict)
