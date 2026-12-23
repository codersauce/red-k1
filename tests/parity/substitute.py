"""Compare Ex replacements, confirmation, caret position and undo through a live terminal."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from lua_host import frame
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

ESC = "\x1b"
TEXT = "foo bar foo\n  xfoo y\nbaz foo fOo\n"
WHOLE = TEXT.replace("foo", "X")
FIRST = TEXT.replace("foo", "X", 1)
ROW = TEXT.replace("foo", "X", 2)
FAR = "foo\n" + "other\n" * 40 + "foo\n"
MARKED = "😀 value one\r\n😀 value two\r\n😀 value three\r\n"
LONGER = ":%s/value/longer_value/g"
EXPANDED = MARKED.replace("value", "longer_value")


@dataclass(frozen=True)
class Case:
    steps: tuple
    source: str
    written: str
    undone: str


def change(*steps, source=TEXT, written=None, undone=None):
    return Case(steps, source, written if written is not None else source, undone if undone is not None else source)


CASES = {
    "utf-mark": change("j8l", "ma", LONGER, "`a", "u", "`a", "\x12", "`a",
                       source=MARKED, written=EXPANDED),
    "mark-delete": change("j8l", "ma", LONGER, "`a", "x", "u", "u", "`a", "\x12", "`a", "x",
                          source=MARKED, written=EXPANDED.replace("two", "to"), undone=EXPANDED),
    "mark-newline": change("j8l", "ma", r":%s/value/part\rvalue/g", "`a", "u", "`a", "\x12", "`a",
                           source=MARKED, written=MARKED.replace("value", "part\r\nvalue")),
    "mark-accent": change("5l", "ma", ":%s/🚀/go/g", "`a", "u", "`a", "\x12", "`a",
                          source="foo éx 🚀\nö 🚀\r\n", written="foo éx go\nö go\r\n"),
    "visual-breaks": change("Vj", r":s/ /\r/g", source="one two\nthree four\nkeep same",
                            written="one\ntwo\nthree\nfour\nkeep same"),
    "visual-crlf": change("Vj", r":s/ /\r/g", source="one two\r\nthree four\r\nkeep same",
                          written="one\r\ntwo\r\nthree\r\nfour\r\nkeep same"),
    "word-confirm": change(r":%s/\b/_/gc", "n", "y", "l", written=TEXT.replace("foo bar", "foo_ _bar")),
    "apostrophe": change(r":s'a\'bc'a\'bcX'g", source="a'bc a'bc\n", written="a'bcX a'bcX\n"),
    "emoji-delimiter": change(":s🚀foo🚀x🚀g", written=TEXT.replace("foo", "x", 2)),
    "greek": change(":%s/Α/B/gi", source="A α α\nA β α\n", written="A B B\nA β B\n"),
    "current": change("j3l", ":s/foo/X/", written=TEXT.replace("xfoo", "xX")),
    "first": change(":%s/foo/X/", written="X bar foo\n  xX y\nbaz X fOo\n"),
    "global": change(":%s/foo/BARBAZ/g", written=TEXT.replace("foo", "BARBAZ")),
    "clamp": change("G$", ":1,7 s/foo/X/gi", written=WHOLE.replace("fOo", "X")),
    "numeric": change("G$", ":1,2s/foo/Z/g", written=TEXT.replace("foo", "Z", 3)),
    "spaces": change(":1,2   s/foo/Y/g", written=TEXT.replace("foo", "Y", 3)),
    "leading": change(":   s/foo/Y/g", written=TEXT.replace("foo", "Y", 2)),
    "longer": change("6l", ":s/foo/123456/", written=TEXT.replace("foo", "123456", 1)),
    "shorter": change("8l", ":s/foo//g", written=TEXT.replace("foo", "", 2)),
    "same": change("8l", ":%s/foo/foo/g"),
    "missing": change(":s/none/X/"),
    "suppress": change(":s/none/X/e"),
    "case": change(":set ignorecase", ":%s/FOO/X/g"),
    "word": change(r":s/(\w+) (\w+)/$1世界$2/", written=TEXT.replace("foo bar", "foo世界bar")),
    "braces": change(r":s/(\w+) (\w+)/${1}世界${2}/", written=TEXT.replace("foo bar", "foo世界bar")),
    "groups": change("2j", r":%s/(\w+)\s+(\w+)/$2→$1/g", written="bar→foo foo\n  y→xfoo\nfoo→baz fOo\n"),
    "named": change(r":s/(?P<item>foo)/[$item]/g", written=TEXT.replace("foo", "[foo]", 2)),
    "cash": change(":s/(foo)/$$$1:$0/", written=TEXT.replace("foo", "$foo:foo", 1)),
    "optional": change(":s/(f)(z)?oo/$1$2/", written=TEXT.replace("foo", "f", 1)),
    "star": change(":%s/a*/#/g", source="aa  b\ncaa\n", written="# # #b#\n#c#\n"),
    "boundaries": change(r":%s/\b/|/g", source="é a\n", written="|é| |a|\n"),
    "zero-width": change(":%s/^/>/g", source="a\n\nb", written=">a\n>\n>b"),
    "eof": change(":%s/$/!/g", source="a\n\nb", written="a!\n!\nb!"),
    "crlf": change(r":%s/:/\r/g", source="a:b\r\nc:d\r\ne:f", written="a\r\nb\r\nc\r\nd\r\ne\r\nf"),
    "mixed": change(r":%s/:/\r/g", source="one:two\r\nthree:four\nfive:six",
                    written="one\r\ntwo\r\nthree\nfour\nfive\r\nsix"),
    "literal-cr": change(r":%s/\r/X/g", source="one\r\ntwo\r\n"),
    "slash": change(r":%s/foo\/bar/baz\/quux/", source="foo/bar\nbar/foo\n", written="baz/quux\nbar/foo\n"),
    "backslash": change(r":s/foo/slash\\/g", written=TEXT.replace("foo", "slash\\", 2)),
    "escapes": change(r":s/foo/xx\n\r\\r/", written=TEXT.replace("foo", "xx\\n\n\\r", 1)),
    "under": change(":s_foo_A_g", written=TEXT.replace("foo", "A", 2)),
    "unicode": change("5l", ":%s§é§👋§g", source="é élève / café\n👋 x\n", written="👋 👋lève / caf👋\n👋 x\n"),
    "width": change("5l", ":s/👋/👋👋/g", source="a 👋 étab\nélève tea\n", written="a 👋👋 étab\nélève tea\n"),
    "tab": change("0l", ":s/foo/X/g", source="\tfoo\tfoo\n", written="\tX\tX\n"),
    "visual": change("vjj", ":s/foo/X/g", written=WHOLE),
    "reverse": change("G", "Vkk", ":s/foo/X/g", written=WHOLE),
    "block": change("\x16jj", ":s/foo/X/g", written=WHOLE),
    "marks": change("G", "Vkk", ESC, "G", ":'<,'>s/foo/X/g", written=WHOLE),
    "confirm": change(":%s/foo/Z/gc", "y", "n", "a", written="Z bar foo\n  xZ y\nbaz Z fOo\n"),
    "all": change(":%s/foo/BAR/gc", "a", written=TEXT.replace("foo", "BAR")),
    "decline": change(":%s/foo/Z/gc", "n", "n", "n", "n"),
    "last": change(":%s/foo/L/gc", "n", "l", written=TEXT.replace("bar foo", "bar L")),
    "quit": change(":%s/foo/BAR/gc", "y", "q", written=TEXT.replace("foo", "BAR", 1)),
    "escape": change("G", ":%s/foo/BAR/gc", ESC),
    "stop": change(":s/foo/YES/c", "\x03", ESC),
    "ignore": change(":%s/foo/L/gc", "r", "n", "y", ESC, written=TEXT.replace("bar foo", "bar L")),
    "newlines": change(r":%s/(fo)(o)/$2\r$1/gc", "n", "a",
                       written="foo bar o\nfo\n  xo\nfo y\nbaz o\nfo fOo\n"),
    "accept": change(":%s/foo/hi/gc", "y", "y", "y", "y", written=TEXT.replace("foo", "hi")),
    "far": change(":%s/foo/BAR/gc", "n", "y", source=FAR, written=FAR[:-4] + "BAR\n"),
    "highlight": change("/bar\r", ":s/oo/QQ/gc", "y", "n", written=TEXT.replace("foo", "fQQ", 1)),
    "search": change("/bar\r", ":%s/foo/X/g", "n", written=WHOLE),
    "repeat": change(":s/foo/X/g", "j", ".", written=TEXT.replace("foo", "X", 3), undone=ROW),
    "previous": change("i!", ESC, ":s/foo/XYZ/g", "j", ".",
                       written="!" + TEXT.replace("foo", "XYZ", 3), undone="!" + TEXT.replace("foo", "XYZ", 2)),
    "redo": change(":%s/foo/X/g", "u", "\x12", written=WHOLE),
    "delete-after": change("G$", ":%s/foo/Q/g", "x", written="Q bar Q\n  xQ y\nbaz Q fO\n",
                           undone=TEXT.replace("foo", "Q")),
    "delete-first": change("6l", ":s/foo//g", "x", written=" bar\n  xfoo y\nbaz foo fOo\n",
                           undone=" bar \n  xfoo y\nbaz foo fOo\n"),
    "collapse": change("G$", ":%s/[a-z A-Z]*/Y/g", "x", written="Y\nY\n\n", undone="Y\nY\nY\n"),
    "empty": change("/foo\r", ":s//Z/g"),
    "no-delimiter": change(":s"),
    "open-pattern": change(":s/foo"),
    "open-replacement": change(":s/foo/y"),
    "zero": change(":0s/foo/Y/"),
    "reversed": change(":3,1s/foo/R/"),
    "past": change(":4,10s/foo/Y/"),
    "overflow": change(":222222222222222222222222s/foo/X/"),
    "no-marks": change(":'<,'>s/foo/Y/"),
    "bad-class": change(":%s/[/X/g"),
    "bad-group": change(":s/(/x/"),
    "dollar": change(":$s/foo/X/"),
    "point": change(":.s/foo/X/"),
    "flag": change(":s/foo/X/gn"),
    "upper-flag": change(":s/foo/X/gI"),
    "flag-spaces": change(":%s/foo/x/g c"),
}


def run(exe, reference, case):
    def setup(root, env):
        (root / "demo.txt").write_bytes(case.source.encode())

    flags = ["key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, name="idle", startup_args=["demo.txt"], prepare=setup, options=flags) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"
        ed.send("q")
        ed.sees("NORMAL")
        frames = []
        for step in case.steps:
            ed.send(step + ("\r" if step.startswith(":") else ""), frame=False)
            settle(ed, 0.16)
            frames.append(frame(ed))
        assert path.read_bytes() == case.source.encode()
        for i, text in enumerate((case.written, case.undone)):
            if i:
                ed.send("u", frame=False)
                settle(ed, 0.16)
                frames.append(frame(ed))
            ed.send(":w!\r", frame=False)
            ed.saved(path)
            assert path.read_bytes() == text.encode(), (case.steps, path.read_bytes(), text)
            frames.append(saved_grid(ed, path))
        return frames


def compare(red, names):
    matched = count = 0
    for name in names:
        case = CASES[name]
        old = run(red, True, case)
        new = run(BINARY, False, case)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            count += 1
            if a == b:
                matched += 1
            else:
                print(name, i, difference(a, b))
    print(f"{len(names)} substitutions, {matched}/{count} screens, {2*len(names)} exact saves including undo.")
    if matched != count:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
