"""Compare Vim motion failures and successful edits in isolated protocol v5 sessions."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

FLAGS = ("clipboard.enabled=false", "completion.auto_trigger=false")
CASES = {}


def add(name, source, steps, expected):
    assert name not in CASES
    CASES[name] = Case((*steps, "\x1b"), expected, source, flags=FLAGS)


# Each triple gives the expected delete, change and uppercase results.
# None means there is no next row in that direction.
for label, text, prefix, up, down in (
    ("first", "abc\ndef\n", "l", None, ("", "\n", "ABC\nDEF\n")),
    ("last", "abc\ndef\n", "Gl", ("", "\n", "ABC\nDEF\n"), ("abc", "abc\n\n", "abc\nDEF\n")),
    ("only", "abc", "l", None, None),
    ("terminated", "abc\n", "l", None, ("", "\n", "ABC\n")),
    ("blank", "\n", "", None, ("", "\n", "\n")),
    ("middle", "abc\ndef\nghi", "jl", ("ghi", "\nghi", "ABC\nDEF\nghi"),
     ("abc", "abc\n", "abc\nDEF\nGHI")),
):
    for direction, results, motions in (("down", down, ("j", "2j", "<Down>")),
                                       ("up", up, ("k", "2k", "<Up>"))):
        for i, op in enumerate(("d", "c", "gU")):
            for j, motion in enumerate(motions):
                add(f"{label}-{direction}-{op}-{j}", text, (prefix, op, motion),
                    text if results is None else results[i])

for action in ("d", "c", "y"):
    for label, key in (("left", "h"), ("backspace", "<BS>"), ("start", "0"), ("first", "^"),
                       ("word", "b"), ("bad", "Z"), ("bad-object", "iZ"), ("missing-object", "i("),
                       ("repeat", "n"), ("reverse", "N"), ("unset", "'Z"), ("bar", "|")):
        add(f"blocked-{action}-{label}", "word\n", (action, key), "word\n")

for kind, forward, backward in (("sentence", ")", "("), ("paragraph", "}", "{")):
    for op in ("d", "c", "y"):
        add(f"blocked-{op}-{kind}", "one.\nTwo!\n", (op, backward), "one.\nTwo!\n")
    for op in ("d", "c"):
        add(f"trailing-{op}-{kind}", "one two\nmore\n", ("w", op, forward), "one ")
        add(f"counted-{op}-{kind}", "one.\nTwo!\n", (op, "2", forward), "")
        add(f"final-{op}-{kind}", "end", ("$", op, forward), "en")

for name, source, steps, saved in (
    ("space", "á🌊b", ("d2 ",), "b"),
    ("backspace", "á🌊b", ("l", "d", "<BS>"), "🌊b"),
    ("change-space", "á🌊b", ("c2 ", "X"), "Xb"),
    ("yank-space", "á🌊b", ("y2 ", "P"), "á🌊á🌊b"),
    ("change-back", "abc\ndef", ("jcb", "X"), "X\ndef"),
    ("delete-back", "one two\nthree", ("jdb",), "one \nthree"),
    ("delete-indented", "  one\nthree", ("jdB",), "three"),
    ("yank-back", "abc\ndef", ("jyb", "P"), "abc\nabc\ndef"),
    ("blank-right", "a\n\nb", ("jcl", "X"), "a\nX\nb"),
    ("missing-char", "abc", ("d;",), "abc"),
    ("missing-reverse", "abc", ("c,",), "abc"),
    ("empty", "", ("dw",), ""),
):
    add(name, source, steps, saved)


def compare(red, names):
    total = 0
    for name in names:
        case = CASES[name]
        original, events, stored = trial(red, True, name, case)
        frames, effects, saves = trial(BINARY, False, name, case)
        assert not events and not effects, name
        assert saves == stored == [case.saved.encode(), case.original.encode()], (name, stored, saves)
        for i, (a, b) in enumerate(zip(original, frames, strict=True)):
            assert a == b, (name, i, a[1], b[1], a[0][-1][0].strip(), b[0][-1][0].strip())
            total += 1
    print(f"{len(names)} operator histories, {total} styled frames and {2 * len(names)} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
