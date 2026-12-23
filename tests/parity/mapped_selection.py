"""Apply named Vim selection commands and inspect the next edit and its undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mapped_input import ESC, F6, MODES, SOURCE, compare, run


ACTIONS = {
    "copy": "Yank",
    "cut": "Delete",
    "change": "ChangeSelection",
    "paste": "Paste",
    "before": "PasteBefore",
    "insert": "InsertBlock",
    "append": "AppendBlock",
}
CASES = {}


def add(name, mode, kind, setup, *, key=F6, follow=(), seed="0yiw", text=SOURCE, options=()):
    steps = [seed, "ggj0l"]
    if setup:
        steps.append(setup)
    steps.append(key)
    if mode == "insert" or (mode.startswith("visual") and kind in ("change", "insert")) or (
            mode == "visual_block" and kind == "append"):
        steps.append("Y")
    steps.extend(follow)
    steps.append(ESC)
    CASES[name] = (ACTIONS[kind], mode, text, steps, ["clipboard.enabled=false", *options])


for kind, action in ACTIONS.items():
    for mode, enter in MODES.items():
        add(f"direct-{kind}-{mode}", mode, kind, enter)
    for mode, enter in MODES.items():
        add(f"letter-{kind}-{mode}", mode, kind, enter, key="Q", options=[f"keys.{mode}.Q={action}"])
    for mode, enter in (("visual", "3lvhh"), ("visual_line", "jVk"), ("visual_block", "jl\x16hk")):
        add(f"reverse-{kind}-{mode}", mode, kind, enter)
    for mode, enter in (("visual", "vj"), ("visual_line", "Vj")):
        add(f"down-{kind}-{mode}", mode, kind, enter)


for kind in ("copy", "cut", "paste", "before"):
    for mode in ("visual", "visual_line", "visual_block"):
        add(f"register-{kind}-{mode}", mode, kind, MODES[mode], follow=(ESC, "Gp"))
        add(f"next-{kind}-{mode}", mode, kind, MODES[mode], follow=("x",))
        add(f"extend-{kind}-{mode}", mode, kind, MODES[mode], follow=("l", "d"))


for kind in ("paste", "before"):
    for mode, enter in MODES.items():
        add(f"line-source-{kind}-{mode}", mode, kind, enter, seed="yy")
        add(f"empty-{kind}-{mode}", mode, kind, enter, seed="0")
    for key, label in ((F6, "fn"), ("Q", "letter")):
        add(f"count-{kind}-{label}", "normal", kind, "3", key=key,
            options=[f"keys.normal.Q={ACTIONS[kind]}"])


for kind in ("copy", "cut", "paste", "before"):
    for mode, enter in (("visual", "3lvhh"), ("visual_line", "jVk"), ("visual_block", "jl\x16hk")):
        add(f"reverse-next-{kind}-{mode}", mode, kind, enter, follow=("x",))
        add(f"double-{kind}-{mode}", mode, kind, MODES[mode], follow=(F6,))
        add(f"unicode-{kind}-{mode}", mode, kind, MODES[mode],
            text="zero one\nπ字👋d e\nαbβc\n")
        for key, label in ((F6, "fn"), ("Q", "letter")):
            binding = f'["{ACTIONS[kind]}",{{EnterMode="Normal"}}]'
            add(f"leave-{label}-{kind}-{mode}", mode, kind, MODES[mode], key=key,
                options=[f"keys.{mode}.{'F6' if key == F6 else 'Q'}={binding}"])


for kind in ACTIONS:
    add(f"three-{kind}", "visual_line", kind, "V2j", text="zero one\nabc def\nxyz\nabc\nlast\n")
    add(f"tail-{kind}", "visual_line", kind, "Vj", text="zero one\nabc def\nxyz")
    add(f"indent-{kind}", "visual_line", kind, "V", text="zero one\n    abc def\n  xyz\n")
    add(f"repeat-{kind}", "visual", kind, "vl", follow=(ESC, "j0", "."))
    add(f"repeat-insert-{kind}", "insert", kind, "iX", follow=(ESC, "j0", "."))


for kind in ("insert", "append", "change"):
    for mode, enter in (("visual", "vj"), ("visual_line", "Vj"), ("visual_block", "\x16lj")):
        add(f"multi-{kind}-{mode}", mode, kind, enter, follow=("Z", "!"))
        add(f"short-{kind}-{mode}", mode, kind, enter, text="zero one\nabc def\n\nlast\n")
        add(f"wide-{kind}-{mode}", mode, kind, enter, text="zero one\n字abc def\nabcd\nlast\n")


for kind in ("cut", "change", "paste", "before"):
    add(f"undo-target-{kind}-visual", "visual", kind, "vl", follow=(ESC, "j0", ".", "u", "x"))


for label, trigger in (("key", "c"), ("bound", F6)):
    for kind, contents in (("offer", "abc\nABC\n"), ("empty", "ab\nAB\n")):
        key = ("Y", "Yc    buffer") if kind == "offer" else "Y"
        CASES[f"completion-{kind}-{label}"] = (
            "ChangeSelection", "visual_block", contents, ["\x16lj", trigger, key, ESC],
            ["clipboard.enabled=false", "completion.auto_trigger=true"],
        )


# Red keeps the original anchor for the next Vim operation, but can draw
# just the cursor. Moving away and back exposes that anchor before the
# next command. Run that control on Red and check its bytes independently.
REVEAL = {"reverse-cut-visual", "reverse-next-cut-visual"}
for kind in ("paste", "before"):
    REVEAL.add(f"repeat-{kind}")
    for prefix in ("direct", "reverse", "down", "register", "next", "extend",
                   "reverse-next", "unicode", "double", "undo-target"):
        REVEAL.add(f"{prefix}-{kind}-visual")
    for prefix in ("reverse", "reverse-next", "line-source"):
        REVEAL.add(f"{prefix}-{kind}-visual_block")

assert REVEAL <= CASES.keys()


def selection_cell(frame, row, col, char, *, mark):
    plain = (row, col, char, b"", b"216;216;222", b"16;16;20")
    selected = (row, col, char, b"", b"217;217;223", b"95;95;103")
    old, new = (plain, selected) if mark else (selected, plain)
    assert frame[3].count(old) == 1, (old, frame[0][:4])
    return (*frame[:3], [new if cell == old else cell for cell in frame[3]])


def control(red, home, name, original, saved):
    action, mode, text, steps, settings = CASES[name]
    expected = original.copy()
    files = saved
    if name.startswith("completion-offer-"):
        # Wait for the live menu in both editors. After Escape compare
        # against the complete block operation without automatic offers.
        keys = [steps[0], steps[1], "Y", ESC]
        baseline, files = run(red, True, home, name, (action, mode, text, keys, ["clipboard.enabled=false"]))
        assert saved == [b"Yc\nC\n", text.encode(), b"Yc\nC\n"]
        assert files == [b"Yc\nYC\n", text.encode(), b"Yc\nYC\n"]
        expected[3:] = baseline[3:]
    if name in REVEAL:
        motion = "lh" if name.startswith("line-source-") else "hl"
        keys = [key + motion if key == F6 else key for key in steps]
        expected, files = run(red, True, home, name, (action, mode, text, keys, settings))
        first = steps.index(F6)
        assert original[first][:3] == expected[first][:3] and original[first] != expected[first], name
        if name.startswith("double-"):
            before = b"azerbc def" if action == "Paste" else b"azerzero def"
            after = b"abc def" if action == "Paste" else b"azero def"
            assert saved[0].splitlines()[1] == before and files[0].splitlines()[1] == after
        else:
            assert files == saved, name
    if name in ("line-source-before-visual", "line-source-paste-visual"):
        # The first selected cell is the line break after the a.
        expected[3] = selection_cell(original[3], 2, 5, " ", mark=True)
    if mode == "visual_block" and name.startswith(("wide-", "unicode-")):
        # Rust highlights a letter past the right edge (#550). A direct
        # paste even removes it. The default Vim paste respects that edge.
        if action in ("Paste", "PasteBefore"):
            paste = "p" if action == "Paste" else "P"
            keys = [paste + "\x16" if key == F6 else key for key in steps]
            expected, files = run(red, True, home, name, (action, mode, text, keys, settings))
            assert saved[0].splitlines()[1].decode() == "πzero e"
            assert files[0].splitlines()[1].decode() == "πzero d e"
        letter = "d" if name.startswith("unicode-") else "c"
        expected[2] = selection_cell(original[2], 2, 7, letter, mark=False)
        if name.startswith("wide-"):
            expected[2] = selection_cell(expected[2], 3, 5, "b", mark=False)
    return expected, files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict, CASES, control):
        raise SystemExit(1)
