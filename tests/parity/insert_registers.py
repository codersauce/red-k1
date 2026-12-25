"""Check explicit Vim Insert register actions with a private protocol 5 client."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from insert_backwards import KEYS, TEXT
from vim_clipboard import BINARY, Case, Mouse, Paste, trial

READ = "\x12"
ESC = "\x1b"
BLOCK = "\x16jly"
FLAGS = (*KEYS, 'keys.insert."Ctrl-r"="InsertRegister"', 'completion.enabled=false')
CASES = {}


def add(name, *steps, text=TEXT, saved=None, clip=None, reads=0, flags=()):
    options = (*FLAGS, *flags)
    if clip is None:
        options += ("clipboard.enabled=false",)
    CASES[name] = Case(steps, saved, text, clipboard=clip, reads=reads, flags=options)


for label, seed, register in (
    ("word", "yiw", '"'), ("number", "yiw", "0"), ("letter", '"ayiw', "a"),
    ("upper", '"ayiw', "A"), ("line", "yy", '"'), ("yank", "yy", "0"),
    ("named-row", '"lyy', "l"), ("block", BLOCK, '"'), ("span", "vjy", '"'),
):
    for suffix, start, ending in (
        ("insert", "j3li", ""), ("count", "j3l3i", ""), ("repeat", "j3li", "j0."),
        ("undo", "j3li", "u"), ("prefix", "j3lib", "j0."),
    ):
        add(label + "-" + suffix, seed, start, READ, register, "X" + ESC, ending)

for label, seed in (("word", "yiw"), ("row", "yy"), ("span", "vjy"), ("block", BLOCK)):
    add("crlf-" + label, seed, "ji", READ, '"X' + ESC, text=TEXT.replace("\n", "\r\n"))
    add("rectangle-" + label, seed, "j\x16jI", READ, '"X' + ESC)
    for cmd in ("c", "i", "a"):
        add("multi-" + label + "-" + cmd, seed, "j\x0e\x0e" + cmd, READ, '"X' + ESC,
            text="ab\ncd\ncd\ncd\n")

for label, text, start, expected in (
    ("extend", "ab\ncd\nefw\n", "G2li", "ab\ncd\nefabw\n  cdX\n"),
    ("unterminated", "ab\ncd\nefw", "G2li", "ab\ncd\nefabw\n  cdX"),
    ("tab", "ab\ncd\n\tq\n", "jli", "ab\ncabd\n cdX   q\n"),
    ("wide", "ab\ncd\n猫q\n", "jli", "ab\ncabd\n猫cdXq\n"),
):
    add("column-" + label, BLOCK, start, READ, '"X' + ESC, text=text, saved=expected)

for kind, seed in (("char", '"ayiw'), ("block", BLOCK), ("line", "yy")):
    name = "a" if kind == "char" else '"'
    for shift, start, tail in (
        ("word", "j3liab", "\x17X"), ("line", "j3liab", "\x15X"),
        ("undo", "j3li", "\x17\x17X"), ("count", "j2i", "X"),
    ):
        add("boundary-" + kind + "-" + shift, seed, start, READ + name, tail + ESC)
    for move in ("<Left>", "<Right>"):
        add("arrow-after-" + kind + move[1:-1], seed, "j3li", READ + name, move, "x\x15Z" + ESC)
        add("arrow-before-" + kind + move[1:-1], seed, "j3l3a", move, READ + name, "X" + ESC)
    add("motion-" + kind, seed, "j2A", "<Left>", "x", READ + name, ESC)
    add("count-before-" + kind, seed, "j3l3iab", "<Left>", READ + name, "x" + ESC)
    add("multi-fewer-" + kind, seed, "j\x0e\x0e\x0ea", READ + name, "X" + ESC, text="ab\ncd\ncd\ncd\n")

add("direct", '"ayiw', "j3li", "<F12>", "X" + ESC, "j0.", flags=('keys.insert.F12={InsertFromRegister="a"}',))
add("different", "yiw", "j3li", READ, '"' + ESC, "j0yiw.", saved="above word\nfooabove bar baz\nabovebelow text qq\n")
add("mixed", '"ayiw', "yy", "j3li", READ, "a", READ, '"X' + ESC, "j0.")
add("macro", '"ayiw', "jqqi", READ, "aX" + ESC, "qj0@q")
add("empty-repeat", "j3i", READ, "zX" + ESC, "j0.")
for label, name in (
    ("absent", "z"), ("discard", "_"), ("small", "-"), ("unsupported", "%"), ("invalid", "!"),
    ("unicode", "ß"), ("expression", "="), ("system", "+"), ("primary", "*"),
):
    add("error-" + label, "j3li", READ + name, "X" + ESC, saved="above word\nfooX bar baz\nbelow text qq\n")

for label, key in (("esc", ESC), ("erase", "<BS>"), ("tab", "<Tab>"), ("left", "<Left>"),
                   ("paste", Paste("a")), ("control", "\x03")):
    add("cancel-" + label, '"ayiw', "j3li", READ, key, "X" + ESC)
add("release", "i", READ, Mouse("Up", 4, 0), "a" + ESC, "j0.", text="one\ntwo\n", saved="aone\natwo\n")
add("cancel-repeat", "i", READ, ESC, "a" + ESC, "j0.", text="one\ntwo\n", saved="aone\natwo\n")
add("paste-repeat", "i", READ, Paste("wa"), "a" + ESC, "j0.", text="one\ntwo\n", saved="waaone\nwaatwo\n")
for name, key in (("again", READ), ("before", "\x0f"), ("after", "\x10")):
    add("modifier-" + name, '"ayiw', "j3li", READ, key, "aX" + ESC)

for label, register in (("default", '"'), ("system", "+"), ("primary", "*")):
    for kind, clip in (("empty", ""), ("word", "λ!"), ("rows", "A\nB\n"), ("span", "a\nb"),
                       ("windows", "A\r\nB\r\n"), ("tabs", "x\ty")):
        add(label + "-clip-" + kind, "j3li", READ + register, "X" + ESC, clip=clip, reads=1)

for label, seed in (("word", "yiw"), ("row", "yy"), ("block", BLOCK)):
    add("same-" + label, seed, "ji", READ, "+X" + ESC, clip="older", reads=1)
for name in ("write-only", "unavailable", "refused"):
    add(name, "ji", READ, ("*" if name == "unavailable" else "+") + "X" + ESC,
        clip="value", reads=int(name != "write-only"))
add("clip-repeat", "ji", READ, "+X" + ESC, "j0", "=new", ".", clip="old", reads=1,
    saved="above word\noldXfoo bar baz\noldXbelow text qq\n")
add("no-refresh", "yiw", "ji", READ, '"X' + ESC, clip="external",
    flags=("clipboard.sync_on_paste=false", "clipboard.sync_on_yank=false"))
add("clip-direct", "ji", "<F12>", "X" + ESC, clip="live", reads=1,
    flags=('keys.insert.F12={InsertFromRegister="+"}',))


# A repeat at one caret must resolve the actions that ran on multiple
# occurrences. Check the intermediate text restored by the first undo.
for cmd in ("i", "a"):
    for label, part in (
        ("typed", ("x", "\x17", "Z")), ("start", ("a bc", "\x15", "Y")),
        ("word", ("\x17",)), ("line", ("\x15",)), ("read", ("a", READ + "a", "B")),
        ("tab", ("aa", "<Tab>", "\x17", "y")), ("enter", ("aa", "\r", "\x17", "y")),
    ):
        for count, dot in (("once", "."), ("twice", "2.")):
            add(f"multi-dot-{cmd}-{label}-{count}", '"ayiwAX' + ESC + "0w", "\x0e\x0e" + cmd, *part, ESC,
                "3G02l", dot, text="xx one two\nyy one two\nlast line\nmore\n",
                flags=("formatting.on_paste=false",))


def compare(red, names):
    checked = callbacks = saves = failures = 0
    for name in names:
        case = CASES[name]
        rust, events, files = trial(red, True, name, case)
        local = replace(case, flags=(*case.flags, "vim_register_prefix=true"))
        k1, sent, written = trial(BINARY, False, name, local)
        reads = [msg for _, msg in sent if msg["type"] in ("clipboard_read", "primary_read")]
        assert len(reads) == case.reads and sent == events, (name, events, sent)
        assert len(k1) == len(rust) and len(written) == len(files) == 2, name
        if case.saved is not None:
            assert written[0] == case.saved.encode(), (name, written[0])
        diff = [i for i, (left, right) in enumerate(zip(rust, k1)) if left != right]
        if diff or files != written:
            print(name, "frames", diff[:8], "writes", (files, written) if files != written else "matched")
            failures += 1
        checked += len(k1) - len(diff)
        callbacks += len(sent)
        saves += sum(a == b for a, b in zip(files, written))
    print(f"{len(names)} histories, {checked} direct screens, {callbacks} clipboard events, "
          f"{saves} matching saves per editor, {failures} differences")
    return int(failures > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES))
