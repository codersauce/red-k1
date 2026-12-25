"""Compare wrapped Vim line ends with the isolated Rust scrolling changes."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wrapped_jumps import BINARY, edit_target
from terminal_test import visible_columns

# Start with the lengths from upstream's movement test. Put E at the end
# of each line so its painted cell, status and saved offset are unambiguous.
CASES = {f"end-{n}": (24, 24, 3, 12, n, "x") for n in range(300, 601, 20)}
for width, height, sides in ((24, 24, 12), (38, 14, 39), (28, 10, 15),
                             (47, 13, 20), (79, 23, 24), (16, 9, 5)):
    for gap in (0, 2, 4):
        for segments in (1, 3, 6, 12, 22, 28, 34):
            for label, char in (("ascii", "x"), ("wide", "界")):
                n = ((width - 5) * segments - 2) // visible_columns(char)
                CASES[f"{width}x{height}-{gap}-{label}-{segments}"] = width, height, gap, sides, n, char

# Undo can restore a continuation offset on a preceding unwrapped row.
# Only its five letters may differ, and only on these specific grids.
FIRST_ROWS = {
    "end-380": 12,
    "28x10-2-wide-6": 15,
    "28x10-4-ascii-6": 14,
    "28x10-4-wide-6": 15,
    "16x9-2-ascii-6": 5,
    "16x9-4-ascii-6": 5,
}


def check_first_row(previous, restored, port, number):
    rows, cursor, state = restored
    blank, styles = rows[0]
    assert blank == f"{number:4d}".ljust(len(blank))
    visible = previous[0][0]
    assert visible == (f"{number:4d} short".ljust(len(blank)), styles)
    assert ((visible, *rows[1:]), cursor, state) == port


def run(exe, reference, name, ending):
    width, height, gap, sides, n, char = CASES[name]
    prefix = ("short" + ending) * sides
    body = char * n
    text = prefix + body + "E" + ending + prefix
    options = ["wrap=true", f"scrolloff={gap}", "formatting.on_save=false", "key_hints.enabled=false"]
    steps = [f"{sides + 1}G", "$"]
    frames = edit_target(exe, reference, name, text, len(prefix) + len(body), steps, options, width, height)
    rows, (x, y), _ = frames[1]
    assert rows[-2][0].split()[-1] == f"{sides + 1}:{n + 1}", (exe, name)
    assert 0 <= y < height - 2
    line = rows[y][0]
    assert "E" in line and visible_columns(line.split("E")[0]) == x, (exe, name, x, y, line)
    return frames


def compare(red, names, strict, ending):
    direct = controls = failed = 0
    for name in names:
        previous = run(red, True, name, ending)
        actual = run(BINARY, False, name, ending)
        for i, (a, b) in enumerate(zip(previous, actual, strict=True)):
            if a == b:
                direct += 1
            elif not strict and i == 3 and name in FIRST_ROWS:
                check_first_row(previous[1], a, b, FIRST_ROWS[name])
                controls += 1
            else:
                failed += 1
                rows = [n for n, pair in enumerate(zip(a[0], b[0], strict=True)) if pair[0] != pair[1]]
                print(name, i, "rows", rows, "cursor", a[1], b[1])
    print(f"{len(names)} histories, {direct} direct frames, {controls} first-row controls, "
          f"{len(names) * 2} writes per editor, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--crlf", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    ending = "\r\n" if args.crlf else "\n"
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict, ending)))
