"""Exercise prompt jumps with the rendered caret, pasted range and save history."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BASIC, ESC, Case, compare

CASES = {
    "next": Case("", ("g", "]", "p", "V", "y"), "Question two", True, load="Turns"),
    "previous": Case("", ("G", "[", "p", "V", "y"), "Question two", True, load="Turns"),
    "previous-twice": Case("", ("G", "[p", "[p", "V", "y"), "Question one", True, load="Turns"),
    "g-next": Case("", ("g", "]p", "y"), "two", load="Turns"),
    "next-last": Case("", ("g", "5", "]p", "y"), "two", load="Turns"),
    "next-none": Case("", ("]p", "V", "y"), "Question one", True, load="Turns"),
    "earliest": Case("", ("g", "[p", "V", "y"), "Question one", True, load="Turns"),
    "same-card": Case("", ("g", "ll", "[p", "v", "l", "y"), "Qu", load="Turns"),
    "from-answer": Case("", ("g", "j", "[p", "v", "l", "y"), "Qu", load="Turns"),
    "no-prompt": Case(BASIC, ("j", "[p", "]p", "V", "y"), "π and 🌊", True),
    "queued": Case("", ("g", "]p", "V", "y"), "Not sent", True, load="MultiPrompt"),
    "multi": Case("", ("g", "]p", "[p", "V", "y"), "Look at this assumption near the end of the first sentence λ", True, load="MultiPrompt"),
    "cancel": Case(BASIC, ("j", "]", ESC, "V", "y"), "π and 🌊", True),
    "unbound": Case(BASIC, ("j", "[", "q", "V", "y"), "π and 🌊", True),
    "long-first": Case("", ("g", "]p", "V", "y"), "Question 2", True, composer=True, load="LongTurns"),
    "long-next": Case("", ("g", "]p", "4", "]", "p", "V", "y"), "Question 6", True, composer=True, load="LongTurns"),
    "long-back": Case("", ("G", "3", "[p", "V", "y"), "Question 10", True, composer=True, load="LongTurns"),
    "long-at-end": Case("", ("[p", "V", "y"), "Question 12", True, composer=True, load="LongTurns"),
    "long-start": Case("", ("G", "99[p", "V", "y"), "Question 1", True, composer=True, load="LongTurns"),
    "cycle": Case("", ("g", "3]p", "2[p", "4]p", "V", "\r"), "Question 6", True, composer=True, load="LongTurns"),
}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, [None], CASES)
