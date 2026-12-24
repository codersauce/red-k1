"""Exercise manual completion after inserting at several Vim cursors."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, saved_grid
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, first_launch, settle


BS, DOWN = "\x7f", ESC + "[B"
STALE = "completion item is stale; buffer changed"
CASES = {}


def add(name, edits, confirm, prefix, primary=None):
    for layout in ("row", "lines"):
        CASES[f"{layout}-{name}"] = (layout, edits, confirm, prefix, primary)


add("tab", ["e"], "\t", "Ze")
add("enter", ["e"], "\r", "Ze")
add("refine", ["e", "b", BS], "\t", "Ze")
add("restore", ["e", BS], "\r", "Z")
add("zero-back", ["Q", BS], "\t", "Z")
add("navigate", ["e", DOWN], "\t", "Ze")
add("backspace", [BS], "\t", "")
add("dismiss", ["e"], "\x05", "Ze")
add("unchanged", [], "\t", "Z", "Zebra")
add("second", [DOWN], "\r", "Z", "Zfoo")
add("refresh", ["e", "\x00"], "\t", "Ze", "Zebra")
add("control", ["\x03"], "\t", "Zc")
add("alt", [ESC + "e"], "\t", "Ze")
add("zero-tab", ["Q"], "\t", "ZQ", "indent")
add("zero-enter", ["Q"], "\r", "ZQ", "ZQ\n")


def run(exe, ref, name):
    layout, edits, confirm, prefix, primary = CASES[name]
    join = " " if layout == "row" else "\n"
    source = "foo" + join + "foo\nZebra Zulu\n"
    accepted = primary in ("Zebra", "Zfoo")
    if primary == "indent":
        primary = "ZQ" + ("    " if layout == "row" else "  ")
    # Check that editing after a stale confirmation still reaches both
    # carets. A fresh completion or native indent retires the second one.
    left = prefix + ("!" if primary is None else "")
    result = left + "foo" + join + (primary or prefix) + "!foo\nZebra Zulu\n"
    edits_to_save = []
    if accepted:
        # Undo typing, accepting a candidate and the next key separately.
        edits_to_save.append(prefix + "foo" + join + prefix + "foo\nZebra Zulu\n")
        edits_to_save.append(prefix + "foo" + join + primary + "foo\nZebra Zulu\n")
    edits_to_save.append(result)
    frames = []
    with first_launch(exe, ref, content=source, options=OPTIONS) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"

        def frame():
            settle(ed, .10)
            frames.append(saved_grid(ed, path))

        def save(expected):
            before, previous = ed.frames, path.read_bytes()
            ed.send(SAVE, frame=False)
            ed.wait_for_write(path, after=before, previous=previous)
            ed.saved(path)
            assert path.read_bytes() == expected.encode(), (name, ref, path.read_bytes(), expected)
            frame()

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.send("\x0e\x0eiZ", frame=False)
        ed.sees("MULTI-I 2/2")
        ed.sees("Zfoo")
        frame()
        ed.send("\x00", frame=False)
        ed.sees("╭─")
        frame()
        for key in edits:
            ed.send(key)
            frame()
        ed.send(confirm, frame=False)
        if primary is None and confirm != "\x05":
            ed.sees(STALE)
        else:
            ed.wait(lambda: "╭─" not in ed.screen)
        frame()
        ed.send("!", frame=False)
        ed.sees("!foo")
        frame()
        ed.send(ESC, frame=False)
        ed.wait(lambda: "MULTI-I" not in ed.screen and "INSERT" not in ed.screen)
        frame()
        save(result)
        undo = [*reversed(edits_to_save[:-1]), source]
        for key, steps in (("u", undo), ("\x12", edits_to_save), ("u", undo)):
            for text in steps:
                ed.send(key, frame=False)
                lines = text.splitlines()
                ed.wait(lambda: all(ed.lines.get(row) == f"{row:3} {line}"
                                    for row, line in enumerate(lines, 1)))
                frame()
                save(text)
    return frames, 1 + 3 * len(edits_to_save)


def compare(red, cases):
    checked = failed = saves = 0
    for name in cases:
        old, count = run(red, True, name)
        actual, other = run(BINARY, False, name)
        assert count == other
        saves += count
        for i, (left, right) in enumerate(zip(old, actual, strict=True)):
            if diff := difference(left, right):
                print(name, i, diff)
                failed += 1
            else:
                checked += 1
    print(f"{len(cases)} multi-cursor completions, {checked} matching screens, "
          f"{saves} saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
