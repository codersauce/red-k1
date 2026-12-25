"""Cancel one Vim prefix through protocol v5. Check target, bytes and undo."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, SAVE, Case, trial

SOURCE = "l1\nU\nl3\nl4\nl5\nl6\nl7\n"
FLAGS = ("clipboard.enabled=false", "clipboard.sync_on_yank=false", "clipboard.sync_on_paste=false",
         "completion.enabled=false")
CANCEL = {"escape": "\x1b", "bracket": "<C-[>", "interrupt": "\x03"}
CASES = {}


def add(name, keys, changed=None, cursor=(0, 2), *, undo=SOURCE, aliases=CANCEL, flags=()):
    # Seed the unnamed register with U, then start each operation on l3.
    saved = SOURCE if changed is None else SOURCE.replace("l3\nl4\nl5\nl6\n", changed)
    for label in aliases:
        steps = ("jylj", *(CANCEL[label] if k == "|" else k for k in keys))
        case = Case(steps, saved, SOURCE, undo, reads=0, flags=FLAGS + flags)
        CASES[f"{name}-{label}"] = case, cursor


for name, prefix in (("count", "2"), ("digits", "23"), ("twice", "2|"), ("before-op", "2d"),
                     ("after-op", "d2"), ("product", "2d3"), ("named", '"a2'),
                     ("before-name", '2"a'), ("named-op", '"a2d')):
    add(name, prefix + "|dd", "l4\nl5\nl6\n")
add("fresh", "2|3x", "\nl4\nl5\nl6\n")
add("down", "2|j", cursor=(0, 3))
add("end", "2|G", cursor=(0, 6))
add("put", '2"a|p', "lU3\nl4\nl5\nl6\n", (1, 2))
add("put-named", '"a2|p', "lU3\nl4\nl5\nl6\n", (1, 2))
for prefix in ("g", "z", "\x17", "f", "t", "r", "@", "q", "m", "'", "[", ">", "gu", "di", "df"):
    name = {"\x17": "window", "@": "macro", "'": "jump", "[": "previous", ">": "indent"}.get(prefix, prefix)
    add(name, "2" + prefix + "|x", "3\nl4\nl5\nl6\n")
add("visual", "v2|j", cursor=(0, 3))
for name, selection in (("char", "v2"), ("line", "V2"), ("block", "\x162"), ("register", 'v2"a')):
    add(name, selection + "|jx", "l3\n4\nl5\nl6\n", (0, 3))
add("visual-find", "v2f|x", "3\nl4\nl5\nl6\n")
add("repeat-lines", "2dd3|.", "", undo=SOURCE.replace("l3\nl4\n", ""))
add("repeat-char", "x3|.", "\nl4\nl5\nl6\n", undo=SOURCE.replace("l3", "3"))

# An actual Escape always clears the count. A bound Ctrl-C still owns it.
add("mapped", "2|dd", "l3\nl5\nl6\n", (0, 3), aliases=["escape"], flags=('keys.normal.Esc="MoveDown"',))
add("mapped", "2|dd", "l3\nl4\nl6\n", (0, 4), aliases=["interrupt"], flags=('keys.normal.Ctrl-c="MoveDown"',))
add("nested", "2Q|dd", "l3\nl4\nl6\n", (0, 4), aliases=["bracket"], flags=('keys.normal.Q."Ctrl-["="MoveDown"',))


# A cancelled Visual search or object leaves the selection active. Move
# one cell and delete so that leaving Visual prematurely changes the file.
TEXT = "abcdefgh\nsecond\nthird\nfourth\nfifth\n"


def check(name, steps, cut, *, start=0, cursor=(0, 0), source=TEXT, flags=()):
    expected = source[:start] + source[start + cut:]
    CASES[name] = Case(steps, expected, source, source, reads=0, flags=FLAGS + flags), cursor


for command in "fFtTiar\"g[":
    label = {"\"": "name", "[": "previous"}.get(command, command)
    check("object-" + label, ("v2" + command, "\x1b", "lx"), 2)
check("line-find", ("V2t", "\x1b", "lx"), 9)
check("block-find", ("\x162t", "\x1b", "lx"), 2)
for label, key in CANCEL.items():
    check("extend-" + label, ("vl2f", key, "lx"), 3)
    check("leave-" + label, ("vl2", key, "x"), 1, start=1, cursor=(1, 0))
check("palette", ("2", "<F12>", "j\x1bdd"), 9, flags=('keys.normal.F12="CommandPalette"',))
check("multi", ("\x0e\x0e2\x1bx",), 1, source="foo\nfoo\nfoo\n", start=5, cursor=(1, 1))
check("nested-escape", ("2Q\x1bx",), 1, flags=('keys.normal.Q.l="MoveDown"',))
check("nested-interrupt", ("2Q\x03x",), 1, start=16, cursor=(0, 2), flags=('keys.normal.Q.Ctrl-c="MoveDown"',))
check("move-bracket", ("2", "<C-[>", "x"), 1, start=16, cursor=(0, 2), flags=('keys.normal."Ctrl-["="MoveDown"',))
check("move-selection", ("v2\x03x",), 3, flags=('keys.visual.Ctrl-c="MoveRight"',))


def compare(red, names):
    total = saves = 0
    for name in names:
        case, (col, row) = CASES[name]
        local = replace(case, flags=case.flags + ("vim_register_prefix=true",))
        old = trial(red, True, name, case)
        new = trial(BINARY, False, name, local)
        for host, (frames, events, writes) in (("Rust", old), ("K1", new)):
            assert not events, (name, host, events)
            assert writes == [case.saved.encode(), case.undone.encode()], (name, host, writes)
            # Skip the two :w commands and the undo key between them.
            target = frames[-(2 * len(SAVE) + 2)]
            assert target[1] == [4 + col, row], (name, host, target[1])
        assert len(old[0]) == len(new[0])
        for index, (a, b) in enumerate(zip(old[0], new[0], strict=True)):
            if a != b:
                rows = [i for i, pair in enumerate(zip(a[0], b[0], strict=True)) if pair[0] != pair[1]]
                raise AssertionError((name, index, rows, a[1], b[1]))
        total += len(old[0])
        saves += len(old[2])
    print(f"{len(names)} histories, {total} styled frames, {saves} saves per editor matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
