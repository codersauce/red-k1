"""Compare a Mac foreground editor with stdin, stdout and a controlling PTY."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terminal_input_test import BINARY, INPUTS, run


def compare(red):
    failed = []
    for source, output in INPUTS:
        rust = run(red, source=source, output=output)
        port = run(BINARY, source=source, output=output)
        assert port[:2] == (0, b"first!\nnext\n"), (source, output, port)
        if rust[:2] != port[:2]:
            failed.append((source, output))
            print(source, output, "Rust", rust, "K1", port)
    print(f"{len(INPUTS) - len(failed)}/{len(INPUTS)} Mac input cases matched, including saved bytes.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    if sys.platform != "darwin":
        parser.error("This comparison requires the macOS terminal adapter")
    compare(args.red.resolve())
