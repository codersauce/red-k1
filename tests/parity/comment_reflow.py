"""Compare manual and Insert-mode reflow, comment objects, exact saves and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare

ESC = "\x1b"
PLAIN = "alpha beta gamma delta epsilon"
LINE = "// " + PLAIN
THREE = "// alpha beta\n// gamma delta\n// epsilon zeta\nlast"
CASES = {}
OPTIONS = {}
UNCHANGED = set()


def add(name, text, steps, width=20, ext="rs", *, same=False, flags=(), expected=None):
    CASES[name] = (text, [*steps, ESC]) if expected is None else (text, [*steps, ESC], expected)
    OPTIONS[name] = dict(filename="main." + ext, overrides=[f"commenting.text_width={width}", *flags])
    if same:
        UNCHANGED.add(name)


add("line", LINE + " zeta", ["gqq"], 24, expected="// alpha beta gamma\n// delta epsilon zeta")
add("plain", PLAIN, ["gqq"], 16, "txt", expected="alpha beta gamma\ndelta epsilon")
add("count", THREE, ["2gqq"])
add("double", THREE, ["2gqgq"])
add("down", THREE, ["gqj"])
prefix = [f"prefix-{n:02}" for n in range(19)]
suffix = [f"suffix-{n:02}" for n in range(30)]
add("distant", "\n".join([*prefix, " ".join(["word"] * 80), *suffix]), ["20G", "gqq"], 10, "txt",
    flags=("scrolloff=3", "wrap=true"), expected="\n".join([*prefix, *(["word word"] * 40), *suffix]))
add("restored-rows", "one two three four\nfive six seven eight\nKEEP\n",
    ["Vj", "gq", "gv", ESC], 9, "txt",
    expected="one two\nthree\nfour five\nsix seven\neight\nKEEP\n")
add("up", THREE, ["j", "gqk"])
add("end", THREE, ["gq2j"])
add("last", THREE, ["gqG"], same=True)
add("top", THREE, ["2j", "gqgg"])
add("word", LINE, ["w", "gqiw"])
add("motion", LINE, ["w", "gq$"])
add("visual", THREE, ["V", "j", "gq"])
add("back", THREE, ["j", "v", "k", "gq"])
add("block", THREE, ["\x16", "jl", "gq"])
add("crlf", THREE.replace("\n", "\r\n"), ["gqj"])
add("crlf-eof", LINE + "\r\n", ["gqq"])
add("noeol", "begin\n" + LINE, ["j", "gqq"])
add("tab", "\t" + LINE, ["gqq"])
add("prefix", "    //! " + PLAIN, ["gqq"])
add("doc", "/// alpha beta\n/// gamma delta\n// tail\n", ["3gqq"])
add("paragraph", "   alpha beta\n   gamma delta\n\n   epsilon", ["4gqq"], 20, "txt")
add("different", "  alpha beta\n   gamma delta\nother", ["3gqq"], 24, "txt", same=True)
add("spaces", " alpha   beta   gamma   delta  \n", ["gqq"], 17, "txt")
add("short", " short words\n", ["gqq"], same=True)
add("blank", "  \n\n\n", ["2gqq"], same=True)
add("only-prefix", "//\n// alpha\n//\n// beta\n", ["4gqq"], same=True)
add("tiny", "   " + LINE, ["gqq"], 4, same=True)
add("word-too-long", "unbreakable-hyphenated-word next", ["gqq"], 9, "txt")
add("trailing-hyphen", "yes bar foo-", ["gqq"], 6, "txt", expected="yes\nbar foo-")
add("last-hyphen", "one two-", ["gqq"], 6, "txt", same=True)
add("trailing-soft-hyphen", "one two\u00ad", ["gqq"], 6, "txt", same=True)
add("soft-hyphen", "a\u00adb cd", ["gqq"], 5, "txt", expected="a\u00adb\ncd")
add("wide", "  你好世界 今天天气很好 雪花飘飘", ["gqq"], 12, "txt")
add("combining", "// café écho 👩‍💻 wave あいう", ["gqq"], 15)
add("html", "<!-- " + PLAIN + " -->\n", ["gqq"], 24, "html")
add("css", "/* " + PLAIN + " */\n", ["gqq"], 22, "css")
add("unclosed", "/* hello\nworld */\n", ["gqj"], 8, "css", same=True)
add("configured", ";; " + PLAIN, ["gqq"], 15, flags=['commenting.languages.rs=";; %s"'])
add("language", LINE, ["gqq"], 10, flags=["languages.rust.text_width=17"])
add("viewport", "// " + "word " * 23 + "last", ["gqq"], 0)
add("object", THREE, ["gcgc"])
add("object-delete", THREE, ["j", "dgc"], expected="last")
add("object-yank", THREE, ["j", "ygc", "G", "p"])
add("object-change", THREE, ["j", "cgc", "new"])
add("object-one", "start\n// one line\nlast", ["j", "dgc"])
add("object-miss", "start\nlast", ["dgc"], same=True)
add("insert", LINE, ["A", " zeta"], 24, expected="// alpha beta gamma\n// delta epsilon zeta")
add("insert-doc", "/// alpha beta", ["A", " gamma delta"], 17)
add("middle", LINE, ["w", "i", "baz"], 12)
add("disabled", LINE, ["A", " zeta"], 12, flags=["commenting.auto_wrap=false"])
add("auto-zero", LINE, ["A", " zeta"], 0)
add("override", "// alpha beta gamma", ["A", " delta"], 12, flags=["languages.rust.text_width=40"])
add("enter", "  /// description", ["A", "\r", "more"], 34)
add("open", "  //! details\nnext", ["o", "note"], 34)
add("open-above", "  // first\nlast", ["O", "earlier"], 34)
add("opt-out", "  // first", ["A", "\r", "word"], flags=["commenting.continue_on_enter=false"])

add("range-blank", "alpha beta gamma delta\n\none two\n", ["Vj", "gq"], 12, "txt")
add("words-and-blank", "  red green blue\n  yellow\n\n  violet black\n", ["4gqq"], 17, "txt", same=True)
add("middle-of-line", "  words word\n  more words\n", ["lll", "gqj"], 19, "txt")
add("indented", "  //! one two three\n  //! four five six", ["gqj"], 24)
add("prefix-only", "// alpha beta \n//\n// gamma delta\n", ["3gqgq"], 16)
add("mixed-crlf", "// alpha beta\n// gamma delta\r\n// tail\n", ["gqj"])
add("horizontal", PLAIN, ["ll", "gql"], 13, "txt")
add("tabs", "\t// one two three four five", ["gqq"], 16, flags=["tabstop=7"])
add("nbsp", "// hello\u00a0world hello\u202fworld ok", ["gqq"], 16)
add("long", "\n".join(["prefix"]*19 + [" ".join(["word"]*80)] + ["suffix"]*30), ["20G", "gqq"], 10, "txt")
add("word-space", "// abcdefghijklm abcde-fghijklmnop", ["gqq"], 14)
add("line-object", "// alpha beta\n// gamma delta\nlast\n", ["gqgc"])
add("object-middle", "first\n  // alpha\n  // beta\nlast\n", ["2j", "cgc", "new"])
add("object-eof", "first\n// alpha\n// beta", ["G", "dgc"])
add("object-final-lf", "first\n// alpha\n// beta\n", ["G", "dgc"])
add("object-final-change", "first\n// alpha\n// beta\n", ["G", "cgc", "note"])
add("object-final-yank", "first\n// alpha\n// beta\n", ["G", "ygc", "gg", "p"])
add("object-only", "// alpha\n// beta\n", ["dgc"])
add("object-final-crlf", "first\r\n// alpha\r\n// beta\r\n", ["G", "dgc"])
add("object-unknown", "word\n", ["dgc"], ext="txt", same=True)
add("insert-spaces", "// one two three", ["A", " "], 9)
add("insert-long", "// one two three", ["A", " zzzzzzzzzzzzz"], 12)
add("insert-tab", "\t// alpha beta", ["A", " gamma delta"], 16)
add("insert-comment-crlf", "// one two\r\n// next\r\n", ["A", " three"], 14)
add("insert-wrapper", "/* hello */", ["A", " extra text"], 9, "css")
add("unicode-marker", "※※ heading", ["A", "\r", "word"], flags=['commenting.languages.rs="※ %s"'])
add("no-continue", "    // alpha beta", ["A", "\r", "plain"], 12,
    flags=["commenting.auto_wrap=false", "commenting.continue_on_enter=false"])

F6 = ESC + "[17~"
for name, op, motion, text in (
    ("format", "StartFormatOperator", "q", THREE),
    ("comment", "StartCommentOperator", "c", THREE),
    ("lower", "StartLowercaseOperator", "j", "ONE\nTWO\nTHREE\n"),
    ("upper", "StartUppercaseOperator", "j", "one\ntwo\nthree\n"),
    ("toggle", "StartToggleCaseOperator", "j", "One\ntwo\nTHREE\n"),
):
    add("map-" + name, text, [F6, motion], flags=[f"keys.normal.F6={{{op}=2}}"])

for name, action in (("format", "FormatSelection"), ("comment", "ToggleCommentSelection")):
    add("map-" + name + "-visual", THREE, ["vj", F6], flags=[f'keys.visual.F6="{action}"'])
    add("map-" + name + "-exit", THREE, ["Vj", F6],
        flags=[f'keys.visual_line.F6=["{action}",{{EnterMode="Normal"}}]'])
    add("map-" + name + "-normal", THREE, [F6], flags=[f'keys.normal.F6="{action}"'], same=True)

for name, action in (("format", "FormatTextRange"), ("comment", "ToggleCommentRange")):
    for part, first, row, column in (("half-open", 0, 2, 0), ("included", 0, 1, 1),
                                    ("clamped", 1, 8, 0), ("reverse", 2, 0, 1)):
        selected = f"{{start={{line={first},character=3}},end={{line={row},character={column}}}}}"
        add("map-" + name + "-" + part, THREE, [F6],
            flags=[f"keys.normal.F6={{{action}={selected}}}"], same=part == "reverse" or (name == "format" and part == "clamped"))

add("map-format-count", THREE, ["3", F6, "q"], flags=["keys.normal.F6={StartFormatOperator=1}"])
add("map-toggle-lines", THREE, [F6], flags=["keys.normal.F6={ToggleCommentLines=2}"])

add("mix-ending", "// alpha beta\r\n// gamma delta\nlast\n", ["gqj"])
add("mix-no-wrap", "// alpha beta\r\n// gamma delta\nlast\n", ["gqj"], 15)
add("invalid", "alpha beta gamma delta", ["gqq"], 12, flags=['commenting.languages.rs="??"'])
add("invalid-object", "// alpha beta\n", ["dgc"], same=True, flags=['commenting.languages.rs="%s%s"'])
add("visual-up", THREE, ["2j", "Vkk", "gq"])
add("visual-up-map", THREE, ["2j", "vkk", F6], flags=['keys.visual.F6="ToggleCommentSelection"'])
add("double-wrap", "/* alpha beta */\n/* gamma delta */\nlast", ["gqj"], 22, "css")
add("prefix-separate", "//! alpha beta\n//! gamma delta\n/// heading\n", ["3gqq"], 22)
add("blank-end", "alpha beta gamma delta\n\n\n", ["3gqq"], 12, "txt")
add("nothing-to-repeat", "alpha\n", ["."], same=True)
add("repeat-count", "alpha\n", ["3."], same=True)
add("format-no-change", "alpha\n", ["gqq", "."], same=True)
add("unknown-width", "alpha beta gamma delta\n", ["gqq"], 0, "md", same=True)
add("object-before-blank", "first\n// a\n// b\n\nlast\n", ["j", "dgc"])
add("paragraph-object", THREE + "\n\nother\n", ["gqap"])
add("paragraph-inner", THREE + "\n\nother\n", ["gqip"])
add("paragraph-next", THREE + "\n\nother\n", ["gq}"])
add("repeated-down", THREE, ["2gqj"])
add("unicode-auto", "※※ hello world", ["A", " more"], 13, flags=['commenting.languages.rs="※ %s"'])
add("continued-open", " /// alpha beta", ["O", "next"], flags=["commenting.continue_on_open_line=false"])
add("doc-suffix", "  //! comment", ["o", "more"], flags=['commenting.languages.rs="//%s"'])
add("indent-after", "\t// alpha beta\nnext", ["o", "more"], flags=["expandtab=true"])
add("indent-enter", "\t// alpha beta\nnext", ["A", "\r", "more"], flags=["expandtab=true"])
add("continued-middle", "// alpha beta\n", ["w", "i", "\r", "new"])
add("continued-prefix", "/// alpha beta\n", ["l", "i", "\r", "new"])

add("continue-blank", "\t// ", ["A", "\r", "next"])
add("blank-mid", "word alpha beta gamma\n\nlast", ["2gqq"], 12, "txt")
add("maybetab", "  // one\tword two\tmore", ["gqq"], 12)
add("wide-leader", "　※※ comment text goes here", ["gqq"], 16, flags=['commenting.languages.rs="※ %s"'])
add("blank-unchanged", "\n\n", ["gqj"], same=True)
add("comment-empty", "  /// alpha\nnext", ["o"])
add("comment-empty-enter", "  /// alpha\nnext", ["A", "\r"])
add("new-line-short", "// abcdefghijklmnopqrst", ["A", "\r", "x"], 12)


def visible_marker(name, step, rust, k1):
    # Rust omits the invisible scalar (#548). Keep its byte count, undo
    # notice, caret and all styling except for one explicit dim marker.
    if name not in ("soft-hyphen", "trailing-soft-hyphen"):
        return False
    rows, cursor, native, cells = rust
    line = rows[0]
    if name == "soft-hyphen":
        assert line == ("  1 ab" if step < 3 else "  1 ab cd")
        at = 5
    else:
        assert line == "  1 one two"
        at = len(line)
    marked = line[:at] + "·" + line[at:]
    shifted = []
    for y, x, ch, flags, fg, bg in cells:
        if y == 1 and at <= x <= len(line):
            if x == at:
                ch, fg = "·", b"142;142;157"
            else:
                ch = line[x - 1]
        shifted.append((y, x, ch, flags, fg, bg))
    assert k1 == ([marked, *rows[1:]], cursor, native, shifted), (name, step)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare invisible characters literally")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, UNCHANGED, launch=OPTIONS.__getitem__,
            correction=None if args.strict else visible_marker, correction_label="visible marker checks (#548)")
