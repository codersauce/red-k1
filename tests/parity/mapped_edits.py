"""Run editing actions from user mappings, including Unicode scalar ranges."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import ESC, compare

F6 = ESC + "[17~"
CASES = {}
OPTIONS = {}
UNCHANGED = set()

TEXT = "alpha beta\n  gamma delta\n  epsilon zeta\nlast\n"
MIXED = "aBcß πΔ\néЁ z雪Z\nNext\n"


def add(name, action, steps, source=TEXT, *, mode="normal", same=False, expected=None):
    OPTIONS[name] = dict(overrides=[f"keys.{mode}.F6={action}"], wait_for_edit=not same)
    # Let Escape finish before taking the last grid and starting the write.
    keys = [*steps, (ESC, "NORMAL")]
    CASES[name] = (source, keys) if expected is None else (source, keys, expected)
    if same:
        UNCHANGED.add(name)


def bounds(start, end):
    def point(row, col):
        return f"{{line={row},character={col}}}"
    return f"{{start={point(*start)},end={point(*end)}}}"


for label, source, start, end in (
    ("word", TEXT, (0, 1), (0, 5)),
    ("other-row", TEXT, (1, 2), (1, 7)),
    ("to-next", TEXT, (0, 0), (1, 0)),
    ("part", TEXT, (0, 3), (1, 8)),
    ("multi", TEXT, (0, 0), (2, 0)),
    ("final", TEXT, (3, 0), (4, 0)),
    ("past-end", TEXT, (2, 2), (15, 1)),
    ("unicode", "ab🌊é水cd\nrest\n", (0, 2), (0, 6)),
    ("delta", MIXED, (0, 2), (0, 19)),
    ("crlf", TEXT.replace("\n", "\r\n"), (1, 0), (2, 0)),
    ("indented", TEXT, (1, 0), (3, 0)),
    ("bare", "one\ntwo\nthree", (1, 0), (2, 5)),
):
    region = bounds(start, end)
    for op, tail in (("Delete", []), ("Yank", ["G", "p"]), ("Change", ["X"])):
        kinds = ("Text", "Linewise") if start[1] == 0 else ("Text",)
        for kind in kinds:
            key = f"{op}{kind}Range"
            add(f"{key}-{label}", f"{{{key}={region}}}", [F6, *tail], source)

for size in (1, 2, 3, 5, 11, 30):
    source = "".join(f"item {i}\n" for i in range(size))
    for op in ("Delete", "Change"):
        for count in (1, 3):
            if count > size:
                continue
            cursor = max(0, size - count)
            region = bounds((cursor, 0), (size, 0))
            steps = [F6, *(["X"] if op == "Change" else [])]
            add(f"end-{op}-{size}-{count}", f"{{{op}TextRange={region}}}", steps, source)

for op in ("Delete", "Yank", "Change"):
    region = bounds((0, 2), (0, 2))
    add(f"{op}-empty", f"{{{op}TextRange={region}}}", [F6, *(["X"] if op == "Change" else [])],
        same=op != "Change")
    for name in ("CurrentLine", "CurrentLines", "ToLineEnd"):
        action = f'"{op}{name}"' if name == "CurrentLine" else f"{{{op}{name}=2}}"
        tail = ["G", "p"] if op == "Yank" else ["X"] if op == "Change" else []
        add(f"{op}-{name}", action, ["jll", F6, *tail])

for key, at in (("DeletePreviousChars", "4l"), ("ChangeCharsAtCursor", "l")):
    for label, source, n in (("word", TEXT, 2), ("clamp", TEXT, 70), ("unicode", "π🌊é水xyz\n", 2)):
        after = ["X"] if key.startswith("Change") else []
        add(f"motion-{key}-{label}", f"{{{key}={n}}}", [at, F6, *after], source)

for key in ("DeleteCurrentLines", "ChangeCurrentLines", "YankCurrentLines", "DeleteToLineEnd",
            "ChangeToLineEnd", "YankToLineEnd", "ChangeCharsAtCursor", "DeletePreviousChars"):
    steps = ["4l", "2", F6]
    # A count repeats DeleteCurrentLines as two transactions. Undo
    # one here so the shared driver can verify the second undo too.
    if key == "DeleteCurrentLines":
        steps.append("u")
    if key.startswith("Change"):
        steps.append("Z")
    if key.startswith("Yank"):
        steps.extend(["G", "p"])
    add("motion-count-" + key, f"{{{key}=1}}", steps)

for op in ("Delete", "Change"):
    for label, source, start, end in (
        ("reversed", TEXT, (2, 1), (1, 0)),
        ("empty-row", "one\n\nthree\n", (1, 0), (1, 0)),
        ("too-far", TEXT, (5, 100), (15, 500)),
        ("tabbed", "first\n\t// x\n  last\n", (1, 0), (2, 0)),
        ("join-final", "  hello\nworld", (0, 5), (1, 5)),
        ("start-at-break", "  hello\nworld", (0, 7), (1, 5)),
    ):
        action = f"{{{op}TextRange={bounds(start, end)}}}"
        steps = [F6] + (["X"] if op == "Change" else [])
        add(f"motion-{op}-{label}", action, steps, source, same=op == "Delete" and label in
            ("reversed", "empty-row", "too-far"))

for mode, start in (("visual", "lv3l"), ("visual_line", "Vj"), ("visual_block", "\x16jl")):
    add("replace-" + mode, '{ReplaceSelection="Z"}', [start, F6], MIXED, mode=mode)

for style in ("Lower", "Upper", "Toggle"):
    for name, start, end in (("unicode", (0, 1), (0, 7)), ("multiline", (0, 2), (1, 5))):
        action = f'{{TransformTextRange={{range={bounds(start, end)},transform="{style}"}}}}'
        add(f"transform-{style}-{name}", action, [F6], MIXED)
    for mode, start in (("visual", "lv3l"), ("visual_line", "Vj"), ("visual_block", "\x16jl")):
        action = f'{{TransformSelection="{style}"}}'
        add(f"transform-{style}-{mode}", action, [start, F6], MIXED, mode=mode)


for key in ("JoinLines", "JoinLinesKeepSpaces"):
    for n, steps in ((1, [F6]), (3, [F6]), (1, ["3", F6]), (3, ["2", F6])):
        add(f"direct-{key}-{n}-{steps[0] if len(steps) > 1 else 'single'}", f"{{{key}={n}}}", steps)

for index, (first, end, raw) in enumerate(((1, 2, False), (1, 3, True), (0, 1, False), (2, 2, False),
                                           (1, 88, True), (2, 1, False), (99, 100, False))):
    action = (f"{{JoinLinesInRange={{start_line={first},end_line={end},"
              f"keep_spaces={str(raw).lower()}}}}}")
    add(f"direct-join-range-{index}", action, [F6], same=first >= 3)

for op in ("Indent", "Unindent"):
    for mode, steps in (("normal", ["jll"]), ("visual", ["jvjl"]), ("visual_line", ["jVj"]),
                        ("visual_block", ["j\x16jl"])):
        action = f'"{op}Line"' if mode == "normal" else f"{{{op}Selection=2}}"
        add(f"direct-{op}-{mode}", action, steps + [F6], mode=mode)

for n in (1, 2, 7, 20):
    add(f"direct-toggle-{n}", f"{{ToggleCharCase={n}}}", [F6], MIXED)
    add(f"direct-replace-{n}", f'{{ReplaceCharsAtCursor={{count={n},character="雪"}}}}',
        [F6], MIXED, same=n > 7)

# Current Red keeps whole lines in a linewise register. Keep the original
# failures and the independent typed controls for earlier builds.
BARE = "one\ntwo\nthree"
YANKS = {}


def check_yank(name, action, source, steps, typed, raw, fixed):
    add(name, action, steps, source)
    control = [typed if step == F6 else step for step in steps]
    YANKS[name] = (raw.encode(), (source, [*control, (ESC, "NORMAL")], fixed))


line = f"{{YankLinewiseRange={bounds((1, 0), (2, 5))}}}"
check_yank("YankLinewiseRange-bare", line, BARE, [F6, "G", "p"], "j2yygg",
           BARE + "\ntwo\nthre", BARE + "\ntwo\nthree")
check_yank("line-before", line, BARE, [F6, "gg", "P"], "j2yygg",
           "two\nthree" + BARE, "two\nthree\n" + BARE)
check_yank("line-middle", line, BARE, [F6, "gg", "p"], "j2yygg",
           "one\ntwo\nthreetwo\nthree", "one\ntwo\nthree\ntwo\nthree")
check_yank("line-final-lf", line, BARE + "\n", [F6, "G", "p"], "j2yygg",
           BARE + "\ntwo\nthree", BARE + "\ntwo\nthree\n")
check_yank("line-current", '"YankCurrentLine"', BARE, ["G", F6, "p"], "yy",
           BARE + "\nthre", BARE + "\nthree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--legacy-yanks", action="store_true", help="Check the pre-47b768e6 register behavior")
    parser.add_argument("--strict", action="store_true", help="Compare the original mapped keys on older builds too")
    args = parser.parse_args()
    if not args.legacy_yanks:
        for name, (_, (_, _, expected)) in YANKS.items():
            CASES[name] = (*CASES[name], expected)
    compare(args.red.resolve(), args.cases or CASES, CASES, UNCHANGED, launch=OPTIONS.__getitem__,
            controls=YANKS if args.legacy_yanks and not args.strict else None)
