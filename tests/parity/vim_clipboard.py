"""Compare Vim paste through real session owners and an in-memory clipboard."""

import argparse
from dataclasses import dataclass, replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import NAMED_KEYS, Mouse, attached, input_event, read, respond, send
from welcome import BINARY

PAIR = "\x0e\x0e"
TEXT = "foo FOO"
SAVE = ":w\r"


@dataclass(frozen=True)
class Paste:
    text: str


@dataclass(frozen=True)
class Case:
    steps: tuple[str | Paste | Mouse, ...]
    saved: str
    original: str = TEXT
    undone: str | None = None
    clipboard: str | None = "X"
    reads: int = 1
    flags: tuple[str, ...] = ()
    writes: tuple[str, ...] | None = None
    filename: str = "demo.txt"


CASES = {
    "delete": Case(("x",), "oo bar\n", "foo bar\n", reads=0, writes=("f",)),
    "delete-line": Case(("dd",), "next\n", "foo bar\nnext\n", reads=0, writes=("foo bar\n",)),
    "change": Case(("cw", "Y\x1b"), "Y bar\n", "foo bar\n", reads=0, writes=("foo",)),
    "repeat-delete": Case(("x", "."), "o bar\n", "foo bar\n", "oo bar\n", reads=0, writes=("f", "o")),
    "repeat-lines": Case(("dd", "."), "line 3\n", "line 1\nline 2\nline 3\n", "line 2\nline 3\n",
                         reads=0, writes=("line 1\n", "line 2\n")),
    "delete-read": Case(("dd", "p"), "line 2\nline 1\nline 3\n", "line 1\nline 2\nline 3\n",
                        "line 2\nline 3\n", writes=("line 1\n",)),
    "delete-last": Case(("G", "dd"), "line 1", "line 1\nline 2\n", reads=0, writes=("line 2\n",)),
    "delete-bare": Case(("G", "dd"), "line 1", "line 1\nline 2", reads=0, writes=("line 2\n",)),
    "change-line": Case(("cc", "X\x1b"), "  X\nnext\n", "  foo bar\nnext\n", reads=0, writes=("  foo bar\n",)),
    "delete-word": Case(("dw",), "next\n", "word next\n", reads=0, writes=("word ",)),
    "visual-delete": Case(("viwd",), " bar\n", "foo bar\n", reads=0, writes=("foo",)),
    "put-line": Case(("V", "p"), "X\nnext\n", "foo bar\nnext\n", writes=("foo bar\n",)),
    "put-newline": Case(("viwp",), "XY\n bar\n", "foo bar\n", clipboard="XY\n", writes=("foo",)),
    "put-block": Case(("\x16jlp",), "Xc\nXf\n", "abc\ndef\n", writes=("ab\nde\n",)),
    "delete-block": Case(("\x16jld",), "c\nf\n", "abc\ndef\n", reads=0, writes=("ab\nde\n",)),
    "empty-change": Case(("ylj", "c$", "\x1bkp"), "aa\n\nb\n", "a\n\nb\n", writes=("a",)),
    "empty-change-local": Case(("ylj", "c$", "\x1bkp"), "aa\n\nb\n", "a\n\nb\n",
                               flags=("clipboard.enabled=false",), reads=0, writes=()),
    "empty-change-end": Case(("j", "C", "X\x1b"), "a\nX\nb\n", "a\n\nb\n", reads=0, writes=()),
    "empty-change-dos": Case(("j", "C", "X\x1b"), "a\r\nX\r\nb\r\n", "a\r\n\r\nb\r\n", reads=0, writes=()),
    "empty-change-file": Case(("", "C", "X\x1b"), "X", "", reads=0, writes=()),
    "real-change-end": Case(("C", "X\x1b"), "X", "z", reads=0, writes=("z",)),
    "multi-skip-yank": Case(("A!\x1b0", PAIR, "qy"), "café CAFÉ café!", "café CAFÉ café",
                            reads=0, writes=("café\ncafé",)),
    "multi-down-read": Case(("<C-Down>", "p"), "éXx\néXx", "éx\néx", writes=()),
    "multi-down-erase": Case(("<C-Down>", "pi", "<BS>", "\x1b"), "Xx\nXx", "éx\néx", "éXx\néXx", writes=()),
    "multi-down-again": Case(("<C-Down>", "pi", "<BS>", "\x1b", "=é", "piY\x1b"),
                             "XYéx\nXYéx", "éx\néx", "Xéx\nXéx", reads=2, writes=()),
    "multi-down-type": Case(("<C-Down>", "pi", "<BS>", "!", "\x1b"),
                            "!Xx\n!Xx", "éx\néx", "éXx\néXx", writes=()),
    "multi-remove-first": Case((PAIR, "NQcZ\x1b"), "foo Z", "foo foo", reads=0, writes=()),
    "multi-skip-full": Case((PAIR, "qcZ\x1b"), "Z foo", "foo foo", reads=0, writes=()),
    "multi-remove-next": Case((PAIR, "\x0enQcZ\x1b"), "foo Z Z", "foo foo foo", reads=0, writes=()),
    "multi-paste-wide": Case((PAIR, "a", "<BS>", Paste("👋🏾"), "\x1b"),
                             "á👋🏾 á👋🏾", "áx áx", reads=0, writes=()),
    "multi-end": Case((PAIR, "$0oecZ\x1b"), "Z\nfoo foo", "foo foo\nfoo foo", reads=0, writes=()),
    "multi-coincident": Case((PAIR, "$\t\tiZ\x1b"), "foo foZo", "foo foo", reads=0, writes=()),
    "multi-adjacent": Case(("vl", "\x0e", "diZ\x1b"), "Z", "....", "", reads=0, writes=("..\n..",)),
    "multi-ordered-yank": Case((PAIR, "yP"), "cafécafé CAFÉCAFÉ tail", "café CAFÉ tail",
                               writes=("café\nCAFÉ",)),
    "multi-ordered-delete": Case((PAIR, "dP"), "café CAFÉ tail", "café CAFÉ tail", "  tail",
                                 writes=("café\nCAFÉ",)),
    "multi-skip-delete": Case((PAIR, "qdP"), "foo fooFOO ", "foo foo FOO", " foo ", writes=("foo\nFOO",)),
    "multi-active": Case((PAIR, "NqQcz\x1b"), "foo z FOO foo", "foo foo FOO foo", reads=0, writes=()),
    "multi-black-hole": Case(("wyiw0", PAIR, "xP"), "two twotwo ", "one two one", " two ", writes=("two",)),
    "multi-short-point": Case(("\x16jly3G0", PAIR + "\x0e", "xp"), "A\nBB\n A BB", "A\nBB\nfoo foo foo",
                              "A\nBB\n  ", writes=("A\nBB\n",)),
    "multi-short-range": Case(("\x16jly3G0", PAIR + "\x0e", "P"), "A\nBB\nA BB foo", "A\nBB\nfoo foo foo",
                              writes=("A\nBB\n",)),
    "multi-same-text": Case((PAIR, "d", "=foo\nFOO", "P"), "fooFOO ", undone=" ", writes=("foo\nFOO",)),
    "multi-line-register": Case(("yyj", PAIR, "p"), "AA\nfoo foo\nAA\nAA\ntail", "AA\nfoo foo\ntail",
                                writes=("AA\n",)),
    "multi-two-lines": Case((PAIR, "px"), "\n\n", "foo\nFOO\n", "x\ny\n\nx\ny\n\n", "x\ny\n", writes=()),
    "multi-x": Case((PAIR, "x"), "\n\n", "abc\nABC\n", reads=0, writes=()),
    "multi-change": Case((PAIR, "c", "X\x1b"), "X\nX\n", "abc\nABC\n", reads=0, writes=()),
    "delete-paste-off": Case(("x", "p"), "ofo bar\n", "foo bar\n", "oo bar\n", reads=0,
                             flags=("clipboard.sync_on_paste=false",), writes=("f",)),
    "delete-paste-disabled": Case(("x", "p"), "ofo bar\n", "foo bar\n", "oo bar\n", reads=0,
                                  flags=("clipboard.enabled=false",), writes=()),
    "delete-off": Case(("x",), "oo bar\n", "foo bar\n", reads=0, writes=(),
                       flags=("clipboard.sync_on_yank=false",)),
    "delete-disabled": Case(("dd",), "next\n", "foo bar\nnext\n", reads=0, writes=(),
                            flags=("clipboard.enabled=false",)),
    "change-off": Case(("cw", "Y\x1b"), "Y bar\n", "foo bar\n", reads=0, writes=(),
                       flags=("clipboard.sync_on_yank=false",)),
    "put-after": Case(("viw", "p"), "X bar\n", "foo bar\n", writes=("foo",)),
    "put-before": Case(("viw", "P"), "X bar\n", "foo bar\n", writes=()),
    "visual-missing": Case(("viw", "P", "\x1b"), "foo bar\n", "foo bar\n", clipboard=None, writes=()),
    "visual-empty-p": Case(("viw", "p", "\x1b"), "foo bar\n", "foo bar\n", clipboard="", writes=()),
    "visual-empty-P": Case(("viw", "P", "\x1b"), "foo bar\n", "foo bar\n", clipboard="", writes=()),
    "unchanged": Case((PAIR, "d", "P"), "fooFOO ", undone=" "),
    "changed": Case((PAIR, "d", "=X", "P"), "XX ", undone=" "),
    "legacy": Case((PAIR, "d", "=X", "P"), "XX ", undone=" "),
    "refused": Case((PAIR, "d", "=X", "P"), "fooFOO ", undone=" "),
    "write-only": Case((PAIR, "d", "=X", "P"), "fooFOO ", undone=" ", reads=0),
    "disabled": Case((PAIR, "d", "=X", "P"), "fooFOO ", undone=" ", reads=0,
                     flags=("clipboard.enabled=false",)),
    "no-read": Case((PAIR, "d", "=X", "P"), "fooFOO ", undone=" ", reads=0,
                    flags=("clipboard.sync_on_paste=false",)),
    "no-write": Case((PAIR, "d", "P"), "XX ", undone=" ", flags=("clipboard.sync_on_yank=false",)),
    "same-lines": Case((PAIR, "d", "P"), "abc\nABC\n", original="abc\nABC\n", undone="\n\n"),
    "second": Case((PAIR, "d", "P", "=λ", "P"), "λabc\nλABC\n", original="abc\nABC\n", reads=2),
    "replace": Case((PAIR, "p"), "X X"),
    "replace-lines": Case((PAIR, "P"), "XY\n\nXY\n\n", original="abc\nABC\n", clipboard="XY\n"),
    "multi-delete": Case((PAIR, "P", "x"), "\n\n", "abc\nABC\n", "XY\n\nXY\n\n", "XY\n", writes=()),
    "multi-tail": Case((PAIR, "P", "x"), "\n\n", "abc\nABC\n", "XY\nQR\nXY\nQR\n", "XY\nQR", writes=()),
    "empty": Case(("p",), TEXT, clipboard=""),
    "empty-after-yank": Case(("yy", "=", "P"), TEXT),
    "empty-disabled": Case(("P",), TEXT, reads=0, flags=("clipboard.enabled=false",)),
    "empty-write-only": Case(("P",), TEXT, reads=0, flags=("clipboard.sync_on_paste=false",)),
    "absent": Case(("P",), TEXT, clipboard=None),
    "after": Case(("p",), "fXoo FOO"),
    "before": Case(("P",), "Xfoo FOO"),
    "count": Case(("2p",), "fλλoo FOO", clipboard="λ"),
    "grapheme": Case(("lp",), "a雪Xb\n", original="a雪b\n"),
    "multiline": Case(("lP",), "aXY\nbc\nABC\n", original="abc\nABC\n", clipboard="XY\n"),
    "multiline-after": Case(("lp",), "abXY\nc\nABC\n", original="abc\nABC\n", clipboard="XY\n"),
    "linewise": Case(("yy", "jp"), "abc\ndef\nabc\n", original="abc\ndef\n"),
    "new-value": Case(("yy", "=λ", "P"), "λfoo FOO"),
    "no-value": Case(("yy", "P"), "foo FOO\nfoo FOO", flags=("clipboard.sync_on_yank=false",), clipboard=None),
    "selection": Case(("viw", "P"), "X FOO"),
    "visual": Case(("viw", "p"), "X FOO", flags=("clipboard.sync_on_yank=false",)),
    "repeat": Case(("p", "=Y", "."), "fXXoo FOO", undone="fXoo FOO"),
    "mapping": Case(("<F12>",), "Xfoo FOO", flags=('keys.normal.F12="PasteBefore"',)),
}


# A printable Paste mapping follows Vim's column-zero put. A function
# key invokes the action directly. Delete once to expose its destination.
for key in ("p", "Q", "<F12>"):
    for label, source, pasted, direct, vim in (
        ("indent", "  foo\nbar", "  foo\nbar\n  foo", "  foo\nbar\n  oo", "  foo\nbar\n foo"),
        ("blank", "\n  bar", "\n  bar\n", "\n  ar\n", "\n bar\n"),
        ("spaces", "  \nbar", "  \nbar\n  ", "  \nbar\n ", "  \nbar\n "),
    ):
        CASES[f"line-{label}-{key}"] = Case(
            ("yyG", key, "x"), direct if key == "<F12>" else vim, source, pasted,
            reads=0, writes=(), flags=("clipboard.enabled=false", 'keys.normal.F12="Paste"', 'keys.normal.Q="Paste"'),
        )

# Bind the action by itself, without an implicit mode change. Compare
# both directions of the in-memory clipboard protocol before saving.
BLOCK_SOURCE = "abc\nABC\n"
BOUND = {
    # model, starting keys, removed text, saved text for Delete and ChangeSelection
    "normal":       ("l",     "",           BLOCK_SOURCE, BLOCK_SOURCE),
    "insert":       ("liZ",   "",           "aZYbc\nABC\n", "aZYbc\nABC\n"),
    "visual":       ("vl",    "ab",         "c\nABC\n", "Yc\nABC\n"),
    "visual_line":  ("V",     "abc\n",      "ABC\n", "Y\nABC\n"),
    "visual_block": ("\x16lj", "ab\nAB\n",   "c\nC\n", "Yc\nYC\n"),
    "multi":        (PAIR,    "",           BLOCK_SOURCE, BLOCK_SOURCE),
}
PASTED = {
    "normal": ("abXYc\nABC\n", "aXYbc\nABC\n"),
    "insert": ("aZbXYYc\nABC\n", "aZXYYbc\nABC\n"),
    "visual": ("XYc\nABC\n", "XYc\nABC\n"),
    "visual_line": ("XY\nABC\n", "XY\nABC\n"),
    "visual_block": ("XYc\nXYC\n", "XYc\nXYC\n"),
    "multi": ("abc\nABCXY\n", "abc\nABXYC\n"),
}
for scope, (enter, copied, cut, changed) in BOUND.items():
    model = "normal" if scope == "multi" else scope
    for action in ("Yank", "Delete", "ChangeSelection", "Paste", "PasteBefore"):
        typing = model == "insert" or (model.startswith("visual") and action == "ChangeSelection")
        saved = {
            "Yank": changed if model == "insert" else BLOCK_SOURCE,
            "Delete": cut,
            "ChangeSelection": changed,
            "Paste": PASTED[scope][0],
            "PasteBefore": PASTED[scope][1],
        }[action]
        CASES[f"bound-{action}-{scope}"] = Case(
            (enter, "<F12>", "Y\x1b" if typing else "\x1b"), saved, BLOCK_SOURCE, clipboard="XY",
            reads=int(action in ("Paste", "PasteBefore")),
            flags=(f'keys.{model}.F12="{action}"', "completion.auto_trigger=false"),
            writes=(copied,) if copied and action != "PasteBefore" else (),
        )


def reveal_paste(red, name, case, frames, events, saves):
    # The bound key can hide the active range. An adjacent round trip
    # in Red restores its selection colors without another copy or read.
    visible, extra, written = trial(red, True, name, replace(case, steps=(*case.steps[:2], "hl", "\x1b")))
    assert events == extra and saves == written, name
    assert visible[3] == frames[3] and visible[5] != frames[3] and visible[5][1:] == frames[3][1:], name
    assert visible[5][0][0][0] == frames[3][0][0][0]
    frames[3] = visible[5]


def screen(rows, delta, directory, height=19):
    for line in delta["lines"]:
        text = line["text"].replace(directory, "#" * len(directory))
        styles = tuple(span["style"] for span in line["spans"] for _ in span["text"])
        rows[line["row"]] = text, styles
    return tuple(rows[i] for i in range(height)), delta["cursor"], delta["cursor_state"]


def trial(exe, reference, name, case=None, *, inspect=None, primary=None, size=(96, 19)):
    case = case or CASES[name]
    flags = ["editing_model=vim", "formatting.on_save=false", "search.ignorecase=true",
             "search.smartcase=false", "clipboard.enabled=true", *case.flags]
    values = {"system": case.clipboard, "primary": primary}
    frames, effects, saves = [], [], []
    with attached(exe, reference, case.original, flags, filename=case.filename, size=size) as (stream, hello, path):
        root = str(path.parent)
        rows = {}
        frames.append(screen(rows, hello["render"], root, size[1]))
        sequence = 0
        for step in (*case.steps, SAVE, "u", SAVE):
            if isinstance(step, str) and step.startswith("="):
                values["system"] = step[1:]
                continue
            for key in ([step] if isinstance(step, (Paste, Mouse)) or step in NAMED_KEYS else step):
                sequence += 1
                if isinstance(key, Paste):
                    send(stream, dict(type="input", sequence=sequence, event=dict(kind="paste", text=key.text)))
                else:
                    send(stream, input_event(key, sequence, name))
                while True:
                    msg = read(stream)
                    if msg["type"] == "render":
                        visible = screen(rows, msg["delta"], root, size[1])
                        if msg["sequence"] == sequence:
                            frames.append(visible)
                            break
                        continue
                    effects.append((sequence, msg))
                    respond(stream, msg, values, name == "refused" and msg["type"] == "clipboard_read")
            if step == SAVE:
                saves.append(path.read_bytes())
        if inspect:
            inspect(path)
    return frames, effects, saves


def selected_rows(name, before, after):
    # Use both selection colors and the caret from before the paste.
    # The following original line break is outside the changed range.
    if name == "multi-two-lines":
        runs = ((0, "x"), (1, "y"), (3, "x"), (4, "y"))
    elif name == "multi-tail":
        runs = ((1, "QR"), (3, "QR"))
    else:
        runs = ((0, "XY"), (2, "XY"))
    rows, cursor, state = after
    last, tail = runs[-1]
    assert cursor == [3 + len(tail), last]
    assert state["color"]["Rgb"] == {"r": 229, "g": 72, "b": 77}
    updated = list(rows)
    for row, letters in runs:
        text, styles = rows[row]
        end = 4 + len(letters)
        assert text[4:].rstrip() == letters
        active = row == last
        if active:
            assert styles[end - 1]["bg"] == state["color"]
        for style in styles[4:end - 1 if active else end]:
            assert style["bg"] == styles[end]["bg"]
        # Both original words occupy three columns after the gutter.
        selected = before[0][1 if active else 0][1][4:7]
        updated[row] = text, (*styles[:4], *selected[-len(letters):], *styles[end:])
    return tuple(updated), cursor, before[2]


def empty_change(red, name, case, events, saves):
    # On an empty row cl starts Insert without clearing the register.
    # Verify the destructive result before comparing this separate path.
    prefix, command, tail = case.steps
    if command == "c$":
        assert saves == [case.original.encode()] * 2
    else:
        assert saves == [case.saved.encode(), case.original.encode()]
    raw = tuple(e["text"] for _, e in events if e["type"] == "clipboard_write")
    assert raw == (() if name == "empty-change-local" else (*case.writes, ""))
    frames, effects, written = trial(red, True, name, replace(case, steps=(prefix, "cl", tail)))
    if command == "C":
        # C has no pending prefix of its own.
        del frames[len(prefix) + 1]
    return frames, effects, written


def empty_selection(red, name, case, changed, events, writes):
    # Verify the destructive reference result before comparing the safe
    # path with a fresh owner that has neither text nor a local register.
    assert writes == [b" bar\n", case.original.encode()]
    assert changed[4][0][0][0].rstrip() == "  1  bar"
    assert "NORMAL" in changed[4][0][17][0]
    assert [e["text"] for _, e in events if e["type"] == "clipboard_write"] == (
        ["foo"] if name.endswith("p") else []
    )
    baseline, reads, saved = trial(red, True, name, replace(case, clipboard=None))
    assert reads == [(4, {"type": "clipboard_read"})]
    assert baseline[4] == baseline[3] and "VISUAL" in baseline[4][0][17][0]
    assert saved == [case.original.encode()] * 2
    return baseline, reads, saved


def compare(red, names, strict):
    failures = frames = effects = saves = 0
    selections = empty = changes = 0
    for name in names:
        case = CASES[name]
        left, events, written = trial(red, True, name)
        right, actual, saved = trial(BINARY, False, name)
        expected = [case.saved.encode(), (case.original if case.undone is None else case.undone).encode()]
        if name in ("bound-Paste-visual", "bound-PasteBefore-visual") and not strict:
            reveal_paste(red, name, case, left, events, written)
            selections += 1
        if name.startswith("empty-change"):
            if not strict and (written != saved or events != actual):
                left, events, written = empty_change(red, name, case, events, written)
                changes += 1
        elif name.startswith("visual-empty-"):
            if not strict:
                left, events, written = empty_selection(red, name, case, left, events, written)
                empty += 1
            assert right[3] == right[4] and saved == expected, (name, saved)
        elif name in ("replace-lines", "multi-delete", "multi-tail", "multi-two-lines") and not strict:
            left[3] = selected_rows(name, left[2], left[3])
            selections += 1
        else:
            assert written == expected, (name, written, expected)
        assert saved == expected, (name, saved, expected)
        if case.writes is not None:
            writes = tuple(m["text"] for _, m in actual if m["type"] == "clipboard_write")
            assert writes == case.writes, (name, writes)
        assert sum(m["type"] == "clipboard_read" for _, m in events) == case.reads, (name, events)
        if name in ("unchanged", "changed"):
            assert events[0][1]["text"] == "foo\nFOO"
            assert "MULTI 2/2" in left[4][0][17][0]
        if events != actual or written != saved:
            print(name, "effects/saves:", events, actual, written, saved)
            failures += 1
        frames += len(left)
        effects += len(events)
        saves += len(written)
        for i, (old, new) in enumerate(zip(left, right, strict=True)):
            if old == new:
                continue
            failures += 1
            for row, (a, b) in enumerate(zip(old[0], new[0], strict=True)):
                if a != b:
                    print(name, i, row, repr(a[0].rstrip()), repr(b[0].rstrip()))
                    break
            else:
                print(name, i, "cursor", old[1:], new[1:])
    if changes:
        print(f"Verified {changes} blank-line change controls.")
    if empty or selections:
        print(f"Verified {empty} empty-paste controls and {selections} corrected selection frames.")
    print(f"{len(names)} histories, {frames} styled frames, {effects} effects, {saves} saves, {failures} differences.")
    return int(failures != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Show all raw reference differences")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
