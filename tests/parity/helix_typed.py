"""Pair Helix typed commands with edits, navigation, exact saves and undo."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from vim_insert_keys import encoded
from welcome import BINARY, first_launch

ESC = "\x1b"
SPLIT = "%" + ESC + "s"
WORDS = "%s\\S+\r"
BACK, NEXT = "\x0f", "\t"
SOURCE = "b\nc\na\n"
SORTED = "a\nb\nc\n"
LONG = "".join(f"line {n:02}\n" for n in range(1, 60))
EDITS = ("iA", ESC, "iB", ESC)
INITIAL = "abc\n"
ONE = "Aabc\n"
TWO = "ABabc\n"


@dataclass(frozen=True)
class Case:
    text: str
    steps: tuple
    changed: str | None = None
    undone: str | None = None


CASES = {
    "sort": Case(SOURCE, (SPLIT, ":sort"), SORTED),
    "reverse": Case(SOURCE, (SPLIT, ":sort -r"), "c\nb\na\n"),
    "fold": Case("B\na\nC\n", (SPLIT, ":sort -i"), "a\nB\nC\n"),
    "ties": Case("a A a B É é i I 絵", (WORDS, ":sort -r -i"), "絵 É é i I B a A a"),
    "case": Case("abc c d A D B b ë Ö ö X Σ ΟΣ Οσ\n", (WORDS, ":sort -i -r"),
                 "Σ Οσ ΟΣ Ö ö ë X d D c B b abc A\n"),
    "fragments": Case("first: dog cat wolf", ("%s\\w+\r", ":sort --insensitive --reverse"),
                      "wolf: first dog cat"),
    "already": Case(SORTED, (SPLIT, ":sort")),
    "unterminated": Case("b\nc\na", (SPLIT, ":sort"), "a\nb\nc"),
    "crlf": Case("b\r\nc\r\na\r\n", (SPLIT, ":sort"), "a\r\nb\r\nc\r\n"),
    "selection": Case(SOURCE, (SPLIT + "v", ":sort", "d"), "\n\n\n", SORTED),
    "register": Case(SOURCE, ("yy" + SPLIT, ":sort", "p"), "ab\nbb\ncb\n", SORTED),
    "single": Case("b a\n", ("x", ":sort")),
    "duplicate": Case(SOURCE, (SPLIT, ":sort -i --insensitive")),
    "duplicate-reverse": Case(SOURCE, (SPLIT, ":sort --reverse -r")),
    "bad-flag": Case(SOURCE, (SPLIT, ":sort -ri")),
    "bad-long": Case(SOURCE, (SPLIT, ":sort --wrong")),
    "goto": Case("one\nthree\n", ("x", ":goto 2", "d"), "one\nhree\n"),
    "clear": Case("a\n  b\nc\n", (SPLIT, ":goto 2", "d"), "a\n b\nc\n"),
    "go-select": Case(SOURCE, ("vjl", ":goto 3", "d"), "b\nc\n\n"),
    "last-line": Case("alpha\nbeta", ("x", ":g 2", "d"), "alpha\neta"),
    "numeric": Case("one\ntwo\n", (":9", "d"), "one\nwo\n"),
    "zero": Case(SOURCE, ("j", ":0")),
    "zero-alias": Case(SOURCE, ("x", ":g 0", "d"), "c\na\n"),
    "positive": Case(SOURCE, ("j", ":goto +3")),
    "negative": Case(SOURCE, ("j", ":goto -1")),
    "missing": Case(SOURCE, ("j", ":goto")),
    "bad": Case(SOURCE, ("j", ":g x")),
    "origin": Case(SOURCE, (":goto 2", BACK, "d"), "\nc\na\n"),
    "round-trip": Case(LONG, ("4jx", ":g 35", BACK, NEXT)),
    "numeric-round-trip": Case(LONG, ("4jl", ":33", BACK)),
    "middle": Case(LONG, ("4jvll", ":goto 35", "d"), LONG.replace("line 35", "ine 35")),
    "last": Case(LONG, ("gg", ":goto 59", "d"), LONG.replace("line 59", "ine 59")),
    "overrun": Case(LONG, ("gg", ":g 90", BACK, NEXT)),
    "overrun-edit": Case(LONG, ("gg", ":90", "d"), LONG.replace("line 59", "ine 59")),
    "no-ending": Case(LONG[:-1], ("gg", ":90", "d"), LONG[:-1].replace("line 59", "ine 59")),
    "older": Case(INITIAL, (*EDITS, ":earlier"), ONE),
    "newer": Case(INITIAL, (*EDITS, "uu", ":later"), ONE),
    "chronology": Case(INITIAL, (*EDITS, ":ear", ":ear", ":lat", ":lat"), TWO, ONE),
    "zero-steps": Case(INITIAL, (*EDITS, ":ear 0"), TWO, ONE),
    "oldest": Case(INITIAL, (":earlier",)),
    "newest": Case(INITIAL, (":lat",)),
    "invalid": Case(INITIAL, (*EDITS, ":ear 1 2"), TWO, ONE),
    "invalid-lat": Case(INITIAL, (*EDITS, ":lat -1"), TWO, ONE),
}

# CSI u can distinguish Ctrl-i from a physical Tab. Unbound modified
# characters retain the text sent by the client, including letter case.
PAIR = encoded("-", 3) + encoded("C", 4) + encoded("i", 5) + encoded("(", 3)
CASES["modified-pair"] = Case("x\n", ("a", PAIR, ESC), "x-Ci()\n")
CASES["modified-pair-type"] = Case("x\n", ("aQ", PAIR + "Z", ESC), "xQ-Ci(Z)\n")
CASES["modified-carets"] = Case("x\nx\n", ("C", "a", PAIR, ESC), "x-Ci()\nx-Ci()\n")
for modifier in range(2, 9):
    for name, chars in (("lower", "apt"), ("upper", "APT"), ("other", "!λ ")):
        # Shift alone uppercases ASCII. Ctrl-Space is a completion request.
        value = "APT" if modifier == 2 and name == "lower" else chars
        if modifier == 5 and name == "other":
            value = "!λ"
        steps = ("aQ", encoded(chars, modifier) + "Z", ESC)
        CASES[f"modified-{modifier}-{name}"] = Case("x\n", steps, f"xQ{value}Z\n")


def run(exe, reference, case):
    def prepare(root, _env):
        (root / "input.txt").write_bytes(case.text.encode())

    options = ["editing_model=helix", "key_hints.enabled=false", "formatting.on_save=false",
               "commenting.text_width=7"]
    with first_launch(exe, reference, name="untouched", prepare=prepare, startup_args=["input.txt"],
                      options=options) as (ed, cfg):
        path = cfg.parents[1] / "input.txt"
        ed.send("q")
        ed.wait(lambda: " NOR " in ed.lines.get(ed.rows - 1, "") and "WELCOME TO RED" not in ed.screen)
        frames = []
        saved = []
        for step in (*case.steps, ":w!", "u", ":w!"):
            ed.send(step + ("\r" if step.startswith(":") else ""), frame=False)
            if step == ":w!":
                ed.saved(path)
                saved.append(path.read_bytes())
                frames.append(saved_grid(ed, path))
            else:
                if step == ESC:
                    ed.wait(lambda: " NOR " in ed.lines.get(ed.rows - 1, ""))
                settle(ed, 0.15)
                frames.append((*grid(ed), styled_cells(ed)))
                if not saved:
                    assert path.read_bytes() == case.text.encode()
        return frames, saved


def check_bytes(name, case, saved):
    expected = [case.text if v is None else v for v in (case.changed, case.undone)]
    assert [value.encode() for value in expected] == saved, (name, expected, saved)


def compare(red, names):
    total = failed = 0
    for name in names:
        case = CASES[name]
        before, saved = run(red, True, case)
        check_bytes(name, case, saved)
        after, saved = run(BINARY, False, case)
        check_bytes(name, case, saved)
        for i, (a, b) in enumerate(zip(before, after, strict=True)):
            total += 1
            if a != b:
                failed += 1
                print(name, i, difference(a, b))
    print(f"{total-failed}/{total} styled Helix command screens, {len(names) * 2} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
