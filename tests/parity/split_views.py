"""Compare cursor, viewport, edit and undo when opening a split."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

WIN = "\x17"
EDIT = "iΩ\x1b"
SOURCE = "".join(f"line number {i} -- abc xyz\n" for i in range(1, 201))
CASES = {}
PINNED = {}
FLAGS = ("clipboard.enabled=false", "completion.enabled=false", "formatting.on_paste=false")


def add(name, mode, steps, row, column, *, source=SOURCE, size=(96, 19), gap=3, wrap=True, pinned=None):
    assert name not in CASES
    flags = (*FLAGS, "editing_model=" + mode, "wrap=" + str(wrap).lower(), f"scrolloff={gap}")
    case = Case((*steps, EDIT), "", source, flags=flags)
    CASES[name] = case, size, (row, column)
    if pinned:
        PINNED[name] = case, size, pinned


for mode, goto in (("vim", "119G5l"), ("helix", "119gg5l")):
    for name, split in (
        ("h", WIN + "s"), ("v", WIN + "v"), ("pair", WIN + "s" + WIN + "w"),
        ("cross", WIN + "s" + WIN + "v" + WIN + "w"), ("three", (WIN + "s") * 2 + WIN + "w"),
        ("split", ":split\r"), ("vsplit", ":vsplit\r"),
        ("path", ":split demo.txt\r"), ("vpath", ":vsplit demo.txt\r"),
    ):
        # At the pinned revision a new Vim leaf starts on line one.
        # Helix copies its directed ranges and visits the selected letter.
        first = mode == "vim" and not split.endswith(WIN + "w")
        add(f"{mode}-{name}", mode, (goto, split), 119, 5, pinned=(1, 0) if first else (119, 5))
    for cmd in ("new", "vnew", "split other.txt", "vsplit other.txt"):
        add(f"{mode}-other-{cmd.split()[0]}", mode, (goto, ":" + cmd + "\r", WIN + "w"),
            119, 5, pinned=(119, 5))

    for width, height in ((96, 19), (60, 15), (40, 10)):
        for label, sample, column in (("latin", "abc defx", 127), ("wide", "α界🙂壱", 57)):
            prefix = ("40G" if mode == "vim" else "40gg") + f"{column}l"
            for name, split in (("h", WIN + "s"), ("v", WIN + "v"),
                                ("switch", WIN + "s" + WIN + "w"),
                                ("cross", WIN + "v" + WIN + "s" + WIN + "w")):
                # A new width can scroll the active pane without moving its sibling.
                source = "".join(f"{i:03d} {sample * 24}\n" for i in range(1, 81))
                add(f"{mode}-pan-{width}-{label}-{name}", mode, (prefix, split), 40, column,
                    source=source, size=(width, height), wrap=False)
                if name in ("h", "v") and width >= 60:
                    wrapped = "".join(f"{i:03d} {sample * (24 if i == 40 else 1)}\n" for i in range(1, 81))
                    add(f"{mode}-wrap-{width}-{label}-{name}", mode, (prefix, split), 40, column,
                        source=wrapped, size=(width, height))

for width, height in ((80, 9), (80, 14), (80, 4), (96, 19), (80, 26)):
    for gap in (0, 3, 9, 20):
        for wrap in (True, False):
            for split in (("", "s", "v") if height >= 9 else ("",)):
                moves = (WIN + split if split else "") + "hlhlj"
                add(f"margin-{height}-{gap}-{int(wrap)}-{split or 'one'}", "vim",
                    ("119G5l", moves), 120, 5, size=(width, height), gap=gap, wrap=wrap)


def exercise(red, name, fixture, pinned):
    case, size, (row, column) = fixture
    lines = case.original.splitlines(keepends=True)
    line = lines[row - 1]
    lines[row - 1] = line[:column] + "Ω" + line[column:]
    expected = ["".join(lines).encode(), case.original.encode()]
    check = case if pinned else replace(case, flags=(*case.flags, "split_keep_view=true"))
    left, old, original = trial(red, True, name, case, size=size)
    right, new, written = trial(BINARY, False, name, check, size=size)
    assert original == written == expected, (name, row, column)
    assert old == new == [], name
    return left, right


def compare(red, names, pinned):
    cases = PINNED if pinned else CASES
    grids = 0
    for name in names:
        left, right = exercise(red, name, cases[name], pinned)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            assert a == b, (name, i, a[1], b[1])
            grids += 1
    print(f"{len(names)} splits and margin histories, {grids} styled screens, {2 * len(names)} exact writes per editor")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--pinned", action="store_true", help="compare default splits with 80d78e10 or 0.17.0")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or (PINNED if args.pinned else CASES), args.pinned)
