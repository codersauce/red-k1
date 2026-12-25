"""Compare paste, caret placement, the next input, saved bytes and undo over v5."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, Paste, trial


BODY = "fn update() {\n    existing();\n}\n"
BLOCK = "if ready() {\n    update();\n}\n"
INDENTED = "fn update() {\n    if ready() {\n        update();\n    }\n    existing();\n}\n"
CASES = {
    # Direct editor actions from tests/editing.rs, delivered on F12.
    "system": Case(("<F12>",), "systemabc", "abc", clipboard="system", flags=("keys.normal.F12=PasteBefore",)),
    "preserve": Case(("ggVGP",), "replacement", "one\ntwo\nthree", clipboard="replacement", writes=()),
    "replace-lines": Case(("jV", "<F12>", "\x1b"), INDENTED,
                          "fn update() {\n    replace();\n    existing();\n}\n",
                          clipboard=BLOCK[:-1], flags=("keys.visual_line.F12=Paste",), filename="main.rs"),
}


def bindings(name, source, clip, start="j", mode="normal", *, flags=(), file="main.rs"):
    for action, key in (("PasteBefore", "P"), ("Paste", "p")):
        for route, trigger in (("key", key), ("action", "<F12>")):
            # In Insert the unbound letter must stay literal.
            steps = (start, trigger, "" if mode == "normal" else "\x1b")
            settings = (f"keys.{mode}.F12={action}", "completion.auto_trigger=false", *flags)
            CASES[f"{name}-{route}-{key}"] = Case(steps, "", source, clipboard=clip, flags=settings, filename=file)


bindings("block", BODY, BLOCK)
bindings("lines", BODY, BLOCK[:-1], "jV", "visual_line")
bindings("inside", BODY, BLOCK, "j^")
bindings("insert", BODY, BLOCK, "j0i", "insert")
bindings("end", BODY, BLOCK, "$")
bindings("whole", "x\n", "  // hi\n    let a = 1;\n", "")
bindings("rebase", "impl Recap {\n    fn update(&mut self) {\n        existing();\n    }\n}\n",
         "    if ready() {\n        update();\n    }\n", "2j")
bindings("leading", BODY, "\n" + BLOCK)
bindings("raw", BODY, 'let message = r#"first\nraw text\n"#;\n')
bindings("tabs", BODY, "if ready() {\n\tone();\n}\n", flags=("expandtab=false", "shiftwidth=3", "tabstop=3"))
bindings("offline", BODY, BLOCK, flags=("lsp.enabled=false",))
bindings("disabled", BODY, BLOCK, flags=("formatting.on_paste=false",))
bindings("text", BODY, BLOCK, file="main.txt")
bindings("single", BODY, "thing();\n")
bindings("partial", BODY, "one();\ntwo();")
bindings("top", BODY, BLOCK, "gg")
bindings("python", "def action():\n    print(1)\n", "if ready:\n    print(5)\n", file="main.py")
bindings("mid", "one\ntwo\nthree\n", "a\nb\n", "jl", file="demo.txt")
bindings("lua", "{\n}\n", "   value()\n", file="main.lua")
bindings("range", BODY, BLOCK, "jvl", "visual")
bindings("char", BODY, "hello", "jvl", "visual")
bindings("stop", BODY, "\t\tif ready() {\n\t\t\tprint(1);\n\t\t}\n", flags=("tabstop=5",))
bindings("js", "function go() {\n    existing();\n}\n", "if (true) {\n    one();\n}\n", file="code.js")
bindings("same", BODY, "    let value = 1;\n")
bindings("same-block", BODY, "    if ok {\n        x();\n    }\n")
bindings("emoji", BODY, '💡 = "🤔";\n  let u = 2;\n')
bindings("tabs-source", BODY, "\tfoo();\n\t\tbar();\n")
bindings("comment", BODY, "// hi\none();\n")
bindings("unicode-leading", BODY, "\u00a0\nfoo();\n")
bindings("empty-first", BODY, "   \n    let a=1;\n    let b=2;\n")
bindings("close", BODY, "}\nfoo();\n")
bindings("literal-indent", BODY, 'let message = r#"first\n    preserve\n    "#;\n', flags=("expandtab=false",))
bindings("inside-string", 'fn run() {\n    let msg = r#"\ninside\n"#;\n}\n', "      extra\n  lines\n", "2j")
bindings("file-start", BODY, "    // outer\n      body\n", "gg")
bindings("newline-prefix", "\n\nfn example(){}\n", "\tlet x=1;\n\tlet y=2;\n")
bindings("unterminated", BODY, "    end();\n  two()")
bindings("crlf", BODY.replace("\n", "\r\n"), "if ok {\r\n    a();\r\n}\r\n")
bindings("blank", BODY, "\n\n")
bindings("variable", "fn run() {\n\tok();\n}\n", "x();\n", flags=("vartabstop=[3,5]",))
bindings("narrow", BODY, "if ok {\n  bar();\n}\n", "j0", flags=("shiftwidth=2",))
CASES["block-action-P"] = replace(CASES["block-action-P"], saved=INDENTED)


def incoming(name, source, start, clip, *, tail="", file="main.rs", flags=()):
    CASES[name] = Case((start, Paste(clip), tail + "\x1b"), "", source, clipboard=None, reads=0,
                       filename=file, flags=("completion.auto_trigger=false", "formatting.trim_trailing_whitespace=false",
                                             *flags))


incoming("module", "", "i", "    //! Note.\n\n    impl View {\n        fn update() {\n            refresh();\n        }\n    }\n")
incoming("module-raw", "", "i", '    //! A note.\n    const MESSAGE: &str = r#"first\n    literal indentation\n    "#;\n')
incoming("whitespace", "", "i", "    \n\n    \t  \n")
incoming("leading", "", "i", "\n    let a = 1;\n    let b = 2;\n")
incoming("basic", BODY, "j0i", BLOCK)
incoming("inserted", BODY, "j0iZ", BLOCK)
incoming("indented", BODY, "j^i", BLOCK)
incoming("brace", "fn update() {\n}\n", "ji", BLOCK)
incoming("join", BODY, "j0i", BLOCK[:-1])
incoming("middle", BODY, "j^i", "cond();\nlast")
incoming("tabs", BODY, "j0i", BLOCK, flags=("expandtab=false", "tabstop=4"))
incoming("string", BODY, "j0i", 'let msg = r#"first\nraw\n"#;\n')
incoming("disabled", BODY, "j0i", BLOCK, flags=("formatting.on_paste=false",))
incoming("offline", BODY, "j0i", BLOCK, flags=("lsp.enabled=false",))
incoming("external", BODY, "j0i", BLOCK, flags=("formatting.provider=external",))
incoming("blank", "impl A {\n    fn f() {\n        \n        skip();\n    }\n}\n", "2jA",
         "done();\nif enabled() {\n    test();\n}")
incoming("plain", "text\n", "i", "    one\n        two\n", file="demo.txt")
incoming("python", "def hello():\n    f()\n", "j0i", "while True:\n    print(1)\n", file="hello.py")
incoming("windows", BODY.replace("\n", "\r\n"), "j0i", BLOCK.replace("\n", "\r\n"))
incoming("json", "{\n}\n", "ji", '"list": [\n  1,\n  2\n]\n', file="input.json")
incoming("lua", "function hello(x)\nend\n", "ji", "if a then\n    return b\nend\n", file="test.lua")
incoming("jsx", "function hello() {\n}\n", "ji", "return <div>\n   α\n  </div>;\n", file="test.jsx")

for ext in ("rs", "txt"):
    for i, (source, start) in enumerate((("", "i"), ("\n", "i"), ("abc", "A"), ("abc\n", "A"), ("HEADER\n", "o"))):
        for j, paste in enumerate(("a\n", "a\nb\n", "a\nb", "a\r\nb\r\n", "a\rb\r")):
            for suffix in ("", "Z"):
                incoming(f"end-{ext}-{i}-{j}{suffix}", source, start, paste, tail=suffix, file="end." + ext)
for size in (1, 2, 3, 4, 6, 11, 15, 16, 17, 18, 20, 32, 40):
    lines = "".join(f"line{i:02d}\n" for i in range(size))
    for wrap, margin, row in (("true", 3, 0), ("false", 3, 0), ("true", 0, 0), ("true", 3, 3)):
        source = "".join(f"before{i}\n" for i in range(1, row)) + "abc"
        incoming(f"view-{size}-{wrap}-{margin}-{row}", source, "GA", lines, tail="Z", file="demo.txt",
                 flags=(f"wrap={wrap}", f"scrolloff={margin}"))


# Tabs and four spaces take the same number of cells. Check the captured
# bytes even when all the source cells look exactly alike.
PROTECTED = {}


def literal_cases():
    for style, indent in (("spaces", "    "), ("tab", "\t")):
        for nested in (False, True):
            for expand in (False, True):
                leading = "    " if nested else ""
                destination = "    " if expand else "\t"
                prefix = destination if nested else ""
                original = BODY if nested else ""
                begin = "j0" if nested else "0"
                flags = ("completion.auto_trigger=false", f"expandtab={str(expand).lower()}",
                         "keys.normal.F12=PasteBefore")

                def declaration(outer, inner):
                    return f'{outer}let raw = r#"first\n{inner}payload\n{inner}last"#;\n'

                def assembled(inner):
                    text = declaration(prefix, inner)
                    return BODY.replace("    existing", text + "    existing") if nested else text

                content = declaration(leading, indent)
                for label, keys in (("typed", (begin + "i", Paste(content), "\x1b")),
                                    ("direct", (begin, "<F12>")), ("letter", (begin, "P"))):
                    name = f"literal-{style}-{int(nested)}-{int(expand)}-{label}"
                    CASES[name] = Case(keys, "", original, clipboard=content, flags=flags, filename="raw.rs")
                    if indent != destination:
                        PROTECTED[name] = (assembled(destination).encode(), assembled(indent).encode())


literal_cases()


def check_literal(name, frames, old, new):
    # The text is unchanged on screen. Only the exact byte count on the
    # first write changes. Keep comparing all styles and the second write.
    altered, preserved = PROTECTED[name]
    assert old[0] == altered and new == [preserved, old[1]], (name, old, new)
    before = f", {len(altered)}B written"
    after = f", {len(preserved)}B written"
    matches = [i for i, frame in enumerate(frames) if before in frame[0][-1][0]]
    assert len(matches) == 1, name
    index, = matches
    rows, cursor, style = frames[index]
    text, cells = rows[-1]
    frames[index] = (*rows[:-1], (text.replace(before, after), cells)), cursor, style


def check_insert_endings(red, case, before, after, old, new):
    # Before #606, Rust wrote LF on the three pasted rows. Compare the
    # corrected notice against a fresh owner that opens the exact bytes.
    original = case.original.encode()
    mixed = b"fn update() {\r\n    if ready() {\n        update();\n    }\n    existing();\r\n}\r\n"
    intact = INDENTED.replace("\n", "\r\n")
    assert old == [mixed, original] and new == [intact.encode(), original]
    assert len(before) == len(after) == 13 and "6L, 76B written" in before[8][0][-1][0]
    control = replace(case, original=intact, steps=("4j",))
    replay, effects, writes = trial(red, True, "windows", control)
    assert not effects and writes == [intact.encode()] * 2
    assert "6L, 79B written" in replay[-5][0][-1][0] and after[8] == replay[-5]
    assert before[:8] == after[:8] and before[9:] == after[9:]


def compare(red, names, strict):
    screens = copies = saves = visible = literals = errors = 0
    for name in names:
        case = CASES[name]
        before, events, old = trial(red, True, name, case)
        after, actual, new = trial(BINARY, False, name, case)
        if case.saved:
            assert old[0] == case.saved.encode(), (name, old)
        if case.writes is not None:
            assert tuple(e["text"] for _, e in events if e["type"] == "clipboard_write") == case.writes
        assert old[1] == case.original.encode(), (name, old)
        assert len(old) == len(new) == 2
        if name == "windows" and old != new and not strict:
            assert not events and not actual
            check_insert_endings(red, case, before, after, old, new)
            screens += len(after)
            saves += len(new)
            print("CRLF insertion checked separately, including one notice and two extra control writes.")
            continue
        expected = old
        if name in PROTECTED and not strict:
            check_literal(name, before, old, new)
            expected = [PROTECTED[name][1], old[1]]
            literals += 1
        if events != actual or expected != new:
            print(name, "effects or files differ", events, actual, old, new)
            errors += 1
        else:
            copies += len(events)
            saves += len(old)

        # Redraw the range that the next Visual command acts on.
        # Movement must leave both saves and clipboard traffic unchanged.
        if not strict and name.startswith(("char-action-", "range-action-")):
            steps = (*case.steps[:-1], "lh", "\x1b")
            control, extra, files = trial(red, True, name, replace(case, steps=steps))
            assert extra == events and files == old and before[4] == control[4] != control[6]
            before[4] = control[6]
            visible += 1
        for index, (expected, frame) in enumerate(zip(before, after, strict=True)):
            if expected != frame:
                print(name, index, "frames differ", expected[1], frame[1])
                errors += 1
            else:
                screens += 1
    print(f"{len(names)} pastes, {screens} screens including {visible} visible selection controls, "
          f"{copies} clipboard events, {saves} saves including {literals} protected literals, {errors} differences.")
    return errors == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
