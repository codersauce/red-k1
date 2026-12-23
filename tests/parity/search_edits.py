"""Compare word searches and Vim operators that resolve a prompt before editing."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import ESC, compare


TEXT = "abcEND defEND xEND zz"
WORDS = "one only someone one more"
CASES = {
    "edit-query": (TEXT, ["c", "/", "ED", ESC + "[D", "N", "\r", "X", ESC]),
    "committed": (TEXT, ["c/END\rX", ESC, "/def\r", ".", "u"]),
    "repeat": (TEXT, ["c/END\rX", ESC, "/def\r", ".", "u", "\x12", "u"]),
    "empty": (TEXT, ["/END\r", "gg0", "c/", "\r", "X", ESC]),
    "recall": (TEXT, ["/END\r", "gg0", "c/", ESC + "[A", "\r", "X", ESC]),
    "cancel": (TEXT, ["l", "d/", "END", ESC, "x"]),
    "stop": (TEXT, ["w", "c?", "END", "\x03", "x"]),
    "blank": (TEXT, ["c/", "\r", "x"]),
    "no-hit": (TEXT, ["c/", "not-here", "\r", "x"]),
    "rejected": (TEXT, ["d/", "[", "\r", "x"]),
    "backspace": (TEXT, ["d/", "E", "\x7f", "\x7f", "x"]),
    "pasted": (TEXT, ["c/", ESC + "[200~END\nZZ" + ESC + "[201~", "\r", "!", ESC]),
    "preview": (TEXT, ["d/", "END", "\x07", "\x14", "\r"]),
    "unicode": ("猫🌊 雪\nβ猫\n", ["d/", "雪", "\r"]),
    "linewise": ("alpha\nEND xyz\na\n", ["c/", "END", "\r", "Q", ESC]),
    "indented": ("    alpha\nEND xyz\na\n", ["2l", "d/", "END", "\r"]),
    "exclusive": ("alpha\nEND xyz\na\n", ["2l", "d/", "END", "\r"]),
    "backwards": ("alpha\nEND xyz\na\n", ["G", "d?", "alpha", "\r"]),
    "miss": (TEXT, ["?", "missing", "\r", "n", "x"]),
    "forward": (WORDS, ["*", "n", "N", "x"]),
    "previous": (WORDS, ["*", "N", "N", "x"]),
    "under": ("foo_bar bar foo_barista foo_bar", ["3l", "*", "x"]),
    "middle": ("a👋 猫 黒猫 猫", ["w", "w", "*", "x"]),
    "accent": ("éname test name", ["*", "x"]),
    "partial": (WORDS, ["*", "x"]),
    "unbound": (WORDS, ["w", "#", "x"]),
    "punctuation": ("! abc !", ["*", "x"]),
    "wrapped": (WORDS, ["3w", "*", "x"]),
    "none": (WORDS, ["n", "N", "x"]),
    "no-next": ("one alone", ["*", "n", "x"]),
    "case": ("Émé émé Émé", ["*", "x"]),
    "case-plain": ("ONE one ONE", ["*", "x"]),
}
OPTIONS = {"case": {"overrides": ["search.ignorecase=true", "search.smartcase=true"]}}
F6 = ESC + "[17~"
for action in ("FindNext", "FindPrevious", "RepeatSearch", "RepeatSearchOpposite", "SearchWordUnderCursor"):
    for direction in ("?", "/"):
        label = action + ("-back" if direction == "?" else "-forward")
        CASES[label] = (WORDS, [direction, "one", "\r", F6, "x"])
        OPTIONS[label] = {"overrides": [f'keys.normal.F6="{action}"']}

for op, tail in (("c", ["X", ESC]), ("d", []), ("y", ["p"]), ("gU", []), ("g~", [])):
    CASES[op + "-ahead"] = (TEXT, [op, "/", "END", "\r", *tail])
    CASES[op + "-count"] = (TEXT, [op, "2", "/", "END", "\r", *tail])
    CASES[op + "-prefix"] = (TEXT, ["2", op, "/", "END", "\r", *tail])
    CASES[op + "-back"] = (TEXT, ["$", op, "?", "END", "\r", *tail])
    CASES[op + "-wrap"] = (TEXT, ["$", op, "/", "END", "\r", *tail])

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, cases=CASES, launch=lambda name: OPTIONS.get(name, {}))
