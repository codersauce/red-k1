"""Verify link routes after pane changes, navigation and unsaved Markdown edits."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from links import BINARY, W, first_launch
from terminal_views import difference, grid, send_step, styled_cells


ESC, BACK, FORWARD = "\x1b", "\x0f", "\t"
LEFT, RIGHT, NEXT, OPEN = (W + key for key in "hlwx")
SOURCE = "[read](b.md)\n[replace](c.md)\n"
SAME = "[one](#one)\n[two](#two)\n# one\n# two\n"
WRAPPED = "word " * 28 + "[read](target.txt:2) " + "tail " * 24 + "\n"
FILES = {"a2.md": SAME, "b.md": "[next](c.md)\n", "c.md": "# End\n\nlast\n",
         "target.txt": "first\nsecond\nthird\n"}

# A checkpoint requires the active file, source position, pane number
# and optional destination. All steps compare the whole styled frame.
CASES = {
    "nested": (SOURCE, [
        (OPEN, "a.md", "1:1 [1/2]", 2), NEXT, (OPEN, "b.md", "1:1 [2/3]", 3), LEFT, "gx",
        (NEXT, "b.md", "1:1 [2/3]", 3), LEFT, "j", ("gx", "a.md", "2:1 [1/3]", 2),
        (NEXT, "c.md", "1:1 [2/3]"), (NEXT, "c.md", "1:1 [3/3]"),
        (NEXT, "a.md", "2:1 [1/3]", 2), (W + "o", "a.md", "2:1"),
    ]),
    "independent": (SAME, [
        ":vsplit\r", "j", (OPEN, "a.md", "2:1 [2/3]", 3), LEFT,
        (OPEN, "a.md", "1:1 [1/4]", 2), (NEXT, "a.md", "3:1 [2/4]"),
        (NEXT, "a.md", "2:1 [3/4]", 4), (NEXT, "a.md", "4:1 [4/4]"),
        (NEXT, "a.md", "1:1 [1/4]", 2), "j", "gx", (NEXT, "a.md", "4:1 [2/4]"),
        (NEXT, "a.md", "2:1 [3/4]", 4), (NEXT, "a.md", "4:1 [4/4]"),
    ]),
    "reindex": ("unused\n", [
        ":vsplit a2.md\r", (OPEN, "a2.md", "1:1 [2/3]", 3), LEFT, ":bd\r",
        (RIGHT, "a2.md", "1:1 [2/3]", 3), "gx", (W + "c", "a2.md", "3:1 [2/2]"),
    ]),
    "close-source": (SAME, [OPEN, (W + "c", "a.md", "3:1"), W + "p", "gg", ("gx", "a.md", "3:1")]),
    "unsaved": (SOURCE, [
        OPEN, NEXT, "gg", "I# Now ", ESC, LEFT, "gx", (RIGHT, "b.md [+]", "1:6 [2/2]"),
        "gg", "A!", ESC, "u", LEFT, "j", "gx", (RIGHT, "c.md", "1:1 [2/2]"),
        (BACK, "b.md [+]", "1:6 [2/2]"), ("u", "b.md", "1:1 [2/2]"),
    ]),
    "heading": ("[open](b.md#new)\n[read](b.md)\n", [
        "j", OPEN, NEXT, "o", "# New", ESC, "gg", LEFT, "gg", "gx",
        (RIGHT, "b.md [+]", "2:1 [2/2]"), ("u", "b.md", "1:1 [2/2]"),
        LEFT, ("gx", "a.md", "1:1 [1/2]", 2),
    ]),
    "manual": (SOURCE, [
        OPEN, NEXT, "iX", ESC, (":e c.md\r", "c.md", "1:1 [2/2]"), LEFT,
        ("gx", "a.md", "1:1 [1/2]", 2), (RIGHT, "b.md [+]", "1:1 [2/2]"), "u",
        LEFT, (":e c.md\r", "c.md", "1:1 [1/2]"), RIGHT, "gg", ("gx", "c.md", "1:1 [2/2]"),
    ]),
    "local": (SAME, [
        OPEN, RIGHT, "G", LEFT, "j", "gx", (RIGHT, "a.md", "4:1 [2/2]"),
        (BACK, "a.md", "3:1 [2/2]"), (LEFT, "a.md", "2:1 [1/2]", 2),
    ]),
    "table": ("| Go | Test |\n|----|-----|\n| [read][file] | check |\n\n[file]: b.md\n", [
        "2j3l", (OPEN, "a.md", "3:4 [1/2]", 2), NEXT, NEXT, "gx",
        (NEXT, "b.md", "1:1 [2/2]"), ("gx", "c.md", "1:1 [2/2]"), (NEXT, "a.md", "3:4 [1/2]", 2),
    ]),
    "table-heading": ("| A | B |\n|---|---|\n| [jump](#end) | etc |\n\n# End\n", [
        "2j3l", OPEN, (RIGHT, "a.md", "5:1 [2/2]"), LEFT,
        ("gx", "a.md", "3:4 [1/2]", 2), (W + "o", "a.md", "3:4"),
    ]),
    "wrap": (WRAPPED, [
        ("141l", "a.md", "1:142"), ("gx", "target.txt", "2:1"), (BACK, "a.md", "1:142"),
        ("gj", "a.md", "1:249"), ("gk", "a.md", "1:142"), "gx", BACK,
        (FORWARD, "target.txt", "2:1"), (BACK, "a.md", "1:142"), ("gx", "target.txt", "2:1"),
    ]),
    "history": (SOURCE, [
        "gx", "gx", BACK, (BACK, "a.md", "1:1"), FORWARD, (FORWARD, "c.md", "1:1"),
        (BACK, "b.md", "1:1"), (BACK, "a.md", "1:1"),
    ]),
}


def at(ed, name, position, destination=None):
    status = ed.lines.get(ed.rows - 1, "")
    suffix = f"[links → {destination}]" if destination else None
    return (name in status and ("[+]" in status) == ("[+]" in name)
            and status.endswith(" " + position)
            and (suffix in status if suffix else "[links →" not in status))


def run(exe, rust, home, name):
    source, steps = CASES[name]
    frames = []
    with first_launch(exe, rust, name="a.md", home=home, content=source,
                      options=["key_hints.enabled=false", "markdown_images=off"]) as (ed, _):
        for filename, text in FILES.items():
            (home / filename).write_text(text)
        ed.send("q", frame=False)
        ed.wait(lambda: at(ed, "a.md", "1:1") and "WELCOME TO RED" not in ed.screen)
        for i, step in enumerate(steps):
            keys, *expected = step if isinstance(step, tuple) else (step,)
            send_step(ed, keys)
            if expected:
                ed.wait(lambda: at(ed, *expected))
            if keys == ESC:
                ed.wait(lambda: "NORMAL" in ed.lines[ed.rows - 1])
            if name == "heading" and i == len(steps) - 1:
                ed.sees("Markdown heading not found: #new")
            settle(ed, .15)
            if expected:
                assert at(ed, *expected), (name, i, ed.lines[ed.rows - 1])
            frames.append((*grid(ed), styled_cells(ed)))
        for filename, text in {"a.md": source, **FILES}.items():
            assert (home / filename).read_bytes() == text.encode(), (name, filename)
    return frames


def compare(red, names):
    total = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-route-") as tmp:
            root = Path(tmp).resolve() / "work"
            old = run(red, True, root, name)
            root.rename(root.with_name("red"))
            new = run(BINARY, False, root, name)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                assert not (diff := difference(a, b)), (name, i, diff)
                total += 1
    print(f"{len(names)} link routes matched across {total} styled grids and {len(names) * 5} files per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES)
