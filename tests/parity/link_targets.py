"""Navigate local Markdown links, verify the next edit and return to the source."""

import argparse
from dataclasses import dataclass, replace
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch


README = "# Intro\n\n## Café 🌊\n\n## Two\n\n## Two\n\n## 2026\n"
CODE = "first\n😀e\u0301 end\nthird line\nfourth\n"
NO_LINK = "No Markdown link under the cursor"
UNSUPPORTED = "Unsupported link scheme: target.txt"
PERCENT = "Invalid percent escape in Markdown link"
HEADING = "Markdown heading not found: #"
MISSING = "Cannot open linked file: "
UNDEFINED = "Undefined Markdown reference: "


@dataclass(frozen=True)
class Link:
    source: str
    expected: tuple[int, int] | str
    file: str = "target.txt"
    body: str = CODE
    motion: str = ""
    conceal: bool = False


CASES = {}
for name, suffix, result in (
    ("relative", "", (1, 1)),
    ("start", "#", (1, 1)),
    ("line", ":2", (2, 1)),
    ("column", ":3:3", (3, 3)),
    ("emoji", ":2:3", (2, 1)),
    ("combining", "#L2C7", (2, 2)),
    ("middle", ":2:9", (2, 4)),
    ("end", ":999:999", (4, 6)),
    ("hash", "#L3", (3, 1)),
    ("range", ":3:2-4:1", (3, 2)),
    ("dash", ":3:2–4:1", (3, 2)),
    ("github", "#L3C2-L4C1", (3, 2)),
    ("compact", "#L3C2-4C1", (3, 2)),
    ("encoded", "#%4C3C4", (3, 4)),
    ("zero", "#L0", HEADING + "L0"),
    ("invalid", ":0", UNSUPPORTED),
    ("overflow", ":18446744073709551616", UNSUPPORTED),
    ("max", ":18446744073709551615", (4, 1)),
    ("long-column", ":2:18446744073709551616", UNSUPPORTED),
    ("extra", ":3:2:1", UNSUPPORTED),
    ("reversed", "#L3C7-L2C1", HEADING + "L3C7-L2C1"),
    ("back", "#L3C4-L3C1", HEADING + "L3C4-L3C1"),
    ("same-line", ":3:2-3", (3, 2)),
    ("wrong-separator", "#L2:3", HEADING + "L2:3"),
    ("hash-colon", "#part:2", MISSING + "target.txt#part"),
    ("hex", "%ZZ", PERCENT),
    ("short", "%", PERCENT),
    ("utf8", "%ff", "Markdown link is not valid UTF-8"),
    ("nul", "%00", "Markdown link contains a null character"),
    ("trailing", "#L4C7", (4, 6)),
    ("lowercase", "#l2c2", HEADING + "l2c2"),
    ("query", "?q=value", MISSING + "target.txt?q=value"),
):
    CASES[name] = Link(f"[go](target.txt{suffix})\n\n## Local\n", result)

for name, file, target, result in (
    ("hash-name", "a#b.md", "a%23b.md#two", (5, 1)),
    ("plus", "a:13+b.md", "a%3A13+b.md#two", (5, 1)),
    ("space", "café note.md", "caf%C3%A9%20note.md#two-1", (7, 1)),
    ("angle", "new note.md", "<new note.md#two>", (5, 1)),
    ("title", "new note.md", '<new note.md#two> "extra"', (5, 1)),
    ("parentheses", "dir(with).md", "dir(with).md#two", (5, 1)),
    ("escaped", "dir(with).md", r"dir\(with\).md#two", (5, 1)),
    ("unicode", "guide.md", "guide.md#caf%C3%A9-", (3, 1)),
    ("duplicate", "guide.md", "guide.md#two-1", (7, 1)),
    ("missing", "guide.md", "guide.md#missing", HEADING + "missing"),
    ("hash-path", "guide.md", "guide.md#two#L3C2", MISSING + "guide.md#two"),
    ("numeric-name", "000", "000:2", MISSING + "000:2"),
):
    CASES[name] = Link(f"[go]({target})\n\n## Local\n", result, file, README)

for name, source, motion, result in (
    ("full", "[hello][Key]\n\n[key]: target.txt:3:2\n", "", (3, 2)),
    ("shortcut", "[Key]\n\n[key]: target.txt:3:2\n", "", (3, 2)),
    ("collapsed", "[Key][]\n\n[key]: target.txt:3:2\n", "", (3, 2)),
    ("end", "[Key][]\n\n[key]: target.txt:3:2\n", "5l", NO_LINK),
    ("missing", "[id][missing]\n", "", UNDEFINED + "missing"),
    ("case", "[Résumé][CAFÉ]\n\n[café]: target.txt:3:3\n", "", (3, 3)),
    ("words", "[hi][two    words]\n\n[two words]: target.txt:3:3\n", "", (3, 3)),
    ("indent", "[id]\n\n  [id]: target.txt:2\n", "", (2, 1)),
    ("multiline", "[id]\n\n[id]:\n  target.txt:2\n", "", (2, 1)),
    ("definition", "[id]: target.txt:3:2\n\n[id]\n", "6l", (3, 2)),
    ("first", "[not][here] [go](target.txt)\n", "", UNDEFINED + "here"),
    ("literal", "`[hi](target.txt)`\n", "l", NO_LINK),
    ("fenced", "~~~md\n[hi](target.txt)\n~~~\n", "j", NO_LINK),
    ("escaped", "\\[hi](target.txt)\n", "l", NO_LINK),
    ("image", "![hi](target.txt)\n", "l", NO_LINK),
    ("markup", '[**bold**](target.txt:2 "title")\n', "3l", (2, 1)),
    ("title", '[**bold**](target.txt:2 "title")\n', "28l", (2, 1)),
    ("angle", '[foo](<target.txt> "optional")\n', "14l", (1, 1)),
    ("broken", "[broken [go](target.txt)\n", "8l", (1, 1)),
    ("label", "[first\nsecond](target.txt:2)\n", "j", (2, 1)),
    ("destination", "[go](\n target.txt:2\n)\n", "", (2, 1)),
    ("inline", "[code](target.txt:2)\n", "", (2, 1)),
    ("duplicate", "[go][id]\n\n[id]: target.txt:2\n[id]: gone.txt\n", "", (2, 1)),
    ("column", "[go](target.txt#L3%434)\n", "", (3, 4)),
    ("task", "- [ ] [go](target.txt:3)\n", "6l", (3, 1)),
    ("table", "| doc | other |\n|---|---|\n| [go](target.txt:3) | word |\n", "2j2l", (3, 1)),
    ("nested", "[![alt](missing.png)](target.txt)\n", "2l", (1, 1)),
    ("tag", "<code>[go](target.txt)</code>\n", "6l", (1, 1)),
):
    CASES["ref-" + name] = Link(source, result, motion=motion)


# Ordinary labels also get a second run with markup concealed.
for name, case in list(CASES.items()):
    if name.startswith("ref-"):
        CASES["render-" + name] = replace(case, conceal=True)

for name, source, motion, result in (
    ("wrap-label", "(before) [Hé 🌊\nnew line](target.txt:2) end\n", "j", (2, 1)),
    ("wrapped", "[first\nsecond][Key] end\n\n[key]: target.txt:3\n", "j", (3, 1)),
    ("def-target", "[id]\n\n[id]:\n  target.txt:3\n", "3j3l", (3, 1)),
    ("def-title", "[ref]\n\n[ref]: target.txt:2\n  \"follow the reference\"\n", "3j4l", (2, 1)),
    ("two-active", "[one](target.txt:2)\n[two](target.txt:3)\n", "j", (3, 1)),
    ("ref-code", "[first](\n  target.txt:2\n  \"a title\"\n)\n", "2j", (2, 1)),
    ("literal-ref", "`[go](target.txt:3)` [go](target.txt:2)\n", "l", NO_LINK),
    ("bad-before", "[bad [ref]\n\n[ref]: target.txt:3\n", "5l", (3, 1)),
    ("malformed", "[bad [ref][id] (\n\n[id]: target.txt:3\n", "6l", (3, 1)),
    ("escaped-bracket", "\\[paren] [go](target.txt:2)\n", "9l", (2, 1)),
    ("inline-code", "[send `]`](target.txt:2)\n", "3l", (2, 1)),
    ("inline-code-target", "[send `]`](target.txt:2)\n", "14l", (2, 1)),
    ("bracket-inline", "[nested [label]](target.txt:2)\n", "6l", (2, 1)),
    ("nested-links", "[outer [inner](target.txt:2)](target.txt:3)\n", "8l", (2, 1)),
    ("spaced-ref", "[x][middle\n label]\n\n[middle label]: target.txt:2\n", "4l", (2, 1)),
    ("unresolved", "[first\nsecond][unknown]\n", "j2l", UNDEFINED + "unknown"),
    ("forbidden-newline", "[first\n\nsecond](target.txt:2)\n", "2j", NO_LINK),
    ("table-link", "|[go](target.txt:2)| data |\n|:--|---|\n|abc| xyz |\n", "2l", (2, 1)),
    ("label-mid", "[a](target.txt:2) [b](target.txt:3)\n", "20l", (3, 1)),
    ("late-link", "[label\nhere](target.txt:2) [bt](target.txt:3)\n", "j22l", (3, 1)),
    ("title-with-close", '[go](target.txt:2 "use ) to end")\n', "22l", (2, 1)),
    ("bad-title", '[go](target.txt:2 bad title)\n', "l", UNDEFINED + "go"),
    ("blank-group", "[label](\n\n target.txt:2)\n", "l", UNDEFINED + "label"),
    ("links-in-span", "<span id='[hi](target.txt:2)'>ok</span>\n", "12l", NO_LINK),
    ("html-image", "<img alt='[hi](target.txt:2)' src='no-file.png'>\n", "12l", NO_LINK),
    ("scheme", "[file](notallowed:local)\n", "", "Unsupported link scheme: notallowed"),
    ("bad-anchor", "[x](#L0)\n\n## L0\n", "", HEADING + "L0"),
    ("eof-destination", "the [draft](target.txt:2)", "4l", (2, 1)),
):
    CASES["render-" + name] = Link(source, result, motion=motion, conceal=True)


def source_position(motion):
    # These moves start at 1:1 and stay within the source line.
    # A render for the count alone can precede the actual cursor move.
    match = re.fullmatch(r"(?:(\d*)j)?(?:(\d*)l)?", motion)
    assert match, motion
    down, right = (0 if n is None else int(n or 1) for n in match.groups())
    return f"{down + 1}:{right + 1}"


def edited(case):
    row, column = case.expected
    lines = case.body.splitlines(keepends=True)
    # Columns are grapheme positions. Do not use Python code-point
    # slicing to split the accented character in this fixture.
    text = lines[row - 1]
    glyphs = ["😀", "e\u0301", *" end\n"] if text.startswith("😀") else list(text)
    del glyphs[column - 1]
    lines[row - 1] = "".join(glyphs)
    return "".join(lines).encode()


def run(exe, reference, home, case, raw=False):
    options = [f"markdown_conceal={str(case.conceal).lower()}", "markdown_images=off", "key_hints.enabled=false",
               "formatting.on_save=false", "formatting.trim_trailing_whitespace=false"]
    if raw:
        options.append("markdown_tables=false")
    frames, saves = [], []
    with first_launch(exe, reference, name="links.md", home=home, content=case.source, options=options) as (ed, _):
        target = home / case.file
        target.write_text(case.body)

        def status():
            return ed.lines.get(ed.rows - 1, "")

        def screen():
            settle(ed, .13)
            frames.append((*grid(ed), styled_cells(ed)))

        def save(previous, wanted):
            prior = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(target, after=prior, previous=previous)
            ed.saved(target)
            saves.append(target.read_bytes())
            assert saves[-1] == wanted, (case, reference, saves)
            settle(ed, .13)
            frames.append(saved_grid(ed, target))

        ed.send("q")
        ed.wait(lambda: "WELCOME TO RED" not in ed.screen and "links.md" in status())
        origin = source_position(case.motion)
        if case.motion:
            ed.send(case.motion, frame=False)
        ed.wait(lambda: status().endswith(" " + origin))
        screen()
        ed.send("gx", frame=False)
        if isinstance(case.expected, str):
            error = case.expected
            if error.startswith(MISSING):
                error = MISSING + str(home / error.removeprefix(MISSING))
            ed.sees(error)
            screen()
            assert "links.md" in status() and status().endswith(" " + origin), status()
        else:
            line, col = case.expected
            ed.wait(lambda: case.file in status() and status().endswith(f" {line}:{col}"))
            screen()
            ed.send("x", frame=False)
            ed.wait(lambda: "[+]" in status())
            screen()
            save(case.body.encode(), edited(case))
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in status())
            screen()
            save(edited(case), case.body.encode())
            ed.send("\x0f", frame=False)
            ed.wait(lambda: "links.md" in status() and status().endswith(" " + origin))
            screen()
        assert target.read_bytes() == case.body.encode()
        assert not (home / "gone.txt").exists()
    return frames, saves


def compare(red, names, strict):
    seen = saved = controls = failures = 0
    for name in names:
        case = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rkl-", dir="/tmp") as directory:
            home = Path(directory).resolve() / "work"
            expected, writes = run(red, True, home, case)
            home.rename(home.with_name("rust"))
            if name in ("ref-table", "render-ref-table") and not strict:
                # The formatted reference hides the bracket under g.
                # Verify that exact character before the jump and on return.
                visible, check = run(red, True, home, case, raw=True)
                home.rename(home.with_name("source"))
                assert check == writes
                for i in (0, -1):
                    for sequence, glyph in ((expected, "g"), (visible, "[")):
                        x, y = sequence[i][1]
                        assert sequence[i][0][y - 1][x - 1] == glyph, sequence[i][:2]
                    expected[i] = visible[i]
                    controls += 1
            actual, files = run(BINARY, False, home, case)
        assert writes == files
        saved += len(files)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            seen += 1
            if problem := difference(a, b):
                print(name, i, problem)
                failures += 1
    print(f"{len(names)} link histories, {seen-failures}/{seen} styled screens including "
          f"{controls} source controls, {saved} saves per editor.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare hidden table markers directly")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
