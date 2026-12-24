"""Check detached owner startup without consulting a user's terminal."""

import argparse
import fcntl
import os
from pathlib import Path
import pty
import struct
import subprocess
import sys
import tempfile
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, OFFLINE

CASES = {"bare": False, "tput": False, "output-terminal": True}
SIZE = """#!/bin/sh
echo "$1" >>"$HOME/sizes"
case "$1" in
  cols) echo 96 ;;
  lines) echo 26 ;;
  *) exit 2 ;;
esac
"""


def run(exe, reference, case):
    with tempfile.TemporaryDirectory(prefix="rk-headless-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        config = root / "config" / ("red" if reference else "red-k1")
        config.mkdir(mode=0o700, parents=True)
        (config / "config.toml").touch()
        (config / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        source = root / "one.txt"
        source.write_bytes(b"sample\n")
        pid_file = (config / "run" if reference else root / "state/red-k1/run") / "plain.pid"
        tools = root / "tools"
        tools.mkdir()
        if case == "tput":
            tput = tools / "tput"
            tput.write_text(SIZE)
            tput.chmod(0o700)
        env = dict(HOME=str(root), XDG_CONFIG_HOME=str(config.parent),
                   XDG_STATE_HOME=str(root / "state"), XDG_DATA_HOME=str(root / "data"),
                   XDG_CACHE_HOME=str(root / "cache"), TERM="xterm-256color",
                   PATH=str(tools), COLUMNS="96", LINES="26")
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 26, 96, 0, 0))
            output = slave if CASES[case] else subprocess.DEVNULL
            args = [arg for f in OFFLINE for arg in ("-c", f)]
            proc = subprocess.Popen(
                [exe, "--core-session", "plain", *args, source.name], env=env, cwd=root,
                start_new_session=True, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.PIPE,
            )
            try:
                deadline = time.monotonic() + 12
                while proc.poll() is None and time.monotonic() < deadline:
                    if pid_file.exists() and pid_file.read_bytes().strip() == str(proc.pid).encode():
                        break
                    time.sleep(.02)
                online = proc.poll() is None
                if online:
                    assert pid_file.is_file() and pid_file.read_text().strip() == str(proc.pid), case
                    subprocess.run([BINARY, "--stop", "plain"], cwd=root, env=env, check=True,
                                   capture_output=True, stdin=subprocess.DEVNULL, timeout=8)
                _, err = proc.communicate(timeout=8)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        finally:
            os.close(master)
            os.close(slave)
        sizes = root / "sizes"
        queries = sizes.read_text().splitlines() if sizes.exists() else []
        assert source.read_bytes() == b"sample\n"
        if online:
            assert proc.returncode == 0, err
        else:
            assert reference and case == "bare" and proc.returncode == 1, (case, err)
            assert not pid_file.exists() and any(code in err for code in (b"os error 2)", b"os error 19)")), err
        if queries:
            assert case == "tput" and reference and queries == ["cols", "lines"], queries
        print("Rust" if reference else "K1", case, proc.returncode, queries, err[:160])
        return online


def compare(red, cases, strict=False):
    differences = 0
    for case in cases:
        left = run(red, True, case)
        right = run(BINARY, False, case)
        differences += int(left != right)
    print(f"{len(cases)} owner launches per editor, {differences} different startup outcomes.")
    if strict and differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
