"""Compare temporary BufferText labels without changing the saved file or undo."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import Case, trial
from welcome import BINARY

SOURCE = "abcdef\n123456\nuvwxyz\n"
BASE = "bold=true,italic=false"
RED = "fg={Rgb={r=255,g=0,b=0}}"
BLUE = "bg={Rgb={r=0,g=0,b=255}}"


def label(x, y, text, style=BASE):
    body = json.dumps(text, ensure_ascii=False)
    return f"{{BufferText={{x={x},y={y},text={body},style={{{style}}}}}}}"


def actions(*parts):
    return "[" + ",".join(parts) + "]"


BADGE = label(11, 2, "Badge")
CASES = {
    "single": BADGE,
    "stack": actions(BADGE, label(14, 2, "😄", BASE + "," + RED)),
    "repeat": actions("2", BADGE),
    "move": actions(BADGE, '"MoveDown"'),
    "notice": actions('{Print="note"}', BADGE),
    "refresh": actions(BADGE, '"Refresh"'),
    "caret": label(4, 0, "Badge"),
    "blank": label(4, 2, ""),
    "bottom": label(10, 18, "Last"),
    "status": label(20, 17, "Status"),
    "past-right": label(96, 2, "Outside"),
    "past-bottom": label(5, 19, "Outside"),
    "negative-y": label(5, -1, "Outside"),
    "left": label(-1, 1, "Ready"),
    "left-empty": label(-20, 1, "Ready"),
    "right": label(94, 1, "cutoff"),
    "clip-wide": label(94, 1, "A💡"),
    "clip-all": label(95, 1, "💡"),
    "fit-wide": label(92, 1, "xx💡"),
    "origin-short": label(0, 2, "abc"),
    "origin": label(0, 2, "Ready"),
    "first": label(1, 2, "Ready"),
    "accent": label(1, 2, "Ré💡ué"),
    "after-motion": actions('"MoveDown"', BADGE),
    "after-blocked-motion": actions('"MoveLeft"', BADGE),
    "after-wrap": actions('"ToggleWrap"', BADGE),
    "around-motion": actions(BADGE, '"MoveDown"', label(23, 2, "Later")),
    "no-style": '{BufferText={x=2,y=1,text="bad"}}',
    "missing": '{BufferText={text="bad",style={bold=true,italic=true}}}',
    "invalid": '{BufferText="bad"}',
}

for name, text in (
    ("accented", "café"), ("combining", "e\u0301"), ("accent-alone", "\u0301"),
    ("wide", "é👋x e\u0301測"), ("family", "👨‍👩‍👧‍👦"), ("worker", "👩‍💻"),
    ("skin", "👋🏻"), ("flag", "🇨🇦"), ("controls", "a\tb\r\nc"), ("blank-space", "  "),
    ("soft", "a\u00adb"), ("nul", "a\0b"), ("cjk", "👋漢字例"), ("quotes", '"字!"'),
    ("arrows", "⋅→↪"), ("separated", "a\0\u0301b"),
):
    CASES[name] = label(11, 2, text)

for name, style in (
    ("ink", BASE + "," + RED), ("paper", BASE + "," + BLUE),
    ("both", BASE + "," + RED + "," + BLUE), ("italic", "bold=false,italic=true"),
    ("underline", BASE + ",underline=true"), ("all", "bold=true,italic=true,underline=true," + RED + "," + BLUE),
    ("alpha", BASE + ",fg={Rgba={r=9,g=17,b=255,a=178}}"),
    ("alpha-paper", BASE + ",bg={Rgba={r=205,g=150,b=122,a=128}}"),
    ("alpha-zero", BASE + ",bg={Rgba={r=205,g=150,b=122,a=0}}"),
    ("alpha-both", BASE + ",fg={Rgba={r=205,g=150,b=122,a=128}}," + BLUE),
    ("invalid-red", BASE + ",fg={Rgb={r=257,g=124,b=53}}"),
    ("invalid-flag", BASE + ',underline="true"'), ("invalid-color", BASE + ',fg="red"'),
    ("missing-flag", "bold=true"), ("extra", BASE + ",other=0"),
):
    CASES[name] = label(11, 2, "Badge", style)

# Split a label into adjacent spans that fit independently. For action
# lists, submit all paint before the action which can force a redraw.
CONTROLS = {
    "origin": actions(label(0, 2, "Rea"), label(3, 2, "dy")),
    "first": actions(label(1, 2, "Rea"), label(4, 2, "dy")),
    "accent": actions(label(1, 2, "Ré"), label(3, 2, "💡ué")),
    "after-motion": CASES["move"],
    "after-blocked-motion": actions(BADGE, '"MoveLeft"'),
    "after-wrap": actions(BADGE, '"ToggleWrap"'),
    "around-motion": actions(BADGE, label(23, 2, "Later"), '"MoveDown"'),
}


def run(exe, reference, name, action):
    flags = ("clipboard.enabled=false", "completion.auto_trigger=false", "keys.normal.F12=" + action)
    case = Case(("<F12>", "l", "i!\x1b"), "", SOURCE, flags=flags)
    views, events, disk = trial(exe, reference, name, case)
    assert not events and disk[1] == SOURCE.encode()
    assert disk[0].count(b"!") == 1 and disk[0].replace(b"!", b"") == disk[1]
    return views, disk


def compare(red, names, strict):
    frames = separate = saved = failed = 0
    for name in names:
        original, old = run(red, True, name, CASES[name])
        actual, new = run(BINARY, False, name, CASES[name])
        assert old == new, (name, old, new)
        saved += len(new)
        if not strict and name in CONTROLS and original != actual:
            control, files = run(red, True, name, CONTROLS[name])
            assert files == new and control == actual, name
        else:
            control = original
        for i, (before, after, expected) in enumerate(zip(original, actual, control, strict=True)):
            if before == after:
                frames += 1
            elif expected == after:
                assert i in (1, 2) and before[1:] == after[1:], (name, i)
                assert before[0][:2] + before[0][3:] == after[0][:2] + after[0][3:], (name, i)
                separate += 1
            else:
                print(name, i, before[0][2][0].strip(), after[0][2][0].strip())
                failed += 1
    print(f"{len(names)} histories, {frames} direct frames, {separate} control frames, "
          f"{saved} saves per editor, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="report raw differences")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
