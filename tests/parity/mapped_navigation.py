"""Run navigation from custom bindings, then edit the indicated text and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, saved_grid
from vim_objects import ESC, compare, settle

F6 = ESC + "[17~"
CASES = {}
OPTIONS = {}
WORDS = "   a.bb c-d   z!  \n    One.  Two?  Three!\n\n  Alpha beta.  End.\n\n  Last row.  \n"
MARKS = "   alpha beta\n  gamma delta\n  epsilon zeta\n"
CHARS = "alpha banana abra apple.\nnext\n"
WIDE = "  水 éϕ foo.bar  \n\t\t🌊 Élan  \n\nlast\n"
WRAPPED = "  alpha " + "abcdef  " * 36 + "last words\nshort\n"
MANY = "".join(f"  Row {i:02} contains words.\n" for i in range(1, 61))


def add(name, action, start="", then="", text=WORDS, *, mode="normal", extra=(), edit=None):
    value = action if action.startswith(("{", "[")) else f'"{action}"'
    opts = [f"keys.{mode}.F6={value}", *extra]
    OPTIONS[name] = dict(overrides=opts)
    if edit is None:
        edit = {"normal": "i!", "visual": "d", "insert": "!"}[mode]
    CASES[name] = text, [x for x in [start, F6, then, edit, ESC] if x]


for action, start in [
    ("MoveToFirstLineChar", "$"), ("MoveToLastLineChar", "0"),
    ("MoveToNextBigWord", "3l"), ("MoveToNextBigWordEnd", "3l"),
    ("MoveToPreviousBigWord", "$"), ("MoveToPreviousBigWordEnd", "$"),
    ("MoveToPreviousWordEnd", "9l"), ("MoveToNextSentence", "j^"),
    ("MoveToPreviousSentence", "j$"), ("MoveToNextParagraph", "l"),
    ("MoveToPreviousParagraph", "G"), ("JumpBack", "lG"), ("JumpForward", "lG\x0f"),
]:
    add(action, action, start)
    add(action + "-count", action, start + "2")
    if not action.startswith("Jump"):
        add(action + "-visual", action, start + "v", mode="visual")

for action in ("MoveToScreenLineStart", "MoveToScreenLineFirstNonBlank", "MoveToScreenLineEnd",
               "MoveScreenLineDown", "MoveScreenLineUp"):
    add(action, action, "122l", text=WRAPPED, extra=("wrap=true",))
    add(action + "-count", action, "jgk2", text=WRAPPED, extra=("wrap=true",))

for action, start in [
    ("MoveToFirstLineChar", "j$"), ("MoveToLastLineChar", "j"),
    ("MoveToPreviousWordEnd", "$"), ("MoveToNextBigWordEnd", "l"),
]:
    add(action + "-unicode", action, start, text=WIDE)
add("First-blank", "MoveToFirstLineChar", "$", text="  \t  \nrest\n")
add("Last-blank", "MoveToLastLineChar", "0", text="  \t  \nrest\n")
for value in (0, 1, 27, 50, 99, 100, 101):
    add("Percent-" + str(value), f"{{MoveToFilePercent={value}}}", "2j", text=MANY)
for x, y in ((0, 0), (3, 1), (4, 2), (100, 999), (2, 37)):
    add(f"MoveTo-{x}-{y}", f"{{MoveTo=[{x},{y}]}}", "j", text=MANY if y == 37 else WIDE)
for op in ("FindCharForward", "TillCharForward", "FindCharBackward", "TillCharBackward"):
    start = "$" if "Backward" in op else "0"
    for count in (1, 2):
        action = f'{{{op}={{target="a",count={count}}}}}'
        add(f"{op}-{count}", action, start, text=CHARS)
        add(f"{op}-{count}-repeat", action, start, ";", CHARS)
for op in ("RepeatCharSearch", "RepeatCharSearchOpposite"):
    for count in (1, 2):
        start = "$Fa" if op.endswith("Opposite") else "fa"
        add(f"{op}-{count}", f"{{{op}={count}}}", start, text=CHARS)
    add(op + "-none", f"{{{op}=1}}", text=CHARS)
add("local", '{SetMark="a"}', "5l", "G" + chr(96) + "a", MARKS)
add("global", '{SetMark="A"}', "5l", "G'A", MARKS)
for line in ("true", "false"):
    add("Jump-" + line, f'{{JumpToMark={{mark="a",linewise={line}}}}}', "5lmaG", text=MARKS)
OPTIONS["Restore"] = dict(overrides=['keys.normal.F6="RestoreLastVisualSelection"'])
CASES["Restore"] = MARKS, ["wvl", ESC, "G", F6, "d"]
add("find-preserve", '{FindCharForward={target="b",count=1}}', "fa", ";", CHARS)
add("find-preserve-miss", '{FindCharForward={target="?",count=1}}', "fa", ";", CHARS)
add("find-preserve-back", '{TillCharBackward={target="b",count=1}}', "$Fa", ";", CHARS)
add("find-miss", '{FindCharForward={target="?",count=1}}', text=CHARS)
add("find-wide", '{FindCharForward={target="雪",count=2}}', text="α雪π é雪Γ\n")


for action, start in [
    ("MoveToLineStart", "7l"), ("MoveToLineEnd", "3l"),
    ("MoveToNextWord", "3l"), ("MoveToPreviousWord", "$"), ("MoveToNextWordEnd", "^"),
    ("MoveToNextBigWord", "^"), ("MoveToNextBigWordEnd", "^"), ("MoveToPreviousBigWord", "$"),
    ("MoveToPreviousWordEnd", "$"), ("MoveToPreviousBigWordEnd", "$"),
    ("MoveToFirstLineChar", "$"), ("MoveToLastLineChar", "3l"),
    ("MoveToTop", "2j"), ("MoveToBottom", "l"),
    ("MoveToNextSentence", "j^"), ("MoveToPreviousSentence", "j$"),
    ("MoveToNextParagraph", "j^"), ("MoveToPreviousParagraph", "G"),
    ("MoveToScreenLineEnd", "j^"), ("MoveToScreenLineStart", "j$"),
    ("MoveScreenLineUp", "j4l"), ("MoveScreenLineDown", "l"),
    ("MoveRight", "l"), ("MoveLeft", "j4l"), ("MoveUp", "j4l"), ("MoveDown", "l"),
]:
    add("insert-" + action, action, start + "i", mode="insert")
    if action not in CASES:
        add("normal-" + action, action, start)
        add("double-" + action, action, start + "2")

for op in ("MoveToFirstLineChar", "MoveToLastLineChar"):
    add("indent-" + op, op, "5l", text="\u2002\t  🌊 字字 é\u2002\nlast\n")
for label, command in (
    ("find-first", '{FindCharForward={target="a",count=1}}'),
    ("find-next", '{FindCharForward={target="a",count=2}}'),
    ("jump-line", '{GoToLine=2}'),
    ("move", '{MoveTo=[3,2]}'),
):
    add("count-" + label, command, "2", text=CHARS)
add("count-find-back", '{FindCharBackward={target="a",count=2}}', "$2", text=CHARS)
add("count-repeat", '{RepeatCharSearch=1}', "fa2", text=CHARS)
add("count-previous", '{RepeatCharSearchOpposite=2}', "$Fa2", text=CHARS)
add("motion-list", '["MoveToNextBigWord","MoveToNextWordEnd"]', "^")
add("motion-append", '["MoveToFirstLineChar",{EnterMode="Insert"}]', "$", edit="!")
add("motion-bind", "MoveToNextBigWord", "^", extra=('keys.normal.W="DeleteCurrentLine"',))


for name, edit, result in (
    ("type", "!", "abc!d"), ("backspace", "\x7f", "abd"), ("delete", "\x1b[3~", "abc"),
):
    case = "end-key-" + name
    add(case, "MoveToLineEnd", "i", text="abcd\nlast\n", mode="insert", edit=edit)
    CASES[case] = (*CASES[case], result + "\nlast\n")


# A direct EnterMode action remembers the entry column. The ordinary
# Vim i command still steps left when leaving Insert without typing.
for label, source, start, direct, plain in (
    ("middle", "read here now\n", "5l", "read ere now\n", "readhere now\n"),
    ("end", "read here now\n", "$", "read here no\n", "read here nw\n"),
    ("wide", "a🌊bla\n", "2l", "a🌊la\n", "abla\n"),
    ("accent", "abCéde\n", "4l", "abCée\n", "abCde\n"),
    ("line", "first\nsecond\n", "j2l", "first\nseond\n", "first\nscond\n"),
    ("start", "abc\n", "0", "bc\n", "bc\n"),
):
    for kind, key, expected in (("direct", F6, direct), ("plain", "i", plain)):
        name = "enter-" + kind + "-" + label
        OPTIONS[name] = dict(overrides=['keys.normal.F6={ EnterMode = "Insert" }'])
        CASES[name] = source, [start, key, ESC, "x"], expected


# These targets have a four-cell gutter, plain ASCII and no wrapped rows.
# A resize refreshes Red's stale position without moving the insertion.
REFRESHED = {}


def check_position(ed, name, path, views):
    if len(views) != 2 or not name.startswith("insert-Move"):
        return
    previous, current = views
    index = ed.rows - 2
    if current[1] == previous[1] or current[0][index] != previous[0][index]:
        return
    width, height = ed.cols, ed.rows
    for cols in (width + 1, width):
        old = ed.frames
        ed.resize(cols, height)
        ed.wait(lambda: ed.frames > old)
        settle(ed, 0.08)
    painted = saved_grid(ed, path)
    assert painted[1] == current[1] == current[2] == painted[2]
    x, y = current[1]
    assert current[0][index].split()[-1] == f"{previous[1][1]}:{previous[1][0] - 4}"
    assert painted[0][index].split()[-1] == f"{y}:{x - 4}"
    # Rust has moved only the terminal cursor. The prior status and active
    # line colors are still on screen. K1 must match the entire redraw.
    assert current[0] == previous[0] and current[3] == previous[3]
    assert current[0][:index] == painted[0][:index] and current[0][-1] == painted[0][-1]
    REFRESHED[name] = painted


def correction(name, step, old, new):
    if step != 1 or old == new:
        return False
    if name in REFRESHED:
        assert REFRESHED[name] == new, (name, difference(REFRESHED[name], new))
        return True
    if name == "insert-MoveToLineEnd" or name.startswith("end-key-"):
        # Red's actual edit and its position label precede both carets by one cell.
        column = 4 + len(CASES[name][0].splitlines()[0])
        assert old[1] == old[2] == (column + 1, 1)
        assert new[1] == new[2] == (column, 1)
        assert old[0] == new[0] and old[3] == new[3]
        assert new[0][-2].endswith(f"1:{column - 4}")
        return True
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Show unrefreshed status and original line-end carets")
    args = parser.parse_args()
    if not args.strict:
        for name in CASES:
            if name.startswith("insert-Move"):
                OPTIONS[name]["inspect_reference"] = check_position
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=OPTIONS.__getitem__,
            correction=None if args.strict else correction, correction_label="mapped Insert position checks")
