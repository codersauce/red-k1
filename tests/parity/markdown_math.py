"""Compare inline source spans, Markdown formulas, bracket colors and local link actions."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markdown_images import BINARY, ESC, ROOT, SAVE, Case, run
from terminal_views import difference

MATH = ("markdown_math=true",)
RAW = MATH + ("markdown_conceal=false",)
LINKS = "intro\n[guide $a^2$](https://example.invalid/$x^2$)\n`code\n$y^2$\nend` $b^2$\nSee <kbd>$z^2$</kbd>\n"
AMOUNT = "alpha\n$5 and $6\n$20$ price$x$more\n`$x$` ($x$)\nenergy $E = mc^2$ rest\n$ x $ $a $ $ b$ $c$\n$5$ and $d$ then $10$\nend\n"
MATHS = r"""first
$\left(x+1\right)^2$ and $\left|x\right|$
$\left\|x\right\|$ and $\left\{x\right\}$
$\left [a+b\right ]$ and $\left.x^2\right|_0$
$\frac{x}{y}^2$ and $\frac{1}{b\cdot\alpha}$
$\left\unknown x\right)$
$\sqrt{x^2}$ and $\sum_{i=1}^n \frac{i}{n}$
last
"""
EMBED = "top\n<pre>\n$$E = mc^2$$\n</pre>\n\n`literal\n$$E = mc^2$$\nend`\n\nsee $$E = mc^2$$ now\n\n~~~text\n$$x^2$$\n~~~\n\n$$\n\\unknown{x}\n$$\nlast\n"
STACK = "top\r\n\r\n$$x^2$$\r\n\r\n$$\r\ny^2\r\nz_1\r\n$$\r\n\r\nlast\r\n"
LINKPROSE = "first\n[link $a^2$](./foo/$b^2$.md)\n`$x^2$` and $y_2$\n<code>$x^2$</code> and <kbd>$z^2$</kbd>\n*em $c^2$* and **strong $d_i$**\ntail\n"
DOLLAR = "top\n$5 and $6 for $a^2$.\n$x$$y$ one $z$.\n\\\\$x^2$ and \\$alpha$.\n\n$alpha \\$ ok$ $x^2$.\n$$x^2$$ and $x_2$.\n$123,456$ $١٢$ $‐$ $(1)$ $x$before\n$ a$ $b$ $c$ $d$\nend\n"
NORMAL = "energy $E = mc^2$ rest\nmore\n"
BLOCK = "hello\n\n$$\nE = mc^2\n\\frac{x}{y}^2\n$$\n\nlast\n"
STEPS = ("", "j", "j", "k", "G", "gg", (37, 16), (96, 26))
CASES = {
    "symbols": Case(MATHS, STEPS, MATH),
    "price": Case(AMOUNT, STEPS, MATH),
    "links": Case(LINKS, STEPS, MATH),
    "links-raw": Case(LINKS, STEPS, RAW),
    "inline": Case(LINKPROSE, STEPS, MATH),
    "raw": Case(LINKPROSE, STEPS, RAW),
    "dollars": Case(DOLLAR, STEPS, MATH),
    "literal": Case(EMBED, ("", "G", "gg", "j", "j", "j", "2j", "j", "j", "j", "gg"), MATH),
    "stack": Case(STACK, STEPS, MATH),
    "cursor": Case(
        NORMAL,
        ("", "7l", "l", "3l", "$", "0", "w", "e", "b", "G", "gg", "A", ESC, ":markdown-math\r", "gg0"),
        MATH,
    ),
    "off": Case(NORMAL, ("", "G", "gg", ":markdown-math\r", "G", "gg")),
    "block": Case(
        BLOCK, ("", "2j", "G", "2k", "4G", ":markdown-math\r", "G", "gg", ":markdown-math\r", "G", "gg"), MATH
    ),
    "escaped": Case(
        "start\n\\$x^2$ and $a_2$ and `$c^2$`\n$\\alpha_i + \\binom{n}{k}$\n$\\Omega^2_1$ and $\\tau$\nend\n",
        STEPS,
        MATH,
    ),
    "splits": Case(
        BLOCK, ("", ":vs\r", "G", "\x17w", "4G", "\x17w", "gg", "G", "\x17w", ":markdown-math\r", "\x17w"), MATH
    ),
    "mixed": Case(
        "top\n" + ("`$a^2$` $x^2$ " * 12) + "\nend\n", ("", "G", "gg", "j", "9l", "3l", "$", "G"), MATH
    ),
}

OFF = ("markdown_math=false",)
CAREFUL = "First\n\nThis is `inline\n$x^2$ and **literal**\nfont` then $y_2$.\n\nEnd\n"
SAMPLES = {
    "cross-tick": "foo `Hello\nworld` next `ok`",
    "cross-tick2": "top ``Hello `bye`\nworld`` and **bold**",
    "three-tick": "one `a\ntwo\nthree` end",
    "one-tick": "text `a *b* $x^2$ and <b>bold</b>` and test",
    "exclusive": "first ¢inner\nafter no code\n\nnot a close ¢ symbol".replace("¢", "`"),
    "italic-multi": "first *start\nthen ends* fine",
    "both-multi": "first ***start\nthen ends*** fine",
    "underline-multi": "first __start\nthen **next** ends__ fine",
    "nested": "one **bold and *inner* still bold** x",
    "mismatch": "one *start **strong** and\nend* plus ~~gone\nnext~~ end",
    "tilde": "one ~single~ two ~~double~~ ~~~three~~~ and ****four****",
    "fours": "**yes** ***both*** ****four**** *****five*****\n_two_ __bold__ ___both___ ____four____",
    "slash": r"text \*no\* *yes\!* *escaped \** and no \!",
    "star-mark": "not * open* but **closed**. a_b_c aa*bb*cc",
    "money": "first $$x^2$$ now $$5$$ $$$a_i$$$\n\n$$x^2$$ and $$y^2$$\n\n$$a$$b 1$$x$$\n\n$aaa$$bbb$ and $x_i$",
    "double": "see $$x^2$$ now\n\n$$ x^2 $$\n\nterm $$ x^2 $$ now",
    "tags": "first <kbd>`$x^2$`</kbd> <code>$z$</code> then $n^2$",
    "raw-html": "a <i>start\nnext</i> done\n\n<code>a\n$y_2$\nb</code> end",
    "link-def": "[text][x] [missing][y] [x] [x][]\n\n[x]: path.md",
    "non-ascii": "é $\u00a0x^2$ and $x^2\u00a0$ and $x_2$\n\n$π_i$ and $$π_1$$",
    "esc-dollar": r"value \$foo $2$ again $y^2$ and $f\$g$ end",
    "amount": r"$5.00 and $7.90 then $a^2$ and $b^2$",
    "html-span": "first `<kbd>\n$x^2$\n</kbd>` end",
    "marked": "==one== `text` *it* a\n==two words\nhere== text",
}
CASES.update(
    {n: Case("Intro\n\n" + v + "\n\nEnd\n", ("", "2j", "j", "G", "gg"), MATH) for n, v in SAMPLES.items()}
)
CASES["walk"] = Case(
    CAREFUL, ("", "2j", "8l", "l", "j", "j", "l", "l", "j", "G", "gg", "V", "3j", ESC, "gg"), MATH
)
CASES["noconceal"] = Case(CAREFUL, ("", "2j", "j", "j", "gg"), RAW)
CASES["nomath"] = Case(CAREFUL, ("", "2j", "j", "j", "gg"), OFF)

LINKDOC = (
    "first\n\n"
    + "\n\n".join(
        [
            "[x][]",
            "[X][]",
            "[**x**][x]",
            "[a][x] [x][]",
            "see [x][] now [x]",
            "[x] [x][]",
            "[x][] [x][]",
            "[x] []",
            "[under score][]",
            "[not defined][]",
            "`[x][]`",
            "[link](url)[]",
        ]
    )
    + "\n\n[x]: path.md\n[under score]: other.md\n\nend\n"
)
MULTILINK = "first\n\n`a\n[click](file.md)\nb` and `ok`\n\nend\n"
HTML = "top\n\nhello <kbd>type *here* $x_i$</kbd> and **next**.\n\nfoo <code>a _x_ and [y](here)</code> end.\n\nlast\n"
EMOJIS = "top\n\n*hi* 👋 `ok` (1) *hi*\n\n**hi** and four ***stars*** then ****more****.\n\n[x](file) and [ref][p].\n\n[p]: file\n"
FOCUS = (
    "top\n\n[guide $a^2$](foo/$b$.md)\n\n(abc) $x^2$ and [more](file)\n\n$x_2$ with {expr} and (sub)\n\nlast\n"
)
TRAIL = "top\n\n~gone~ ~~gone~~ ~~~gone~~~ and ~yes~.\n\n *bad** left ***word** good\n\nSome ~~a `t` ~~ *b***\n\nlast\n"
WRAPS = "above\n\n`first \nthis **is** $code$ \nlast` and `one`\n\n``a` test\n↔ ` b``\n\nend\n"
CASES.update(
    {
        "reference-all": Case(LINKDOC, ("", (88, 45), "j", "j", "k", "G", "gg"), MATH),
        "collapsed": Case("a\n\n[x][]\n\n[x]: target\n", ("", "2j", "l", "l", "l", "l", "G", "gg"), MATH),
        "code-link": Case(MULTILINK, ("", "j", "j", "j", "j", "j", "G", "gg"), MATH),
        "control-tags": Case(HTML, ("", "G", "gg", (40, 16)), MATH),
        "emoji": Case(EMOJIS, ("", "2j", "7l", "j", "k", "$", "0", "G", "gg"), MATH),
        "bracket": Case(FOCUS, ("", "2j", "2j", "4l", "2j", "5l", "10l", "$", "gg"), MATH),
        "bracket-raw": Case(FOCUS, ("", "2j", "2j", "4l", "2j", "5l", "10l", "$", "gg"), RAW),
        "tilde-broken": Case(TRAIL, ("", "G", "gg", "2j", "2j", "2j"), MATH),
        "space": Case(WRAPS, ("", "j", "j", "j", "j", "G", "gg"), MATH),
    }
)

TEXT = "[x][]\n\n[x]: #near\n\n## Near\n\nok\n"
CODE = "start `literal\n[x](#near)\nstop` and [x](#near)\n\n## Near\n\nok\n"
REF = "[x][addr]\n\n[addr]: #near\n\n## Near\n\nok\n"

# All destinations are local anchors. A code example and the empty
# suffix of a shortcut reference must never start navigation.
ACTIVE = {}
for name, source, offsets in [("shortcut", TEXT, range(5)), ("reference", REF, (0, 4, 8))]:
    for i in offsets:
        key = f"jump-{name}-{i}"
        CASES[key] = Case(source, ("", "l" * i, "gx"))
        ACTIVE[key] = name == "reference" or i < 3
for motion in ("j", "jl", "2j11l", "2j12l"):
    name = f"jump-code-{motion}"
    CASES[name] = Case(CODE, ("", motion, "gx"))
    ACTIVE[name] = motion.startswith("2j")


def changed(source, keys, expected):
    return Case(source, ("", *keys, SAVE, "G", "gg", "u", SAVE, "G"), MATH, (expected, source))


CASES.update(
    {
        "energy-edit": changed(NORMAL, ("fE", "rK"), NORMAL.replace("E", "K")),
        "edit-script": changed(BLOCK, ("4G", "f2", "r3"), BLOCK.replace("mc^2", "mc^3")),
        "edit-code": changed(CAREFUL, ("4G", "fx", "rp"), CAREFUL.replace("$x", "$p")),
        "edit-marker": changed(CAREFUL, ("3G", "f`", "x"), CAREFUL.replace("`", "", 1)),
        "edit-end": changed(CAREFUL, ("5G", "f`", "x"), CAREFUL.replace("font`", "font")),
        "edit-label": changed(LINKPROSE, ("2G", "fa", "rU"), LINKPROSE.replace("$a", "$U")),
        "edit-heading": changed(FOCUS, ("3G", "0", "x"), FOCUS.replace("[guide", "guide")),
    }
)


PAIR = "`$a^2$` $x^2$ "

LONG_LINES = {
    "100": PAIR * 100,
    "1000": PAIR * 1000,
    "1200": PAIR * 1200,
    "5000": PAIR * 5000,
    "10000": PAIR * 10000,
    "late": "y" * 17000 + " $x^2$",
    "tick": "`ok` " + "a" * 20000,
    "rare": "$x^2$ " + "x" * 18000,
    "nested": "$" + "\\sqrt{" * 12000 + "x" + "}" * 12000 + "$",
    "mixed": "`a` $x^2$ **note** " * 2000,
    "unicode": "$x^2$ 🪴é𝛀 · " * 1200,
    "spaces": "   " + "$x^2$  " * 3000,
}
for name, body in LONG_LINES.items():
    CASES[f"long-{name}"] = Case("intro\n\n" + body + "\n\ntail\n", ("", "G", "gg", (55, 15), "G", "gg"), MATH)


# Deliver G before waiting for formulas, then repeat after the initial layout.
CASES["long-early-jump"] = Case(CASES["long-mixed"].text, ("G", "gg", "G"), MATH)


def sample_ready(ed, case, step):
    if step in ("G", "gg"):
        row = len(case.text.splitlines()) if step == "G" else 1
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(f" {row}:1"))


def long_line_ready(ed, case, step):
    # A jump over ten thousand formulas can take longer than one
    # normal refresh. Require the actual destination in both editors.
    expected = "5:1" if step == "G" else "1:1"
    ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(expected))
    if step == "" and case.text.startswith("intro\n\n`$a^2$`"):
        # K1 can show source while its idle parser completes the tree.
        ed.wait(lambda: "$a^2$ x²" in ed.lines.get(3, ""))
    if case.text == CASES["long-mixed"].text:
        ed.wait(lambda: "x² note" in ed.screen)


def compare(red, names, themes=False):
    total = failed = saves = 0
    for name in names:
        case = Case(FOCUS, ("", "2j", "2j", "4l"), (*RAW, f"theme={name}.json")) if themes else CASES[name]
        ready = None
        if not themes and name.startswith("long-"):
            ready = long_line_ready
        elif not themes and name in SAMPLES:
            ready = sample_ready
        expected = run(red, True, case, wait_for=ready)
        actual = run(BINARY, False, case, wait_for=ready)
        saves += len(case.writes)
        if name == "long-early-jump":
            for frames in (expected, actual):
                assert frames[0] == frames[-1], difference(frames[0], frames[-1])
        if name in ACTIVE and not themes:
            for frames in (expected, actual):
                rows, caret = frames[-1][:2]
                if ACTIVE[name]:
                    assert caret == (5, 5) and rows[-2].endswith("5:1"), (name, rows, caret)
                else:
                    assert caret == frames[-2][1] and rows[-1] == "No Markdown link under the cursor", (
                        name,
                        rows,
                        caret,
                    )
        for i, (before, after) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if reason := difference(before, after):
                failed += 1
                print(name, i, repr(case.steps[i]), reason)
    print(f"{total-failed}/{total} styled formula and inline screens, {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument(
        "--all-themes", action="store_true", help="Compare projected bracket highlights in each theme"
    )
    args = parser.parse_args()
    names = sorted(p.stem for p in (ROOT / "runtime/themes").glob("*.json")) if args.all_themes else CASES
    compare(args.red.resolve(), args.cases or names, args.all_themes)
