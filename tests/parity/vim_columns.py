"""Compare Vim screen columns and the letters edited after vertical motions."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

# Each sample is one grapheme between the initial a and the cursor.
WIDTHS = {
    "ascii": ("1", 1), "mark": ("á", 1), "flag": ("🇧🇷", 2), "family": ("👨‍👩‍👧", 2),
    "joined": ("👩‍❤", 3), "joined-selector": ("👩‍❤️", 2), "tone": ("👋🏾", 2),
    "jamo": ("ᄀ가", 4), "syllable": ("가", 2), "vowel": ("हि", 2),
    "prepend": ("\u0600a", 2), "double-prepend": ("\u0600\u0600b", 3),
    "arrow": ("→️", 1), "text": ("⛄︎", 1), "plain-key": ("2⃣", 1),
    "keycap": ("1️⃣", 2), "number-key": ("#️⃣", 2),
}
CASES = {f"{label}-{cmd}": (glyph, width, cmd)
         for label, (glyph, width) in WIDTHS.items() for cmd in ("llx", "lljrx", "llvjrx")}
SECOND = "ABCDEFGH"


def check(exe, reference, name, first, glyph, cmd, width):
    prefix = first + glyph
    source = prefix + "bc\n" + SECOND + "\n"
    case = Case((cmd,), "", source, flags=("clipboard.enabled=false", "completion.auto_trigger=false"))
    frames, effects, saves = trial(exe, reference, name, case)
    assert not effects, (name, effects)
    column = 1 + width
    if reference and first == "a" and glyph in ("1️⃣", "#️⃣") and frames[2][1] == [6, 0]:
        column = 2
    assert frames[2][1] == [4 + column, 0], (name, frames[2][1])
    assert frames[2][0][17][0].split()[-1] == "1:3"
    if cmd == "llx":
        edited = prefix + "c\n" + SECOND + "\n"
    else:
        assert frames[cmd.index("j") + 1][1] == [4 + column, 1]
        top, left = ("xx", "x" * column) if "v" in cmd else ("bc", SECOND[:column])
        edited = prefix + top + "\n" + left + "x" + SECOND[column + 1:] + "\n"
    assert saves == [edited.encode(), source.encode()], (name, reference, saves)
    return frames, saves


def accented_control(red, name, glyph, cmd):
    # A one-cell non-ASCII prefix keeps the keycap intact through the
    # reference's column calculation. Account for its extra UTF-8 byte
    # only in the two save notices. Preserve styles and cursor coordinates.
    frames, saves = check(red, True, name, "é", glyph, cmd, 2)
    written = {len(frames) - 5: saves[0], len(frames) - 1: saves[1]}
    for i, (rows, cursor, state) in enumerate(frames):
        cells = list(rows)
        text, style = cells[0]
        assert text[4:].startswith("é" + glyph)
        cells[0] = (text[:4] + "a" + text[5:], style)
        if i in written:
            text, style = cells[18]
            size = len(written[i])
            old = f"2L, {size}B written"
            assert text.count(old) == 1
            cells[18] = (text.replace(old, f"2L, {size - 1}B written"), style)
        frames[i] = (tuple(cells), cursor, state)
    return frames


def compare(red, names, strict):
    direct = controls = differences = 0
    for name in names:
        glyph, width, cmd = CASES[name]
        original, old_saves = check(red, True, name, "a", glyph, cmd, width)
        port, new_saves = check(BINARY, False, name, "a", glyph, cmd, width)
        if not strict and original[2][1] != port[2][1]:
            original = accented_control(red, name, glyph, cmd)
            controls += len(original)
        else:
            direct += len(original)
            if old_saves != new_saves:
                print(name, old_saves, new_saves)
                differences += 1
        for i, (a, b) in enumerate(zip(original, port, strict=True)):
            if a != b:
                print(name, i, a[1], b[1])
                differences += 1
    print(f"{len(names)} column histories, {direct} direct frames, {controls} control frames, "
          f"{2 * len(names)} saves per editor, {differences} differences")
    if differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
