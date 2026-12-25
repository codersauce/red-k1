"""Compare Markdown block styles, motion, source edits and undo in the two terminals."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from blocks import DIAGRAMS, DOC, STEPS
from markdown_images import BINARY, ESC, PAGES, ROOT, SAVE, Case, run
from terminal_views import difference, visible_first_row

BASE = "---\ntitle: Release notes\nready: true\nnumber: 21\n---\n\n# Title\n\nend\n"
META = "---\nname: 'K1 draft'\npeople:\n  - Ada\n  - Felipe\nsummary: >\n  hello\n  world\ndone: true\nweight: 2\n...\n\nhello\n"
NESTED = "---\nname: Example\nowner:\n  first: Ada\n  last: L\nitems: [one, two, three]\n---\n\ntext\n"
FLOW = "top\n\n```mermaid\nflowchart LR\n A[Start] --> B[Read] --> C[Done]\n```\n\nlast\n"
WIDE = "---\n編者: '春の風'\ntitle: 'a｜b 👩‍🎨'\nreview: élan\n---\n\n# Top\n\nlast\n"
REJECT = "---\nbad: [unclosed\nvalue: {oops: true\n---\n\nbody\n"
EXTRA = "top\n\n$$\n\\sqrt{a}\n$$\n\none\ntwo\nend\n"
TRAIL = "zero\none\n```mermaid\ngraph TD\nA-->B\n```\n"
TOP = "```mermaid\ngraph TD\nA-->B\n```\nafter\ntail\n"
BODY = "alpha\nbefore\n```mermaid\nflowchart LR\n A[Start] --> B[Read] --> C[Done]\n```\nafter\ntail\n"
THREE = "one\n\n$$\nx^2\n$$\n```mermaid\ngraph LR\nA-->B\n```\n\n$$\ny_2\n$$\n\nend\n"
INTERLEAVE = "top\n\n![hi](a.png)\nbefore\n~~~mermaid\ngraph LR\nA-->B\n~~~\nafter\n![hi](a.png)\nend\n"


def meta(body, options=()):
    return Case(body, ("", "G", (40, 18), (24, 17), (14, 16), (9, 18), (8, 18), (96, 26), "gg"), options)


CASES = {
    "diagram-pages": Case(FLOW + "after\n" * 41, PAGES),
    "base": meta(BASE),
    "vertical": meta(META),
    "nested": meta(NESTED),
    "wide": meta(WIDE),
    "invalid": meta(REJECT),
    "ascii": meta(BASE, ("window_borders_ascii=true",)),
    "flow": Case(FLOW, ("", "G", (25, 17), (54, 25), "gg", "2j", "G", ":markdown-mermaid\r", "gg")),
    "flow-ascii": Case(FLOW, ("", "G", (25, 17), (54, 25), "gg"), ("window_borders_ascii=true",)),
    "both": Case(DOC, ("", *STEPS[1:])),
    "diagrams": Case(DIAGRAMS, ("", (100, 107), (32, 110))),
    "dia-ascii": Case(DIAGRAMS, ("", (100, 107), (32, 110)), ("window_borders_ascii=true",)),
    "meta-change": Case(
        BASE, ("", "G", "2G", "0", "rX", SAVE, "G", "u", SAVE, "G"), (), (BASE.replace("title", "Xitle"), BASE)
    ),
    "flow-change": Case(
        FLOW, ("", "5G", "0", "fS", "rX", SAVE, "G", "u", SAVE, "G"), (), (FLOW.replace("Start", "Xtart"), FLOW)
    ),
}


def counted(start, direction):
    return tuple(key for n in range(2, 8) for key in (start, f"{n}{direction}"))


MOTIONS = {
    "jump": ("", *"jjjkkk", *counted("gg", "j"), *counted("G", "k")),
    "count": ("", "2j", "k", "j", "gg", "3j", "l", "k", "j", "G", "2k", "h", "j", "gg"),
    "direct": ("", "3G", "4G", "5G", "6G", "7G", "8G", "gg", "gj", "gj", "gj", "gk", "gk", "gk", "gg"),
    "down": ("", "j", "j", "gg", "j", "v", "j", "j", ESC, "gg"),
    "up": ("", "G", "k", "k", "k", "k", "k", "gg"),
}
for name, steps in MOTIONS.items():
    CASES[name] = Case(FLOW, steps)
    CASES["math-" + name] = Case(EXTRA, steps, ("markdown_math=true",))
    CASES["meta-" + name] = Case(BASE, steps)


def custom(text, seq, extra=()):
    return Case(text, tuple(seq), ("markdown_math=true", *extra))


CASES.update(
    {
        "leading": custom(TOP, ["", "G", "k", "k", "G", "2k", "gg", "j", "3j", "k", "gg"]),
        "trailing": custom(TRAIL, ["", "2j", "j", "j", "k", "gg", "G", "k", "gg", "j", "j", "k", "gg"]),
        "vs": custom(BODY, ["", "V", "2j", "k", ESC, "G", "v", "2k", ESC, "gg", "v", "2j", ESC]),
        "column": custom(BODY, ["", "2l", "j", "j", "k", "gk", "2gj", "4h", "G", "k", "k", "gg", "2j", "G"]),
        "gj": custom(BODY, ["", "2gj", "gj", "2gk", "G", "gk", "gk", "gk", "gg", "3gj", "9gj", "9gk"]),
        "visual": custom(BODY, ["", "v", "j", "j", "j", "k", "k", "k", ESC, "3G", "V", "k", "k", ESC]),
        "insert": custom(BODY, ["", "i", "\x1b[B", "\x1b[B", "\x1b[A", ESC, "gg"]),
        "nowrap": custom(
            BODY, ["", "2j", "gg", "gj", "gj", "gj", "gk", "gk", "gk", "G", "2k", "gg"], ("wrap=false",)
        ),
        "unfold": custom(BODY, ["", "4G", "j", "j", "j", "k", "4G", "k", "k", "j", "gg", "5G"]),
        "fixed": custom(BODY, ["", ":markdown-mermaid\r", "2j", "3k", "G", "2k", "j", "gg"]),
        "loop": custom(
            THREE, ["", "2j", "j", "j", "k", "k", "k", "gg", "3j", "2k", "G", "2k", "2k", "gg", "4j", "gg"]
        ),
        "two-gj": custom(
            THREE, ["", "2gj", "gj", "gj", "gk", "gk", "gk", "gg", "3gj", "2gk", "G", "2gk", "2gk", "gg"]
        ),
        "images": custom(
            INTERLEAVE, ["", "2j", "2j", "j", "j", "k", "k", "k", "gg", "4j", "G", "4k", "gg", "5gj", "gg"]
        ),
        "tiny-meta": custom(BASE, [(9, 10), "G", "k", "k", "k", "k", "gg", "G", "2k", "gg", "5j"]),
        "narrow": custom(FLOW, [(25, 14), "2j", "j", "k", "k", "gg", "3j", "G", "2k", "gg"]),
        "tall": custom(FLOW, [(30, 7), "j", "j", "k", "gg", "3j", "G", "2k", "gg", "3G", "j"]),
        "blank": custom(BODY, ["", "3j", "2k", "gg", "2j", "G", "2k"]),
    }
)


CODE = "```rust\nfn example() {}\n```\n"


def fence(extra="", kind="TD"):
    return "~~~mermaid\ngraph " + kind + "\nA-->B\n" + extra + "~~~\n"


TWIN = "intro\n" + CODE + fence("\n" * 40) + CODE
FLAT = "intro\n" + fence("\n" * 40) + "after\nlast\n"
MANY = "top\n" + fence() * 65 + "after\ntail\n"
LONG = "top\n" + fence("A-->B\n" * 128) + "after\n"
LABEL = "top\n" + fence("  B[" + "x" * 8200 + "]\n") + "after\n"
DOUBLE = "intro\n" + fence("\n" * 25, "LR") + "middle\n" + fence("\n" * 30, "LR") + "after\n"
WALK = ("", (80, 24), "j", "k", "G", "k", "gg", "2j", "gg")
CASES.update(
    {
        "code-below": Case(TWIN, ("", (80, 24), "2j", "2j", "G", "3k", "gg")),
        "below": Case(FLAT, WALK),
        "many-below": Case(DOUBLE, WALK),
        "too-many-lines": Case(LONG, ("", "j", "j", "k", "G", "gg")),
        "too-many-bytes": Case(LABEL, ("", "j", "2j", "G", "gg")),
        "diagram-limit": Case(MANY, ("", "j", "G", "k", "k", "k", "k", "k", "j", "gg")),
        "sibling-fences": Case(TWIN.replace("rust", "js"), ("", "2j", "j", "j", "j", "k", "G", "gg")),
        "tall-source": Case(
            META.replace("people:", "people:" + "\n  - Ben" * 30), ("", "G", "k", "k", "k", "G", "gg")
        ),
    }
)


def check_fences(frame):
    rows, _, _, cells = frame
    colors = []
    for y, row in enumerate(rows, 1):
        if row.endswith("fn example() {}"):
            x = row.index("fn")
            colors.append(next(fg for line, col, _, _, fg, _ in cells if (line, col) == (y, x)))
    text = next(fg for line, _, char, _, fg, _ in cells if line == 1 and char == "i")
    assert len(colors) == 2 and colors[0] == colors[1] != text, colors


# A block above or below the visible page still contributes to
# placement. Isolate that behavior with plain and disabled controls.
HEADING = "above - the quick brown fox jumps over the lazy dog"
TAIL = BODY.replace("alpha", HEADING)
SENTENCE = "over the river and through the woods"
SEQUENCE = "top\n\n```mermaid\nsequenceDiagram\nAlice->>Bob: Hello\nBob-->>Alice: World\n```\n\nlast\n"
SHORT = BASE + "hello user - the quick brown fox jumps over the lazy dog\nshort\ntail\n"


def sideways(text, jump, width=28, extra=()):
    steps = ((width, 25), jump, "$", "0", "6l", "30l", "0", "j", "k", "$", "gg", "G")
    return Case(text, steps, ("wrap=false", *extra))


CASES.update(
    {
        "clip-heading": sideways(SHORT, "10G"),
        "clip-distant": sideways(SHORT.replace("end\n", "x\n" * 30), "39G"),
        "clip-above": sideways(TAIL, "gg", 25),
        "clip-plain": sideways(SHORT.replace("---", "..."), "10G"),
        "clip-near": sideways(SHORT.replace("\n\n# Title\n\nend\n", "\n"), "6G"),
        "clip-zero": sideways(SHORT, "10G", extra=("scrolloff=0",)),
        "clip-disabled": sideways(SHORT, "10G", extra=("markdown_frontmatter=false",)),
        "clip-wide": sideways(SHORT, "10G", 36),
        "clip-sequence-first": sideways(SEQUENCE.replace("top", HEADING), "gg", 29),
        "clip-sequence-last": sideways(SEQUENCE.replace("last", HEADING), "G", 29),
        "clip-both": sideways(BASE + TAIL, "10G"),
        "clip-before": sideways(BODY.replace("before", SENTENCE), "j", 25),
        "clip-after": sideways(BODY.replace("after", SENTENCE), "7G", 25),
        "wrap-after": Case(
            FLOW.replace("last", "last longer than a line with some text"),
            ((8, 18), "G", "0", "$", "0", "k", "j", "gg"),
        ),
    }
)


# Unlike a normal move into a diagram, operator-pending j counts
# source lines. Assert the exact replacement independently of the grid.
def edit(source, keys, expected, size=(64, 20)):
    steps = (size, *keys, (96, 26), SAVE, "u", SAVE, "gg")
    return Case(source, steps, (), (expected, source))


FIRST = BODY[1:]
AFTER = BODY.replace("after", "fter")
BEFORE = BODY.replace("before", "efore")
NARROW = (25, 14)
CASES.update(
    {
        "down-edit": edit(BODY, ("2j", "x"), AFTER),
        "screen-edit": edit(BODY, ("2gj", "x"), AFTER),
        "up-edit": edit(BODY, ("G", "2k", "x"), BEFORE),
        "reveal-edit": edit(BODY, ("3G", "x"), BODY.replace("```mermaid", "``mermaid")),
        "inside-edit": edit(BODY, ("4G", "x"), BODY.replace("flowchart", "lowchart")),
        "visual-edit": edit(BODY, ("v", "2j", "d"), "fter\ntail\n"),
        "line-edit": edit(BODY, ("G", "V", "2k", "d"), "alpha"),
        "operator": edit(BODY, ("d2j",), BODY[BODY.index("flowchart") :]),
        "next-row": edit(BODY, ("j", "dj"), "alpha\n" + BODY[BODY.index("flowchart") :]),
        "last-block": edit(TRAIL, ("2j", "x"), TRAIL.replace("```mermaid", "``mermaid")),
        "first-block": edit(TOP, ("G", "2k", "x"), TOP[1:]),
        "just-after": edit(BODY, ("2j", "x"), AFTER, NARROW),
        "just-before": edit(BODY, ("G", "2k", "x"), BEFORE, NARROW),
        "hidden": edit(BODY, ("G", "2k", "k", "x"), FIRST, NARROW),
        "short": edit(BODY, ("G", "2k", "k", "x"), FIRST, (25, 12)),
        "top-motion": edit(BODY, ("2j", "k", "k", "x"), FIRST, NARROW),
        "top-again": edit(BODY, ("2j", "k", "k", "k", "x"), FIRST, NARROW),
        "top-jump": edit(BODY, ("G", "gg", "x"), FIRST, NARROW),
    }
)


# The reference can apply a residual diagram offset to ordinary text.
# Check the entire affected row, caret and styles through delete and undo.
ORIGINAL = ("  1 alpha", (5, 1))
DELETED = ("  1 lpha", (5, 1))
ABOVE = ("  1 alpha", (5, 2))
RETURN = {2: ABOVE, 3: ORIGINAL, 4: DELETED, 5: DELETED, 6: DELETED, 7: ORIGINAL, 8: ORIGINAL}
FIRST_ROWS = {
    "narrow": {4: ("  1 top", (5, 2)), 8: ("  1 top", (5, 2))},
    "hidden": RETURN,
    "short": RETURN,
    "top-motion": {4: DELETED, 5: DELETED, 6: DELETED},
    "top-again": {5: DELETED, 6: DELETED, 7: DELETED},
    "just-before": {i: ABOVE for i in range(2, 8)},
}


def wait_for_layout(ed, case, step):
    status = ed.rows - 1
    if step == "gg" and case.steps in MOTIONS.values():
        ed.wait(lambda: ed.lines.get(status, "").endswith(" 1:1"))
    elif step == "gg":
        # A long horizontal motion can leave a nonzero goal column.
        # Check the row here and compare the exact column in the grid.
        ed.wait(lambda: ed.lines.get(status, "").rsplit(" ", 1)[-1].startswith("1:"))
    elif step == "G" and not case.writes:
        last = len(case.text.splitlines())
        ed.wait(lambda: ed.lines.get(status, "").rsplit(" ", 1)[-1].startswith(f"{last}:"))
    elif step == ESC:
        ed.wait(lambda: "NORMAL" in ed.lines.get(status, ""))
    elif case is CASES["narrow"] and step == "3j":
        # The diagram occupies several source lines, but one motion.
        ed.wait(lambda: ed.lines.get(status, "").endswith(" 8:1"))
    elif case is CASES["both"] and step == ":markdown-frontmatter\r":
        # At the top the first line is already raw. Away from it,
        # toggling the header changes the first visible row.
        if ed.lines.get(status, "").endswith(" 20:1"):
            ed.wait(lambda: ed.lines.get(1, "").endswith(" ---"))


def compare(red, names, themes, strict):
    total = failed = saves = corrected = 0
    for name in names:
        if themes:
            case = Case(BASE + FLOW, ("", "G", "4G", "gg"), (f"theme={name}.json",))
        else:
            case = CASES[name]
        expected = run(red, True, case, wait_for=wait_for_layout)
        actual = run(BINARY, False, case, wait_for=wait_for_layout)
        if name == "code-below":
            check_fences(expected[1])
            check_fences(actual[1])
        if name == "diagram-limit":
            for run_frames in (expected, actual):
                assert run_frames[1][0][-2].endswith("258:1")
        saves += len(case.writes)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if diff := difference(a, b):
                if not themes and not strict and i in FIRST_ROWS.get(name, {}):
                    visible_first_row(a, b, *FIRST_ROWS[name][i], offset=4)
                    corrected += 1
                    continue
                print(name, i, repr(case.steps[i]), diff)
                failed += 1
    print(
        f"{total-failed-corrected}/{total} styled block screens, {corrected} checked top rows, {saves} exact saves."
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--all-themes", action="store_true", help="Check metadata and a diagram in every theme")
    parser.add_argument("--strict", action="store_true", help="Compare even missing source text directly")
    args = parser.parse_args()
    names = sorted(p.stem for p in (ROOT / "runtime/themes").glob("*.json")) if args.all_themes else CASES
    compare(args.red.resolve(), args.cases or names, args.all_themes, args.strict)
