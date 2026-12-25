"""Copy rendered Markdown from a plugin response and verify the paste and undo."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BINARY, Case, compare, difference, trial

CASES = {}


def add(name, source, copied, width=42, *, steps=("v", "G", "y"), kind="agent", lines=False):
    CASES[name] = Case(source, steps, copied, lines, "markdown", kind=kind, width=width)


def code(name, source, copied, **kw):
    add("code-" + name, source, copied, **kw)


BASH = "```bash\n/game\n\npwd\n```"
BODY = "/game\n\npwd"
code("empty-row", BASH, BODY)
code("line", BASH, BODY, steps=("V", "G", "y"), lines=True)
code("first", BASH, "/game", steps=("v", "$", "y"))
code("last", BASH, "pwd", steps=("G", "0", "v", "$", "y"))
code("search", BASH, "pwd", steps=("/pwd", "\r", "v", "$", "y"))
code("plain", BASH, BODY, kind="text")
code("rust", "```rust,ignore\nfn main() {\n    let x = 32;\n}\n```", "fn main() {\n    let x = 32;\n}")
code("literal", "```\n[[url]](file.txt) ⭐\t*em*\n```", "[[url]](file.txt) ⭐    *em*")
code("indent", "Para\n\n    no indent\n    ya\n\nAfter", "Para\n\nno indent\nya\n\nAfter")
code("tildes", "~~~bat\n" + "abcdefghij" * 5 + "\n~~~", "abcdefghij" * 5, width=25)
code("wrapped", "```\n" + "abcdefghij" * 5 + "\n```", "abcdefghij" * 5, width=25,
     steps=("V", "y"), lines=True)
code("after", "Intro\n```\nabc\n```\nafter", "Intro\n\nabc\n\nafter")
code("blank", "before\n\n```\n\n```\n\nafter", "before\n\n\n\nafter")
code("many", "```foo\n    one\n\n\nend\n\n```", "    one\n\n\nend")
code("empty", "```\n```\nnext", "next")
code("open", "```sql\nSELECT 1", "SELECT 1")
code("close-long", "~~~python x\na\n~~~~", "a")
code("close-short", "````plain\n```\na\n````", "```\na")
code("close-tail", "~~~\n  a\n~~~ extra\nb\n~~~", "  a\n~~~ extra\nb")
code("two", "```\na\n```\n~~~\nb\n~~~", "a\n\nb")
code("crlf", BASH.replace("\n", "\r\n"), BODY)
code("quote", "> foo\n> ```txt\n> q\n> ```", "foo\n\nq")
code("spaces", "  ```lua\n  indented\n one\n   tail\n  ```", "indented\none\n tail")
code("tabs", "~~~\n\tindented\n\t\tmore\n~~~", "    indented\n        more")


add("list-simple", "- one\n- two\n- three", "• one\n• two\n• three")
add("list-number", "3. three\n7. four\n2. five", "3. three\n4. four\n5. five")
add("list-paren", "2) first\n3) next", "2. first\n3. next")
add("list-mixed", "- first\n- second\n1. then\n8. end", "• first\n• second\n\n1. then\n2. end")
add("list-ordered", "10. one\n    - sub\n      2) item\n      5) item\n11. two",
    "10. one\n    • sub 2) item 5) item\n11. two")
add("list-nested", "- outer\n  - inner\n    - deepest\n- back", "• outer\n  • inner\n    • deepest\n• back")
add("list-task", "- [x] done **now**\n- [ ] open\n- [X] again", "• ☑ done now\n• ☐ open\n• ☑ again")
add("list-short", "- [x]\n- [ ]\n- [x]word\n+ new\n* two\n- three",
    "• ☑\n• ☐\n• [x]word\n\n• new\n\n• two\n\n• three")
add("list-extra", "   - item\n   - more\n     join here", "• item\n• more join here")
add("list-space", "about\n- one\n- two\n\n- three\n\nout", "about\n\n• one\n\n• two\n\n• three\n\nout")
add("list-header", "about\n# title\nline\n## extra\nword", "about\n\ntitle\n\nline\n\nextra\n\nword")
add("list-quote", "> a\n> b\n>\n> c\n\n> d", "a b\nc\n\nd")
add("list-deep", "> > nested\n> out\n\nend", "nested out\n\nend")
add("list-twolist", "- a\n- b\n\n1. c\n2. d", "• a\n• b\n\n1. c\n2. d")
add("list-listwrap", "- outer item with enough words to wrap\n   - nested é item\n   - [ ] a longer nested task that wraps\n- last",
    "• outer item with enough words to wrap\n  • nested é item\n  • ☐ a longer nested task that wraps\n• last", width=25)
add("list-orderedwrap", "12. item with enough words to wrap the content\n    - another interesting task\n      - end.",
    "12. item with enough words to wrap the content\n    • another interesting task\n      • end.", width=25)
add("list-codeindent", "- one\n\n    a\n    b\n\n- next", "• one\n\n  a b\n\n• next")
add("list-esc", "* one\n  one cont\n* two  \n  next", "• one one cont\n• two\n  next")
add("list-hard", "A paragraph  \nNext here\ncontinues\n\n\n\nAfter",
    "A paragraph\nNext here continues\n\nAfter")
add("list-hheading", "#### title ##\n\n###### head\n\n#\n\nmore", "title\n\nhead\n\n\nmore")
add("list-quotehead", "> # Header\n> Quote\n>\n> - hello\n> - bye", "Header\n\nQuote\n\n• hello\n• bye")
add("list-multiquote", "> one\n>> inner\n> again\n>\n> more", "one\ninner again\nmore")

NESTED = ("# Café 👩‍💻\n\n- outer item with enough words to wrap\n   - nested é item\n\n"
          "> quoted words that also wrap\n\n```bash\necho 👩‍💻-abcdefghijk\n```")
COPIED = ("Café 👩‍💻\n\n• outer item with enough words to wrap\n  • nested é item\n\n"
          "quoted words that also wrap\n\necho 👩‍💻-abcdefghijk")
for width in (20, 25, 42, 82):
    add(f"list-width-{width}", NESTED, COPIED, width)
add("list-links", "- item\n- [x] done\n\n1. numbered\n\n[label](example.txt)",
    "• item\n• ☑ done\n\n1. numbered\n\nlabel")
add("list-check-first", "- [x] first\n- [ ] next", "• ☑ first", steps=("V", "y"), lines=True)
add("list-check-search", "- [x] first\n- [ ] next", "next", steps=("/next", "\r", "v", "$", "y"))
add("list-reflow", NESTED, COPIED, 25, steps=("v", "G", (94, 32), "y"))
add("entity-escaped", "Press <kbd>Ctrl&lt;&#47;kbd> then [real](f.txt).", "Press <kbd>Ctrl</kbd> then real.")
add("entity-amp", "one &amp; &quot;hi&quot; &lt;tag&gt; &apos;ok&apos;", "one & \"hi\" <tag> 'ok'")
add("entity-numeric", "A &#x96EA; &#127754; B", "A 雪 🌊 B")
add("entity-paired", "[[ref]] &amp; `&amp;` and **e&#769;**", "[[ref]] & &amp; and é")
add("entity-slash", "\\*plain\\* and \\&amp; \\[word\\]", "*plain* and &amp; [word]")
add("entity-code", "`&lt;` &gt; `&#65;`", "&lt; > &#65;")
add("entity-combine", "e&#769;cho and &#x65;&#x301;ry", "écho and éry")
add("entity-path", "A [one &amp; two](src/a.txt)", "A one & two")
add("entity-named", "&copy; &reg; &mdash; &hellip; &trade;", "© ® — … ™")
add("entity-invalid", "Bounds &zz; and &#xD800;", "Bounds &zz; and �")
add("entity-entities", "&#x2A;&#x2A;literal&#x2A;&#x2A;", "**literal**")
add("entity-inline", "a_b x_y **A &lt; B**", "a_b x_y A < B")
add("entity-nbsp", "A&nbsp;B", "A B")
add("entity-quotes", "&lt;tag attr=&quot;A&quot;&gt;", "<tag attr=\"A\">")
add("entity-tab", "x\t&amp; y", "x & y")
add("entity-growth", "&nGt; &nLt; &nGt;", "≫⃒ ≪⃒ ≫⃒")
add("entity-high", "a&Afr; &NotEqualTilde; &CounterClockwiseContourIntegral;", "a𝔄 ≂̸ ∳")
add("entity-amp-once", "&amp;lt; &amp;#x41; &amp;amp;", "&lt; &#x41; &amp;")
add("entity-literal-frame", "```txt\n&amp; \\* \\|\n```", "&amp; \\* \\|")
add("entity-search", "it is &#x96EA; time", "雪 time", steps=("/雪", "\r", "v", "$", "y"))
add("entity-wrap", "one &amp; two &lt;word&gt; &quot;three&quot;", "one & two <word> \"three\"", width=20)

# Keep the original cursor stops for closing tags. Encoding the first
# two characters of the tag as entities yields the same visible label
# without offering its slash to the reference's path detector.
NEXT = ("g", "]l", "]l", "g", "v", "G", "y")
TAGS = {
    "tag-key": ("Press <kbd>Ctrl</kbd> beside ![diagram](missing.png).",
                "Press <kbd>Ctrl</kbd> beside diagram.", (18, 18), (2, 2)),
    "tag-label": ("Press <kbd>Ctrl</kbd> then [real](f.txt).",
                  "Press <kbd>Ctrl</kbd> then real.", (18, 29), (29, 29)),
    "tag-pair": ("Press <em>word</em> then src/ref.rs.", None, (17, 27), (27, 27)),
    "tag-inner": ("See <kbd>src/code.rs</kbd> now", None, (11, 23), (11, 11)),
    "tag-code": ("Use <code>link</code> in a sample", None, (17, 17), (2, 2)),
}
for name, (text, copied, _, _) in TAGS.items():
    add(name, text, copied or text, steps=NEXT)
add("path-absolute", "Open /src/lib.rs or src/note.rs.", "Open /src/lib.rs or src/note.rs.", steps=NEXT)
add("path-angle", "See <src/app.rs> or <file.rs:3:1>", "See <src/app.rs> or file.rs:3:1", steps=NEXT)
add("path-image", "Start ![diagram](missing.png) end", "Start diagram end", steps=NEXT)


def check_tags(red, names, themes, strict):
    count = raw = 0
    for theme in themes:
        for name in names:
            case = CASES[name]
            _, _, wrong, right = TAGS[name]
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-tag-") as tmp:
                root = Path(tmp).resolve() / "home"
                a = trial(red, True, root, case, theme)
                root.rename(root.with_name("original"))
                b = trial(BINARY, False, root, case, theme)
                root.rename(root.with_name("port"))
                control = case._replace(text=case.text.replace("</", "&lt;&#47;"))
                c = trial(red, True, root, control, theme)
                for shot, cols in ((a, wrong), (b, right), (c, right)):
                    assert [f[1] for f in shot[1:3]] == [(x, 3) for x in cols], (name, cols)
                for i, (old, actual, expected) in enumerate(zip(a, b, c, strict=True)):
                    raw += old != actual
                    assert not (diff := difference(expected, actual)), (name, i, diff)
                    count += 1
    n = len(names) * len(themes)
    print(f"{n} inline tag histories, {count} control frames, {2*n} saves per editor, "
          f"{2*n} extra control saves, {raw} original differences.")
    if strict and raw:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", nargs="+")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    names = args.cases or CASES
    if shared := [name for name in names if name not in TAGS]:
        compare(args.red.resolve(), shared, args.themes or [None], CASES)
    if separate := [name for name in names if name in TAGS]:
        check_tags(args.red.resolve(), separate, args.themes or [None], args.strict)
