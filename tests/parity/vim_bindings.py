"""Press complete default Vim bindings and confirm the edited bytes and undo."""

import argparse
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import ESC, compare

DEFAULTS = tomllib.loads((Path(__file__).resolve().parents[2] / "runtime/default_config.toml").read_text())["keys"]
SPECIAL = {
    "Home": "\x1b[H", "End": "\x1b[F", "Alt-e": "\x1be", "Ctrl-a": "\x01", "Ctrl-x": "\x18",
}
CASES = {}
OPTIONS = {}
BINDINGS = {}


def bind(name, binding, action, text, before=(), after=(), expected=None, *, mode="normal", width=0, rust=False, wrap=True):
    sequence = tuple(binding) if isinstance(binding, str) else binding
    configured = DEFAULTS[mode]
    for label in sequence:
        configured = configured[label]
    assert configured == action, (name, configured, action)
    assert name not in CASES
    keys = [SPECIAL.get(key, key) for key in sequence]
    BINDINGS[name] = (mode, sequence)
    steps = [*before, *keys, *after]
    CASES[name] = (text, steps, expected) if expected is not None else (text, steps)
    flags = [f"wrap={str(wrap).lower()}"]
    if width:
        flags.append(f"commenting.text_width={width}")
    OPTIONS[name] = dict(filename="main.rs" if rust else "file.txt", overrides=flags, wait_for_edit=True)


TEXT = "one Two! last\nsecond Line\nthird\n"
WIDE = "  a short phrase to anchor 🌊 one two three four five six seven eight nine ten. end\nnext row\n"
ROWS = "".join(f"row {i:02} body\n" for i in range(1, 61))
HORIZ = "".join(f"{i}abc" for i in range(33)) + "\nend\n"
BRANCH = ("iA", ESC, "u", "iB", ESC, "u")
LINE = "// alpha beta gamma delta\nother\n"
bind("home", ("Home",), "MoveToLineStart", TEXT, ("$",), ("x",), TEXT[1:])
bind("end", ("End",), "MoveToLineEnd", TEXT, (), ("x",), TEXT.replace("last", "las"))
bind("top", "gg", "MoveToTop", TEXT, ("G",), ("x",), TEXT[1:])
bind("word", "dw", "DeleteWord", TEXT, (), (), TEXT[4:])
bind("line", "dd", "DeleteCurrentLine", TEXT, ("j",), (), "one Two! last\nthird\n")
bind("indent", ">>", "IndentLine", TEXT, expected="    " + TEXT)
bind("unindent", "<<", "UnindentLine", "    " + TEXT, expected=TEXT)
bind("upper", "gU", {"StartUppercaseOperator": 1}, TEXT, (), ("e",), "ONE" + TEXT[3:])
bind("lower", "gu", {"StartLowercaseOperator": 1}, TEXT, ("w",), ("e",), TEXT.replace("Two", "two"))
bind("toggle", "g~", {"StartToggleCaseOperator": 1}, TEXT, ("w",), ("e",), TEXT.replace("Two", "tWO"))
bind("comment", "gc", {"StartCommentOperator": 1}, "alpha\nbeta\n", (), ("c",), "// alpha\nbeta\n", rust=True)
bind("reflow", "gq", {"StartFormatOperator": 1}, LINE, (), ("q",), "// alpha beta\n// gamma delta\nother\n", width=16, rust=True)
bind("join", "gJ", {"JoinLinesKeepSpaces": 2}, "word\n    next\n", expected="word    next\n")
bind("earlier", "g-", "SelectPreviousUndoBranch", TEXT, BRANCH, ("\x12",), "A" + TEXT)
bind("later", "g+", "SelectNextUndoBranch", TEXT, (*BRANCH, "g-"), ("\x12",), "B" + TEXT)
bind("restore", "gv", "RestoreLastVisualSelection", TEXT, ("v", "2l", ESC, "j"), ("d",), TEXT[3:])
bind("everything", " a", ["MoveToTop", {"EnterMode": "VisualLine"}, "MoveToBottom"], TEXT, ("j",), ("U",), TEXT.upper())
bind("last-word", "ge", "MoveToPreviousWordEnd", "old ab.cd tail\n", ("7l",), ("x",), "old abcd tail\n")
bind("last-big-word", "gE", "MoveToPreviousBigWordEnd", "old ab.cd tail\n", ("7l",), ("x",), "ol ab.cd tail\n")
bind("match-back", "g%", "MatchitBackward", "fn(x) {}\n", ("4l",), ("x",), "fnx) {}\n")
bind("previous-pair", "[%", "MatchitPreviousUnmatched", "a(bc) d\n", ("3l",), ("x",), "abc) d\n")
bind("next-pair", "]%", "MatchitNextUnmatched", "a(bc) d\n", ("3l",), ("x",), "a(bc d\n")
bind("scroll", ("Alt-e",), {"ScrollLineDown": 0}, ROWS, ((60, 12), "21G"), ("x",), ROWS.replace("row 21", "ow 21"))
bind("center", "zz", "MoveLineToViewportCenter", ROWS, ((60, 12), "21G", "4j"), ("x",), ROWS.replace("row 25", "ow 25"))
bind("wrap", "gW", "ToggleWrap", WIDE, ((32, 12), "40l"), ("x",), WIDE.replace("three", "thre"))
for name, suffix, action in (
    ("screen-down", "j", "MoveScreenLineDown"),
    ("screen-up", "k", "MoveScreenLineUp"),
    ("screen-end", "$", "MoveToScreenLineEnd"),
    ("screen-start", "0", "MoveToScreenLineStart"),
    ("screen-indent", "^", "MoveToScreenLineFirstNonBlank"),
):
    removed = {"j": ("eight", "eiht"), "k": ("phrase", "phras"), "$": ("five", "fiv")}.get(suffix, ("🌊", ""))
    bind(name, "g" + suffix, action, WIDE, ((32, 12), "39l"), ("x",), WIDE.replace(*removed))


def verify_scroll(ed, name, path, frames):
    # The binding precedes the final x. A no-op at a viewport boundary
    # could otherwise produce the same file in both editors.
    if len(frames) == len(CASES[name][1]) - 1:
        before, after = frames[-3], frames[-1]
        assert before[0][0] != after[0][0] and before[1] != after[1], name


for name, suffix, action in (
    ("half-left", "H", "ScrollViewHalfPageLeft"),
    ("half-right", "L", "ScrollViewHalfPageRight"),
    ("left", "h", "ScrollViewLeft"),
    ("right", "l", "ScrollViewRight"),
    ("at-start", "s", "ScrollCursorToViewStart"),
    ("at-end", "e", "ScrollCursorToViewEnd"),
):
    # Make room in the direction of travel. From the rightmost column
    # the cursor would immediately force a leftward scroll back again.
    start = ("67l", "15h") if suffix in "Hhe" else ("52l",)
    bind(name, "z" + suffix, action, HORIZ, ((32, 12), *start), ("x",), HORIZ[:52] + HORIZ[53:], wrap=False)

    OPTIONS[name]["inspect_reference"] = verify_scroll
for key, delta in (("Ctrl-a", 1), ("Ctrl-x", -1)):
    values = "5\n5\n5\n"
    expected = "".join(f"{5 + n * delta}\n" for n in (1, 2, 3))
    bind("series-" + key[-1], ("g", key), {"AdjustNumber": {"delta": delta, "progressive": True}}, values,
         ("v", "2j"), (), expected, mode="visual")
NORMAL = {"EnterMode": "Normal"}
bind("selected-join", "gJ", [{"JoinLinesKeepSpaces": 2}, NORMAL], "word\n    next\n", ("v", "j"), (),
     "word    next\n", mode="visual")
bind("selected-comment", "gc", ["ToggleCommentSelection", NORMAL], "alpha\nbeta\n", ("v", "j"), (),
     "// alpha\n// beta\n", mode="visual", rust=True)
bind("selected-format", "gq", ["FormatSelection", NORMAL], LINE, ("v", "$"), (),
     "// alpha beta\n// gamma delta\nother\n", mode="visual", width=16, rust=True)
bind("selected-restore", "gv", "RestoreLastVisualSelection", TEXT, ("v", "2l", ESC, "j", "v", "l"),
     ("d",), TEXT[3:], mode="visual")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=OPTIONS.__getitem__)
