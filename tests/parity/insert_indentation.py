"""Check autoindent and undo with a Rust terminal containing the #597 fix."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, SAVE, Case, Paste, trial

ESC = "\x1b"
FILE = "    foo bar\nbelow\n"
KEEP = "    foo bar\n    \nbelow\n"
CLEAN = "    foo bar\n\nbelow\n"
SPACE = "    foo bar\n      \nbelow\n"
FLAGS = ("clipboard.enabled=false", "completion.enabled=false")
CASES = {}
CONTROLS = {}


def add(name, steps, saved, *, source=FILE, undone=None):
    CASES[name] = Case(steps, saved, source, undone, flags=FLAGS)


# The first twelve routes cover the arrows, edits and undos in the
# upstream fix. The separate Ctrl-U case needs the newer Insert map.
add("left", ("5lo", "<Left>", ESC), KEEP)
add("right", ("5lo", "<Right>", ESC), CLEAN)
add("back", ("5lo", "<Left>", "<Right>", ESC), KEEP)
add("home", ("5lo", "<Home>", ESC), KEEP)
add("up", ("5lo", "<Up>", ESC), CLEAN)
add("down", ("5lo", "<Down>", ESC), CLEAN)
add("above", ("5lo", "<Up>", "x", ESC), CLEAN.replace("foo", "xfoo"), undone=CLEAN)
add("top", ("5lO", "<Left>", ESC), "    \n" + FILE)
add("enter-left", ("5lA\r", "<Left>", ESC), KEEP)
add("enter-right", ("5lA\r", "<Right>", ESC), CLEAN)
add("undo", ("5loab", "<Right>", "X", ESC, "u"), FILE)
add("delete", ("5lo", "<Left>", "<Delete>", ESC), KEEP.replace("    \n", "   \n"), undone=KEEP)
add("typed", ("o  ", ESC), SPACE)
add("typed-move", ("o  ", "<Up>", ESC), SPACE)
add("typed-enter", ("o  \r", ESC), SPACE.replace("below", "\nbelow"))
add("tail", ("o", "<Right>", ESC, "rX"), "   Xfoo bar\n", source="    foo bar", undone="    foo bar\n")
add("tab-tail", ("o", "<Right>", ESC, "rX"), "\twoXd\n", source="\tword", undone="\tword\n")
add("wide-tail", ("o", "<Right>", ESC, "rX"), " X猫🍒\n", source="  猫🍒", undone="  猫🍒\n")
add("final", ("o", "<Right>", "Z", ESC), "abcd\nZ", source="abcd")


def control(name, steps, saved, alternate, raw, undone=None):
    add(name, steps, saved, undone=undone)
    CONTROLS[name] = alternate, raw


# Type the spaces or mark the insertion with a disposable character.
# The first line of a multiline paste must survive too.
control("spaces", ("o", Paste("  "), ESC), SPACE, ("o  ", ESC), CLEAN)
control("tab", ("o", Paste("\t"), ESC), KEEP.replace("    \n", "    \t\n"),
        ("o", Paste("\t"), "X", "<BS>", ESC), CLEAN)
control("multiline", ("o", Paste("  \nmore"), ESC), SPACE.replace("below", "more\nbelow"),
        ("o  ", Paste("\nmore"), ESC), CLEAN.replace("below", "more\nbelow"))
# Omitting an arrow that cannot move must produce the same repeat.
control("dot", ("oab", "<Right>", "X", ESC, "."), "    foo bar\n    abX\n    abX\nbelow\n",
        ("oabX", ESC, "."), "    foo bar\n    abXX\nbelow\n", KEEP.replace("    \n", "    abX\n"))
control("dot-append", ("Aa", "<Right>", "X", ESC, "."), FILE.replace("bar", "baraXaX"),
        ("AaX", ESC, "."), FILE.replace("bar", "baraXX"), FILE.replace("bar", "baraX"))


def compare(red, names, strict):
    direct = independent = additional = failed = 0
    for name in names:
        case = CASES[name]
        old, events, writes = trial(red, True, name, case)
        new, sent, saved = trial(BINARY, False, name, case)
        undo = case.original if case.undone is None else case.undone
        assert saved == [case.saved.encode(), undo.encode()], (name, saved)
        assert not events and not sent and len(old) == len(new), name
        if not strict and name in CONTROLS and (old != new or writes != saved):
            steps, raw = CONTROLS[name]
            assert writes == [raw.encode(), undo.encode()], (name, writes)
            fixed, callbacks, files = trial(red, True, name, replace(case, steps=steps))
            assert not callbacks and files == saved, (name, files)
            # Compare up to Escape or dot, then check that key and both
            # writes against the independent input on the same Rust build.
            tail = 1 + len(SAVE + "u" + SAVE)
            assert old[:-tail] == new[:-tail] and fixed[-tail:] == new[-tail:], name
            direct += len(new) - tail
            independent += tail
            additional += len(files)
        else:
            different = [i for i, (x, y) in enumerate(zip(old, new, strict=True)) if x != y]
            if different or writes != saved:
                failed += 1
                print(name, "frames", different, "same files", saved == writes)
            direct += len(new) - len(different)
    print(f"{len(names)} histories, {direct} direct frames, {independent} independent frames, "
          f"{len(names)*2} saves per editor, {additional} extra writes, {failed} differences.")
    return int(failed != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
