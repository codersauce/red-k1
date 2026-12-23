"""Compare the applied inline dialog, shortcuts, pointer and follow-up actions."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from inline_review import prepare
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch


def click(x, y):
    return f"\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m"


CASES = {
    "escape": ["\x1b"], "enter": ["\r"], "keep": ["k"], "undo": ["u"],
    "view": ["v", "\x1b"], "refine": ["r"], "pin": ["p"], "restore": ["s"],
    "menu": ["\x1bOP", "j", "\x1b"], "ignored": ["x", "q"], "agent-unavailable": ["A"],
    "click-pin": [click(31, 8)], "click-view": [click(17, 8)], "click-undo": [click(52, 8)],
    "click-help": [click(64, 8)], "click-above": [click(23, 2)], "click-body": [click(36, 7)],
    "click-close": [click(3, 8)], "tab": ["\t", "\x1b"], "menu-action": ["\x1bOP", "\r"],
    "refine-edit": ["r", "much better", "\x1b", "d"], "undo-redo": ["u", "\x12"],
}


def run(exe, reference, root, steps):
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    with first_launch(exe, reference, options=options, home=root, name="sample.txt",
                      content="red\n", prepare=prepare) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        ed.send(" ireplace the color line\r", frame=False)
        ed.sees("Applied to buffer (unsaved)")
        frames = []
        for step in [None, *steps]:
            if step is not None:
                ed.send(step, frame=False)
            settle(ed, 0.18)
            frames.append((*grid(ed), styled_cells(ed)))
            assert (root / "sample.txt").read_bytes() == b"red\n"
        events = (root / "provider.events").read_text().splitlines()
        assert sum(json.loads(row).get("method") == "turn/start" for row in events) == 1
        return frames


def compare(red, names):
    total = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rkpost", suffix="xx", dir="/tmp") as folder:
            root = Path(folder).resolve() / "work"
            old = run(red, True, root, CASES[name])
            root.rename(root.with_name("reference"))
            new = run(BINARY, False, root, CASES[name])
            for i, (left, right) in enumerate(zip(old, new, strict=True)):
                assert left == right, (name, i, difference(left, right))
                total += 1
    print(f"{total} styled applied-edit screens matched across {len(names)} cases. One turn each, no writes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
