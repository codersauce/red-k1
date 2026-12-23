"""Verify dot after a substitution against a fresh, explicit confirmation command."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from substitute import BINARY, Case, ESC, TEXT, difference, run

ALL = TEXT.replace("foo", "YES")
FIRST = TEXT.replace("foo", "YES", 1)
BOTH = TEXT.replace("foo", "YES", 2)
PROMPT = ":%s/foo/YES/gc"


def trial(decisions, tail, result, undo, raw, raw_undo, *, command=PROMPT, before=()):
    steps = (*before, command, *decisions, ".", *tail)
    direct = Case(steps, TEXT, raw, raw_undo)
    expected = Case(steps, TEXT, result, undo)
    control = replace(expected, steps=(*before, command, *decisions, command, *tail))
    return direct, expected, control


CASES = {
    "all": trial("a", ("x", ESC), ALL[1:], ALL, "Yx" + ALL[1:], ALL),
    "last": trial("l", ("x", ESC), FIRST, TEXT, "Y" + FIRST[2:], FIRST),
    "quit": trial("yq", (ESC,), FIRST, TEXT, FIRST, TEXT),
    "yes": trial("y", ("y", ESC), BOTH, FIRST, FIRST, TEXT, command=":s/foo/YES/c"),
    "no": trial("yn", (ESC,), FIRST, TEXT, FIRST, TEXT, command=":1s/foo/YES/gc"),
    "prior": trial("a", ("x", ESC), "!" + ALL[1:], "!" + ALL,
                   "!Yx" + ALL[1:], "!" + ALL, before=("i!", ESC)),
    "delete": trial("a", (ESC,), ALL.split("\n", 1)[1], TEXT.split("\n", 1)[1],
                    ALL.split("\n", 1)[1], TEXT.split("\n", 1)[1], before=("dd",)),
}


def compare(red, names, strict):
    matches = count = 0
    for name in names:
        direct, expected, control = CASES[name]
        original = run(red, True, direct)
        repeated = run(red, True, control)
        port = run(BINARY, False, expected)
        assert len(original) == len(port) == len(repeated)
        for i, (a, b, c) in enumerate(zip(original, repeated, port, strict=True)):
            assert b == c, (name, i, difference(b, c))
            count += 1
            if a == c:
                matches += 1
            elif strict:
                print(name, i, difference(a, c))
    print(f"{len(names)} repeats, {matches}/{count} direct screens, {count} control screens, "
          f"{2*len(names)} checked saves per run including undo.")
    if strict and matches != count:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
