"""Keep literal spacing and empty-table labels when selecting Markdown."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BINARY, Case, difference, trial


def markdown(text, copy, width=42):
    return Case(text, ("g", "v", "G", "y"), copy, style="markdown", kind="agent", width=width)


CASES = {
    "command": markdown('Run `echo "a   b"` now.', 'Run echo "a   b" now.'),
    "column": markdown('Key | Command\n---|---\nA | `echo "a   b"`', 'Key\tCommand\nA\techo "a   b"'),
    "quote": markdown("> Code: `a   b` finished.", "Code: a   b finished.", 38),
    "word": markdown("a | b\n---|---\n`echo x` | `one   two`", "a\tb\necho x\tone   two"),
    "header": markdown("Before\n\nName|Value\n---|---\n\nAfter", "Before\n\nName\nValue\n\nAfter", 14),
}


def verify(name, reference, result):
    rows, cursor, native, ink = reference
    actual, caret, visible, cells = result
    assert (cursor, native) == (caret, visible), (name, cursor, caret)
    if name == "header":
        assert rows == actual and "Name" in actual[4] and "Value" in actual[5]
        for a, b in zip(ink, cells, strict=True):
            y, x = a[:2]
            if (y == 5 and 1 <= x <= 4) or (y == 6 and 1 <= x <= 5):
                assert a[:3] == b[:3] and b"1;" in b[3], (a, b)
            else:
                assert a == b, (a, b)
    else:
        # Use a printable one-cell marker for each literal space. Its
        # position, width, selection background and code style must match.
        assert [s.replace("@@@", "   ") for s in rows] == actual
        assert any("@@@" in s for s in rows)
        for a, b in zip(ink, cells, strict=True):
            if a[2] == "@":
                assert b[2] == " " and a[:2] == b[:2] and a[3:] == b[3:], (a, b)
            else:
                assert a == b, (a, b)


def compare(red, names, strict):
    count = raw = 0
    for name in names:
        case = CASES[name]
        if name == "header":
            old = case._replace(expected="Before\n\nAfter")
            control = case._replace(text="Before\n\nName  \nValue\n\nAfter")
        else:
            old = case._replace(expected=case.expected.replace("   ", " "))
            control = case._replace(text=case.text.replace("   ", "@@@"),
                                    expected=case.expected.replace("   ", "@@@"))
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-content-") as d:
            home = Path(d).resolve() / "profile"
            a = trial(red, True, home, old)
            home.rename(home.with_name("original"))
            b = trial(BINARY, False, home, case)
            home.rename(home.with_name("port"))
            c = trial(red, True, home, control)
            for original, result, wanted in zip(a, b, c, strict=True):
                verify(name, wanted, result)
                raw += difference(original, result) is not None
                count += 1
    print(f"{len(names)} literal selections, {count} control screens, {2*len(names)} saves per editor, "
          f"{2*len(names)} extra control saves, {raw} raw differences.")
    if strict and raw:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
