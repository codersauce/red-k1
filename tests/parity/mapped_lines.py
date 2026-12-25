"""Compare explicit comment and paragraph ranges with the operator and Visual paths."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapped_edits import F6, bounds
from vim_objects import ESC, compare

TEXT = "alpha beta gamma delta\n  epsilon zeta eta theta\n  third long word follows\nlast line goes here\n"
MARKED = "// alpha beta gamma delta\n// epsilon zeta eta theta\n// third long word follows\nlast line goes here\n"
CASES = {}
OPTIONS = {}
UNCHANGED = set()


def add(
    name, source, binding, before="", mode="normal", *, changed=True, ext="rs", flags=(), expected=None, after=()
):
    steps = [before] if before else []
    keys = [*steps, F6, *after, (ESC, "NORMAL")]
    target = binding if binding.startswith(('"', "[")) else "{" + binding + "}"
    CASES[name] = (source, keys) if expected is None else (source, keys, expected)
    OPTIONS[name] = dict(
        filename="topic." + ext,
        overrides=["commenting.text_width=13", f"keys.{mode}.F6={target}", *flags],
        wait_for_edit=changed,
    )
    if not changed:
        UNCHANGED.add(name)


for name, start, end, changed in (
    ("first", (0, 0), (0, 1), True),
    ("one", (1, 6), (1, 8), True),
    ("empty-span", (2, 4), (2, 4), True),
    ("empty-last", (2, 0), (3, 0), True),
    ("exclusive", (0, 3), (2, 0), True),
    ("inclusive", (0, 3), (2, 1), True),
    ("tail", (3, 0), (4, 0), True),
    ("reverse", (2, 3), (0, 1), False),
    ("same-reverse", (1, 6), (1, 2), True),
    ("past", (0, 1), (20, 0), True),
    ("outside", (30, 0), (40, 0), True),
):
    spec = bounds(start, end)
    for op in ("ToggleCommentRange", "FormatTextRange"):
        add(f"{op}-{name}", TEXT, f"{op}={spec}", "jll", changed=changed)

for n in [0, 1, 2, 4, 65535]:
    for count in ["", "2"]:
        add(f"lines-{n}-{count or 'base'}", TEXT, f"ToggleCommentLines={n}", "j" + count)
for mode, start in [("visual", "vj"), ("visual_line", "Vj"), ("visual_block", "\x16jl")]:
    for op in ("ToggleCommentRange", "FormatTextRange"):
        add(f"{mode}-{op}", TEXT, f"{op}={bounds((1,2),(3,0))}", start, mode)
    add(f"{mode}-lines", TEXT, "ToggleCommentLines=2", start, mode)
for label, source, ext, flags in (
    ("bare", TEXT.rstrip("\n"), "rs", []),
    ("marked", MARKED, "rs", []),
    ("tabs", "\t// first word here\n\t// second word there\nthird\n", "rs", []),
    ("mixed", TEXT.replace("delta\n", "delta\r\n"), "py", []),
    ("crlf", TEXT.replace("\n", "\r\n"), "rs", []),
    ("wide", "// 漢字 東京 の 長い 言葉 と 雪\n// 🙂a é world again\n", "rs", []),
    ("custom", TEXT, "rs", ['commenting.languages.rs=";; %s"']),
    ("block", "/* alpha beta gamma delta */\n/* epsilon zeta eta theta */\n", "css", []),
    ("blank-middle", "alpha beta gamma delta\n\nsecond paragraph is here\n", "rs", []),
):
    for op in ("ToggleCommentRange", "FormatTextRange"):
        add(f"{op}-{label}", source, f"{op}={bounds((0,0),(3,0))}", ext=ext, flags=flags)
for label, mode, before in [("normal", "normal", ""), ("visual", "visual", "vj"), ("line", "visual_line", "Vj")]:
    add("blank-" + label, "\n   \n\n", "ToggleCommentLines=2", before, mode, changed=False)
    add("missing-" + label, TEXT, "ToggleCommentLines=2", before, mode, ext="txt", changed=False)
    add(
        "unclosed-" + label,
        "/* first line is open\nsecond goes here */\n",
        f"FormatTextRange={bounds((0,0),(1,1))}",
        before,
        mode,
        changed=False,
        ext="css",
    )


for label, mode, before in [
    ("visual", "visual", "vj"),
    ("line", "visual_line", "Vj"),
    ("block", "visual_block", "\x16jl"),
]:
    for op, action in [
        ("lines", "ToggleCommentLines=2"),
        ("range", f"ToggleCommentRange={bounds((0,0),(2,0))}"),
        ("selection", '"ToggleCommentSelection"'),
    ]:
        remaining = TEXT.split("\n", 2)[2] if label == "line" else None
        add(f"repeat-{label}-{op}", TEXT, action, before, mode, ext="txt", after=("x",), expected=remaining)
        add(f"space-{label}-{op}", "\n  \n\n", action, before, mode, changed=False)
        add(f"missing-{label}-{op}", TEXT, action, before, mode, ext="txt", changed=False)
    add(
        f"format-trailing-{label}",
        "alpha beta gamma delta\n\nthird\n",
        f"FormatTextRange={bounds((0,0),(2,0))}",
        before,
        mode,
    )
    add(
        f"format-blank-{label}",
        "alpha beta gamma delta\n\nthird\n",
        f"FormatTextRange={bounds((0,0),(1,3))}",
        before,
        mode,
    )
    add(f"format-selected-{label}", "alpha beta gamma delta\n\nthird\n", '"FormatSelection"', before, mode)

    add(
        f"sequence-{label}",
        TEXT,
        '["ToggleCommentSelection",{EnterMode="Normal"}]',
        before,
        mode,
        changed=False,
        ext="txt",
    )
    add(
        f"empty-sequence-{label}",
        "\n   \n\n",
        '[{ToggleCommentLines=2},{EnterMode="Normal"}]',
        before,
        mode,
        changed=False,
    )
    add(
        f"empty-range-syntax-{label}",
        TEXT,
        f"ToggleCommentRange={bounds((2,0),(0,0))}",
        before,
        mode,
        changed=False,
        ext="txt",
    )
    add(f"counted-{label}", TEXT, "ToggleCommentLines=1", before + "2", mode)
    add(f"shifted-{label}", MARKED, "ToggleCommentLines=3", before, mode)
    add(f"whole-{label}", MARKED, '"ToggleCommentSelection"', before, mode)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, UNCHANGED, launch=OPTIONS.__getitem__)
