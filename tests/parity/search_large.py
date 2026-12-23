"""Verify incremental search, navigation and exact edits on large files."""

import argparse
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from statusline import layout
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

BASE = ("formatting.on_save=false", "key_hints.enabled=false", "wrap=false")
WITH_COUNT = (*BASE, *layout("mode search_matches filename", "position"))


class Case(NamedTuple):
    text: str
    pattern: str
    target: str
    count: int | None
    first: str
    second: str
    previous: str


def long_line(size):
    # Deleting a match on the longer row brings the whole view back
    # under the highlight limit. Its newline counts toward the threshold.
    line = "ab marker marker ".ljust(size - 1, "x") + "\n"
    return Case("begin\n" + line + "last marker\n", "marker", "marker", 3, "2:4", "2:11", "3:6")


CASES = {
    "large": Case("START a\n" + "no-hit 0123456789\n" * 123456 + "last zebra\nEND zebra\n",
                  "zebra", "zebra", 2, "123458:6", "123459:5", "123459:5"),
    "dense": Case("START a\n" + "xxxxxxxxxx\n" * 25005 + "last x\nEND x\n",
                  "x", "x", 250052, "2:1", "2:2", "25008:5"),
    "unicode": Case("START a\n" + "猫🌊雪\n" * 85123 + "tail\n",
                    "[猫雪🌊]", "猫", 255369, "2:1", "2:2", "85124:3"),
    "limit": long_line(512 * 1024),
    "oversized": long_line(512 * 1024 + 1),
    # With no total in the status, the draft needs only the next hit.
    "preview": Case("aXc" + "x" * (2 * 1024 * 1024 - 2) + "\n",
                    ".", "X", None, "1:2", "1:3", "1:1"),
}


def run(exe, reference, case):
    frames = []
    options = WITH_COUNT if case.count else BASE
    with first_launch(exe, reference, name="find.txt", options=options, content=case.text) as (ed, config):
        path = config.parents[1] / "find.txt"
        ed.send("q")
        ed.sees("NORMAL")
        for keys, position, index in (
            ("/" + case.pattern, case.first, 1), ("\x1b", "1:1", None),
            ("/" + case.pattern + "\r", case.first, 1), ("n", case.second, 2),
            ("N", case.first, 1), ("N", case.previous, case.count), ("n", case.first, 1),
        ):
            ed.send(keys, frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(" " + position))
            settle(ed, 0.09)
            if case.count and index:
                assert f" {index}/{case.count} " in ed.lines[ed.rows - 1], ed.screen
            frames.append((*grid(ed), styled_cells(ed)))
        start = case.text.index(case.target)
        deleted = case.text[:start] + case.text[start + 1:]
        for op, expected in (("x", deleted), ("u", case.text)):
            ed.send(op, frame=False)
            settle(ed, 0.12)
            ed.send(":w!\r")
            ed.saved(path)
            assert path.read_bytes() == expected.encode(), (case.pattern, op)
            frames.append(saved_grid(ed, path))
    return frames


def compare(red, names):
    total = failed = 0
    for name in names:
        expected = run(red, True, CASES[name])
        actual = run(BINARY, False, CASES[name])
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if diff := difference(a, b):
                print(name, i, diff)
                failed += 1
    print(f"{total-failed}/{total} large search screens and {2*len(names)} exact saves.")
    if failed:
        raise SystemExit(1)


def sample(exe, reference, text, steps):
    times = []
    with first_launch(exe, reference, name="find.txt", options=WITH_COUNT, content=text) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        settle(ed, 0.15)
        for key, mode, count, prompt in steps:
            start = perf_counter()
            ed.send(key, frame=False)
            ed.wait(lambda: mode in ed.lines.get(ed.rows - 1, "")
                    and f" {count} " in ed.lines[ed.rows - 1]
                    and (not prompt or ed.lines.get(ed.rows, "") == prompt), timeout=20)
            times.append((perf_counter() - start) * 1000)
            settle(ed, 0.02)
    return times


def measure(red, trials, text, steps):
    runs = {"Rust": [], "K1": []}
    for i in range(trials):
        pair = [("Rust", red), ("K1", BINARY)]
        for label, exe in reversed(pair) if i % 2 else pair:
            runs[label].append(sample(exe, label == "Rust", text, steps))
    for label, entries in runs.items():
        print(len(text), label, *[f"{median(c):.2f}" for c in zip(*entries, strict=True)])


def time_search(red, trials):
    for row in ("x sample text and other data".ljust(39), "x" * 79):
        text = "start\n" + (row + "\n") * ((10 * 1024 * 1024) // (len(row) + 1))
        count = text.count("x")
        print(f"Median ms to the terminal status for /x, Enter and n with {count} matches")
        measure(red, trials, text, [
            ("/x", "SEARCH", f"1/{count}", "/x"), ("\r", "NORMAL", f"1/{count}", ""),
            ("n", "NORMAL", f"2/{count}", ""),
        ])

    # The two expressions differ only in the last letter. Verify the draft
    # as well as its count so earlier prefix frames cannot stop the timer.
    row = "xyz abc. " * 13 + "\n"
    text = "go\n" + ("headers " + row + "red xy. " * 15 + "\n"
                     + ("xyz abc. " * 9 + "\n") * 12 + "header " + row) * 4096
    pattern = "/[a-z]+der"
    print(f"Median ms to the terminal status for {pattern}, s, Backspace and s")
    measure(red, trials, text, [
        (pattern, "SEARCH", "1/8192", pattern), ("s", "SEARCH", "1/4096", pattern + "s"),
        ("\x7f", "SEARCH", "1/8192", pattern), ("s", "SEARCH", "1/4096", pattern + "s"),
    ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--time-search", type=int, metavar="TRIALS")
    args = parser.parse_args()
    if args.time_search is None:
        compare(args.red.resolve(), args.cases or CASES)
    elif args.time_search > 0 and not args.cases:
        time_search(args.red.resolve(), args.time_search)
    else:
        parser.error("Use --time-search with a positive trial count and no case names.")
