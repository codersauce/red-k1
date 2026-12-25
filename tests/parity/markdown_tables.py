"""Exercise table styling, edit targets, wrapped positions and released pointer gestures."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markdown_source import HEADINGS
from markup import NARROW, alignment_cursor
from markdown_images import BINARY, DOWN, ESC, PAGES, SAVE, UP, Case, difference, run

PLAIN = "top\n\n| Name | Score |\n| :--- | ---: |\n| apple | 12 |\n| orange | 3 |\n\nend\n"
COMPACT = "Lead\n\n|Item|Value|Link|\n|--|--|--|\n|a|b|c|\n|d|e|f|\n\nEnd\n"
RICH = "top\n\nKey | Item | Note\n:--- | :--: | ---:\n**one** | *two* | [three](#end)\nfish | `v` | ~~gone~~\n\n# End\n"
TARGET = "top\n\n| Key | Item |\n| --- | --- |\n| a   | [hello](#end) |\n| b   | other |\n\n# End\n"
WRAPPED = ("top\n\nKey | Value\n:--- | ---\nfirst | alpha bravo charlie delta echo foxtrot golf hotel india "
           "juliet\nlast | okay\n\nend\n")
WIDE = ("top\n\n| Head | Description |\n| :---: | --- |\n| **界** wave | [See also](#end) and `code  X` and "
        "*italics here* |\n| emoji 🌊 | **bold words** |\n\n# End\n")
NESTED = """top

Key | Item | Note
:--- | :--: | ---:
**one** | *two* | [three](#end)
fish | `v` | ~~gone~~
[a *b*](#end) | [`code`](#x) | ***strong***
==text== | <b>big</b> | a     b
x\ty | &amp; | <https://example.invalid>

# End
"""
# Keep one table in the wheel fixture so the raw control can toggle
# it off at the desired source position without changing another table.
SCROLL = "before\none\ntwo\nthree\nfour\nfive\n\n" + NARROW.split("\n", 7)[7]
LONG = "Before\n" * 19 + "\nA | B\n--- | ---\n" + "words " * 45 + " | tail\n\nAfter\n"
THEME_CASE = HEADINGS + "\n" + WIDE


def click(x, y):
    return f"{ESC}[<0;{x};{y}M{ESC}[<0;{x};{y}m"


def drag(start, end, pasted):
    # Read the first motion on the table, then release on the visible source.
    steps = ("", f"{ESC}[<0;{start};5M", f"{ESC}[<32;{end};5M", f"{ESC}[<0;{end};5m",
             "y", "G", "p", SAVE, "u", SAVE, "gg")
    return Case(TARGET, steps, (), (TARGET.replace("# End", "# End" + pasted), TARGET))


def edit_target(text, keys, old, new):
    return Case(text, ((60, 17), keys, "x", SAVE, "u", SAVE, "gg"), (), (text.replace(old, new), text))


CASES = {
    "table-pages": Case(PLAIN + "after\n" * 41, PAGES),
    "plain": Case(PLAIN, ("", "2j", "j", "j", "3l", "i", ESC, "V", ESC, "gg")),
    "insert-anchor": Case(LONG, ((40, 12), "22j", "20w", "i", ESC, "v", ESC, "V", ESC, "0", "gg")),
    "mapped-anchor": Case(LONG, ((40, 12), "22j", "20w", ESC+"OR", ESC, ESC+"OS", ESC, "V", ESC, "gg"),
                          ('keys.normal.F3={ EnterMode = "Insert" }', 'keys.normal.F4={ EnterMode = "Visual" }')),
    "long-word": Case(LONG, ((29, 13), "22j", "31w", "l", "h", "18b", "i", ESC, "$", "A", ESC, "gg")),
    "long-view": Case(LONG, ((28, 9), "22j", "15w", "i", ESC, "v", ESC, "7w", "7b", "V", ESC, "gg")),
    "return": Case(WRAPPED, ((24, 10), "4j", "6w", "v", "3w", "3b", ESC, "i", ESC, "gg")),
    "compact": Case(COMPACT, ("", "2j", "l", "w", "j", "j", "w", "l", "$", "k", "gg")),
    "nested": Case(NESTED, ("", "jjjj", "j", "j", "j", "j", "gg", (46, 18), (30, 20))),
    "entities": Case("top\n\n| a | b | c |\n|:--|:-:|--:|\n| &amp; | \\| | [`**nested**`](#end) |\n"
                     "| some | x<br/>y | last |\n\n# End\n", ("", "4j", "j", "gg")),
    "raw": Case(WIDE, ((42, 16), "4j", "l", "gj", "gk", "i", ESC, ":markdown-tables\r", (33, 20))),
    "toggle": Case(PLAIN, ("", ":vsplit\r", "4j", "w", ":markdown-tables\r", "\x17w", "gg", "j")),
    "ascii": Case(PLAIN, ("", "4j", "0", "$", "3h", "j", "k"), ("window_borders_ascii=true",)),
    "plain-crlf": Case(PLAIN.replace("\n", "\r\n"), ("", "4j", "l", "i", ESC, "gg"),
                       ("window_borders_ascii=true",)),
    "wrap": Case(WRAPPED, ((31, 14), "4j", "4w", "w", "w", "gj", "gk", "0", "$", "gg")),
    "overflow": Case(WRAPPED, ((27, 17), "4j", "$", "h", "0", "gg"), ("wrap=false",)),
    "padded": Case(TARGET, ("", "4j", "r", ESC, "3l", "rZ", "u", "gg")),
    "modes": Case(PLAIN, ("", "4j", "3l", "v", "l", "l", ESC, "V", ESC, "y", ESC, "r", ESC, "gg")),
    "touch": Case(PLAIN, ("", click(9, 5), click(11, 5), click(9, 6), click(13, 5), click(6, 4),
                         click(9, 3), click(17, 5), "gg")),
    "link": Case(TARGET, ("", click(15, 5), "gx", "\x0f", "gg")),
    "split": Case(TARGET, ("", click(15, 5), "\x17x", "\x17w", "\x17w", "gg")),
    "source-click": Case(TARGET, ("", "4j", "v", click(16, 5), ESC, "gg")),
    "wrapped-click": Case(WRAPPED, ((31, 14), click(18, 6), click(19, 7), "j", "k", "gj", "gk", "gg")),
    "wrapped-yank": Case(WRAPPED, ((31, 14), click(19, 6), "yiw", "G", "p", "u", "gg")),
    "drag": drag(14, 17, "ell"),
    "drag-full": drag(13, 17, "hell"),
    "drag-reverse": drag(17, 14, "hello"),
    "drag-left": drag(17, 13, "[hello"),
    "edit": Case(PLAIN, ("", "4j0", "w", "x", SAVE, "u", SAVE),
                 (), (PLAIN.replace("apple", "pple"), PLAIN)),
    "undo-redo": Case(PLAIN, ("", "4j", "3l", "x", "u", "\x12", "u", "gg")),
    "leading-mark": edit_target(RICH, "4j", "**one**", "*one**"),
    "visible-letter": edit_target(RICH, "4j2l", "**one**", "**ne**"),
    "open-mark": edit_target(WIDE, "4j0w", "**界**", "*界**"),
    "close-mark": edit_target(WIDE, "4j06l", "**界**", "**界*"),
    "overflow-tall": Case(WIDE, ((19, 12), "4j0", "8l", "w", "$", "j", "k", "g", "k")),
    "wheel": Case(WRAPPED, ((24, 10), click(17, 6), DOWN, DOWN, UP, UP, "gg")),
    "wheel-one": Case(WRAPPED, ((24, 10), click(17, 6), DOWN, DOWN, DOWN, UP, UP, UP, "gg"),
                      ("mouse_scroll_lines=1",)),
    "wheel-cjk": Case("X | Y\n--- | ---\nZ | " + "漢字abc" * 31 + "\n\nlast\n",
                      ((24, 10), DOWN, DOWN, DOWN, DOWN, DOWN, UP, UP, UP, "gg")),
    "wheel-top": Case(WRAPPED, ((24, 10), DOWN, DOWN, DOWN, DOWN, UP, UP, UP, UP, "gg")),
    "wheel-motion": Case(WRAPPED, ((24, 10), "4j", "w", DOWN, DOWN, DOWN, DOWN, UP, UP, UP, UP, "gg")),
    "words": Case(WRAPPED, ((24, 10), "4j", *("w" for _ in range(10)), "0", "j", "k", "gg")),
    "last-column": Case(WRAPPED, ((24, 10), "4j", "8w", "0", "$", "G", "gg")),
    "wheel-colon": Case(SCROLL, ((29, 13), "8j", DOWN, "x", (96, 20), SAVE, "u", SAVE, "gg"),
                        writes=(SCROLL.replace(":----", "----"), SCROLL)),
    "wheel-asterisk": Case(SCROLL, ((29, 13), "8j", DOWN, DOWN, "x", (96, 20), SAVE, "u", SAVE, "gg"),
                           writes=(SCROLL.replace("**界", "*界"), SCROLL)),
    "wheel-delete": Case(WRAPPED, ((24, 10), click(17, 6), DOWN, "x", "u", DOWN, "x", "u", UP, "gg")),
}

# Default Red projects a hidden source character onto another letter.
# Compare those particular frames to Red with the source fully visible.
REVEAL = {
    "leading-mark": {1, 2, 3, 4, 5},
    "open-mark": {1, 2, 3, 4, 5},
    "close-mark": {1, 4, 5},
    "nested": {1, 3},
    "drag-left": {4},
    "wheel-asterisk": {3, 4, 5, 6, 7, 8},
}
ALIGNMENT = {"wheel-colon": {1, 2, 6, 7}, "wheel-asterisk": {1, 2}}

for name, prefix in (
    ("paragraph", "Before\n"), ("space", "Before\n\n"), ("trailing", "Before  \n"),
    ("paragraph-pipe", "One | two\n"), ("accent", "🍃\n"), ("section", "## New\n"),
    ("quote", "> text\n"), ("list", "- item\n"), ("rule", "---\n"),
    ("tilde", "~~~\nX\n~~~\n"), ("setext", "Header\n---\n"), ("reference", "[a]: hello.md\n"),
):
    CASES["after-" + name] = Case(prefix + "A | B\n--- | ---\nitem | tail\n\nAfter\n", ((64, 18), "G"))

for key in ("g", "d", "y", "c", "r", "f", "t", "F", "T", "z", "[", "]", " ", "\x17", "q", "@", "1", "2", "3", "4"):
    label = {" ": "Space", "\x17": "Ctrl-W"}.get(key, key)
    CASES["prefix-" + label] = Case(TARGET, ("", "4j", key, ESC, "gg"))

for i, (word, expected) in enumerate((
    ("bravo", "brvo"),
    ("charlie", "harlie"),
    ("foxtrot", "oxtrot"),
    ("delta echo", "deltaecho"),
    ("alpha bravo", "alphabravo"),
)):
    # Show the generated path in full before comparing the save notice.
    steps = ((24, 10), click(17, 6), *(DOWN, DOWN, UP, UP)[:i], "x", (96, 18), SAVE, "u", SAVE, "gg")
    CASES[f"wheel-save-{i}"] = Case(WRAPPED, steps, (), (WRAPPED.replace(word, expected), WRAPPED))


# After the first wheel notch the status and editable end both advance
# to 5:41. Verify the active end by extending the range and by leaving it.
VISUAL = ((24, 10), click(17, 6), "v", DOWN)
VISUAL_CASES = {
    "wheel-selection": Case(WRAPPED, (*VISUAL, DOWN, UP, UP, ESC, "gg")),
    "wheel-left": Case(WRAPPED, (*VISUAL, "h", "h", "l", "l", "l", "l", "gg", ESC)),
    "wheel-yank": Case(WRAPPED, (*VISUAL, "y", "gg")),
    "wheel-lower": Case(WRAPPED, (*VISUAL, "u", "gg")),
    "wheel-upper": Case(WRAPPED, (*VISUAL, "U", "u", "gg")),
    "wheel-undo": Case(WRAPPED, (*VISUAL, "d", "u", "gg")),
    "wheel-reenter": Case(WRAPPED, ((24, 10), click(17, 6), "i", ESC, "v", ESC, click(15, 7),
                                      "v", DOWN, ESC, "gg")),
}
for name, change, source, result in (
    ("wheel-range", ("d",), "avo charlie delta echo fo", ""),
    ("wheel-extend", ("l", "d"), "avo charlie delta echo fox", ""),
    ("wheel-shrink", ("h", "d"), "avo charlie delta echo f", ""),
    ("wheel-escape", (ESC, "x"), "foxtrot", "fxtrot"),
):
    steps = (*VISUAL, *change, (96, 20), SAVE, "u", SAVE, "gg")
    changed = WRAPPED.replace(source, result)
    VISUAL_CASES[name] = Case(WRAPPED, steps, writes=(changed, WRAPPED))
CASES.update(VISUAL_CASES)


def active_endpoint(frame, reentered):
    """Only the two endpoint colors differ before the next key."""
    rows, cursor, native, cells = frame
    assert rows[-2].endswith("5:61" if reentered else "5:41")
    caret = b"16;16;20", b"241;156;158"
    selection = b"217;217;223", b"95;95;103"
    old = (2, 12, "d", b"", *caret) if reentered else (2, 20, "a", b"", *caret)
    new = (4, 4, "d" if reentered else "o", b"", *selection)
    result = cells.copy()
    result[cells.index(old)] = (*old[:4], *selection)
    result[cells.index(new)] = (*new[:4], *caret)
    return rows, cursor, native, result


def source_frames(red, name, case):
    flags = ("markdown_tables=false", "markdown_conceal=false")
    if name == "wheel-asterisk":
        # Move on the projected rows, then inspect the underlying target.
        steps = (*case.steps[:4], ":markdown-tables\r", *case.steps[4:])
        frames = run(red, True, Case(SCROLL, steps, ("markdown_conceal=false",), case.writes))
        return frames[:3] + frames[4:]
    if name == "drag-left":
        # Yanking leftwards returns to the opening bracket of this link.
        control = run(red, True, Case(TARGET, ("", "4j8l"), flags))
        return {4: control[1]}
    return run(red, True, Case(case.text, case.steps, flags, case.writes))


def alignment_frame(frame):
    rows, cursor, native, cells = frame
    x, y = cursor
    changed = [(r, c, ":" if (r, c) == (y, x-1) else ch, *style) for r, c, ch, *style in cells]
    return alignment_cursor(rows, cursor), cursor, native, changed


def wait_for_table_mode(ed, case, step):
    # The table shows source widths in Insert and aligned widths in
    # Normal. Narrow windows abbreviate these to INS and NOR. Check
    # the entire grid independently after the mode change.
    if step == "i":
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("INS"))
    elif step == ESC and "i" in case.steps:
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NOR"))


def compare(red, names, themes, strict):
    total = corrected = failures = saves = 0
    for name in names:
        if themes:
            case = Case(THEME_CASE, ((88, 38), "28j", "i", ESC), (f"theme={name}.json",))
        else:
            case = CASES[name]
        expected = run(red, True, case, wait_for=wait_for_table_mode)
        actual = run(BINARY, False, case, wait_for=wait_for_table_mode)
        saves += len(case.writes)
        controls = None
        for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            target = left
            if not themes and not strict:
                if name in VISUAL_CASES and i == case.steps.index(DOWN):
                    target = active_endpoint(left, name == "wheel-reenter")
                elif i in ALIGNMENT.get(name, ()):
                    target = alignment_frame(left)
                elif i in REVEAL.get(name, ()):
                    if controls is None:
                        controls = source_frames(red, name, case)
                    target = controls[i]
            if reason := difference(target, right):
                print(name, i, repr(case.steps[i]), reason)
                failures += 1
            elif target is not left:
                corrected += 1
    print(f"{total-failures-corrected}/{total} styled Markdown table frames, "
          f"{corrected} edit-target controls and {saves} exact saves.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--all-themes", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Include concealed edit targets in direct checks")
    args = parser.parse_args()
    if args.all_themes:
        themes = Path(__file__).resolve().parents[2] / "runtime/themes"
        compare(args.red.resolve(), args.names or sorted(f.stem for f in themes.glob("*.json")), True, args.strict)
    else:
        compare(args.red.resolve(), args.names or CASES, False, args.strict)
