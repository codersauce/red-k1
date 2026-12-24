"""Compare transcript motions through selection, actual paste, save and undo."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BASIC, BINARY, ESC, WIDE, WORDS, Case, trial
from terminal_views import difference

SAMPLE = "aXbXcXdX"
PARAS = "first\nsecond\n\nthird\n  more\n\n\nfifth\nlast"

CASES = {
    "find": Case(BASIC, ("v", "f", "s", "y"), "firs"),
    "find-back": Case(BASIC, ("$", "v", "F", "i", "y"), "irst"),
    "till": Case(BASIC, ("v", "t", "s", "y"), "fir"),
    "till-back": Case(BASIC, ("$", "v", "T", "i", "y"), "rst"),
    "count": Case(SAMPLE, ("v", "3", "f", "X", "y"), "aXbXcX"),
    "count-back": Case(SAMPLE, ("$", "v", "2", "F", "X", "y"), "XcXdX"),
    "count-till": Case(SAMPLE, ("v", "2", "t", "X", "y"), "aXb"),
    "count-till-back": Case(SAMPLE, ("$", "v", "3", "T", "X", "y"), "bXcXdX"),
    "repeat": Case(SAMPLE, ("fX", "v", ";", ";", "y"), "XbXcX"),
    "reverse": Case(SAMPLE, ("2fX", "v", ",", "y"), "XbX"),
    "again": Case(SAMPLE, ("2fX", "v", ",", ";", ";", "y"), "XcX"),
    "count-repeat": Case(SAMPLE, ("fX", "v", "2", ";", "y"), "XbXcX"),
    "count-reverse": Case(SAMPLE, ("$", "FX", "v", "2", ",", "y"), "X"),
    "from-till": Case(SAMPLE, ("v", "tX", ";", "y"), "a"),
    "same": Case(SAMPLE, ("v", "f", "a", "y"), "a"),
    "without-find": Case(SAMPLE, ("v", ",", ";", "y"), "a"),
    "miss": Case(SAMPLE, ("v", "l", "f", "x", "y"), "aX"),
    "miss-last": Case(SAMPLE, ("v", "5", "f", "X", "y"), "a"),
    "miss-repeat": Case(SAMPLE, ("v", "5fX", ";", "y"), "aX"),
    "hard-break": Case("first\nother", ("v", "fo", "y"), "f"),
    "soft-break": Case("a" * 43 + "Z", ("v", "fZ", "y"), "a"),
    "soft-end": Case(WORDS, ("v", "f", "t", "$", "y"), WORDS[:36]),
    "zero": Case("var 20b", ("v", "f", "0", "y"), "var 20"),
    "space": Case("var 20b", ("v", "f", " ", "y"), "var "),
    "literal-G": Case("aGz\n" + "line\n" * 32, ("g", "v", "f", "G", "y"), "aG"),
    "literal-copy": Case("a year", ("v", "f", "y", "y"), "a y"),
    "literal-visual": Case("a view", ("v", "f", "v", "y"), "a v"),
    "literal-stop": Case("a question", ("v", "f", "q", "y"), "a q"),
    "literal-command": Case("label: body", ("v", "f", ":", "y"), "label:"),
    "escape": Case(SAMPLE, ("v", "2l", "f", ESC, "y"), "aXb"),
    "escape-count": Case(BASIC, ("v", "ll", "3", ESC, "l", "v", "l", "y"), "st"),
    "large-count": Case(SAMPLE, ("v", "655359", "f", "X", "y"), "a"),
    "cancel-nonchar": Case(SAMPLE, ("v", "l", "t", "\x1b[C", "y"), "aX"),
    "emoji": Case(BASIC, ("j", "v", "f", "🌊", "y"), "π and 🌊"),
    "pi": Case(BASIC, ("v", "j", "$", "F", "π", "y"), "first\nπ"),
    "combined": Case(WIDE, ("v", "f", "e", "y"), "🚀é"),
    "wide-till": Case(WIDE, ("v", "t", "👩", "y"), "🚀ét "),
    "wide-reverse": Case(WIDE, ("G", "v", "T", "日", "y"), "本語"),
    "line": Case(BASIC, ("V", "f", "s", "j", "y"), "first\nπ and 🌊", True),
    "composer": Case(SAMPLE, ("2", "f", "X", "v", ",", "\r"), "XbX", composer=True),
    "paragraph": Case(PARAS, ("v", "}", "y"), "first\nsecond\n\nt"),
    "para-back": Case(PARAS, ("G", "v", "{", "y"), "th\nlast"),
    "para-middle": Case(PARAS, ("2l", "}", "v", "}", "y"), "ird\nmore\n\n\nfif"),
    "para-start": Case(PARAS, ("j", "2l", "v", "{", "y"), "rst\nsec"),
    "para-count": Case(PARAS, ("2", "}", "v", "l", "y"), "fi"),
    "para-count-back": Case(PARAS, ("G", "2", "{", "v", "l", "y"), "rd"),
    "para-edge": Case(PARAS, ("4}", "v", "l", "y"), "la"),
    "para-none": Case(BASIC, ("v", "}", "y"), "first\nπ and 🌊\nt"),
}

# Digit targets are compared with ordinary horizontal motions on the
# same reference. Capture the literal reference keys and their saves too.
DIGITS = {
    "number": ("var 20b", ("v", "f", "2", "y"), "var 2", "4l"),
    "till-digit": ("var 20b", ("v", "t", "2", "y"), "var ", "3l"),
    "back-digit": ("var 20b", ("$", "v", "F", "2", "y"), "20b", "2h"),
    "back-till-digit": ("var 20b", ("$", "v", "T", "2", "y"), "0b", "h"),
    "repeat-digit": ("id 7 - 7", ("v", "2", "f", "7", "y"), "id 7 - 7", "7l"),
    "wide-digit": ("世🌊9x", ("v", "f", "9", "y"), "世🌊9", "2l"),
}
for name, (sample, steps, expected, motion) in DIGITS.items():
    CASES[name] = Case(sample, steps, expected, composer=True)


def compare(red, names, strict):
    raw = controlled = extras = different = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-reader-") as tmp:
            case = CASES[name]
            home = Path(tmp).resolve() / "home"
            target = case
            if name in DIGITS:
                target = case._replace(expected="one")
            reference = trial(red, True, home, target)
            home.rename(home.with_name("reference"))
            port = trial(BINARY, False, home, case)
            if name in DIGITS:
                # A displayed count leaves the cursor in place. The following
                # y completes the pending search and never copies a range.
                capture = len(case.steps) - 2
                assert reference[capture][0][-1].strip() == case.steps[-2], name
                assert reference[capture][1] == reference[capture - 1][1], name
                assert "Esc cancel" in reference[capture + 1][0][-3], name
                start = case.steps.index("v") + 1
                independent = case._replace(steps=(*case.steps[:start], DIGITS[name][3], "y"))
                home.rename(home.with_name("candidate"))
                control = trial(red, True, home, independent)
                extras += 2
            for i, (a, b) in enumerate(zip(reference, port, strict=True)):
                if name in DIGITS and i >= capture:
                    expected = control[i - capture + start]
                    assert not (diff := difference(expected, b)), (name, i, diff)
                    controlled += 1
                    if diff := difference(a, b):
                        different += 1
                        if strict:
                            print(name, i, diff[:256])
                else:
                    assert not (diff := difference(a, b)), (name, i, diff)
                    raw += 1
    print(f"{len(names)} reader motions, {raw} direct and {controlled} control screens, "
          f"{2 * len(names)} saves per editor and {extras} control saves, {different} raw differences.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require raw digit handling too.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
