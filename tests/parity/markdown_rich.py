"""Compare markup, literal text, revealed Markdown and actual edits."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markdown_images import BINARY, ESC, SAVE, Case, difference, run

TARGET = "lead\n\nSee <kbd>Alt</kbd> and <sup>123</sup> after <u>[text](#end)</u>\n\n# End\n"
MATH = "top\n\n$y= \\alpha + \\theta$ and **strong**\n\n$$\n\\frac{a+b}{c} = \\sqrt{x}\n$$\n\nend\n"
SAMPLES = {
    "html": (
        "lead\n\none <b>bold</b>, <em>italic</em>, <i>more</i>, <u>under</u>, <ins>new</ins>\n"
        "two <code>foo</code>, <kbd>keys</kbd>, <mark>hilite</mark>, <strong>yes</strong>\n"
        "three <sub>aex012n</sub> <sup>2+n14i</sup>\n\nend\n"
    ),
    "nested": (
        "lead\n\n<u>one <em>two</em> three</u> <b>here <i>and <u>under</u></i></b>\n"
        "*<em>inline</em>* <strong>**bold**</strong> <b>`code`</b> <u>[link](f)</u>\n"
        "foo <del>strike</del> <s>🌊é</s> <strike>123</strike>\n"
        "<strong><s>here</s></strong> <sub>abc−xy</sub> <sup>4+5=e</sup>\n\nend\n"
    ),
    "unsupported": (
        "lead\n\nfoo <small>Hi</small> <span>text</span> <div>raw</div> <br /> end\n"
        "<code>**Hi** and <b>raw</b></code> <kbd>==test==</kbd> end\n"
        "<kbd><i>K</i></kbd> and `<mark>Hi</mark>`\n\nend\n"
    ),
    "pairs": (
        "lead\n\nfoo <B>Upper</B> and <b title='a > b'>yes</b> and <strong>late</STRONG>\n"
        "misnest <b><em>word</b> things</em> *italic*\n"
        "foo <b>not closed <br> <b /> <u>adjacent</u><u>pairs</u>\n"
        "<code>x and <i>unclosed</i>\n\nend\n"
    ),
    "br": "lead\n\na<br>b<br/>c<br />d<BR>e\n\nline <br> text\n\n<br/>\n\nend\n",
    "links": (
        "lead\n\n[**OK**](a) and *see [this](b)* and `abc`\n"
        "# title **word** and `code`\n\nText `code`trailing and ~~strike~~\n\nend\n"
    ),
    "last-line": "start\n\nFinal **line**: [link](x) <kbd>Alt</kbd> *em* `src`",
    "keyboard": "Start\n\nPress <kbd>Ctrl</kbd> + <kbd>C</kbd> or <code>cmd</code>.\n\nEnd\n",
    "marks": "top\n\n*<kbd>Ctrl</kbd>* **<kbd>Alt</kbd>** <mark><kbd>Q</kbd></mark>\n\nEnd\n",
    "heading": (
        "## Nested [**title**](#x) and **test**\n\n<strong>plain</strong> or <i><ins>combination</ins></i>.\n"
        "**bold** inside *em* and `code`.\n\n# X\n"
    ),
    "example": (
        "top\n\nEscaped \\<kbd>Alt</kbd>, `<i>literal</i>` and <code>A<B</code>.\n"
        "\n~~~md\n<b>literal</b>\n~~~\n\nend\n"
    ),
    "scripts": (
        "intro\n\nH<sub>2</sub>O, a<sup>n+1</sup>, x<sub>i−1</sub>, "
        "<sub>p𝛑s</sub>, <sup>ĩò</sup>.\n\nend\n"
    ),
    "reveal": "intro\n\n<u>A</u> goes with <kbd>go</kbd> and <mark>paint</mark>.\n\nend\n",
    "match": "intro\n\nfoo ==bar== and <mark>bar</mark>, `bar`, <code>bar</code>.\n\nend\n",
    "images": (
        "top\n\na ![hi](file.png) and [two](file.txt)\n![nope](nope.png)\n"
        "![**bold**](absent.png) + example\nFirst ![size =20x30](missing.md) here\n\nend\n"
    ),
}
STEPS = ("", "2j", "3l", "f<", "l", "i", ESC, "gg", "G")
CASES = {name: Case(text, STEPS) for name, text in SAMPLES.items()}
CASES.update({
    "math": Case(MATH, ("", "G", "gg"), ("markdown_math=true",)),
    "edit": Case(TARGET, ("", "2j", "6l", "rX", SAVE, "u", SAVE, "gg"),
                 writes=(TARGET.replace("kbd>", "kXd>", 1), TARGET)),
    "last": Case(TARGET, ("", "2j", "$", "h", "h", "h", "h", "gg")),
    "search": Case(SAMPLES["match"], ("", "/bar", "\r", "n", "n", "n", ":nohlsearch\r", "gg")),
    "raw": Case(TARGET, ("", "2j", "4l", "ll", ":markdown-conceal\r", ":markdown-conceal\r",
                         ":nowrap\r", "gg", ":wrap\r")),
})


ALERTS = """lead

> [!NOTE]
> first *line* with [a **link**](doc.txt)
> second
>
> third

> [!tip]
> hint

>[!IMPORTANT]
> marked

> [!Warning]
> careful

> [!CAUTION]
> error

> [!NOPE]
> plain

end
"""
NESTED = "lead\n\n> [!NOTE]\n> outer\n> > [!warning]\n> > inner\n> continues\n> > nested again\n> text\n\nend\n"
MESSAGE = "top\n\n> [!CAUTION]\n> edit caution\n> more\n\n# End\n"
ORDINARY = "top\n\n> plain\n> [!TIP]\n> plain again\n\n> [!NOTE] suffix\n> next\n\nhello\n> [!TIP]\n> tip\n\nend\n"
INDENT = "top\n\n  > [!NOTE]\n  > indent\n\n>   [!NOTE]   \n> yes\n\n>\t[!TIP]\n> tab\n\n   >[!WARNING]\n   > caution\n\nend\n"
COMPACT = "top\n\n> [!NOTE]\n> Caution\n> [!WARNING]\n> Danger\n\n> [!TIP]\n>\n> nested\n\nend\n"
EDGE = "top\n\n> [!IMPORTANT]\n> αβ γδ, 控制 ✨ !\n> hello world long line to wrap.\n\nend\n"
FENCES = "top\n\n> [!NOTE]\n> lead\n\n```md\n> [!TIP]\n> raw\n```\n\n    > [!TIP]\n\nend\n"

CASES.update({
    "alert-kinds": Case(ALERTS, ((94, 33), "2j", "l", "l", "j", "j", "2j", "G", "gg")),
    "alert-nested": Case(NESTED, ("", "2j", "2j", "l", "l", "j", "0", "j", "j", "gg")),
    "alert-body": Case(ORDINARY, ("", "G", "gg", "3j", "2l", "j", "gg")),
    "alert-spaces": Case(INDENT, ("", "2j", "l", "l", "2l", "3j", "3j", "3j", "gg")),
    "alert-compact": Case(COMPACT, ("", "2j", "j", "j", "j", "3j", "gg")),
    "alert-tiny": Case(EDGE, ((22, 10), (13, 10), "2j", "l", "j", "k", "gg")),
    "alert-wrap": Case(EDGE, ((28, 13), ":nowrap\r", "2j", ":wrap\r", "gg")),
    "alert-fences": Case(FENCES, ("", "2j", "j", "5j", "gg")),
    "alert-off": Case(MESSAGE, ("", "2j", "j", ":markdown-conceal\r", "gg"), ("markdown_conceal=false",)),
    "alert-edit": Case(MESSAGE, ("", "2j", "4l", "rT", SAVE, "u", SAVE, "gg"),
                       writes=(MESSAGE.replace("CAUTION", "TAUTION"), MESSAGE)),
    "alert-select": Case(MESSAGE, ("", "2j", "v", "l", "j", ESC, "V", "k", ESC, "gg")),
    "alert-search": Case(MESSAGE, ("", "/CAUTION", "\r", "n", "gg", ":nohlsearch\r")),
    "alert-split": Case(EDGE, ("", ":vsplit\r", "2j", ":markdown-conceal\r", "\x17w", "gg")),
})


MARKS = (
    "lead\n\nbefore ==marked== after\n==one== ==two==\n==unclosed\n====\n"
    "\\==literal\\== ==marked==\n\\\\==marked==\n== text ==\nx == y and ==marked== end\n"
    "==héllo==\nsee `==code==` here\n<!-- ==x== -->\n\n<div>\n==stay==\n</div>\n\n"
    "see [a](http://example.invalid/==b==) end\n\nlast\n"
)
NESTED_MARKS = (
    "lead\n\n==**here**==\n==[yes](a.md)==\n==one==two==three==\n=eq== ==foo==\n\n"
    "```\n==no==\n```\n\n==alpha\nbeta==\n\nend\n"
)
MARK_STEPS = ("", "2j", "w", "l", "i", ESC, "gg", ":markdown-extended-marks\r", "G")
CASES.update({
    "marks-literal": Case(MARKS, MARK_STEPS),
    "marks-nested": Case(NESTED_MARKS, MARK_STEPS),
    "marks-light": Case(MARKS, MARK_STEPS, ("theme=github-light.json",)),
    "marks-edit": Case(MARKS, ("", "2j", "fm", "x", SAVE, "u", SAVE, "gg"),
                       writes=(MARKS.replace("marked", "arked", 1), MARKS)),
})

# The two windows alternate between source and formatted presentation.
# Each raw fragment must fit in the narrower half of the terminal.
F6 = "\x1b[17~"
SWITCH = "\x17w"
TOGGLES = {
    "Frontmatter": ("---\ntitle: Draft\nready: true\n---\n\nend\n", "title: Draft"),
    "Tables": ("top\n\n| Name | Score |\n| :--- | ---: |\n| apple | 12 |\n\nend\n", "| Name | Score |"),
    "Mermaid": ("top\n\n~~~mermaid\nflowchart LR\n A --> B\n~~~\n\nend\n", "flowchart LR"),
    "Math": ("intro\n\nenergy $E = mc^2$ rest\nmore\n", "$E = mc^2$"),
    "Conceal": (TARGET, "<kbd>Alt</kbd>"),
    "ExtendedMarks": ("lead\n\nbefore ==marked== after\n\nend\n", "==marked=="),
}
for action, (content, _) in TOGGLES.items():
    command = ":markdown-" + ("extended-marks" if action == "ExtendedMarks" else action.lower()) + "\r"
    options = (f'keys.normal.F6="ToggleMarkdown{action}"', "markdown_math=true", "markdown_extended_marks=true")
    CASES["toggle-" + action] = Case(
        content, ("G", F6, command, ":vsplit\r", "G", F6, SWITCH, command, SWITCH, F6), options,
    )


def check_panes(name, frames):
    marker = TOGGLES[name.removeprefix("toggle-")][1]
    # A new split starts at line one and reveals a frontmatter block.
    # Move both cursors away before testing the pane-local settings.
    initial = 1 if name == "toggle-Frontmatter" else 0
    for frame, expected in zip(frames, (0, 1, 0, initial, 0, 1, 1, 2, 2, 1), strict=True):
        count = sum(row.count(marker) for row in frame[0][:-2])
        assert count == expected, (name, count, expected, frame[0])
        assert "[+]" not in frame[0][-2]


def compare(red, names, themes):
    total = failed = saves = 0
    for name in names:
        if themes:
            text = SAMPLES["html"] + SAMPLES["links"] + "\n" + ALERTS
            case = Case(text, ((96, 44), "2j", "5l", "gg"), (f"theme={name}.json",))
        else:
            case = CASES[name]
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        if not themes and name.startswith("toggle-"):
            check_panes(name, expected)
            check_panes(name, actual)
        saves += len(case.writes)
        for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if reason := difference(left, right):
                print(name, i, repr(case.steps[i]), reason)
                failed += 1
    print(f"{total-failed}/{total} styled Markdown screens and {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--all-themes", action="store_true")
    args = parser.parse_args()
    if args.all_themes:
        root = Path(__file__).resolve().parents[2] / "runtime/themes"
        compare(args.red.resolve(), args.names or sorted(p.stem for p in root.glob("*.json")), True)
    else:
        compare(args.red.resolve(), args.names or CASES, False)
