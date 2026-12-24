"""Check argument errors before an update or a clipboard action can start."""

import argparse
from pathlib import Path
import shlex
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from cli_help import standalone
from cli_report import capture
from terminal_test import BINARY


def cases():
    for command, flag in (("clipboard", "--test-copy"), ("update", "--check")):
        # Only syntax failures and requests for help. No standalone update,
        # --auto, --check, or well-formed copy request is executed.
        for raw in (
            "extra", "-x", "--missing", "--help=arg", "--hel", "-V", "--version",
            "-- --help", "-- --unknown", "-- --", "-- unknown", "-", "--bad --help",
            "-hmore", "--help --bad", "--help", "-h", flag + "=yes", flag + "=false",
            flag + " extra", flag + " --bad", flag + " --hel", flag + " " + flag,
            flag + " --help", "-- " + flag, flag[:-1],
        ):
            yield [command, *shlex.split(raw)]
    for args in ("--check --auto", "--auto --check", "--auto --auto", "--auto=1",
                 "--auto extra", "--auto --bad", "--auto --help", "--check --check --help"):
        yield ["update", *args.split()]


def run(exe, home, args, terminals):
    home.mkdir()
    env = {
        "HOME": str(home), "PATH": str(home / "empty"), "TERM": "xterm-256color",
        **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("DATA", "STATE", "CONFIG", "CACHE")},
    }
    flags = ["-cclipboard.enabled=false"] if args[0] == "clipboard" else []
    code, out, err = capture([exe, *flags, *args], home, env, terminals)
    assert b"\x1b]52;" not in out + err
    assert not list(home.iterdir()), (args, list(home.iterdir()))
    return code, standalone(out.decode()), standalone(err.decode())


def compare(red):
    count = failed = 0
    for args in cases():
        for streams in ((), (1, 2)):
            with tempfile.TemporaryDirectory(prefix="rk-utility-", dir="/tmp") as temp:
                root = Path(temp).resolve()
                left = run(red, root / "red", args, streams)
                right = run(BINARY, root / "k1", args, streams)
            assert left[0] in (0, 2) and (left[0] == 2 or "Usage:" in left[1]), (args, left)
            if left != right:
                failed += 1
                print("Different", streams, tuple(args), repr(left), repr(right))
            count += 1
    print(f"{count-failed}/{count} utility reports, statuses and untouched homes matched.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    compare(args.red.resolve())
