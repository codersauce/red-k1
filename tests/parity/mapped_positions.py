"""Compare explicit character positions, insertions and line operations from key bindings."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import ESC, compare

F6 = ESC + "[17~"
TEXT = "alpha beta\n  gamma delta\n  epsilon zeta\nlast\n"
UNICODE = "ab🌊é水cd\nnext row\n"
CASES = {}
OPTIONS = {}
UNCHANGED = set()


def add(name, action, source=TEXT, *, before="", after="", mode="normal", same=False, expected=None):
    steps = list(filter(None, (before, F6, after, ESC)))
    CASES[name] = (source, steps) if expected is None else (source, steps, expected)
    OPTIONS[name] = dict(overrides=[f"keys.{mode}.F6={{{action}}}", "formatting.on_paste=false"])
    if same:
        UNCHANGED.add(name)


for label, source, x, y, count in (
        ("first", TEXT, 0, 0, 1), ("next", TEXT, 2, 1, 3), ("last", TEXT, 2, 3, 2),
        ("unicode", UNICODE, 2, 0, 3), ("accent", UNICODE, 4, 0, 2),
        ("crlf", TEXT.replace("\n", "\r\n"), 1, 2, 11), ("bare", TEXT.rstrip(), 1, 3, 2)):
    add("delete-at-" + label, f"DeleteCharAt=[{x},{y}]", source)
    add("delete-through-" + label, f"DeleteRange=[{x},{y},{x + count},{y}]", source)

add("delete-two", "DeleteRange=[3,0,2,1]")
add("delete-to-end", "DeleteRange=[3,0,99,4]")
add("delete-past", "DeleteRange=[999,1,1111,1]", same=True)
add("delete-end", "DeleteCharAt=[10,0]", same=True)
add("delete-after-motion", "DeleteRange=[0,0,2,2]", before="j3l")
add("delete-after-target", "DeleteCharAt=[2,0]", before="j5l")
add("before-current", "DeleteCharAt=[2,0]", before="6l")

for label, source, row in (
        ("first", TEXT, 0), ("next", TEXT, 1), ("last", TEXT, 3), ("bare", TEXT.rstrip(), 3),
        ("eof", TEXT, 4), ("crlf", TEXT.replace("\n", "\r\n"), 1), ("wide", "🌊abc\n雪\n", 0)):
    add("delete-line-" + label, f"DeleteLineAt={row}", source, same=label == "eof")
    add("replace-line-" + label, f'ReplaceLineAt=[{row},"Z水"]', source)
    add("insert-line-" + label, f'InsertLineAt=[{row},"X air"]', source)

for label, text in (("one", "X"), ("wide", "🌊"), ("words", "red apple"), ("line", "A\\nB")):
    for action in ("InsertString", "InsertPastedText"):
        for mode, before in (("normal", "ll"), ("insert", "lli")):
            add(f"input-{action}-{mode}-{label}", f'{action}="{text}"', before=before, mode=mode)
    if label in ("one", "wide"):
        for mode, before in (("normal", "ll"), ("insert", "lli")):
            add(f"input-char-{mode}-{label}", f'InsertCharAtCursorPos="{text}"', before=before, mode=mode)

for kind, content in (("Charwise", "π"), ("Linewise", "red\\n"), ("Blockwise", "X\\nY\\n")):
    for x, y in ((0, 0), (2, 1), (5, 0)):
        action = f'InsertText={{x={x},y={y},content={{kind="{kind}",text="{content}"}}}}'
        add(f"content-{kind}-{x}-{y}", action)

for label, source, x, y in (("other", TEXT, 3, 1), ("last", TEXT, 9, 3), ("unicode", UNICODE, 4, 0),
                             ("bottom", TEXT, 1, 12), ("crlf", TEXT.replace("\n", "\r\n"), 3, 2)):
    add("cursor-" + label, f"SetCursor=[{x},{y}]", source, after="x")

for n in (0, 1, 2, 4, 5, 17, 34, 50, 1000):
    add(f"go-{n}", f"GoToLine={n}", "".join(f"{i:02} hello\n" for i in range(50)), before="ll", after="x")


def content_case(label, kind, text, source, x, y, **options):
    payload = json.dumps(text, ensure_ascii=False)
    action = f'InsertText={{x={x},y={y},content={{kind="{kind}",text={payload}}}}}'
    add("extra-" + label, action, source, **options)


content_case("pad-short", "Blockwise", "A\nB\n", "a\nhi\nlast\n", 4, 0,
             expected="a   A\nhi  B\nlast\n")
content_case("pad-empty", "Blockwise", "A\nB", "a\n\nlast\n", 4, 0)
content_case("pad-empty-payload", "Blockwise", "A\n\nB\n", "a\nx\nlast\n", 4, 0)
content_case("block-grapheme", "Blockwise", "X\nY", "🌊éf\n雪abc\n", 2, 0)
content_case("block-tab", "Blockwise", "X\nY\n", "abc\n\tdef\n", 1, 0)
content_case("block-crlf-data", "Blockwise", "A\r\nB\r\n", "abc\nxyz\n", 1, 0)
content_case("block-bare", "Blockwise", "A\nB\n", "abc\nxyz", 1, 0, before="jll")
content_case("block-extend", "Blockwise", "A\nB\nC\n", "abc\n", 2, 0)
content_case("block-grow", "Blockwise", "A\nB\nC\n", "abc", 2, 0)
content_case("block-skip", "Blockwise", "A\nB", "abc\n", 2, 2)
content_case("line-crlf-data", "Linewise", "one\r\ntwo\r\n", TEXT, 2, 1)
content_case("line-multiple", "Linewise", "one\ntwo", TEXT, 0, 2)
content_case("line-empty", "Linewise", "", TEXT, 1, 2)
content_case("line-bare", "Linewise", "  abc\n", TEXT.rstrip(), 1, 2)
content_case("line-at-end", "Linewise", "  abc\n", TEXT.rstrip(), 1, 4)
content_case("line-skip", "Linewise", "  abc\n", TEXT, 1, 9)
content_case("char-grapheme", "Charwise", "ça🌊", UNICODE, 4, 0)
content_case("char-long", "Charwise", "  abc\nmore", TEXT, 1, 1)
content_case("char-to-end", "Charwise", "λΩ", TEXT, 80, 1)
content_case("char-beyond", "Charwise", "ABC", TEXT, 80, 8)

for label, source in (("unicode", UNICODE), ("tab", "\talpha\nnext\n"),
                      ("empty", "\nnext\n"), ("bare", "hello")):
    add("extra-cursor-" + label, "SetCursor=[4,0]", source, after="iX")
    add("extra-insertchar-" + label, 'InsertCharAtCursorPos="π"', source, before="$")
    add("extra-insertstr-" + label, 'InsertString="π字"', source, before="$")
    add("extra-pasted-" + label, 'InsertPastedText="π字"', source, before="$")

for index, line in enumerate(("  red blue", "π🌊β", "a\tb", "", "ééé")):
    add("control-insert-" + str(index), 'InsertString="X"', line + "\n", before="i", after="a", mode="insert")
    add("control-paste-" + str(index), 'InsertPastedText="X\\nY"', line + "\n", before="i", after="a", mode="insert")

for action in ("InsertString", "InsertPastedText", "InsertCharAtCursorPos"):
    add("insert-run-" + action, f'{action}="X"', TEXT, before="iY", after="Z", mode="insert")

for index, values in enumerate(((0, 0), (1, 0), (2, 1), (8, 2))):
    x, y = values
    content_case("block-tail-" + str(index), "Blockwise", "ab\nxy", "a\nbc\n", x, y)
    content_case("block-tail-bare-" + str(index), "Blockwise", "ab\nxy", "a\nbc", x, y)
    content_case("block-ends-" + str(index), "Blockwise", "ab\nxy", "a\r\nbc\r\n", x, y)

# The release splits rows on a bare CR. The LF-only reader keeps the
# rows but duplicates CR on save. K1 must always write the last result.
ENDINGS = {
    "extra-block-ends-0": (b"aba\rxy\r\r\nbc\r\n", b"aba\r\r\nxybc\r\r\n", b"aba\r\nxybc\r\n"),
    "extra-block-ends-1": (b"aab\r\rxy\r\nbc\r\n", b"aab\r\r\nbxyc\r\r\n", b"aab\r\nbxyc\r\n"),
    "extra-block-ends-2": (b"a\r\nbcab\r\r xy\r\n", b"a\r\nbcab\r\r\n  xy\n", b"a\r\nbcab\r\n  xy\n"),
}


def reference_notice(ed, path):
    saved = path.read_bytes()
    if saved in (split for split, _, _ in ENDINGS.values()):
        # Only the release counts these exact split rows as four lines.
        ed.wait(lambda: ed.lines.get(ed.rows, "").startswith('✓ "'))
        assert ed.lines[ed.rows] == f'✓ "{path}" 4L, {len(saved)}B written'
    else:
        ed.saved(path)


for name in ENDINGS:
    OPTIONS[name].update(wait_for_edit=True, reference_notice=reference_notice)


def intact_crlf(name, step, old, new):
    if name not in ENDINGS or step >= 3 or old == new:
        return False
    split, doubled, fixed = ENDINGS[name]
    assert old[1:3] == new[1:3] == ((5, 1), None)
    if old[0][:4] == new[0][:4]:
        # On the LF-only reader, only the byte count in the notice
        # changes. Require the same cells and styles everywhere else.
        assert step == 2 and old[0][-1].endswith(f", {len(doubled)}B written")
        rows = old[0].copy()
        rows[-1] = rows[-1].removesuffix(f"{len(doubled)}B written") + f"{len(fixed)}B written"
        cells = [(y, x, rows[-1][x] if y == len(rows) and x < len(rows[-1]) else ch, *style)
                 for y, x, ch, *style in old[3]]
        assert (rows, *old[1:3], cells) == new, (name, old[0][-1], new[0][-1])
        return True
    for frame, saved in zip((old, new), (split, fixed), strict=True):
        lines = saved.decode().splitlines()
        expected = [f"{i:3} {line}".rstrip() for i, line in enumerate(lines, 1)]
        assert frame[0][:4] == expected + [""] * (4 - len(expected)), (name, step, frame[0][:4])
        if step == 2:
            assert frame[0][-1].endswith(f'file.txt" {len(lines)}L, {len(saved)}B written')
        else:
            assert not frame[0][-1]
    # Compare all other rows and their styling, including the status line.
    assert old[0][4:-1] == new[0][4:-1]
    assert [c for c in old[3] if 4 < c[0] < len(old[0])] == [c for c in new[3] if 4 < c[0] < len(new[0])]
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require identical block insertion grids and file bytes")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, UNCHANGED, launch=OPTIONS.__getitem__,
            correction=None if args.strict else intact_crlf, correction_label="CRLF block screens",
            expected_edits=None if args.strict else ENDINGS)
