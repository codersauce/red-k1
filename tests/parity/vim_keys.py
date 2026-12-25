"""Check Vim key dispatch while a count or a Visual selection is active."""

import argparse
from itertools import product
from pathlib import Path
import string
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import check_visual_end, compare_cases


TEXT = "one two 11\nAND next\nlast 🎈 row\n"
MODES = {"normal": "", "visual": "v", "line": "V", "block": "<C-v>"}
KEYS = [
    *string.ascii_letters, *string.digits, *string.punctuation,
    " ", "<Esc>", "<Tab>", "<Enter>", "<BS>", "<Delete>", "<Left>", "<Right>", "<Down>", "<Up>",
    *(f"<C-{x}>" for x in "acdebfghijklmnoprsuvwxy"),
]


def cases():
    for (mode, key), prefix, final in product(MODES.items(), ("", "2"), KEYS):
        # The state harness has no workspace picker. Its real Normal
        # shortcut and the two-count case run in the live terminal suite.
        if mode == "normal" and final == "<C-p>":
            continue
        start = ["l", key, "l"] if key else ["l"]
        yield dict(id=f"matrix-{mode}-{prefix or 'one'}-{final}",
                   initial=TEXT, keys=[*start, *prefix, final])

    counts = (
        "2*", "*3n", "*3N", ["2", "<C-n>"], ["3", "<C-n>"], "2:",
        ["3", "I", "X", "<Esc>"], ["G", "<C-y>"], ["<C-d>", "<C-y>"],
        ["I", "x", "<Esc>", "u"], "Ju", ["2", "<C-w>", "j"],
    )
    for label, text in (("word", "one someone else one or none one two one\n"),
                        ("short", "a\nb\nc\n"), ("long", "cat\ndog\n" * 22)):
        for mode, key in MODES.items():
            start = ["v", "l"] if mode == "visual" else [key] if key else []
            for i, sequence in enumerate(counts):
                yield dict(id=f"count-{label}-{mode}-{i}", initial=text, keys=[*start, *sequence])


def visible_target(name, step, key, gaps):
    if key in ("U", "~") and ((name == f"matrix-line-one-{key}" and step == 4)
                             or (name == f"matrix-line-2-{key}" and step == 5)):
        return check_visual_end(gaps, "one two 11\n")

    # The reference reports column 1 but leaves the painted cursor on
    # the previous Visual endpoint. Both next edits act on the first cell.
    if not name.startswith(("matrix-visual-", "matrix-line-", "matrix-block-")) or key not in ("<", ">"):
        return False
    assert step == (5 if "-2-" in name else 4)
    assert gaps == [{"path": ("caret", 0), "red": 6, "k1": 4}], (name, gaps)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="Compare the original Visual marks and shift carets too.")
    args = parser.parse_args()
    compare_cases(args.oracle.resolve(), args.report, list(cases()),
                  correction=None if args.strict else visible_target)
