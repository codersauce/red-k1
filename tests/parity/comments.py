"""Compare comment commands, selections, saved text and undo in both editing models."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare

ESC = "\x1b"
LINES = "  alpha\n    beta\n\n  gamma\n"
MIXED = "  // one\n    two\n  // three\n"
CASES = {}
OPTIONS = {}
HELIX = set()
UNCHANGED = set()


def add(name, keys, text=LINES, ext="rs", *, same=False, config=()):
    CASES[name] = text, [*keys, ESC]
    OPTIONS[name] = dict(filename="main." + ext, overrides=config)
    if name.startswith("hx-"):
        HELIX.add(name)
    if same:
        UNCHANGED.add(name)


add("vim-line", ["gcc"], "    let value = 1;")
add("vim-count", ["3gcc"], "alpha\nbeta\ngamma\ndelta")
add("vim-vertical", ["gcj"])
add("vim-motion-count", ["gc2j"])
add("vim-backward", ["2j", "gck"])
add("vim-object", ["w", "gciw"])
add("vim-forward", ["v", "j", "gc"])
add("vim-backward-lines", ["3j", "V", "3k", "gc"])
add("vim-block", ["ll", "\x16", "jjl", "gc"])
add("vim-all", ["gcG"])
add("vim-remove", ["3gcc"], "  // first\n    // second\n//\n")
add("vim-mixed", ["3gcc"], MIXED)
add("vim-compact", ["2gcc"], "//foo\n// bar\n")
add("vim-blank", ["2gcc"], "   \n\t\n", same=True)
add("vim-blank-middle", ["3gcc"], "\talpha\n \n\t\tbeta\n")
add("vim-tabs", ["3gcc"], "\talpha\n\t\tbeta\n\tgamma")
add("vim-crlf", ["3gcc"], "  alpha\r\n  beta\r\n  gamma\r\n")
add("vim-unicode", ["3gcc"], "  α\n    é\n 雪\n")
add("vim-custom", ["gcc"], config=['commenting.languages.rust=";; %s"'])
add("vim-extension", ["gcc"], config=['commenting.languages.rs="! %s"'])
add("vim-wrap", ["3gcc"], "  <p>x</p>\n  \n  <p>y</p>\n", "html")
add("vim-unwrap", ["3gcc"], "  <!--hello-->\n<!---->\n  <!-- world -->\n", "html")
add("vim-python", ["gcc"], "  return 'red'\n", "py")
add("vim-sql", ["gcc"], "SELECT 1\n", "sql")
add("vim-unknown", ["gcc"], "words\n", "txt", same=True)
add("vim-unknown-visual", ["V", "j", "gc"], "first\nsecond\n", "txt", same=True)
add("vim-trailing", ["3gcc"], "// alpha  \n//  beta \n//\n")

for suffix, ext in (
    ("rust", "rs"), ("python", "py"), ("lua", "lua"), ("html", "html"),
    ("css", "css"), ("sql", "sql"), ("markdown", "md"), ("plain", "txt"),
    ("json", "json"), ("zig", "zig"), ("xml", "xml"), ("php", "php"),
):
    for action, key in [("auto", " c"), ("block", " C"), ("line", " \x1bc")]:
        add(f"hx-{suffix}-{action}", ["x", key], "alpha\n  beta\n", ext)
add("hx-direct", ["x", "\x03"])
add("hx-all", ["%", " c"])
add("hx-blank", ["%", " c"], "  \n\n", same=True)
add("hx-tabs", ["%", " c"], "\talpha\n\t\tbeta\n\n")
add("hx-crlf", ["%", " c"], "  alpha\r\n    beta\r\n")
add("hx-mixed", ["%", " c"], MIXED)
add("hx-padded", ["%", " c"], "//abc\n  // def\n")
add("hx-compact", ["%", " c"], "  // one\n // two\n")
add("hx-doc", ["%", " c"], "/** Foo */\n/*! bar */\n")
add("hx-unblock", ["%", " C"], "  /* alpha */\n")
add("hx-embedded", ["w", "v", "e", " C"], "one two three\n")
add("hx-xml", ["%", " c"], "<!--one-->\n<!-- two -->\n", "html")
add("hx-lua-unblock", ["%", " C"], "--[[ one --]]\n", "lua")
add("hx-lua-auto", ["%", " c"], "--[[ one --]]\n", "lua")
add("hx-touching", ["%", "sword\r", " c"], "word, word\nword\n")
add("hx-touching-block", ["%", "sword\r", " C"], "word, word\nword\n")

# Mixed indentation must stay on a UTF-8 boundary. The last row can
# be blank or unterminated, and a tab can span several styled cells.
add("vim-cut-space", ["2gcc"], " one\n\u2002two\n")
add("vim-remove-space", ["2gcc"], "\u2002// one\n // two\n")
add("vim-mark-only", ["2gcc"], "//\n//\n")
add("vim-tab-width", ["gcc"], "start\t\tend\n")
add("vim-block-empty", ["\x16", "j", "gc"], "a\n\nc\n")
add("vim-block-cross", ["\x16", "jj", "gc"], "a\n\nc\n")
add("vim-block-offset", ["ll", "\x16", "jj", "gc"], "abc\n\nxyz\n")
add("vim-block-left", ["ll", "\x16", "j", "gc"], "abc\n\nxyz\n")
add("vim-line-empty", ["V", "j", "gc"], "abc\n\nxyz\n")
add("vim-final", ["j", "gcc"], "alpha\nbeta")
add("vim-markdown", ["gcc"], "A paragraph\n", "md")
add("vim-html-tab", ["gcc"], "text\ttext\n", "html")
add("vim-ignore", ["gcc"], "hello\n", "foo", same=True)
add("hx-scalar-align", ["%", " c"], "\u2002hello\n  world\n")
add("hx-scalar-remove", ["%", " c"], "\u2002// one\n // two\n")
add("hx-doc-inline", ["%", " C"], "/** alpha */\n")
add("hx-rust-bang", ["%", " C"], "/*! alpha */\n")
add("hx-php-doc", ["%", " C"], "/** alpha */\n", "php")
add("hx-php-short", ["%", " C"], "/* alpha */\n", "php")
add("hx-css-whole", ["%", " c"], "  alpha\n  beta\n", "css")
add("hx-html-gap", ["%", " \x1bc"], "one\n\ntwo", "html")
add("hx-html-reverse", ["j", "v", "k", " C"], "one\ntwo\n", "html")
add("hx-block-tab", ["%", " C"], "alpha\t\tbeta\n")
add("hx-markdown-multi", ["%", " C"], "Alpha\nBeta\n", "md")
add("hx-lua-bare", ["%", " C"], "--[[abc--]]\n", "lua")
add("hx-lua-leading", ["%", " C"], "   --[[ x --]]  \n", "lua")
add("hx-ps-block", ["x", " C"], "hello\n", "ps1")
add("hx-ps-auto", ["%", " c"], "<# abc #>\n", "ps1")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, UNCHANGED, HELIX, OPTIONS.__getitem__)
