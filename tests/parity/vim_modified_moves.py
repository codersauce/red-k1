"""Check modified navigation keys both idle and while a Vim operator awaits a motion."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, difference, first_launch, saved_grid, settle


SOURCE = "first\nsecond foo\nthird\n"
CASES = {}
# The cursor starts on the o of second. An operator consumes the physical
# direction, including vertical motions which select both complete lines.
DELETES = {
    "A": "third\n",
    "B": "first",  # At EOF the linewise operator takes the preceding break.
    "C": "first\nsecnd foo\nthird\n",
    "D": "first\nseond foo\nthird\n",
    "H": "first\nond foo\nthird\n",
    "F": "first\nsec\nthird\n",
}
MODIFIERS = {"shift": 2, "alt": 3, "control": 5, "shift-control": 6, "alt-control": 7, "all": 8}
DIRECTIONS = dict(A="up", B="down", C="right", D="left", H="home", F="end")


def add(name, mod, code, initial, finish, expected, flags=()):
    CASES[name] = ("j3l" + initial, f"{ESC}[1;{mod}{code}", finish, expected, flags)


for label, mod in MODIFIERS.items():
    for code, motion in DIRECTIONS.items():
        add(f"delete-{label}-{motion}", mod, code, "d", "", DELETES[code])
        add(f"insert-{label}-{motion}", mod, code, "iZ", "Q" + ESC, SOURCE.replace("ond", "ZQond"))
        if code in "CD":
            add(f"idle-{label}-{motion}", mod, code, "", "x", DELETES["C"])
            add(f"count-{label}-{motion}", mod, code, "2", "x", SOURCE.replace("ond", "d"))
            add(f"change-{label}-{motion}", mod, code, "c", "Q" + ESC,
                SOURCE.replace("ond", "Qnd") if code == "C" else SOURCE.replace("cond", "Qond"))
add("map-left", 5, "D", "", "x", DELETES["D"], ('keys.normal."Ctrl-Left"="MoveLeft"',))
add("map-end", 3, "F", "", "x", SOURCE.replace("foo", "fo"), ('keys.normal."Alt-End"="MoveToLineEnd"',))


def run(exe, reference, name):
    first, motion, finish, expected, flags = CASES[name]
    with first_launch(exe, reference, content=SOURCE, options=[*OPTIONS, *flags]) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        frames = []
        for key in (first, motion, finish, SAVE, "u", SAVE):
            if not key:
                continue
            before = ed.frames
            old = path.read_bytes()
            ed.send(key, frame=False)
            if key == SAVE:
                ed.wait_for_write(path, after=before, previous=old)
                ed.saved(path)
                want = expected if old == SOURCE.encode() else SOURCE
                assert path.read_bytes() == want.encode(), (name, reference, path.read_bytes(), want)
            elif key == first:
                ed.wait(lambda: "1:1" not in ed.lines.get(ed.rows - 1, "") and ed.frames > before)
            elif key.endswith(ESC):
                ed.wait(lambda: ed.frames > before and "NORMAL" in ed.lines.get(ed.rows - 1, ""))
            elif key == "x" or (key == motion and first.endswith("d")):
                ed.wait(lambda: ed.frames > before and "[+]" in ed.lines.get(ed.rows - 1, ""))
            elif key == "u":
                ed.wait(lambda: "second foo" in ed.screen and ed.frames > before)
            settle(ed, .12)
            frames.append(saved_grid(ed, path))
        return frames


def compare(red, names):
    checked = failed = 0
    for name in names:
        old = run(red, True, name)
        new = run(BINARY, False, name)
        for step, (a, b) in enumerate(zip(old, new, strict=True)):
            if error := difference(a, b):
                print(name, step, error)
                failed += 1
            else:
                checked += 1
    print(f"{len(names)} Vim motions, {checked} direct grids, {2 * len(names)} exact saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
