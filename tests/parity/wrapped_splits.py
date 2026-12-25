"""Follow a wrapped line through a split, a focus change, an edit and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split_views import Case, EDIT, FLAGS, WIN, exercise
from terminal_test import visible_columns


def cases():
    for width, height in ((96, 19), (60, 15), (40, 10), (80, 26)):
        for label, sample, col in (("latin", "abc defx", 127), ("wide", "α界🙂壱", 57)):
            for shape in ("all", "single"):
                text = "".join(f"{i:03d} " + sample * (24 if i == 40 or shape == "all" else 1) + "\n"
                               for i in range(1, 81))
                for mode in ("vim", "helix"):
                    prefix = ("40G" if mode == "vim" else "40gg") + f"{col}l"
                    flags = (*FLAGS, f"editing_model={mode}", "wrap=true", "scrolloff=3", "key_hints.enabled=false")
                    for keys in ("", "s", "v", "sw", "vw", "vsw"):
                        steps = (prefix, "".join(WIN + key for key in keys), EDIT)
                        name = f"{mode}-{width}-{label}-{shape}-{keys or 'none'}"
                        yield name, (Case(steps, "", text, flags=flags), (width, height), (40, col))


CASES = dict(cases())
BLANK_PANE = {"vim-40-wide-single-v": 1, "vim-40-wide-single-vw": 0, "vim-40-wide-single-vsw": 0}


def check_restored(name, before, old, new):
    # A continuation offset from the long line can hide row 39 on undo.
    # Check the untouched pane, every other row, both cursors and the
    # exact styled row that Rust showed before the edit.
    rows, cursor, state = old
    expected = before[0][0]
    pane = BLANK_PANE[name]
    parts = expected[0].split("│")
    assert len(parts) == 2 and parts[pane].strip() == "39 039 α界🙂壱"
    parts[pane] = "  39".ljust(visible_columns(parts[pane]))
    assert rows[0][0] == "│".join(parts)
    assert ((expected, *rows[1:]), cursor, state) == new


def compare(red, names, default, strict):
    matches = restored = different = 0
    for name in names:
        fixture = CASES[name]
        if default and not name.startswith("helix-"):
            raise ValueError("The default comparison here covers only Helix splits")
        old, new = exercise(red, name, fixture, default)
        prefix, keys, _ = fixture[0].steps
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if a == b:
                matches += 1
            elif not strict and name in BLANK_PANE and i >= len(old) - 4:
                check_restored(name, old[len(prefix + keys)], a, b)
                restored += 1
            else:
                print(name, i, a[1], b[1])
                different += 1
    print(f"{len(names)} histories, {matches} direct frames, {restored} first-row controls, "
          f"{len(names) * 2} saves per editor, {different} differences.")
    return different


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--default-helix", action="store_true", help="Leave split_keep_view at its default")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    names = args.cases or [k for k in CASES if not args.default_helix or k.startswith("helix-")]
    raise SystemExit(bool(compare(args.red.resolve(), names, args.default_helix, args.strict)))
