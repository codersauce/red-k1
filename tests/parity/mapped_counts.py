"""Run counted custom keys through both owners, type one ! and verify save and undo."""

import argparse
import json
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import Case, trial
from welcome import BINARY

CASES = {}
TEXT = "  alpha beta gamma\n  1234567890\n  third and last\none\ntwo\nthree\nfour\n"
LONG = ("1234567890" * 16 + "\n") * 5
PANES = ":vsplit\r:split\rjll"
THEME = "nord.json"


def add(name, action, *, start="jll", source=TEXT, nested=False, counts=("", "2")):
    value = action if action.startswith(("[", "{")) else json.dumps(action)
    key = "F12.l" if nested else "F12"
    flags = ("clipboard.enabled=false", "wrap=false", "completion.auto_trigger=false",
             "scrolloff=0", f"keys.normal.{key}={value}")
    for count in counts:
        steps = (start, count, "<F12>", "l" if nested else "", "i!\x1b")
        CASES[name + (f"-{count}" if count else "")] = Case(steps, "", source, flags=flags)


for action in ("SplitVertical", "SplitHorizontal"):
    add(action, action, counts=("", "2", "3"))
for action in ("NextWindow", "PreviousWindow", "MoveWindowLeft", "MoveWindowUp", "MoveWindowRight",
               "MoveWindowDown", "TogglePaneZoom", "BalanceWindows", "MaximizeWindow", "ExitPaneResizeMode"):
    add(action, action, start=PANES, counts=("", "2", "3"))
for direction in ("Left", "Right", "Up", "Down"):
    divider = f"{{MovePaneDivider{direction}=2}}"
    add("inactive-" + direction, divider, start=PANES, counts=("", "2", "3"))
    add("active-" + direction, '["EnterPaneResizeMode",' + divider + ',"ExitPaneResizeMode"]', start=PANES)
for direction in ("Right", "Up"):
    add("grow-" + direction, f"{{ResizeWindow{direction}=2}}", start=PANES, counts=("", "2", "3"))

for action in ("Save", "ForceSave", "SaveAll", "ForceSaveAll", "Refresh", "MoveRight", "MoveLeft",
               "MoveUp", "MoveDown", "MoveToViewportMiddle", "DeleteCurrentLine", "Undo", "Redo"):
    add(action, action)
for action in ("set wrap", "set number", "set relativenumber"):
    add(action.replace(" ", "-"), f'{{Command="{action}"}}')
for action in ("Print", "PrintWarning"):
    for tag, text in (("plain", "plain test"), ("unicode", "雪の月")):
        add(f"{action}-{tag}", f'{{{action}="{text}"}}')
for tag, params in (
    ("begin", 'token="Indexing 雪",value={kind="begin",title="Build",message="Reading"}'),
    ("number", 'token=7,value="opaque"'),
    ("digits", 'token="7",value={kind="report",percentage=25}'),
    ("end", 'token="Done",value={kind="end",message="result"}'),
    ("empty", 'token="",value=false'),
):
    add(f"progress-{tag}", "{ShowProgress={" + params + "}}")
for action in ("SetTheme", "PreviewTheme"):
    for theme in (THEME, "missing-test"):
        add(f"{action}-{theme}", f'{{{action}="{theme}"}}')
for key, action in (("relative", "{SetRelativeLineNumbers=true}"), ("wrap", "{SetWrap=true}"),
                    ("toggle", "ToggleWrap")):
    add(key, action, source=LONG)
for key, action in (("percent", "{MoveToFilePercent=25}"), ("line", "{GoToLine=2}"),
                    ("change", "{ChangeToLineEnd=2}"), ("motions", '["MoveDown","MoveRight"]'),
                    ("toggle-first", '["ToggleWrap","MoveRight"]'), ("toggle-last", '["MoveRight","ToggleWrap"]'),
                    ("repeat", '[2,"MoveRight"]')):
    add(key, action)
for action in ("NextWindow", "MoveRight", "ToggleWrap", "Refresh"):
    add("prefix-" + action, action, nested=True)


def run(exe, reference, name):
    case = CASES[name]

    def settings(path):
        config = path.parent / "cfg" / ("red" if reference else "red-k1") / "config.toml"
        if name.startswith("SetTheme-" + THEME):
            assert tomllib.loads(config.read_text()) == {"theme": THEME}
        else:
            assert not config.exists(), (name, config)

    frames, events, files = trial(exe, reference, name, case, inspect=settings)
    assert not events, (name, events)
    assert files[0].count(b"!") == 1 and b"!" not in files[1], (name, files)
    return frames, files


def compare(red, names):
    screens = writes = failed = 0
    for name in names:
        left, disk = run(red, True, name)
        right, saved = run(BINARY, False, name)
        assert disk == saved, (name, disk, saved)
        writes += len(saved)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            if a == b:
                screens += 1
            else:
                changed = [n for n, (x, y) in enumerate(zip(a[0], b[0], strict=True)) if x != y]
                print(name, i, changed, a[1], b[1])
                failed += 1
    print(f"{len(names)} histories, {screens} exact frames, {writes} saves per editor, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES)))
