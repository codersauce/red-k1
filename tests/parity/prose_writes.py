"""Inspect Vim text-object boundaries in both live terminals and on disk."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prose import ENDPOINTS, SAMPLES, WORDS
from vim_objects import ESC, compare


CASES = {}
for label, commands in {
    "plain": ["dis", "das", "d2is", "d3is", "d2as", "4ldis", "4ldas", "v2isx",
              "cisnew" + ESC, "vasx", "7lyasGp", "$yasGp"],
    "breaks": ["dis", "das", "d3is", "d2as", "2jdis", "2jdap", "3jvipx", "v2asx"],
    "blank": ["2jdip", "2jdap", "4jd2is", "4jdap", "4jvipx", "Gdap"],
    "spaces": ["dis", "jvipx", "jvapx", "Gd2ip"],
    "joined": ["jdis", "jdas", "v2isx"],
    "unicode": ["das", "7ldis", "4lvisx", "7lcasλ" + ESC],
    "eof": ["Gdap", "jvisx", "dip", "v2ipx"],
}.items():
    for keys in commands:
        steps = list(keys)
        CASES[f"{label}-{keys.rstrip(ESC)}"] = (SAMPLES[label][0], steps)

for label, start in (("word", "2w"), ("rows", "G"), ("glyph", "$")):
    for keys in ("dge", "dgE", "d2ge", "cgeXY" + ESC, "ygEp"):
        CASES[f"{label}-{keys.rstrip(ESC)}"] = (WORDS[label][0], [start, *keys])

# While waiting for the argument, Red shows a counted find or replace
# twice. A count on an operator still appears between the two keys.
for keys in ("2ra", "2fex", "v2fex", "v3t.x", "d2fe", "d2is", "2dis"):
    CASES["prefix-" + keys] = ("one. two. three. more.\n", list(keys))

for keys in ENDPOINTS:
    CASES["crlf-" + keys] = (SAMPLES["crlf"][0], [*keys, "x"])


def visible_column(name, index, rust, port):
    if not name.startswith("crlf-"):
        return False
    keys = name.removeprefix("crlf-")
    if index - len(keys) not in (-1, 2, 3):
        return False
    # Selection, undo and the second save share the same endpoint.
    # Only the column in the status line may change, including its cell.
    column = ENDPOINTS[keys]
    rows, cursor, native, cells = rust
    status = rows[-2]
    assert status.endswith(f":{column + 1}"), (name, status)
    y = int(status.split()[-1].split(":")[0])
    assert rows[y - 1][4 + column - 1] == SAMPLES["crlf"][0].splitlines()[y - 1][-1]
    updated = rows.copy()
    updated[-2] = status[:-1] + str(column)
    updated_cells = [
        (r, x, str(column), *style) if r == len(rows) - 1 and x == len(status) - 1 else (r, x, ch, *style)
        for r, x, ch, *style in cells
    ]
    assert (updated, cursor, native, updated_cells) == port, (name, index, port[0][-2])
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require the raw CRLF status column too.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, cases=CASES,
            correction=None if args.strict else visible_column, correction_label="CRLF status columns (#549)",
            launch=lambda _: {"overrides": ["formatting.trim_trailing_whitespace=false"]})
