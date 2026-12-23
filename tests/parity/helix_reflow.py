"""Reflow the selected fragments and check text, ranges, cursor and one undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_typed import BINARY, ESC, SOURCE, SPLIT, Case, check_bytes, difference, run

CASES = {}


def example(name, text, width, result, select="%", undone=None):
    command = ":reflow" if width is None else f":reflow {width}"
    CASES[name] = Case(text, (select, command), result, undone)


PROSE = "one two three four\n"
SHORT = "one two\nthree\nfour\n"
example("one", PROSE, 9, SHORT, "x")
example("configured", PROSE, None, SHORT, "x")
example("zero", PROSE, 0, "\n".join("onetwothreefour") + "\n", "x")
example("whole", "one two\nthree four\n", 6, "one\ntwo\nthree\nfour\n")
example("large", SOURCE, 2**64 - 1, "b c a\n")
example("beyond", SOURCE, 4000, SOURCE, "x")
example("plus", "34 9 2016 410\n", "+5", "34 9\n2016\n410\n", "x")
for name, arg in (("extra", "3 4"), ("negative", "-1"), ("bad", "width"), ("overflow", 2**64)):
    example(name, SOURCE, arg, SOURCE, "x")

example("tabs", "\tfoo\tbar  baz\n", 7, "\tfoo\tbar\nbaz\n", "x")
example("indent", "   one  two three   four\n   five six seven\n", 12,
        "   one  two\n   three\n   four five\n   six seven\n")
example("mixed-indent", "    some  words\n  next  end\n", 7, "    \n  some\n  words\n  next\n  end\n")
example("comment", "// one two three\n", 7, "// \none two\nthree\n", "x")
example("list", "- one two three\n  four five six\n", 7, "- one\n  two\n  three\n  four\n  five\n  six\n")
example("unicode", "日記 👋🏿 🪴 Hi πς 漢A\n", 6, "日記\n👋🏿\n🪴 Hi\nπς 漢A\n", "x")
example("multiline", "## one  two\r\n## three   four\r\n", 11, "## one  two\n## three\n## four\n")
example("missing-lf", PROSE[:-1], 9, SHORT[:-1])
example("emoji", "ab🌊cd 荷花 mixedΣ É\n", 4, "ab🌊\ncd\n荷花\nmixe\ndΣ É\n", "x")
example("spaces", "a     red  b  the  \n", 7, "a\nred  b\nthe\n", "x")
example("whitespace", " \n  \n  \n", 2, " \n")
example("crlf", "hello-people\r\nend\r\n", 7, "hello-p\neople\nend\n")
example("split", "abc def ghi\nxyz xyz hello\n", 6, "abc\ndef\nghi\nxyz\nxyz\nhello\n", SPLIT)
example("rotate", "al fa βγι η\n田月 光流 天光\n两个 ok\n", 4,
        "两个\nok\nal\nfa\nβγι\nη\n田月\n光流\n天光\n", SPLIT + ESC + ")",
        "两个 ok\nal fa βγι η\n田月 光流 天光\n")
CASES["select"] = Case("abc def ghi\nxyz xyz hello\n", ("%v", ":reflow 4", "d"), "",
                       "abc\ndef\nghi\nxyz\nxyz\nhell\no\n")
for name, select in (("subset", "4lv12l"), ("reverse", "17lv10h")):
    example(name, "16. alpha bravo charlie! oo\n", 6, "16. alpha\nbravo\ncharlie! oo\n", select)

example("punctuation", "A long-last-word breaks words 🇪🇺🙃\n", 10,
        "A\nlong-last-\nword\nbreaks\nwords 🇪🇺🙃\n", "x")
example("gap", "### title\n\n### ✨1 and ✨2\n", 8, "### \ntitle\n### ✨1\nand ✨2\n")
example("empty", "\n\n", 9, "")
CASES["empty-document"] = Case("", (":reflow 4",))
example("search", "Before 1: one two three 2: four five six\n", 6, "Before 1: one\ntwo\nthree 2: four\nfive\nsix\n",
        "%s[a-z]+ [a-z]+ [a-z]+\r")
example("long", "Long words " * 50 + "\n", 30,
        "Long words Long words Long\nwords Long words Long words\n" * 10, "x")
example("escapes", "\x1b[31mred\x1b[0m and \x1b[32mgreen\x1b[0m\n", 6,
        "\x1b[31mred\x1b[0m\nand\n\x1b[32mgreen\x1b[0m\n")
example("soft", "a\u00adbcdefghijklmnop\n", 3, "a\u00adb\ncde\nfgh\nijk\nlmn\nop\n")


def check_marker(name, step, before, after):
    # Only the cells corresponding to real ESC or soft hyphen bytes may
    # change. Preserve the original selection backgrounds and save notices.
    case = CASES[name]
    body = case.changed if step in (1, 2) else case.text
    marks = {(y, x) for y, line in enumerate(body.split("\n"), 1)
             for x, char in enumerate(line, 4) if char in "\x1b\u00ad"}
    rows, cursor, native, cells = before
    visible = rows.copy()
    painted = []
    for y, x, c, flags, fg, bg in cells:
        if (y, x) in marks:
            line = visible[y - 1]
            assert c == line[x] == " "
            c = "·"
            visible[y - 1] = line[:x] + c + line[x + 1:]
            if fg == b"217;217;223":
                fg = b"218;218;222"
        painted.append((y, x, c, flags, fg, bg))
    assert marks and after == (visible, cursor, native, painted), (name, step)


def compare(red, names, strict):
    total = failed = corrected = 0
    for name in names:
        case = CASES[name]
        before, saved = run(red, True, case)
        check_bytes(name, case, saved)
        after, saved = run(BINARY, False, case)
        check_bytes(name, case, saved)
        for i, (a, b) in enumerate(zip(before, after, strict=True)):
            total += 1
            if a == b:
                continue
            if not strict and name in ("escapes", "soft"):
                check_marker(name, i, a, b)
                corrected += 1
            else:
                print(name, i, difference(a, b))
                failed += 1
    print(f"{total-failed-corrected}/{total} Helix reflow screens, {corrected} visible controls, {2*len(names)} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
