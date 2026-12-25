"""Compare Vim block insertion at the primary row and every secondary target."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import Mouse
from vim_clipboard import BINARY, SAVE, Case, Paste, trial

BLOCK, ESC = "\x16", "\x1b"
OPTIONS = ("clipboard.enabled=false", "completion.enabled=false", "formatting.on_paste=false")
PASTE = Paste("p1\n  p2\np3")
CASES = {}


def add(name, source, *steps):
    CASES[name] = Case(steps, "", source, flags=OPTIONS, reads=0, clipboard=None)


for layout, source, start in (
    ("middle", "one two\none two\nlast\n", "l" + BLOCK + "j"),
    ("crlf", "one two\r\none two\r\nlast\r\n", BLOCK + "j"),
    ("tab", "one two\n\tsecond\nlast\n", BLOCK + "j"),
    ("empty", "abc\n\nnext", "l" + BLOCK + "j"),
):
    for cmd in "IAc":
        for label, body in (
            ("left", ("x", "<Left>")), ("right", ("x", "<Right>")),
            ("left-edit", ("x", "<Left>", "q")), ("right-edit", ("x", "<Right>", "r")),
            ("down", ("x", "<Down>", "z")), ("shorten", ("xx", "<BS>", "x")),
            ("earlier", ("<BS>", "q")), ("up", (PASTE, "<Up>", "q")),
            ("below", (PASTE, "<Down>", "X")), ("home", (PASTE, "<Home>", "Y")),
            ("end", (PASTE, "<End>", "Z")), ("inside", (PASTE, "<Left>", "<Left>", "X")),
            ("remove", ("p", "\r", "x", "<BS>", "Y")), ("split", ("q", "\r")),
            ("join", ("q", "\r", "<BS>", "x")), ("tab", ("q", "<Tab>", "z")),
            ("up-split", ("x", "\r", "<Up>", "q")),
        ):
            add(f"{layout}-{cmd}-{label}", source, start + cmd, *body, ESC)

for layout, source, start in (
    ("ragged", "abcd\nx\n\nuvwx\nrest\n", "2l" + BLOCK + "3j"),
    ("plain", "abcd\na123\nb234\nrest\n", "l" + BLOCK + "2j"),
    ("wide", "abc\n\td\n🙂fgh\nend", "l" + BLOCK + "2j"),
    ("mixed", "aa\r\nfoo\nbar\r\ntail", BLOCK + "2j"),
):
    for cmd in "IAc":
        for label, body in (
            ("before", ("0", "<Down>", "<Home>", "ZZ")), ("prefix", ("A", "<Down>", "<Home>", PASTE)),
            ("paste", ("x", "<Down>", PASTE)), ("between", ("x", "<Down>", "z", "<Down>", "q")),
            ("erase", ("X", "<Down>", "<BS>", "z")), ("append", ("x", "<Down>", "<End>", "q")),
            ("shift", ("x", "<Down>", "<Left>", "Z", "<Down>", "Y")), ("twice", (PASTE, "<Up>", PASTE)),
            ("blocked", ("x", "<Up>", "u")), ("delete", ("<BS>", "<BS>", "t")),
            ("jump", (PASTE, "<Down>", "<Down>", "<Home>", "XX")), ("after", (PASTE, "<Right>", "y")),
            ("split", (PASTE, "<End>", "\r", "z")), ("join", ("1", "<Down>", "<Home>", "<BS>", "x")),
        ):
            add(f"{layout}-{cmd}-{label}", source, start + cmd, *body, ESC)

for label, ending, other in (
    ("lf", "\n", "\n"), ("crlf", "\r\n", "\r\n"),
    ("mixed", "\r\n", "\n"), ("inverse", "\n", "\r\n"),
):
    source = "one two" + ending + "one two" + other + "last" + ending
    for cmd in "IAc":
        for name, tail in (("once", ""), ("dot", "j0."), ("motion", "jk")):
            add(f"{label}-literal-{cmd}-{name}", source, BLOCK + "j" + cmd, PASTE, "y" + ESC, tail)


CLICK_SOURCE = "alpha\nbeta\ngamma\nfinal\n"
for cmd in "IAc":
    for target, x, y in (("first", 7, 0), ("inside", 6, 1), ("outside", 5, 3)):
        click = (Mouse("Down", x, y), Mouse("Up", x, y))
        for before in ("", "x"):
            for after in ("", "Q"):
                label = f"click-{target}-{cmd}-{before or 'empty'}-{after or 'empty'}"
                add(label, CLICK_SOURCE, BLOCK + "j" + cmd + before, *click, after, ESC)


INVALIDATED = {
    "stale-letter": ("end", b"abc\nQ Q   nd\nrQest\n"),
    "stale-adjacent": ("\tend", b"abc\nQ Q   end\nrQest\n"),
    "stale-wide": ("🙂end", None),
}
for label, (tail, _) in INVALIDATED.items():
    add(label, f"abc\n\t{tail}\nrest\n", BLOCK + "2jA", "<Down>", "<Home>", "<Delete>", "Q", ESC)


def check_removed_tab(red, name, case, old, new, files, saved):
    tail, raw = INVALIDATED[name]
    source = case.original.encode()
    assert saved == [f"abc\nQ{tail}\nrest\n".encode(), source]
    if raw is None:
        # Escape left the reference in Insert. Neither attempted write ran.
        assert files == [source, source] and "INSERT" in old[-8][0][-2][0]
        assert old[-7][0][1][0].strip() == "2 Q:🙂end"
    else:
        assert files == [raw, source] and "NORMAL" in old[-8][0][-2][0]
    # Delete the tab at a single cursor and return to the block origin.
    other = replace(case, steps=("j0i", "<Delete>", "Q", ESC, "gg0"))
    control, effects, writes = trial(red, True, name, other)
    assert not effects and writes == saved and new[-7:] == control[-7:]
    assert new[-8][0][:-1] == control[-8][0][:-1] and new[-8][1:] == control[-8][1:]
    assert new[-8][0][-1][0].strip() == "Block insertion target changed"
    return len(writes)


def check_highlight(name, old, new):
    # A tab covers four cells here. The selection ends before the d
    # after that tab and the f after the two-cell glyph. A style in
    # this protocol follows its Unicode scalar, even on a wide character.
    rows, cursor, state = old
    assert "V-BLOCK" in rows[-2][0]
    plain, selected = rows[0][1][12], rows[0][1][4]
    assert plain != selected
    expected = list(rows)
    if name in INVALIDATED:
        ranges = [(1, 5, 8)]
    else:
        ranges = [(0, 5, 8)] if name.startswith("tab-") else [(1, 6, 9), (2, 5, 6)]
    before, after = (plain, selected) if name.startswith("tab-") else (selected, plain)
    for line, start, stop in ranges:
        text, styles = rows[line]
        assert styles[start:stop] == (before,) * (stop - start), (name, styles[start:stop])
        expected[line] = text, styles[:start] + (after,) * (stop - start) + styles[stop:]
    assert new == (tuple(expected), cursor, state), name


def check_blocked(red, name, case, old, new, files, saved):
    prefix, x, up, u, escape = case.steps
    assert up == "<Up>"
    at = len(prefix) + 2
    assert old[at] == old[at - 1] == new[at] == new[at - 1]
    first, tail = saved[0].split(b"\n", 1)
    assert b"xu" in first and b"xu" in tail
    assert files[0] == first + b"\n" + tail.replace(b"xu", b"u")
    assert saved[1] == case.original.encode()
    extra = 0
    if files[1] != saved[1]:
        # Before the Insert arrow fix the blocked key also split undo.
        # Move away and back deliberately to check the intermediate save.
        moved = replace(case, steps=(prefix, x, "<Left>", "<Right>", u, escape))
        frames, effects, split = trial(red, True, name, moved)
        assert not effects and files == split and old[-8:] == frames[-8:]
        extra = len(split)
    control = replace(case, steps=(prefix, x, u, escape))
    frames, effects, written = trial(red, True, name, control)
    assert not effects and written == saved and frames[at:] == new[at + 1:]
    return len(written) + extra


def check_click(red, name, case, old, new, files, saved):
    prefix, down, _, key, _ = case.steps
    assert key == "Q" and files[0] == saved[0] and files[1] == CLICK_SOURCE.encode()
    assert old[-4][1] == [4, 1]
    # Start a separate session at the state before the click. Inserting
    # just the final letter there gives an independent undo boundary.
    lines = CLICK_SOURCE.splitlines(keepends=True)
    if prefix[2] == "c":
        lines[:2] = [line[1:] for line in lines[:2]]
    if prefix.endswith("x"):
        at = int(prefix[2] == "A")
        lines[0] = lines[0][:at] + "x" + lines[0][at:]
    to = f"{down.row + 1}G0{down.column - 4}liQ"
    other = replace(case, original="".join(lines), steps=(to, ESC))
    frames, effects, writes = trial(red, True, name, other)
    assert not effects and frames[-8:] == new[-8:] and writes == saved
    return len(writes)


def check_undo(red, name, case, old, new, saved):
    # Both cursors cover the last visible character. A CR can add one
    # to the reference's status column. Move there explicitly and save.
    x, y = new[-4][1]
    column = x - 4 + 1
    assert column > 1 and old[-4][1:] == new[-4][1:]
    assert old[-4][0][-2][0].rstrip().endswith(f"{y + 1}:{column + 1}")
    assert new[-4][0][-2][0].rstrip().endswith(f"{y + 1}:{column}")
    control = replace(case, steps=(*case.steps, SAVE, "u", f"0{column - 1}l"))
    frames, effects, written = trial(red, True, name, control)
    assert not effects and written[:2] == saved and frames[-8:-4] == new[-4:]
    return len(written)


def compare(red, names, strict):
    direct = highlights = arrows = clicks = undo = protected = extra = failures = different = 0
    for name in names:
        case = CASES[name]
        old, events, files = trial(red, True, name, case)
        new, sent, saved = trial(BINARY, False, name, case)
        assert not events and not sent and len(files) == len(saved) == 2
        diff = {i for i, (left, right) in enumerate(zip(old, new, strict=True)) if left != right}
        direct += len(new) - len(diff)
        different += sum(a != b for a, b in zip(files, saved))
        same = files == saved
        if not strict:
            frame = {"tab": 2, "wide": 4, "stale": 3}.get(name.split("-")[0])
            if frame in diff:
                check_highlight(name, old[frame], new[frame])
                diff.remove(frame)
                highlights += 1
            if name in INVALIDATED:
                assert diff and min(diff) == len(new) - 8
                extra += check_removed_tab(red, name, case, old, new, files, saved)
                protected += len(diff)
                continue
            stop = len(new) - 4 if files[1] == saved[1] else len(new)
            if name.endswith("-blocked") and diff == set(range(len(new) - 8, stop)):
                extra += check_blocked(red, name, case, old, new, files, saved)
                arrows += len(diff)
                continue
            if name.startswith("click-") and diff == set(range(len(new) - 4, len(new))):
                extra += check_click(red, name, case, old, new, files, saved)
                clicks += len(diff)
                continue
            if same and name.startswith(("crlf-", "mixed-")) and diff == set(range(len(new) - 4, len(new))):
                extra += check_undo(red, name, case, old, new, saved)
                undo += len(diff)
                continue
        if diff or not same:
            print(name, "screens", sorted(diff), "files", (files, saved) if not same else "matched")
            failures += 1
    print(f"{len(names)} histories, {direct} direct screens, {highlights} highlights, {arrows} blocked,"
          f" {clicks} click undos, {undo} undo columns, {protected} protected screens, {len(names) * 2} file checks per editor,"
          f" {different} differing files,"
          f" {extra} extra writes, {failures} failed")
    return int(bool(failures))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="include raw edit and display differences")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
