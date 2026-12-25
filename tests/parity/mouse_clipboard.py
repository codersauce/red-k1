"""Compare v5 drag endpoints, clipboard requests and the exact edit and undo."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import Mouse
from vim_clipboard import Case, trial
from welcome import BINARY

CASES = {}
FLAGS = ("clipboard.backend=osc52", "formatting.on_paste=false", "completion.auto_trigger=false", "scrolloff=0")
WINDOWS = "abc\r\ndef\r\nghi\r\n"
BLANK = "abc\n\nxy"
WORDS = "alpha beta  水α\npath (one two)\nend\n"
ROWS = "abcdefghij\nklmnopqrst"
MIXED = "\t界é🙂Z\n    spaced\nab\tcd\nlast"


def drag(x, y, to_x, to_y, modifier="", *, clicks=1, release_only=False):
    down = Mouse("Down", x, y, modifier)
    preceding = (down, Mouse("Up", x, y, modifier)) * (clicks - 1)
    motion = () if release_only else (Mouse("Drag", to_x, to_y, modifier),)
    return (*preceding, down, *motion, Mouse("Up", to_x, to_y, modifier))


def selection(name, source, gesture, copied, deleted, changed, pasted):
    for key, result in (("d", deleted), ("cZ\x1b", changed), ("yG$p", pasted)):
        CASES[f"{name}-{key[0]}"] = Case(
            (*gesture, key), result, source, flags=FLAGS, writes=(copied,), reads=int(key.startswith("y")),
        )


selection("release", "abcdef", drag(5, 0, 7, 0, release_only=True), "bcd", "aef", "aZef", "abcdefbcd")
selection("past-line", "abc\nxyz", drag(5, 0, 70, 0), "bc\n", "axyz", "aZxyz", "abc\nxyzbc\n")
selection("past-eof", BLANK, drag(5, 0, 70, 10), "bc\n\nxy", "a", "aZ", BLANK + "bc\n\nxy")
selection("blank", BLANK, drag(7, 1, 5, 2), "\nxy", "abc\n", "abc\nZ", BLANK + "\nxy")
selection("last", BLANK, drag(70, 2, 5, 2), "y", "abc\n\nx", "abc\n\nxZ", BLANK + "y")
selection("inside-tab", MIXED, drag(5, 0, 6, 0), "\t", MIXED[1:], "Z" + MIXED[1:], MIXED + "\t")
selection("through-emoji", MIXED, drag(6, 0, 12, 0), "\t界é🙂",
          "Z\n    spaced\nab\tcd\nlast", "ZZ\n    spaced\nab\tcd\nlast", MIXED + "\t界é🙂")
selection("to-tab", MIXED, drag(11, 0, 5, 2), "🙂Z\n    spaced\nab",
          "\t界é\tcd\nlast", "\t界éZ\tcd\nlast", MIXED + "🙂Z\n    spaced\nab")
selection("joined-emoji", "é👨‍👩‍👧‍👦word\nnext", drag(4, 0, 6, 0), "é👨‍👩‍👧‍👦",
          "word\nnext", "Zword\nnext", "é👨‍👩‍👧‍👦word\nnexté👨‍👩‍👧‍👦")
selection("shift-tie", ROWS, (*drag(5, 0, 11, 0), *drag(8, 0, 8, 0, "SHIFT", release_only=True)),
          "efgh", "abcdij\nklmnopqrst", "abcdZij\nklmnopqrst", ROWS + "efgh")
selection("closing", WORDS, drag(17, 1, 17, 1, clicks=2), "(one two)",
          "alpha beta  水α\npath \nend\n", "alpha beta  水α\npath Z\nend\n", WORDS[:-1] + "(one two)\n")
for way, x, end in (("left", 12, 7), ("right", 6, 10)):
    selection("word-" + way, WORDS, drag(x, 0, end, 0, clicks=2), "alpha beta",
              WORDS[10:], "Z" + WORDS[10:], WORDS[:-1] + "alpha beta\n")
for way, row in (("down", 0), ("up", 1)):
    selection("line-" + way, WORDS, drag(10, row, 10, 1 - row, clicks=3), WORDS[:-4],
              "end\n", "Z\nend\n", WORDS + WORDS[:-4])
selection("alt-reverse", ROWS, ("6l", *drag(6, 1, 6, 1, "ALT")), "cdefg\nmnopq\n",
          "abhij\nklrst", "abZhij\nklZrst", ROWS + "cdefg\n          mnopq")
selection("alt-wide", "a🌊bc\nA字cd\ndone", ("2l", *drag(6, 0, 6, 1, "ALT")), "🌊b\n字c\n",
          "ac\nAd\ndone", "aZc\nAZd\ndone", "a🌊bc\nA字cd\ndone🌊b\n    字c")
selection("alt-tab", "\tfoo\n\tbar\n", drag(4, 0, 4, 1, "ALT"), "\t\n\t\n",
          "foo\nbar\n", "Zfoo\nZbar\n", "\tfoo\n\tbar\t\n       \t")
selection("alt-tab-end", "ab\tcd\nAB\tCD\n", ("ll", *drag(9, 0, 9, 1, "ALT")), "\tcd\n\tCD\n",
          "ab\nAB\n", "abZ\nABZ\n", "ab\tcd\nAB\tCD\tcd\n      \tCD")
selection("crlf-end", WINDOWS, drag(5, 0, 70, 0), "bc\r\n",
          "adef\r\nghi\r\n", "aZdef\r\nghi\r\n", "abc\r\ndef\r\nghibc\r\n\r\n")
selection("crlf-start", WINDOWS, drag(70, 1, 5, 0), "bc\r\ndef",
          "a\r\nghi\r\n", "aZ\r\nghi\r\n", "abc\r\ndef\r\nghibc\r\ndef\r\n")
CASES["crlf-click"] = Case((*drag(70, 1, 70, 1, release_only=True), "x"),
                           "abc\r\nde\r\nghi\r\n", WINDOWS, flags=FLAGS, writes=("f",), reads=0)

lf = WINDOWS.replace("\r\n", "\n")
selection("lf-start", lf, drag(70, 1, 5, 0), "bc\ndef", "a\nghi\n", "aZ\nghi\n", "abc\ndef\nghibc\ndef\n")
CASES["lf-click"] = Case((*drag(70, 1, 70, 1, release_only=True), "x"),
                         "abc\nde\nghi\n", lf, flags=FLAGS, writes=("f",), reads=0)
for name, source, end in (("lf", lf, "\n"), ("crlf", WINDOWS, "\r\n")):
    CASES[name + "-insert"] = Case(
        ("i", *drag(70, 1, 5, 0), "d\x1b"), "aghi" + end, source, reads=0,
        flags=FLAGS, writes=(f"bc{end}def{end}",),
    )
CASES["no-sync"] = replace(CASES["release-d"], flags=(*FLAGS, "clipboard.sync_on_yank=false"), writes=())

# In Normal a press in empty space starts at the last letter, while a
# drag ending there includes the newline. Pin both old and corrected
# results. A press directly on f supplies an independent control.
PAST = {
    "crlf-click": ((), WINDOWS),
    "crlf-start-d": (("bc\r\ndef\r\n",), "aghi\r\n"),
    "crlf-start-c": (("bc\r\ndef\r\n",), "aZghi\r\n"),
    "crlf-start-y": (("bc\r\ndef\r\n",), "abc\r\ndef\r\nghibc\r\ndef\r\n\r\n"),
}


# The Rust block cursor is on the correct letter on these frames,
# but the position in the status bar includes the CR (#549). Pin both
# coordinates and compare every other character, style and cursor.
COLUMNS = {
    "crlf-end-d": (range(8, 12), "1:4", "1:3"),
    "crlf-end-c": (range(10, 14), "1:4", "1:3"),
    "crlf-end-y": ((6, 11, 12, 13, 14), "3:4", "3:3"),
    "crlf-start-d": (range(4, 8), "1:2", "1:1"),
    "crlf-start-y": ((6, 11, 12, 13, 14), "3:4", "3:3"),
    "crlf-click": (range(3, 7), "2:3", "2:2"),
}


# A selection made while typing returns to Insert. Immediate Escape
# must leave the next x on the returned caret, even without typing.
for way, gesture in (("forward", drag(5, 0, 7, 0)), ("back", drag(7, 0, 5, 0))):
    forward = way == "forward"
    for label, command, victim, result, moved in (
        ("delete", "d", "e", "af", "aZeMf"),
        ("cut", "x", "e", "af", "aZeMf"),
        ("change", "c", "e", "af", "aZeMf"),
        ("yank", "y", "b", "acdef", "aZbMcdef"),
        ("cancel", "\x1b", "d" if forward else "b", "abcef" if forward else "acdef",
         "abcZdMef" if forward else "aZbMcdef"),
    ):
        start = ("i", *gesture, command)
        copied = () if label == "cancel" else ("bcd",)
        CASES[f"resume-{label}-{way}"] = Case(
            (*start, "\x1bx"), result + "\n", "abcdef\n", reads=0, writes=(*copied, victim),
            flags=FLAGS, undone="aef\n" if command in "dxc" else None,
        )
        # A mapped MoveRight after the return belongs to the same edit.
        # Change owns the removal too, while delete and cut commit first.
        name = f"move-{label}-{way}"
        CASES[name] = Case(
            (*start, "Z", "<F12>", "M\x1b"), moved + "\n", "abcdef\n", reads=0, writes=copied,
            flags=(*FLAGS, 'keys.insert.F12="MoveRight"'), undone="aef\n" if command in "dx" else None,
        )
        # The cursor moves before the reference refreshes its status.
        old, new = ("1:5", "1:6") if label == "cancel" and forward else ("1:3", "1:4")
        COLUMNS[name] = ((7,), old, new)


def column_check(name, step, left, right):
    if name not in COLUMNS:
        return False
    indices, old, new = COLUMNS[name]
    rows = list(left[0])
    status, styles = rows[17]
    if step not in indices or not status.endswith(" " + old + " "):
        return False
    rows[17] = (status.removesuffix(old + " ") + new + " ", styles)
    return (tuple(rows), *left[1:]) == right


def checked(exe, reference, name, case):
    frames, events, files = trial(exe, reference, name, case)
    writes = tuple(event["text"] for _, event in events if event["type"] == "clipboard_write")
    assert sum(event["type"] == "clipboard_read" for _, event in events) == case.reads, (name, events)
    assert len(events) == len(writes) + case.reads, (name, events)
    undone = case.original if case.undone is None else case.undone
    assert files[1] == undone.encode(), (name, files)
    return frames, events, files, (writes, files[0].decode())


def compare(red, names, strict):
    screens = columns = effects = saves = controls = failed = 0
    repeats = 0
    for name in names:
        case = CASES[name]
        a, requests, old, before = checked(red, True, name, case)
        b, received, new, after = checked(BINARY, False, name, case)
        expected = case.writes, case.saved
        assert after == expected, (name, after, expected)
        repeat = before != expected and not strict
        if repeat:
            assert PAST.get(name) == before, (name, before, expected)
            direct = tuple(replace(s, column=6) if isinstance(s, Mouse) and s.column == 70 else s
                           for s in case.steps)
            a, requests, old, before = checked(red, True, name, replace(case, steps=direct))
            assert before == expected, (name, before, expected)
            controls += 1
        if requests != received or old != new:
            print(name, "effects or files", requests, received, old, new)
            failed += 1
        effects += len(received)
        saves += len(new)
        for i, (left, right) in enumerate(zip(a, b, strict=True)):
            if left == right:
                if repeat:
                    repeats += 1
                else:
                    screens += 1
                continue
            if not strict and column_check(name, i, left, right):
                columns += 1
                continue
            rows = [j for j, (x, y) in enumerate(zip(left[0], right[0], strict=True)) if x != y]
            print(name, i, "different rows", rows, "cursor", left[1], right[1])
            failed += 1
    print(f"{len(names)} histories, {screens} direct frames, {repeats} control frames, {columns} column checks, "
          f"{controls} "
          f"repeat gestures, {effects} clipboard requests, {saves} saves, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
