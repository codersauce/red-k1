"""Compare what Vim dot replays after editing several occurrences."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import Mouse
from vim_clipboard import BINARY, PAIR, Case, Paste, trial

ESC = "\x1b"
SOURCE = "one two\none two\nlast line\nanother row\n"
OPTIONS = ("completion.auto_trigger=false", "formatting.on_paste=false", "clipboard.enabled=false")
CASES = {}
PROTECTED = {}
MOVED = {}


def add(label, steps):
    CASES[label] = Case(steps, "", SOURCE, flags=OPTIONS, reads=0, clipboard=None)


for prior, prefix in (("fresh", ""), ("previous", "AX" + ESC + "0")):
    for count, dot in (("once", "."), ("twice", "2."), ("again", "..")):
        for cmd in ("i", "a"):
            for name, values in (
                ("letter", ("X",)), ("word", ("qX",)), ("empty", ()), ("accent", ("β",)),
                ("wide", ("語",)), ("combined", ("é",)), ("emoji", ("🌊",)),
                ("backspace", ("a", "<BS>", "b")), ("paste", (Paste("p1\n  p2\np3"),)),
                ("spaces", (Paste("  x  "),)), ("literal", (Paste("dd"),)),
            ):
                add(f"{cmd}-{prior}-{name}-{count}", (prefix, PAIR + cmd, *values, ESC, "3G0", dot))
        for cmd in ("y", "x"):
            add(f"{cmd}-{prior}-{count}", (prefix, PAIR + cmd, "3G0", dot))

    for command in ("p", "P"):
        for register, setup in (("different", "wyiw0"), ("same", "yiw0"), ("line", "yy")):
            for suffix, action in (("once", "."), ("count", "2."), ("new", "yiw0.")):
                add(f"{command}-{prior}-{register}-{suffix}", (prefix, setup, PAIR, command, "3G0", action))

    for cmd in ("i", "a"):
        label = f"{cmd}-{prior}-ignored-arrow"
        add(label, (prefix, PAIR + cmd + "Y", "<Right>", "Z" + ESC, "3G0."))
        MOVED[label] = cmd

    for label, change, dot, result in (
        ("line", "cj", ".", "\n"),
        ("word", "cw", ".", " line\nanother row\n"),
        ("letters", "ccw", ".", "w\nanother row\n"),
        ("invalid", "cZ", ".", None),
        ("pending", "d", ".", None),
        ("counted", "d", "2.", "another row\n"),
    ):
        name = f"{prior}-{label}"
        keys = change if change == "d" else change + ESC
        add(name, (prefix, PAIR + keys, "3G0", dot))
        suffix = "X" if prefix else ""
        inserted = change[1:]
        begin = f"{inserted} two{suffix}\n{inserted} two\n"
        current = begin + "last line\nanother row\n"
        before = SOURCE.replace("two\n", "two" + suffix + "\n", 1)
        PROTECTED[name] = (
            [begin + result, current] if result is not None else [current, before],
            [current, before],
        )


for command in ("i", "a"):
    for count, dot in (("once", "."), ("count", "2.")):
        for name, values in (
            ("delete", ("<BS>",)), ("replace", ("<BS>", "X")), ("empty", ("q", "<BS>")),
            ("earlier", ("q", "<BS>", "<BS>")), ("split", ("x", "\r", "Z")),
            ("tab", ("a", "<Tab>", "b")), ("many", ("x", "\ry\rz")),
            ("indent", ("aa", "<Tab>", "<BS>", "y")), ("erase", ("one", "<BS>", "<BS>", "z")),
        ):
            steps = ("AX" + ESC + "0w", PAIR + command, *values, ESC, "3G02l", dot)
            CASES[f"{command}-input-{name}-{count}"] = Case(
                steps, "", "xx one two\nyy one two\nlast line\nmore\n", flags=OPTIONS, reads=0, clipboard=None,
            )


for clicks in range(1, 5):
    original = "one two\none two\nlast line\nrepeat here\n"
    for cmd in ("i", "a", "c"):
        label = f"mouse-{cmd}-{clicks}"
        pointer = (Mouse("Down", 5, 2), Mouse("Up", 5, 2)) * clicks
        steps = (PAIR + cmd + "j", *pointer, ESC, ESC, "4G0", ".")
        CASES[label] = Case(steps, "", original, flags=OPTIONS, reads=0, clipboard=None)
        if cmd == "c":
            changed = original.replace("one", "j")
            PROTECTED[label] = ([changed.replace("repeat here", ""), changed], [changed, original])


def check_target(red, name, case, old, new, raw, saved):
    expected, preserved = PROTECTED[name]
    assert raw == [s.encode() for s in expected], (name, raw)
    assert saved == [s.encode() for s in preserved], (name, saved)
    # Stay at the start of the same line. Writing and undoing must
    # reach the original multi-selection change with no intervening edit.
    control = replace(case, steps=(*case.steps[:-1], "0"))
    safe, events, writes = trial(red, True, name, control)
    assert not events and writes == saved
    assert old[:-8] == new[:-8] and new[-7:] == safe[-7:]
    assert new[-8][0][:-1] == safe[-8][0][:-1] and new[-8][1:] == safe[-8][1:]
    assert new[-8][0][-1][0].strip() == "no change to repeat"
    if name.endswith("-pending"):
        assert old[-8][0][-1][0].strip() == "d"
    if name.endswith("-invalid"):
        assert old[-8][0][-1][0].strip() == "invalid operator motion"


def check_ignored_arrow(red, name, case, old, new, raw, saved):
    # The multiple cursors stay put at Right. Replaying it as a new
    # movement can split YZ around a letter at the destination.
    control = replace(case, steps=case.steps[:2] + case.steps[3:])
    safe, events, writes = trial(red, True, name, control)
    index = 1 + sum(map(len, case.steps[:2]))
    assert not events and old[index] == old[index - 1] == new[index]
    assert old[:-8] == new[:-8] and safe == new[:index] + new[index + 1:]
    assert writes == saved
    first, last = [data.splitlines()[2] for data in raw]
    assert (first, last) == ((b"YlZast line", b"Ylast line") if MOVED[name] == "i"
                             else (b"lYaZst line", b"lYast line"))


def check_combining(red, name, case, old, new, raw, saved):
    # Typing e and the accent separately can leave Red's repeat caret
    # one column past the whole grapheme. Paste the identical bytes once.
    prior, entry, value, esc, at, dot = case.steps
    control = replace(case, steps=(prior, entry, Paste(value), esc, at, dot))
    frames, effects, writes = trial(red, True, name, control)
    first = 1 + len(prior) + len(entry)
    assert not effects and frames == new[:first] + new[first + 1:] and saved == writes
    assert old[:first + 2] == new[:first + 2]
    copies = 1 if dot == "." else 2
    after = entry.endswith("a")
    assert old[-8][1] == [4 + copies * (2 if after else 1), 2]
    assert new[-8][1] == [4 + (copies if after else 0), 2]
    if after and copies == 2:
        assert raw[0].splitlines()[2] == "léaést line".encode()
        assert saved[0].splitlines()[2] == "lééast line".encode()
        assert raw[1] == saved[1]
    else:
        assert raw == saved


def compare(red, names, strict):
    direct = checked = extra = failures = different = 0
    for name in names:
        case = CASES[name]
        old, events, raw = trial(red, True, name, case)
        new, sent, saved = trial(BINARY, False, name, case)
        assert not events and not sent and len(raw) == len(saved) == 2, name
        differences = [i for i, (left, right) in enumerate(zip(old, new, strict=True)) if left != right]
        direct += len(new) - len(differences)
        different += sum(a != b for a, b in zip(raw, saved))
        if not strict and name in PROTECTED:
            check_target(red, name, case, old, new, raw, saved)
        elif not strict and name in MOVED:
            check_ignored_arrow(red, name, case, old, new, raw, saved)
        elif not strict and differences and "-combined-" in name:
            check_combining(red, name, case, old, new, raw, saved)
        elif differences or raw != saved:
            print(name, "frames", differences, "files", raw, saved)
            failures += 1
            continue
        else:
            continue
        checked += len(differences)
        extra += 2
    print(f"{len(names)} histories, {direct} direct screens, {checked} separate screens, "
          f"{2 * len(names)} saves per editor, {different} differing saves, {extra} extra writes, {failures} failed")
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="require raw repeat outcomes")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
