"""Compare the user-visible register contents and history after a bound action."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from mapped_files import ESC, F6
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch


INITIAL = "abc def\nsecond line\nthird word\nlast\n"
CASES = {}
for action in ("YankCurrentLine", "DeleteCurrentLine", "ChangeCurrentLine", "DeleteCharAtCursorPos",
               "YankCurrentLines", "ChangeCurrentLines", "DeleteCurrentLines",
               "YankToLineEnd", "DeleteToLineEnd", "ChangeToLineEnd", "DeletePreviousChars", "ChangeCharsAtCursor"):
    binding = f"{{{action}=2}}" if action.endswith(("Lines", "End", "Chars", "Cursor")) else f'"{action}"'
    CASES[action] = ("normal", binding, "3l", "X" if action.startswith("Change") else "")
for mode, select in (("visual", "vl"), ("visual_line", "Vj"), ("visual_block", "\x16jl")):
    for action in ("Delete", "Yank", "ChangeSelection", "Paste", "PasteBefore"):
        CASES[f"{mode}-{action}"] = (mode, f'"{action}"', select, "X" if action == "ChangeSelection" else "")


def run(binary, reference, home, name):
    mode, action, setup, text = CASES[name]
    flags = ["formatting.on_save=false", "key_hints.enabled=false", "completion.auto_trigger=false",
             "clipboard.enabled=false", f"keys.{mode}.F6={action}"]
    path = home / "work.txt"
    frames, saves = [], []
    with first_launch(binary, reference, home=home, name="sentinel", startup_args=[path.name],
                      prepare=lambda *_: path.write_text(INITIAL), options=flags) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def capture(keys):
            ed.send(keys, frame=False)
            if F6 in keys:
                if "Yank" not in action:
                    ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
                ed.wait(lambda: "NORMAL" in ed.lines.get(ed.rows - 1, ""))
            elif keys == ":registers\r":
                ed.wait(lambda: ed.lines.get(ed.rows, "").startswith('": '))
            elif keys == ":undotree\r":
                ed.sees("Undo tree")
            settle(ed, 0.12)
            frames.append((*grid(ed), styled_cells(ed)))

        # Give the numbered, small-delete and yank registers distinct
        # contents. A named editor action writes only the default slot.
        capture("Gxdduuggyiwj0")
        capture(":registers\r")
        assert ed.lines[ed.rows] == '": abc  -: l  0: abc  1: ast', ed.lines[ed.rows]
        capture(setup + F6 + text + ESC)
        capture(":registers\r")
        capture(":undotree\r")
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Undo tree" not in ed.screen)
        assert path.read_text() == INITIAL
        for keys in ("", "u", "\x12"):
            if keys:
                capture(keys)
            ed.send(":w!\r")
            ed.saved(path)
            saves.append(path.read_bytes())
    return frames, saves


def compare(red, names):
    grids = writes = errors = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-registers-", dir="/tmp") as td:
            root = Path(td).resolve()
            before, original = run(red, True, root / "rust", name)
            after, actual = run(BINARY, False, root / "k1", name)
            for i, (a, b) in enumerate(zip(before, after, strict=True)):
                if diff := difference(a, b):
                    print(name, i, diff)
                    errors += 1
                grids += 1
            for i, (a, b) in enumerate(zip(original, actual, strict=True)):
                if a != b:
                    print(name, "save", i, a, b)
                    errors += 1
                writes += 1
    print(f"{len(names)} histories, {grids} styled screens, {writes} saves, {errors} differences.")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
