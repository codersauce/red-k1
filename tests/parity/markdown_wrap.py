"""Compare source columns, Markdown wrapping and the text selected for a Helix edit."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markdown_images import BINARY, Case, ESC, SAVE, run
from terminal_views import difference

ON = ("markdown_math=true",)
WALK = ("", (20, 14), (14, 16), (10, 16), (9, 13), (28, 11), "G", "gg", "2j", "3l", "j", "k", "gg", (96, 26))
forms = {
    "edge": "1234567 $a^2$ and $x_1$",
    "multi": "12345 $a_i = b^2$ and $x^2 + y^2$!",
    "before": "$a_i = b^2$ $x_1$",
    "unicode": "a🪴ç界 $a^2$ and $π_i$ + $\\Omega_1$",
    "indent": "   text $a^2$ and $b_i$; $C_i$ long $x^2$ stuff",
    "spaces": "ending with a formula $x^2$",
    "broken": "none $\\unknown{x}$ bad $x__1$",
    "tags": "select <sup>2</sup> end $a_i$ note",
    "amount": "one $5$ two $x_i$ more $10,500$",
    "begin": "alpha $$x_1$$ middle $a_i$ end",
    "bold": "*one* **more** and $x_i$ $\\sum\\alpha_i$",
    "tab": "a\t$a^2$\t and `code`\t tab",
    "width": "test $\\sqrt{a_i + x^2}$ end more",
}
CASES = {"width-" + n: Case("first\n\n" + v + "\n\ntail\n", WALK, ON) for n, v in forms.items()}

H = ON + ("editing_model=helix",)
TEXTS = {
    "tabs": "a\t$a^2$\t and `code`\t tab",
    "basic": "`abc`\tx\t**bold**\ty",
    "link": "[label](foo.md)\tthen\t$x_2$\tz",
    "blend": "a\t`k`\tfoo\t$v^2$ z\tm",
    "math": "a $x^2$\tword\tstuff",
    "later": "prefix longer than a single viewport with `test`\tb\tand more",
}
STEPS = ("", (22, 18), (18, 17), (14, 20), (9, 16), (96, 26), "j", "j", "l", "l", "l", "l", "l", "$", "0", "gg")
CASES.update({"tab-" + n: Case("first\n\n" + v + "\n\nlast\n", STEPS, ON) for n, v in TEXTS.items()})
for n, v in TEXTS.items():
    CASES["hx-" + n] = Case("first\n\n" + v + "\n\nlast\n", STEPS[:12], H)
for n, v in TEXTS.items():
    text = "first\n\n" + v + "\n\nlast\n"
    CASES["edit-" + n] = Case(
        text, ("2j", "$", "x", SAVE, "u", SAVE, "gg"), ON, (text.replace(v, v[:-1]), text)
    )

# These inputs show identical highlights in the reference but delete
# different bytes. Compare K1 with the literal source for a partial cut.
MATH_LINE = "a $x^2$ word"
PARTIAL = {
    "cut-end": ("2j5lvll" + ESC, MATH_LINE, "a $x^word"),
    "cut-dollar": ("2j6lvl" + ESC, MATH_LINE, "a $x^2word"),
    "cut-active": ("2j5lvll", MATH_LINE, "a $x^word"),
    "cut-tab": ("2j5lvll" + ESC, "a $x^2$\tword", "a $x^word"),
}
CONTROLS = {
    "whole": ("2j2lv5l" + ESC, MATH_LINE, "a word"),
    "outside": ("2j7lvl" + ESC, MATH_LINE, "a $x^2$ord"),
    "reverse": ("2j8lvhhh" + ESC, MATH_LINE, "a $x^ord"),
    "emphasis": ("2j6lv3l" + ESC, "a **abc** word", "a **abword"),
    "literal": ("2j5lvll" + ESC, "a `abc` word", "a `abword"),
    "reference": ("2j5lv9l" + ESC, "a [abc](guide) word", "a [abword"),
}
for name, (keys, source, edited) in (PARTIAL | CONTROLS).items():
    text = "first\n\n" + source + "\n\nlast\n"
    CASES[name] = Case(text, ("", keys, "d", SAVE, "u", SAVE, "gg"), H, (text.replace(source, edited), text))


def selection(frame):
    return "".join(
        char
        for y, x, char, _, _, bg in frame[3]
        if y == 3
        and x >= 4
        and bg
        in (
            b"99;99;107",
            b"178;56;60",
            b"242;164;166",
        )
    )


def compare(red, names, strict=False):
    total = corrected = saves = failed = 0
    for name in names:
        case = CASES[name]
        before = run(red, True, case)
        after = run(BINARY, False, case)
        saves += len(case.writes)
        if name in PARTIAL:
            literal = run(red, True, replace(case, options=("editing_model=helix", "markdown_math=false")))
            # Undo restores the selection. Saving again must leave it in place.
            for i in (1, 4, 5):
                rendered = "x²" + ("    " if name == "cut-tab" else " ")
                source = "$ " if name == "cut-dollar" else "2$ "
                assert selection(before[i]) == rendered, (name, i, selection(before[i]))
                assert selection(after[i]) == source, (name, i, selection(after[i]))
                assert after[i] == literal[i], (name, i, difference(literal[i], after[i]))
        for i, (left, right) in enumerate(zip(before, after, strict=True)):
            total += 1
            if reason := difference(left, right):
                if not strict and name in PARTIAL and i in (1, 4, 5):
                    corrected += 1
                    continue
                print(name, i, repr(case.steps[i]), reason)
                failed += 1
    print(
        f"{total-failed-corrected}/{total} styled Markdown wrap screens, {corrected} literal selections, {saves} exact saves."
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument(
        "--strict", action="store_true", help="Report partial formula selections as differences"
    )
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
