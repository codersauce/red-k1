"""Compare sentence and paragraph objects, previous word ends and undo."""

import argparse
from itertools import product
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import compare_cases


SAMPLES = {
    "plain": ("One.  Two! Three? End", ("", "4l", "7l", "$")),
    "breaks": ("One.\nTwo!\n\nThree?  Fish.\n", ("", "j", "2j", "3j")),
    "joined": ("one\n   two....')  Next ? No!", ("", "j", "j10l")),
    "unicode": ("Olá! 💡a 👨‍👩‍👧 élan.\u00a0Fim", ("", "4l", "7l", "$")),
    "blank": ("\n\n  One?)  More.\n\n\nTwo", ("", "2j", "4j", "G")),
    "spaces": ("hi.\t  Next\n    \nLast!  ", ("", "l", "j", "G")),
    "eof": ("One.\n\nTwo.\n", ("", "j", "G")),
    "letter": ("A", ("",)),
    "empty": ("", ("",)),
    "newline": ("\n", ("",)),
    "crlf": ("a.\r\nb\r\n\r\nc!\r\n", ("", "j", "2j", "G")),
}
WORDS = {
    "word": ("alpha.beta gamma delta", ("", "2l", "w", "2w", "$")),
    "rows": ("one\ntwo\nthree", ("", "j", "G")),
    "glyph": (" á 🌈👋 next", ("", "w", "$")),
}
TAIL = {"v": ["x"], "c": ["X", "<Esc>"], "y": ["G", "p"]}


def cases():
    for label, (text, starts) in SAMPLES.items():
        for start, op, obj in product(starts, ("d", "v", "c", "y", "d2", "d3", "2d2"), ("is", "as", "ip", "ap")):
            keys = [*start, *op, *obj, *TAIL.get(op, []), "u", "<C-r>"]
            yield dict(id=f"prose-{label}-{start}{op}{obj}", initial=text, keys=keys)
    # Reuse the register before undo. A characterwise range and a
    # whole-row range may remove the same bytes but paste differently.
    for label, text, start in (
        ("final", "one two\nmore\n", "w"),
        ("no-eol", "one two\nmore", "w"),
        ("single", "a. b", ""),
        ("cluster", "a. é", ""),
        ("empty", "", ""),
        ("newline", "\n", ""),
        ("indent", "\n  more", "G"),
        ("gap", "one.\n\ntwo\n", ""),
        ("last-gap", "word\n\n", ""),
        ("crlf", "one\r\ntwo\r\n", "j"),
    ):
        for op, motion in product(("d", "c", "y"), (")", "(", "}", "{", "2)", "2}")):
            keys = [*start, op, *motion, *TAIL.get(op, []), "u", "<C-r>"]
            yield dict(id=f"boundary-{label}-{op}{motion}", initial=text, keys=keys)
    for label, (text, starts) in WORDS.items():
        for start, end, op in product(starts, ("ge", "gE"), ("d", "c", "y", "d2", "2d", "gu", "gU")):
            suffix = {"y": ["p"], "c": ["T", "<Esc>"]}.get(op, [])
            keys = [*start, *op, *end, *suffix, "u", "<C-r>"]
            yield dict(id=f"prior-{label}-{start}{op}{end}", initial=text, keys=keys)


# Red #549 reports a position on CR. These end columns are the first
# invisible positions on the three nonempty rows of the CRLF example.
ENDPOINTS = {
    "vis": 2, "vas": 2, "vip": 1,
    "jvis": 1, "jvas": 1, "jvip": 1,
    "2jvap": 2, "Gvis": 2, "Gvas": 2, "Gvip": 2, "Gvap": 2,
}


def visible_target(name, step, key, gaps):
    prefix = "prose-crlf-"
    if not name.startswith(prefix):
        return False
    command = name.removeprefix(prefix)
    if command not in ENDPOINTS or step < len(command):
        return False
    column = ENDPOINTS[command]
    offset = step - len(command)
    expected = set()
    if offset in (0, 2):
        expected.update({("session", "buffers", 0, "cursor_x"),
                         ("session", "window_layout", "root", "cx"), ("state", "x")})
    if offset == 0:
        expected.add(("state", "selection", 2))
    else:
        expected.add(("session", "buffers", 0, "undo_history", "nodes", 0,
                      "transaction", "before_cursor", "x"))
    assert key == (command[-1], "x", "u", "<C-r>")[offset]
    assert {d["path"]: (d["red"], d["k1"]) for d in gaps} == {
        path: (column, column - 1) for path in expected
    }, (name, step, gaps)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="Compare the original CR positions too.")
    args = parser.parse_args()
    compare_cases(args.oracle.resolve(), args.report, list(cases()),
                  correction=None if args.strict else visible_target)
