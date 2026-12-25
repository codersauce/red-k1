"""Check terminal Markdown tables, cell positions and exact yanked bytes."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BINARY, Case, difference, pointer, trial

BASIC = "| Name | Value |\n|---|---|\n| one | 1 |\n| two | 2 |"
GRID = "Name\tValue\none\t1\ntwo\t2"
STACKED = "Name\none\nValue\n1\nName\ntwo\nValue\n2"
EMPTY = "A | B | C\n--|--|--\none || three\n| left |right||\n| |mid|last|\n| x |y|z|"
ALIGN = "A | B | C\n:--|:--:|--:\none | az | 1\n| x |🎧|z|"
WRAP = "| Name | Notes |\n|---|---|\n| abc | one two three |\n| xyz | second item |"
BOTH = "| Name | Value |\n|---|---|\n| first second third | value one two |\n| two | 2 |"
STYLES = "| **Name** | Value | Type |\n|:---|---:|---|\n| [one](a.txt) | *value* | ~~gone~~ |\n| π | 🌊 | `code` |"
CASES = {}
ORIGINAL_COPY = {}


def add(name, source, expected, width=42, steps=("g", "v", "G", "y"), *, raw=None):
    CASES[name] = Case(source, steps, expected, "V" in steps, "markdown", kind="agent", width=width)
    if raw is not None:
        ORIGINAL_COPY[name] = raw


add("basic", BASIC, GRID)
add("fit", BASIC, GRID, 16)
add("tiny", BASIC, STACKED, 12)
add("stack", BASIC, STACKED, 15)
add("one", "|one|\n|---|\n|two|", "one\ntwo")
add("bare", "a|b\n-|-\nc|d", "a\tb\nc\td")
add("title", "a|b\n-|-", "a\tb")
add("before", "Before\n\n| First | Second |\n|---|---|\n| a | b |\n\nAfter",
    "Before\n\nFirst\tSecond\na\tb\n\nAfter")
add("escaped", "Key | Example\n:-- | ---\nitem | `a\\|b`\ncat | b\\|c &amp; d", "Key\tExample\nitem\ta|b\ncat\tb|c & d")
add("quote", "> |a|b|\n> |--|--|\n> |1|x|", "a\tb\n1\tx")
add("align", ALIGN, "A\tB\tC\none\taz\t1\nx\t🎧\tz")
add("styles", STYLES, "Name\tValue\tType\none\tvalue\tgone\nπ\t🌊\tcode", 60)
add("long-word", "Name | LongestWordSpan\n---|---\none | alpha beta gamma delta\nzero | 3",
    "Name\none\nLongestWordSpan\nalpha beta gamma delta\nName\nzero\nLongestWordSpan\n3", 23)
add("blank-records", EMPTY, "A\none\nB\n—\nC\nthree\nA\nleft\nB\nright\nC\n—\nA\n—\nB\nmid\nC\nlast\nA\nx\nB\ny\nC\nz", 18)

# Every case checks both the first saved file and the restored original.
# Use explicit expected text for both editors where Red drops separators
# or copies physical wraps as if they belonged to separate data rows.
add("missing", EMPTY, "A\tB\tC\none\t\tthree\nleft\tright\t\n\tmid\tlast\nx\ty\tz",
    raw="A\tB\tC\none\tthree\nleft\tright\nmid\tlast\nx\ty\tz")
add("short-row", "|left|mid|right|\n|-|-|-|\nonly | second\nshort end\nnext | three | four | five",
    "left\tmid\tright\nonly\tsecond\t\nshort end\t\t\nnext\tthree\tfour", 36,
    raw="left\tmid\tright\nonly\tsecond\nshort end\nnext\tthree\tfour")
add("empty-middle", "|A|B|C|\n|-|-|-|\n|one||three|\n|four|five|six|",
    "A\tB\tC\none\t\tthree\nfour\tfive\tsix", raw="A\tB\tC\none\tthree\nfour\tfive\tsix")
add("wrapped", WRAP, "Name\tNotes\nabc\tone two three\nxyz\tsecond item", 20,
    raw="Name\tNotes\nabc\tone two\nthree\nxyz\tsecond\nitem")
add("wide", WRAP, CASES["wrapped"].expected, 84)
add("both", BOTH, "Name\tValue\nfirst second third\tvalue one two\ntwo\t2", 28,
    raw="Name\tValue\nfirst second\tvalue one\nthird\ttwo\ntwo\t2")
add("both-wide", BOTH, CASES["both"].expected, 84)
add("wrap-word", WRAP, "abc\tone two three", 20, ("g", "j", "V", "j", "y"),
    raw="abc\tone two\nthree")
add("wrap-label", BOTH, "first second third\tvalue one two", 28,
    ("g", "j", "v", "j", "$", "y"), raw="first second\tvalue one\nthird\ttwo")
add("wrap-part", BOTH, "rst second\tvalue one\nthird\ttwo", 28, ("g", "j", "2l", "v", "j", "$", "y"))
add("wrap-first", WRAP, "abc\tone two", 20, ("g", "j", "v", "$", "y"))
add("wrap-fragment", WRAP, "three", 20, ("g", "3j", "v", "$", "y"))
add("record-value", BASIC, "one", 12, ("g", "j", "v", "$", "y"))
add("link", STYLES, "one", 60, ("g", "]l", "v", "2l", "y"))
add("right", ALIGN, "1", 42, ("g", "$", "j", "v", "$", "y"))
add("emoji", ALIGN, "🎧\tz", 42, ("g", "j", "j", "l", "v", "l", "y"))


# Verify table recognition and surrounding paragraphs independently.
add("more-case-spacing", "|   a   | b |\n|:---|---:|\n| one   two | many    spaces |",
    "a\tb\none two\tmany spaces", 42)
add("more-multi", "A|B\n-|- \n1|2\n\n## After\n\nName|Value\n--|--\nx|y",
    "A\tB\n1\t2\n\nAfter\n\nName\tValue\nx\ty", 42)
add("more-wrap-before", "Paragraph\nname|first|second\n---|---|:---:\none|héllo 🌊|fine words",
    "Paragraph name|first|second ---|---|:---: one|héllo 🌊|fine words", 34)
add("more-blankheader", "|A||C|\n|-|-|-|\n|one|two|three|",
    "A\t\tC\none\ttwo\tthree", 44, raw="A\tC\none\ttwo\tthree")
add("more-blankright", "|A|B| |\n|:-|:-:|-:|\n|one|two|three|\n|four|five| |",
    "A\tB\t\none\ttwo\tthree\nfour\tfive\t", 42, raw="A\tB\none\ttwo\tthree\nfour\tfive")
add("more-quoted", "before\n\n> Title\n>\n> Name | Value\n> ---|---\n> lower | `right`\n\nnext",
    "before\n\nTitle\n\nName\tValue\nlower\tright\n\nnext", 38)
add("more-alignright", "ID | Name | Count | Tone\n---:|:--|:-:|:-\na | b | 123 | light\nc|d|456|dark",
    "ID\tName\tCount\tTone\na\tb\t123\tlight\nc\td\t456\tdark", 33)
add("more-blankfirst", "| | Field |\n|---|---|\n| | only |\n| first | second |",
    "\tField\n\tonly\nfirst\tsecond", 32, raw="Field\nonly\nfirst\tsecond")
add("more-styles-more", "Key|Details\n---|---\n**bold**|A `code` and *em*\n\\*hi\\*|&amp; &#x1f30a; e&#769;",
    "Key\tDetails\nbold\tA code and em\n*hi*\t& 🌊 é", 46)
add("more-title", "[Name](a.txt) | **Price**\n:--- | ---:\nApple|$1\nBerry|$2",
    "Name\tPrice\nApple\t$1\nBerry\t$2", 32)
add("more-shortest", "| left | right |\n|---|---|\n|one|two|\n\nEnd",
    "left\none\nright\ntwo\n\nEnd", 15)
add("more-columns", "a|b|c|d|e|f|g\n-|-|-|-|-|-|-\n1|2|3|4|5|6|7",
    "a\n1\nb\n2\nc\n3\nd\n4\ne\n5\nf\n6\ng\n7", 36)
add("more-plain", "first | second\n---+---\none | two\n\nfoo | bar\nnot | a | delimiter",
    "first | second ---+--- one | two\n\nfoo | bar not | a | delimiter", 41)
add("more-code-tail", "|x|y|\n|---|---|\n|1|2|\n```\nliteral\n```",
    "x\ty\n1\t2\n\nliteral", 42)
add("more-body-head", "alpha | beta\n---|---\n1|2\n# Outside\nmore",
    "alpha\tbeta\n1\t2\n\nOutside\n\nmore", 42)
add("more-uri", "A | Link\n---|---\none | see src/first.rs:2 and [other](file.txt)\ntwo | checked",
    "A\tLink\none\tsee src/first.rs:2 and other\ntwo\tchecked", 40)
add("more-emoji", "Header|Value\n---|---\né|🌊\n犬|👋🏾",
    "Header\tValue\né\t🌊\n犬\t👋🏾", 33)
add("more-blankrow", "A|B\n---|---\n1|2\n| |\n|\n||\n3|4",
    "A\tB\n1\t2\n\t\n\n| || 3|4", 42, raw="A\tB\n1\t2\n\n| || 3|4")


def click(x):
    return pointer(x, 3) + pointer(x, 3, release=True)


for name, keys, copied in (
    ("header-right", ("4l", "v", "$"), "Value"),
    ("header-cross", ("2l", "v", "3l"), "me\tVa"),
    ("header-back", ("$", "v", "5h"), "e\tValue"),
    ("header-rule", ("V", "j"), "Name\tValue\none\t1"),
    ("row-left", ("j", "v", "2l"), "one"),
    ("row-right", ("4l", "j", "v", "$"), "1"),
    ("last", ("G", "v", "0"), "two\t2"),
    ("search", ("/Value", "\r", "v", "$"), "Value"),
    ("search-item", ("/wo", "\r", "v", "l"), "wo"),
    ("search-next", ("/Value", "\r", "n", "v", "l"), "Va"),
    ("search-boundary", ("/eV", "\r", "v", "l"), "Na"),
    ("gap-left", (click(7), "v", "$"), "e\tValue"),
    ("gap-right", (click(8), "v", "$"), "Value"),
    ("pointer", (click(11), "v", "$"), "alue"),
):
    add(name, BASIC, copied, steps=("g", *keys, "y"))


def checked_notice(grid, case):
    """Check the right-aligned count against this editor's verified register."""
    rows, cursor, native, cells = grid
    assert case.expected.isascii()
    count = len(case.expected.splitlines())
    if count == 1 and not case.lines:
        label = f"Copied {len(case.expected)} characters"
    else:
        label = f"Copied {count} line" + ("s" if count != 1 else "")
    text = f" {label} "
    start = case.width - 1 - len(text)
    assert start > 0 and rows[1][:case.width] == "─" * start + text + "─"
    strip = [c for c in cells if c[0] == 2 and c[1] < case.width]
    assert len(strip) == case.width
    # Every cell in each of the two runs retains its exact style. Compare
    # those styles too, even if one count is wider than the other.
    for x, cell in enumerate(strip):
        sample = strip[start] if start <= x < case.width - 1 else strip[0]
        assert cell[1] == x and cell[2] == rows[1][x] and cell[3:] == sample[3:]
    kept = [c for c in cells if c[0] != 2 or c[1] >= case.width]
    return ([rows[0], rows[1][case.width:], *rows[2:]], cursor, native,
            [strip[0][3:], strip[start][3:], *kept])


def compare(red, names, strict, theme=None):
    direct = controlled = raw = changed = 0
    for name in names:
        case = CASES[name]
        reference = case._replace(expected=ORIGINAL_COPY.get(name, case.expected))
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-table-") as temp:
            home = Path(temp).resolve() / "home"
            a = trial(red, True, home, reference, theme)
            home.rename(home.with_name("original"))
            b = trial(BINARY, False, home, case, theme)
            changed += reference.expected != case.expected
            for i, (left, right) in enumerate(zip(a, b, strict=True)):
                diff = difference(left, right)
                adjusted = (name in ORIGINAL_COPY and reference.expected.count("\n") != case.expected.count("\n")
                            and i >= len(case.steps) - 1 and "Copied " in left[0][1][:case.width])
                if adjusted:
                    old = checked_notice(left, reference)
                    new = checked_notice(right, case)
                else:
                    old, new = left, right
                if name in ORIGINAL_COPY and i in (len(a) - 4, len(a) - 3):
                    # The paste and its first save can also differ. Compare
                    # the panel in full while the independently checked
                    # text occupies the adjacent file. Then compare undo.
                    width = case.width
                    def panel(grid):
                        labels = [s[:width] for s in grid[0][:-2]]
                        colors = [p for p in grid[3] if p[0] <= len(labels) and p[1] < width]
                        if adjusted:
                            labels[1] = ""
                            colors = [p for p in colors if p[0] != 2]
                        return labels, colors
                    assert panel(left) == panel(right), (name, i)
                    if adjusted:
                        assert old[3][:2] == new[3][:2]
                    controlled += 1
                    raw += diff is not None
                elif adjusted:
                    assert old == new, (name, i, diff)
                    controlled += 1
                    raw += diff is not None
                else:
                    assert not diff, (name, i, diff)
                    direct += 1
    print(f"{len(names)} table selections, {direct} direct and {controlled} independent screens, "
          f"{2*len(names)} saves per editor, {changed} different yanks, {raw} raw differences.")
    if strict and raw:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--theme")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict, args.theme)
