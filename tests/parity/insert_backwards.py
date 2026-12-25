"""Compare explicitly bound Insert deletions on a Red build with the Vim Insert actions."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, SAVE, Case, Paste, trial

ESC, WORD, LINE, EXIT = "\x1b", "\x17", "\x15", "\x03"
TEXT = "above word\nfoo bar baz\nbelow text qq\n"
BASE = ("clipboard.enabled=false", "completion.enabled=false")
KEYS = ('keys.insert."Ctrl-w"="DeletePreviousWord"', 'keys.insert."Ctrl-u"="DeleteToLineStart"',
        'keys.insert."Ctrl-c"={EnterMode="Normal"}')
CASES = {}
STAYS = {}


def add(name, *steps, text=TEXT, mapping=KEYS, wanted=None):
    CASES[name] = Case(steps, wanted, text, flags=BASE + mapping)


for action, key in (("word", WORD), ("line", LINE)):
    for label, start in (("middle", "i"), ("typed", "iab cd"), ("end", "A"),
                         ("open", "oab"), ("change", "cw"), ("count", "3iabc ")):
        for move, step in (("here", ""), ("left", "<Left>"), ("right", "<Right>"),
                           ("join", "\r"), ("tab", "<Tab>"), ("erase", "<BS>")):
            add(f"{action}-{label}-{move}", "j8l" + start, step, key, "X", ESC)
    add(action + "-prefix", "j8liab", key, key, "X", ESC, "u")
    add(action + "-repeat", "j8liab", key, key, "X", ESC, "j$.")
    add(action + "-macro", "j8lqqi", key, "X", ESC, "qj$@q")
    add(action + "-join", "ji", key, "ab", key, "X", ESC, "j0.", text="one two\nthree four\nfive\n")
    add(action + "-crlf", "ji", key, "!", ESC, text="one two\r\nthree\r\n", wanted="one two!three\r\n")
    add(action + "-indent", "oab cd", key, key, "X", ESC, text="    foo bar\nbelow\n")
    add(action + "-paste", "j8li", Paste("α βγ"), key, "X", ESC)
    add(action + "-counted", "j8l2oab ", key, "X", ESC, "j$.")
    add(action + "-cancel", "j8li", key, "X", EXIT)
    add(action + "-vertical", "jA", "<Up>", key, "X", ESC)
    add(action + "-block", "ggw\x16jjAab cd", key, "X", ESC, text="aa bb cc\n" * 3)
    add(action + "-first", "i", key, "X", ESC, text="ab\n", wanted="Xab\n")
    add(action + "-miss", "i", key, "X", ESC, "j$.", text="first line\nmiddle banana\n",
        wanted="Xfirst line\nmiddle bananXa\n")
    add(action + "-empty", "i", key, ESC, "j$.", text="abc\nsecond\n", wanted="abc\nsecond\n")
    for label, initial in (("same", "cab cd"), ("previous", "aB"), ("unicode", "aÉ猫"),
                           ("merged", "cyou"), ("break", "iAB"), ("undo", "cab ")):
        steps = ["\x0e\x0e" + initial]
        if label == "break":
            steps.append("\rcd")
        steps.extend((key, "X", ESC))
        if label in ("previous", "merged"):
            steps.insert(1, key * (2 if label == "merged" else 1))
        if label == "undo":
            steps.append("u")
        add(action + "-multi-" + label, *steps, text="one two\n" * 3)

    name = action + "-blocked-right"
    add(name, "j8l2A !", "<Right>", key, "X", ESC)
    STAYS[name] = ("j8l2A !", key, "X", ESC)

for name, before, suffix in (
    ("hiragana", "foo日本語", "かな"), ("hangul", "foo", "한국"), ("combining", "foo.", "hé"),
    ("emoji", "foo", "👍🏽👩‍👧"), ("blank", "foo ", "a_b   "), ("quotes", "foo “a", "”"),
    ("punctuation", "alpha", "…….."), ("tab", "alpha\t", "beta"), ("keycap", "foo ", "2️⃣"),
):
    add("class-" + name, "A", WORD, "X", ESC, text=before + suffix + "\n", wanted=before + "X\n")
add("mapped", "j8li", "<F12>", "X", ESC, mapping=('keys.insert.F12="DeletePreviousWord"',))
add("escape", "j8l2oab", EXIT)


def keycap_caret(red, name, case, frame):
    # See vim_columns.py. An accented one-cell prefix keeps the
    # reference from measuring only the first byte of a keycap.
    frames, events, files = trial(red, True, name, replace(case, original="föo 2️⃣\n"))
    assert not events and files == ["föo X\n".encode(), "föo 2️⃣\n".encode()]
    rows, cursor, state = frames[1]
    assert cursor == state["position"] == [10, 0]
    text, styles = rows[0]
    assert "föo 2️⃣" in text
    assert (((text.replace("föo", "foo"), styles), *rows[1:]), cursor, state) == frame


def compare(red, names, strict):
    direct = controls = extra = failed = 0
    for name in names:
        case = CASES[name]
        old, events, files = trial(red, True, name, case)
        new, sent, saved = trial(BINARY, False, name, case)
        assert not events and not sent and len(old) == len(new), name
        if case.saved is not None:
            assert saved[0] == case.saved.encode(), (name, saved[0])
        if not strict and name == "class-keycap" and old[1] != new[1]:
            assert old[1][1] == old[1][2]["position"] == [9, 0]
            keycap_caret(red, name, case, new[1])
            assert old[:1] + old[2:] == new[:1] + new[2:] and files == saved
            controls += 1
            direct += len(new) - 1
            extra += 2
            continue
        if not strict and name in STAYS and (old != new or files != saved):
            # A blocked Right can cancel Red's count. Keep the count
            # and check the repeated text by omitting only that key.
            other, callbacks, writes = trial(red, True, name, replace(case, steps=STAYS[name]))
            assert not callbacks and writes == saved, name
            start = len(case.steps[0])
            assert old[start + 1] == old[start], name
            tail = 1 + len(SAVE + "u" + SAVE)
            assert new[:-tail] == old[:-tail] and new[-tail:] == other[-tail:], name
            controls += tail
            extra += len(writes)
            direct += len(new) - tail
            continue
        changed = [i for i, (a, b) in enumerate(zip(old, new, strict=True)) if a != b]
        if changed or files != saved:
            failed += 1
            print(name, "frames", changed, "first and undo", files, saved)
        direct += len(new) - len(changed)
    print(f"{len(names)} histories, {direct} direct frames, {controls} independent frames, "
          f"{2*len(names)} saves per editor, {extra} extra writes, {failed} differences.")
    return int(failed != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="show raw arrow and keycap differences")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
