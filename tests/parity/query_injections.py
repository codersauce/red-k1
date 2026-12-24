"""Compare nested syntax colors, including source edits, saved bytes and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare

STATIC = '((fenced_code_block (code_fence_content) @injection.content) (#set! injection.language "javascript"))'
DYNAMIC = '(fenced_code_block (info_string (language) @injection.language) (code_fence_content) @injection.content)'
BOTH = f'({DYNAMIC} (#set! injection.language "javascript"))'
SCRIPT = '((script_element (raw_text) @injection.content) (#set! injection.language "javascript"))'
JS = "const value = true;\n"
CODE = "fn wave() {}\n"
CASES = {}
SETTINGS = {}


def sample(name, ext, text, query, extra="", line=2, lang="markdown"):
    rows = text.splitlines(keepends=True)
    rows[line - 1] = "Z" + rows[line - 1][1:]
    CASES[name] = text, ["gg", f"{line}G", "rZ"], "".join(rows)
    SETTINGS[name] = ext, lang, query, extra


def fence(name, tag, query=None, extra="", code=JS):
    sample(name, "md", "```" + tag + "\n" + code + "```\n", query, extra)


fence("static", "unknown", STATIC)
fence("dynamic", "js", DYNAMIC)
fence("first-word", "js custom", DYNAMIC)
fence("precedence", "rust", BOTH)
fence("unavailable", "js", BOTH.replace("javascript", "not-installed"))
fence("empty", "js", "")
fence("dot", ".rs", DYNAMIC, code=CODE)
fence("wrong-capture", "js", DYNAMIC.replace("@injection.content", "@other"))
fence("alias", "localjs", None, '[languages.javascript]\naliases=["localjs"]\n')
fence("extension", "samplejs", None, '[languages.javascript]\nextensions=["samplejs"]\n')
fence("renamed", "thing", None, '[languages.thing.grammar]\nbuiltin="javascript"\n')
fence("override", "js", None, '[languages.javascript.grammar]\nhighlights=["highlight.scm"]\n')
sample("markup", "md", "Hello 🌊\n\n*Hello* **test**\n", STATIC, line=3)
sample("html", "html", "<script>\n" + JS + "</script>\n", SCRIPT, lang="html")

fence("normal", "js")
fence("alias-case", "localjs", DYNAMIC, '[languages.javascript]\naliases=["LOCALJS"]\n')
fence("extension-dot", ".ext", DYNAMIC, '[languages.javascript]\nextensions=[".EXT"]\n')
fence("replaced-extension", ".js", DYNAMIC, '[languages.javascript]\nextensions=["other"]\n')
fence("outer-empty", "js", None, '[languages.markdown.grammar]\nhighlights=["empty.scm"]\n')
fence("inside-empty", "js", None, '[languages.javascript.grammar]\nhighlights=["empty.scm"]\n')
fence("absent-tag", "", STATIC)
fence("match", "js", f'({DYNAMIC} (#eq? @injection.language "js"))')
fence("no-match", "js", f'({DYNAMIC} (#not-match? @injection.language "^js$"))')
fence("second-level", "html", None, '[languages.html.grammar]\ninjections="script.scm"\n',
      "<script>\n" + JS + "</script>\n")
sample("inline", "md", "header\n\nA **hello world** word.\n", None, line=3)
sample("combined", "html", "<script>\nconst value = \n</script>\n<script>\ntrue;\n</script>\n",
       SCRIPT[:-1] + " (#set! injection.combined))", lang="html")
sample("non-ascii", "md", "é 🌊\n\n~~~python\n" + JS + "~~~\n", BOTH, line=4)

sample("span", "md", "Line with <span>html</span> and more.\n", None, line=1)
sample("kbd", "md", "x\n\nNow <kbd>É</kbd> and <i>ok</i> text.\n", None, line=3)
sample("paired-divs", "md", "<div>\nalpha\n</div>\n\n<div>\nbeta\n</div>\n", None, line=2)

# Expand from the name to its binding or enclosing tag. Check deletion and
# undo in full, including markup between combined script fragments.
HELIX = set()
EXPAND = "\x1b[111;3u"


def expansions(case, *results, position="2G7l"):
    source = CASES[case][0]
    for count, expected in enumerate(results, 1):
        name = f"helix-{case}-{count}"
        HELIX.add(name)
        SETTINGS[name] = SETTINGS[case]
        CASES[name] = source, [position] + [EXPAND] * count + ["d"], expected


for kind in ("normal", "static", "precedence", "alias", "renamed", "html"):
    original = CASES[kind][0]
    expansions(kind, original.replace("value", ""), original.replace("value = true", ""))
for kind in ("unavailable", "empty"):
    expansions(kind, CASES[kind][0].replace(JS, ""), "")
expansions("inline", "header\n\nA  word.\n", "header\n\n\n", position="3G5l")
expansions("combined", CASES["combined"][0].replace("value", ""), "<script>\nconst ;\n</script>\n")


expansions("span", "Line with <>html</span> and more.\n", "Line with html</span> and more.\n",
           "\n", "", position="12l")
expansions("kbd", "x\n\nNow <>É</kbd> and <i>ok</i> text.\n", "x\n\nNow É</kbd> and <i>ok</i> text.\n",
           "x\n\n\n", "x\n\n", position="3G6l")
expansions("paired-divs", "<>\nalpha\n</div>\n\n<div>\nbeta\n</div>\n",
           "\nalpha\n</div>\n\n<div>\nbeta\n</div>\n", "\n\n<div>\nbeta\n</div>\n", "", position="2l")


def check_combined_selection(ed, name, path, views):
    if name != "helix-combined-2" or len(views) != 3:
        return
    # Expanding a second time spans two script blocks. Verify the tags
    # between them are visibly selected before deleting them.
    cells = {(row, col): (char, bg) for row, col, char, _, _, bg in views[-1][3]}
    paper = cells[2, 4][1]
    selected = cells[2, 10][1]
    assert paper != selected
    for y, tag in ((1, "<script>"), (3, "</script>"), (4, "<script>"), (6, "</script>")):
        background = selected if y in (3, 4) else paper
        assert all(cells[y, col] == (ch, background) for col, ch in enumerate(tag, 4)), (y, tag)


def launch(name):
    ext, lang, query, extra = SETTINGS[name]

    def prepare(root, env):
        for user in ("red", "red-k1"):
            folder = root / "config" / user
            folder.mkdir(parents=True)
            config = extra
            if query is not None:
                config += f'[languages.{lang}.grammar]\ninjections="nested.scm"\n'
                (folder / "nested.scm").write_text(query)
            (folder / "config.toml").write_text(config)
            (folder / "script.scm").write_text(SCRIPT)
            (folder / "empty.scm").write_bytes(b"")
            (folder / "highlight.scm").write_text("(identifier) @comment\n")

    return dict(filename="sample." + ext, prepare=prepare, welcome=False, wait_for_edit=True,
                overrides=["markdown_conceal=false"], inspect_reference=check_combined_selection)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=launch, helix=HELIX)
