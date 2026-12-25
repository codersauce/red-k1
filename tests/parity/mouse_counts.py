"""Check one real mouse gesture independently of a pending numeric Vim count."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, Mouse, trial

SOURCE = "01234 6789\nghi\nxyz\n"
ESC = "\x1b"
FLAGS = ("clipboard.enabled=false", "completion.enabled=false", "formatting.on_paste=false")
CASES = {}
for column in (0, 6):
    for label, prefix in (("plain", ""), ("one", "1"), ("two", "2"), ("three", "3"),
                          ("four", "4"), ("seven", "7"), ("nine", "9"), ("escape", "3" + ESC)):
        CASES[f"{column}-{label}"] = column, prefix, 1
    for clicks in (2, 3, 4):
        CASES[f"{column}-click-{clicks}"] = column, "", clicks


def outcome(column, clicks):
    if clicks == 2:
        left, right = (0, 5) if column == 0 else (6, 10)
        return "VISUAL", SOURCE[:left] + SOURCE[right:]
    if clicks == 3:
        return "V-LINE", SOURCE.split("\n", 1)[1]
    return ("V-BLOCK" if clicks == 4 else "NORMAL"), SOURCE[:column] + SOURCE[column + 1:]


def run(exe, ref, name, case):
    frames, events, saved = trial(exe, ref, name, case)
    assert not events and saved[1] == SOURCE.encode(), name
    mode = frames[-10][0][-2][0].strip().split()[0]
    return frames, mode, saved[0]


def compare(red, names, strict):
    direct = separate = writes = independent = fails = 0
    for name in names:
        column, prefix, clicks = CASES[name]
        pair = Mouse("Down", 4 + column, 0), Mouse("Up", 4 + column, 0)
        case = Case((prefix, *pair * clicks, "x", ESC), "", SOURCE, flags=FLAGS)
        left, label, original = run(red, True, name, case)
        right, actual, saved = run(BINARY, False, name, case)
        mode, expected = outcome(column, clicks)
        assert (actual, saved) == (mode, expected.encode()), (name, actual, saved)
        if left == right and original == saved:
            direct += len(left)
            writes += 2
            continue
        if strict:
            print(name, label, actual, "first write matched", original == saved)
            fails += 1
            continue
        assert prefix and clicks == 1, name
        repeated = (int(prefix[0]) - 1) % 4 + 1
        legacy, edited = outcome(column, repeated)
        assert (label, original) == (legacy, edited.encode()), (name, label, original)
        # Check the complete candidate sequence after the count against
        # a single click at the same position in a fresh reference session.
        control = replace(case, steps=case.steps[1:])
        base, visible, correct = run(red, True, name, control)
        assert (visible, correct) == (actual, saved)
        if prefix == "3" + ESC:
            # The older terminal retains the numeric hint after Escape.
            # The corrected frame must equal the fresh, idle grid.
            assert left[:2] == right[:2] and left[2] == left[1], name
            assert right[2:] == base, name
            direct += 2
            separate += len(base)
        else:
            assert left[:len(prefix) + 1] == right[:len(prefix) + 1]
            assert right[len(prefix) + 1:] == base[1:], name
            direct += len(prefix) + 1
            separate += len(base) - 1
        writes += 1 + (original == saved)
        independent += original != saved
    print(f"{len(names)} histories, {direct} direct screens and {separate} separate checks, "
          f"{writes} matching writes and {independent} independent deletes, {fails} failures")
    return int(fails > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
