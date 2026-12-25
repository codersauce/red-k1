"""Compare Vim, direct and Ex joins in protocol v5, including the next edit and undo."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

FLAGS = ("clipboard.enabled=false", "completion.auto_trigger=false",
         "formatting.trim_trailing_whitespace=false", "key_hints.enabled=false")
CASES = {}
CONTROLS = {}


def add(name, source, steps, expected, undo=None, *, bindings=()):
    assert name not in CASES
    CASES[name] = Case((*steps, "\x1b"), expected, source, undo, flags=(*FLAGS, *bindings))


for label, left, right, vim, command in (
    ("empty-end", "one", "", "one", "one "),
    ("empty-first", "", "two", "two", " two"),
    ("blank", "one", " \t ", "one", "one "),
    ("both", "", "", "", " "),
    ("tabs", "one", "\t  two", "one two", "one two"),
    ("padded", "one\t", "   two", "one\ttwo", "one\ttwo"),
    ("close", "one", "\t)", "one)", "one)"),
    ("em-space", "a", "\u2003b", "a \u2003b", "a b"),
    ("nonbreaking", "a", "\u00a0b", "a \u00a0b", "a b"),
    ("before", "a\u2003", "b", "a\u2003 b", "a\u2003b"),
):
    tail = "\nKEEP\nlast\n"
    source = left + "\n" + right + tail
    for key in ("J", "VjJ", "jVkJ", "Vj3J", "Q", "VjQ"):
        add(f"{label}-{key}", source, (key,), vim + tail,
            bindings=("keys.normal.Q={JoinLines=2}",
                      'keys.visual_line.Q=[{JoinLines=2},{EnterMode="Normal"}]'))
    for key in ("gJ", "VjgJ", ":join!"):
        add(f"{label}-{key}", source, (key + ("\r" if key.startswith(":") else ""),), left + right + tail)
    for key in (":join", ":1,2join"):
        add(f"{label}-{key}", source, (key + "\r",), command + tail)
    add(label + "-bound", source, ("<F12>",), command + tail, bindings=("keys.normal.F12={JoinLines=2}",))


def complete(name, first, right, rest):
    source = first + "\n" + right + rest
    combined = first + right
    for key in ("gJ", "VjgJ", ":join!"):
        keys = key + ("\r" if key.startswith(":") else "")
        add(name + "-" + key, source, (keys, "x"), combined + rest[1:], combined + rest)


complete("flag", "🇨", "🇦", "x\nlast")
complete("regional", "🇨", "🇦", "🇧x\nlast")
add("count", "a\n\n\n  next\nlast", ("4J",), "a next\nlast")
add("no-next", "only", ("VgJ",), "only")
add("repeat", "a\n\nb\n\nend", ("J", "j."), "a\nb\nend", "a\nb\n\nend")


# A deletion can also form a cluster without a line break. The next
# operation must start beyond it in both Normal and Insert mode.
for label, left, right in (("flag", "🇨", "🇦"), ("emoji", "👩‍", "💻"), ("syllable", "ᄀ", "ᅡ")):
    source = left + "z" + right + "bc\n"
    combined = left + right
    joined = combined + "bc\n"
    for key in ("DeleteCharAtCursorPos", "DeleteWord", "ChangeCharsAtCursor"):
        change = key == "ChangeCharsAtCursor"
        binding = "{ChangeCharsAtCursor=1}" if change else f'"{key}"'
        # DeleteWord also consumes the vowel and the following letters.
        word = label == "syllable" and key == "DeleteWord"
        erased = left + "\n" if word else joined
        normal = "\n" if word else combined + ("xbc\n" if change else "c\n")
        insert = left + "T\n" if word else combined + "Tbc\n"
        add(f"{label}-{key}", source, ("l", "<F12>", "x"), normal,
            source if change else erased, bindings=("keys.normal.F12=" + binding,))
        add(f"{label}-{key}-insert", source, ("li", "<F12>", "T"), insert,
            erased if key == "DeleteWord" else source, bindings=("keys.insert.F12=" + binding,))
    add(f"{label}-delete", source, ("lxx",), combined + "c\n", joined)
    add(f"{label}-cut", source, ("lvxx",), combined + "c\n", joined)
    add(f"{label}-backspace", source, ("lli", "<BS>", "T"), combined + "Tbc\n")

add("replace", "🇨z🇦bc\n", ("l", "<F12>", "x"), "🇨🇦bc\n", "🇨🇦🇦bc\n",
    bindings=('keys.normal.F12={ReplaceCharsAtCursor={count=1,character="🇦"}}',))

# Use a complete two-action binding in Rust. A motion following just
# the join can panic there because the selection has already been cleared.
PAIRED = {}
for scope, key in (("visual", "v"), ("visual_line", "V"), ("visual_block", "\x16")):
    for action, joined, deleted in (("JoinLines", "one two", "one wo"),
                                    ("JoinLinesKeepSpaces", "onetwo", "oneto")):
        binding = "keys." + scope + ".F12="
        join = "{" + action + "=2}"
        name = f"{scope}-{action}-motion"
        add(name, "one\ntwo\nKEEP\n", (key + "j", "<F12>", "lx"),
            deleted + "\nKEEP\n", joined + "\nKEEP\n", bindings=(binding + join,))
        PAIRED[name] = replace(CASES[name], flags=(*FLAGS, binding + "[" + join + ',{EnterMode="Normal"}]'))


# Joining in Visual mode consumes the range once. A repeated action
# list in Red can apply its next join in Normal mode to an unrelated row.
ROW = "one\ntwo\nKEEP\nnext\nlast\n"
for count in (2, 3):
    for label, motion, pressed, bindings, joined, extra in (
        ("raw", "g", "J", (), "onetwo", ""),
        ("bound", "", "<F12>", ('keys.visual_line.F12=[{JoinLines=2},{EnterMode="Normal"}]',),
         "one two", " "),
    ):
        name = f"{label}-count-{count}"
        add(name, ROW, ("Vj", str(count), motion, pressed), joined + "\nKEEP\nnext\nlast\n", bindings=bindings)
        raw = joined + extra + "KEEP"
        undo = CASES[name].saved
        if count == 3:
            undo = raw + "\nnext\nlast\n"
            raw += extra + "next"
        saves = [raw + ("\nnext" if count == 2 else "") + "\nlast\n", undo]
        CONTROLS[name] = (replace(CASES[name], steps=("Vj", motion, pressed, "\x1b")), 3 + len(motion), saves)


def show_isolated_vowel(frame):
    # The standalone Hangul vowel occupies a dim marker cell in K1 (#548).
    # Reconstruct just that cell and shift the two following letters.
    rows, cursor, state = frame
    text, styles = rows[0]
    if text.rstrip() != "  1 ᄀzbc":
        return frame
    if cursor == [7, 0] and styles[6]["bg"] == state["color"]:
        # The block stays on the vowel. Both letters have normal colors.
        extra = (styles[6], styles[7])
    else:
        marker = dict(styles[6], fg={"Rgb": {"r": 142, "g": 142, "b": 157}})
        extra = (marker, styles[6])
    row = text[:6] + "·" + text[6:-1], styles[:6] + extra + styles[7:-1]
    return (row, *rows[1:]), cursor, state


def compare(red, names, strict):
    direct = controlled = paired = markers = differences = 0
    for name in names:
        case = CASES[name]
        wanted, old_effects, old = trial(red, True, name, PAIRED.get(name, case))
        found, effects, files = trial(BINARY, False, name, case)
        assert not effects and not old_effects, name
        assert files == [case.saved.encode(), (case.original if case.undone is None else case.undone).encode()], (name, files)
        if name.startswith("syllable-") and not strict:
            assert old == files
            for a, b in zip(wanted, found, strict=True):
                expected = show_isolated_vowel(a)
                assert expected == b, name
                markers += expected != a
                direct += expected == a
            continue
        if wanted == found and old == files:
            if name in PAIRED:
                paired += len(found)
            else:
                direct += len(found)
            continue
        if strict or name not in CONTROLS:
            print(name, old, files, [i for i, (a, b) in enumerate(zip(wanted, found, strict=True)) if a != b])
            differences += 1
            continue
        control, pending, original = CONTROLS[name]
        assert old == [s.encode() for s in original], (name, old)
        manual, events, stored = trial(red, True, name, control)
        assert not events and stored == files, name
        assert wanted[:pending + 1] == found[:pending + 1], name
        assert manual[pending:] == found[pending + 1:], name
        direct += pending + 1
        controlled += len(manual) - pending
    print(f"{len(names)} histories, {direct} direct frames, {paired} paired frames, "
          f"{controlled} single-join frames, {markers} markers, {len(names) * 2} K1 saves, "
          f"{differences} differences.")
    return differences != 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Include invisible vowels and extra joins outside the selection")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
