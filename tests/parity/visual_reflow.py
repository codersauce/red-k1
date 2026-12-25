"""Restore a Visual selection after an edit and inspect what the next deletion removes."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

FLAGS = ("clipboard.enabled=false", "commenting.text_width=20")
CASES = {}


def add(name, selection, operation, body, control, *, replay="", removed="", reference="after\n", newline="\n"):
    tail = "KEEP\nafter\n"
    prefix = "yyj" + selection + operation + replay
    source = "copy\none\ntwo\n" + tail
    edited = "copy\n" + ("one\ntwo\n" if replay == "u" else body) + tail
    saved = "copy\n" + removed + tail
    case = Case((prefix, "gv", "d"), saved.replace("\n", newline), source.replace("\n", newline),
                edited.replace("\n", newline), flags=FLAGS)
    CASES[name] = case, control, ("copy\n" + reference).replace("\n", newline)


# After an edit, restore only the replaced rows. Compare the result with
# a fresh selection of those rows in Rust, including the caret and undo.
for label, keys, replacement in (
    ("case", "U", "ONE\nTWO\n"), ("swap", "~", "ONE\nTWO\n"),
    ("replace", "rX", "XXX\nXXX\n"), ("paste", "p", "copy\n"),
    ("before", "P", "copy\n"), ("reflow", "gq", "one two\n"),
):
    for phase, keys_after in (("edit", ""), ("undo", "u"), ("redo", "u\x12")):
        control = "2G0Vj$" if keys_after == "u" or replacement.count("\n") == 2 else "2G0V$"
        if keys == "gq" and not keys_after:
            control = "2G0V"
        add(f"{label}-{phase}", "Vj", keys, replacement, control, replay=keys_after)

for kind, key, removed in (("chars", "v", ""), ("block", "\x16", "ne two\n")):
    add(kind, key + "j", "gq", "one two\n", "2G0" + key, removed="ne two\n",
              reference=removed + "EEP\nafter\n")
# Two l moves stop on O. Rust's $ also counts the hidden CR (#549).
add("crlf", "Vj", "U", "ONE\nTWO\n", "2G0Vj2l", newline="\r\n")


def compare(red, names, strict):
    direct = controlled = changed = failures = 0
    for name in names:
        case, manual, original = CASES[name]
        baseline, events, old = trial(red, True, name, case)
        actual, effects, saves = trial(BINARY, False, name, case)
        assert not events and not effects
        assert saves == [case.saved.encode(), case.undone.encode()], (name, saves)
        if baseline == actual and old == saves:
            direct += len(actual)
            continue
        changed += 1
        if strict:
            print(name, old, saves)
            failures += 1
            continue
        assert old == [original.encode(), case.undone.encode()], (name, old)
        prefix, _, delete = case.steps
        check = replace(case, steps=(prefix, manual, delete))
        fresh, extra, written = trial(red, True, name, check)
        assert not extra and written == saves, (name, written)
        start = len(prefix) + 2  # Initial screen, original edit and pending g.
        assert baseline[:start] == actual[:start], name
        assert fresh[len(prefix) + len(manual):] == actual[start:], name
        direct += start
        controlled += len(actual) - start
    print(f"{len(names)} histories, {direct} direct screens, {controlled} manual screens, "
          f"{2 * len(names)} K1 saves, {changed} different histories, {failures} failures.")
    return int(failures != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require the original restored selection too")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
