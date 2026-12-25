"""Exercise default, inherited and overridden bindings in the three Visual modes."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapped_files import ESC, F6
from vim_objects import compare


SOURCE = "one two 11\nAND next\nlast 🎈 row\n"
MODES = {"visual": "v", "visual_line": "V", "visual_block": "\x16"}
CASES = {}
OPTIONS = {}
# Older releases keep the selection on Ctrl-C. Check those original
# bytes and compare the new behavior with a separate Escape run.
STOP_CONTROLS = {}
KEYS = {
    "substitute": "s", "whole-line": "S", "end": "C", "backwards": "X", "copy": "Y",
    "record": "q", "play": "@", "mark": "m", "viewport": "z", "diagnostics": "D",
    "hover": "K", "character": "v", "line": "V", "block": "\x16", "stop": "\x03",
    "panes": "\x17", "find-files": "\x10", "previous": "\x7f", "forward": "/", "reverse": "?",
    "join-one": "J",
}

for mode, start in MODES.items():
    selection = "l" + start + "l"
    for label, key in KEYS.items():
        CASES[f"{mode}-{label}"] = (SOURCE, [selection, key, "x"])
    original = SOURCE.split("\n", 1)[1] if mode == "visual_line" else SOURCE[:1] + SOURCE[3:]
    STOP_CONTROLS[f"{mode}-stop"] = original.encode(), (SOURCE, [selection, ESC, "x"])
    if mode != "visual_block":
        CASES[f"{mode}-append"] = (SOURCE, ["l" + start + "l", "A", "x"])
    for pre, selection in (("forward", "l" + start + "j"), ("reverse", "j2l" + start + "hk")):
        CASES[f"{mode}-insert-{pre}"] = (SOURCE, [selection, "I", "Z", ESC])
    for key in ("s", "q", "v", "m", "X"):
        CASES[f"{mode}-count-{key}"] = (SOURCE, [start, "2", key, "l", "x"])
    for label, binding, key in (
        ("normal-motion", ['keys.normal.Q="MoveDown"'], "Q"),
        ("normal-actions", ['keys.normal.Q=["MoveDown","MoveRight"]'], "Q"),
        ("normal-mixed", ['keys.normal.Q=["MoveDown","Delete"]'], "Q"),
        ("normal-edit", ['keys.normal.l="DeleteCharAtCursorPos"'], "l"),
        ("visual-motion", ['keys.visual.Q="MoveDown"'], "Q"),
        ("visual-wins", ['keys.visual.Q="MoveDown"', 'keys.normal.Q="MoveRight"'], "Q"),
        ("mode-wins", ['keys.visual.Q="MoveDown"', f'keys.{mode}.Q="MoveRight"'], "Q"),
        ("visual-overrides", [f'keys.{mode}.s="MoveDown"'], "s"),
        ("function", ['keys.normal.F6="MoveDown"'], F6),
        ("nested", ['keys.normal.Q.a="MoveDown"', 'keys.normal.Q.b="DeleteCurrentLine"'], "Qa"),
        ("blocked", ['keys.normal.Q.a="MoveDown"', 'keys.normal.Q.b="DeleteCurrentLine"'], "Qb"),
        ("nested-visual", ['keys.normal.Q.a="MoveDown"', 'keys.visual.Q.a="MoveRight"'], "Qa"),
        ("prefix", ['keys.normal.g.Q="MoveDown"'], "gQ"),
        ("fallback", ['keys.normal.Q.a="MoveDown"', 'keys.visual.Q.b="MoveRight"'], "Qa"),
        ("nested-shadow", ['keys.normal.Q.a="MoveDown"', 'keys.visual.Q.b="MoveRight"'], "Qb"),
        ("visual-repeat", ['keys.visual.Q=[2,"MoveRight"]'], "Q"),
        ("inherited-repeat", ['keys.normal.Q=[2,"MoveRight"]'], "Q"),
        ("two-moves", ['keys.normal.Q=[2,["MoveDown","MoveRight"]]'], "Q"),
        ("normal-shadow", ['keys.normal.s="Delete"', 'keys.visual.s="MoveDown"'], "s"),
        ("mixed-shadow", ['keys.normal.l=["MoveDown","Delete"]'], "l"),
        ("partial", ['keys.normal.g.Q="Delete"'], "gQ"),
    ):
        if label == "mode-wins" and mode == "visual":
            continue
        name = mode + "-" + label
        CASES[name] = (SOURCE, [start, key, "x"])
        OPTIONS[name] = {"overrides": binding}
for label, key in (("backspace", "\x7f"), ("unbound", "Q"), ("hash", "#"), ("double-quote", '"')):
    CASES["normal-" + label] = (SOURCE, ["l", "2", key, "l", "x"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare Ctrl-C directly without Escape controls")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, cases=CASES, launch=lambda name: OPTIONS.get(name, {}),
            controls=None if args.strict else STOP_CONTROLS)
