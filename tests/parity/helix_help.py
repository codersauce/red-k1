"""Check the actions reached by following Helix and Vim shortcut help."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from sample_comments import KEYS, TEXT, sample
from shortcut_help import HELP
from welcome import BINARY, first_launch

CASES = {
    "sample": ("helix", "sample"),
    "sample-vim": ("vim", "sample"),
    "invoke-sample": ("helix", "invoke"),
    "explore": ("helix", "explore"),
    "explore-vim": ("vim", "explore"),
}


def run(exe, reference, case):
    model, operation = CASES[case]
    helix = model == "helix"
    options = [f"editing_model={model}", "key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, options=options, name="main.rs", content=TEXT.decode()) as (ed, cfg):
        path = cfg.parents[1] / "main.rs"

        def save(expected):
            before = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.frames > before and "written" in ed.lines.get(ed.rows, ""))
            ed.saved(path)
            assert path.read_bytes() == expected

        ed.send("q", frame=False)
        ed.sees("NOR")
        if operation == "explore":
            ed.send(" oe" if helix else " ee", frame=False)
            ed.sees("opens keyboard shortcuts")
            key = "o" if helix and not reference else "e"
            assert f"Space {key} ? opens keyboard shortcuts" in ed.lines[ed.rows]
            ed.send(" " + key, frame=False)
            if reference and helix:
                ed.sees("NORMAL")
                settle(ed, 0.18)
                ed.send("?", frame=False)
                ed.sees("Neo-tree keys")
            else:
                ed.send("?", frame=False)
                ed.sees("Keyboard shortcuts")
                close, = (s for s in ed.screen.splitlines() if f"Space {key} q" in s)
                assert "Close" in close
                ed.send(HELP, frame=False)
                ed.wait(lambda: "Keyboard shortcuts" not in ed.screen)
                ed.send(f" {key}q", frame=False)
                ed.sees("Code explore off.")
            return key, 0

        ed.send(HELP, frame=False)
        ed.sees("Keyboard shortcuts")
        ed.send("/sample", frame=False)
        ed.sees("sample▏")
        label, = (s for s in ed.screen.splitlines() if "› Space " in s and "Add sample inline comment" in s)
        shown = label.split("› ", 1)[1].split("  ", 1)[0]
        assert shown == ("Space V" if helix and not reference else "Space C")
        if operation == "invoke":
            ed.send("\r\r", frame=False)
        else:
            ed.send(HELP, frame=False)
            ed.wait(lambda: "Keyboard shortcuts" not in ed.screen)
            ed.send(KEYS[shown], frame=False)
        if operation == "sample" and reference and helix:
            ed.sees("/* f */n run()")
            save(b"/* f */n run() {}\nsecond\n")
            ed.send("u", frame=False)
            ed.sees("fn run() {}")
            save(TEXT)
            return shown, 2
        ed.sees("sample comment · line 1")
        sample(ed.screen.splitlines())
        save(TEXT)
        return shown, 1


def compare(red, cases):
    saves = corrected = 0
    for case in cases:
        old, first = run(red, True, case)
        new, second = run(BINARY, False, case)
        saves += first + second
        corrected += int(old != new)
    print(f"{len(cases)} help workflows, {corrected} corrected bindings, {saves} checked saves across both editors.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
