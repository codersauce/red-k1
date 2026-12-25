"""Compare Insert arrows, line boundaries, saved bytes and individual undo records."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import compare_cases
from vim_objects import ESC, check_last_column, compare


SOURCES = {
    "plain": "abcdef\nbeta\nlonger line\n",
    "crlf": "abc\r\ndefg\r\nhello\r\n",
    "empty": "a\n\nc\n",
    "wide": "雪🌊é\nhello\na\n",
    "tabs": "\tfoo\nabc\n\tend\n",
    "single": "abcd",
    "final": "a\nbc",
}
STARTS = {
    "top": "i", "append": "A", "middle": "ji", "end": "jA", "last": "GA",
    "fresh": "o", "open": "O", "lead": "Ia", "after": "iZZ", "typed": "jA!",
}
ARROWS = {"Left": "D", "Right": "C", "Up": "A", "Down": "B"}
CASES = {}
for label, text in SOURCES.items():
    for at in ("top", "append", "middle", "end", "last"):
        for direction, code in ARROWS.items():
            name = f"{label}-{at}-{direction}"
            CASES[name] = (text, [STARTS[at], ESC + "[" + code, "Z", ESC])


def states():
    for label, text in SOURCES.items():
        for at, keys in STARTS.items():
            for direction in ARROWS:
                yield dict(id=f"{label}-{at}-{direction}", initial=text,
                           keys=[*keys, f"<{direction}>", "Z", "<Esc>", "u", "<C-r>"])


# The reference can place an undo position on the CR of CRLF. The
# cursor in the file and both copies of its saved location must agree.
UNDO = {
    "crlf-append-Right": 3, "crlf-append-Up": 3, "crlf-end-Right": 4,
    "crlf-last-Right": 5, "crlf-typed-Right": 5,
}


def visible_target(name, step, key, gaps):
    if not gaps or name not in UNDO or key != "u":
        return False
    column = UNDO[name]
    paths = {("session", "buffers", 0, "cursor_x"), ("session", "window_layout", "root", "cx"), ("state", "x")}
    assert {p["path"]: (p["red"], p["k1"]) for p in gaps} == {
        path: (column, column - 1) for path in paths
    }, (name, step, gaps)
    return True


def visible_column(name, index, rust, port):
    if rust == port or name not in UNDO or index not in (5, 6):
        return False
    return check_last_column(name, index, SOURCES["crlf"], UNDO[name], rust, port)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.oracle:
        compare_cases(args.red.resolve(), args.report, list(states()),
                      correction=None if args.strict else visible_target)
    else:
        compare(args.red.resolve(), args.cases or CASES, cases=CASES,
                correction=None if args.strict else visible_column,
                correction_label="CRLF status columns (#549)")
