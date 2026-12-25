"""Drive SetWaitingKey through session owners, including saved bytes and undo."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY
from vim_clipboard import Case, Mouse, Paste, trial

TEXT = "abcdef\n123456\nuvwxyz\n"
CASES = {}


def add(name, group, key, *, start="jl", mode="normal", tail="i!\x1b", outer=None, trigger="F12", before=()):
    action = "{SetWaitingKey={" + group + "}}"
    if outer:
        action = outer.replace("GROUP", action)
    flags = (
        "clipboard.enabled=false",
        "completion.auto_trigger=false",
        "key_hints.enabled=false",
        f"keys.{mode}.{trigger}={action}",
    )
    steps = (start, "<F12>", *before, key, tail)
    CASES[name] = Case(steps, "", TEXT, flags=flags)


for name, binding, key in [
    ("alternate", 'k="MoveRight"', "k"),
    ("unbound", 'k="MoveUp"', "x"),
    ("unbound-delete", 'k="MoveDown"', "d"),
    ("escape", 'k="MoveDown"', "\x1b"),
    ("mapped-escape", 'Esc="MoveDown"', "\x1b"),
    ("zero", '0="MoveDown"', "0"),
    ("number", '2="MoveDown"', "2l"),
    ("space", 'Space="MoveDown"', " "),
    ("raw-space", '" "="MoveRight"', " "),
    ("enter", 'Enter="MoveRight"', "\r"),
    ("unicode", '"中"="MoveRight"', "中"),
    ("function", 'F12="MoveUp"', "<F12>"),
    ("actions", 'k=["MoveRight","MoveDown"]', "k"),
    ("repeated", 'x=[2,"MoveRight"]', "x"),
    ("nested", 'g={x="MoveRight"}', "gx"),
    ("nested-miss", 'g={x="MoveRight"}', "gg"),
    ("nested-long", 'z={l={j="MoveRight"}}', "zlj"),
    ("rearm", 's={SetWaitingKey={j="MoveUp"}}', "sj"),
    ("bound-delete", 'k="DeleteCurrentLine"', "k"),
    ("group-empty", "", "x"),
]:
    add(name, binding, key)
add("twice", 'k="MoveRight"', "k", start="j2")
add("combo", 'q="MoveRight"', "q", outer='[{Print="note"},GROUP]')
add("after", 'q="MoveRight"', "q", outer='[GROUP,"MoveDown"]')
add("repeat-outer", 'q="MoveRight"', "q", outer='[2,GROUP]')
add("nested-action", 'k="MoveRight"', "k", trigger="F12.x", before=("x",))
add("mouse", 'k="MoveRight"', "k", before=(Mouse("Down", 7, 0), Mouse("Up", 7, 0)))
add("paste", 'k="MoveRight"', "k", before=(Paste("foo"),))
for mode, key in [("insert", "i"), ("visual", "v"), ("visual_line", "V"), ("visual_block", "\x16")]:
    add(mode, 'x="MoveRight"', "x", mode=mode, start="jl" + key, tail="!\x1b" if key == "i" else "\x1bi!\x1b")
    add(
        mode + "-miss",
        'x="MoveRight"',
        "k",
        mode=mode,
        start="jl" + key,
        tail="!\x1b" if key == "i" else "\x1bi!\x1b",
    )

add("nested-space", 'Space={x="MoveRight"}', " x")
add("nested-space-raw", '" "={x="MoveRight"}', " x")
add("miss-after-space", 'Space={x="MoveRight"}', " h")
add("notice-last", 'q="MoveRight"', "q", outer='[GROUP,{Print="note"}]')
add("warning-last", 'q="MoveRight"', "q", outer='[GROUP,{PrintWarning="watch"}]')
add("warning-first", 'q="MoveRight"', "q", outer='[{PrintWarning="watch"},GROUP]')
add("replace-group", 'x="MoveRight"', "k", outer='[GROUP,{SetWaitingKey={k="MoveDown"}}]')
add("record-q", 'q="MoveRight"', "q", start="qajl", tail="qi!\x1b")
add("nested-case", 'K="MoveRight"', "K")
add("paste-insert", 'k="MoveRight"', "k", mode="insert", start="jli", before=(Paste("foo"),), tail="!\x1b")
add("count-three", 'x="MoveRight"', "x", start="j3")
add("count-list", 'x=["MoveDown","MoveRight"]', "x", start="3")
add("count-delete", 'x="DeleteCharAtCursorPos"', "x", start="3")
add("count-prefix", 'x={l="MoveDown"}', "xl", start="j2")
add("list-move", 'x=["MoveRight","MoveUp"]', "x")
add("delete-next", 's="DeleteCharAtCursorPos"', "s")
add("delete-then-repeat", 'k="DeleteCharAtCursorPos"', "k", tail="l.i!\x1b")
add("word", 'k="MoveToNextWord"', "k")
add("motion-down", 'x="MoveDown"', "x")
add("motion-up", 'x="MoveUp"', "x")
add("move-to-end", 'x="MoveToLineEnd"', "x")
add("insert-mode", 'k={EnterMode="Insert"}', "k", tail="!\x1b")
add("insert-key", 'k="InsertTab"', "k", mode="insert", start="jli", tail="!\x1b")
add("normal-prefix", 'x="MoveRight"', "x", trigger="F12.g", before=("g",))
add("normal-multiple", 's="MoveRight",q="MoveUp"', "s")
add("nested-extra", 'x={g="MoveUp",j="MoveDown"}', "xj")
add("insert-motion-typed", 'x="MoveRight"', "x", mode="insert", start="jliX", tail="!\x1b")
add("nested-digit", 'g={2="MoveDown"}', "g2l")
add("prefix-wrapped", 'Ctrl-n="MoveRight"', "\x0e")

for tag, action in [("bound", "x"), ("unbound", "k")]:
    add("macro-" + tag, action + '="MoveRight"', "x", start="qa", tail="q0@a")


def play(exe, reference, name, case):
    frames, events, saves = trial(exe, reference, name, case)
    assert not events and len(saves) == 2, (name, events, saves)
    return frames, saves


def control(red, name, case, left, right):
    """Check both outcomes when the Rust sequence edits different text."""
    original = TEXT.encode()
    if name.startswith("macro-"):
        # Recording drops a function key on Rust. A printable prefix
        # retains both keys. The unbound x must be consumed as well.
        other = replace(
            case, steps=("qa", "Q", "x", "q0@a"), flags=(*case.flags[:-1], case.flags[-1].replace("F12", "Q"))
        )
        assert left[1] == [original[1:], original] and right[1] == [original, original]
        assert right == play(red, True, name, other)
        assert right[0][8][1] == ([5, 0] if name == "macro-bound" else [4, 0])
        return True
    if name == "paste":
        # A Normal paste cancels the pending shortcut. Compare each
        # editor to its own unprefixed paste and check both file versions.
        assert left[1] == [b"a!bcdef\n123456\nuvwxyz\n", original]
        assert right[1] == [b"abc!def\n1foo23456\nuvwxyz\n", b"abcdef\n1foo23456\nuvwxyz\n"]
        for exe, ref, (frames, saves) in ((red, True, left), (BINARY, False, right)):
            other = replace(case, steps=(case.steps[0], *case.steps[2:]))
            assert (frames[:3] + frames[4:], saves) == play(exe, ref, name, other)
        return True
    if name in ("insert", "insert-motion-typed"):
        typed = name == "insert-motion-typed"
        moved = 6 if typed else 5
        saved = b"abcdef\n1X2!3456\nuvwxyz\n" if typed else b"abcdef\n12!3456\nuvwxyz\n"
        assert left[1] == [saved, original]
        assert right[1] == [saved, b"abcdef\n1X23456\nuvwxyz\n" if typed else original]
        # The ordinary nested binding splits the undo step in both editors.
        # Check the cursor itself and the separately rendered position.
        other = replace(case, flags=(*case.flags[:-1], 'keys.insert.F12.x="MoveRight"'))
        alternate, files = play(red, True, name, other)
        assert files == right[1]
        for i, (expected, actual) in enumerate(zip(alternate, right[0], strict=True)):
            if i == moved - 1:  # Ordinary prefixes are named. Explicit waits have no label.
                assert left[0][i] == actual
            elif i == moved:
                x = 7 if typed else 6
                # The ordinary Rust prefix label is still on its old footer
                # while the cursor has moved. Check it independently.
                assert expected[0][-1] == alternate[i - 1][0][-1]
                assert expected[0][-1][0].strip() == "F12"
                assert left[0][i][0][:-1] == expected[0][:-1]
                assert left[0][i][1:] == expected[1:]
                assert expected[1] == actual[1] == [x, 1]
                assert expected[0][-2][0].strip().endswith(f"2:{x-4}")
                assert actual[0][-2][0].strip().endswith(f"2:{x-3}")
                assert expected[0][:-2] == actual[0][:-2] and left[0][i][0][-1] == actual[0][-1]
                assert expected[2] == actual[2]
            else:
                assert expected == actual, (name, i)
        return True
    return False


def compare(red, names, strict):
    exact = controlled = equal_saves = other_saves = failed = 0
    for name in names:
        case = CASES[name]
        left = play(red, True, name, case)
        right = play(BINARY, False, name, case)
        separate = left != right and not strict and control(red, name, case, left, right)
        for kind, rows in (
            ("frame", zip(left[0], right[0], strict=True)),
            ("save", zip(left[1], right[1], strict=True)),
        ):
            for i, (a, b) in enumerate(rows):
                if a == b:
                    if kind == "frame":
                        exact += 1
                    else:
                        equal_saves += 1
                elif separate:
                    if kind == "frame":
                        controlled += 1
                    else:
                        other_saves += 1
                else:
                    print(name, kind, i, (a[1], b[1]) if kind == "frame" else (a, b))
                    failed += 1
    print(
        f"{len(names)} histories, {exact} direct frames, {controlled} control frames, "
        f"{equal_saves} direct saves, {other_saves} control saves per editor, {failed} unresolved."
    )
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="report all raw differences")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
