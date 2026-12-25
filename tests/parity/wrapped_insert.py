"""Compare every step of Vim typing on a wrapped line, including save and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from split_views import FLAGS
from terminal_test import visible_columns
from vim_clipboard import BINARY, Case, trial

def cases():
    sizes = ((19, 10), (20, 10), (23, 13), (28, 10), (42, 13), (64, 20))
    long_sizes = ((19, 10), (20, 10), (27, 12), (42, 13))
    for grids, columns, edits in (
        (sizes, (11, 20, 31, 46, 57, 64, 77, 91), ("Ω", "!abcdefghijk?")),
        (long_sizes, (11, 31, 46, 57, 91), ("界" * 37, "A" * 81)),
    ):
        for width, height in grids:
            for name, sample in (("ascii", "abc defx"), ("wide", "α界🙂壱")):
                for col in columns:
                    for typed in edits:
                        key = f"{width}x{height}-{name}-{col}-{len(typed)}"
                        yield key, (width, height, sample, col, typed)


CASES = dict(cases())


def run(binary, reference, name, ending):
    width, height, sample, col, typed = CASES[name]
    original = "".join(f"{i:03d} " + sample * (40 if i == 40 else 1) + ending for i in range(1, 81))
    at = original.index("040 ") + col
    flags = (*FLAGS, "wrap=true", "scrolloff=3", "key_hints.enabled=false")
    case = Case((f"40G{col}l", "i", typed, "\x1b"), "", original, flags=flags)
    paths = []
    frames, requests, saves = trial(binary, reference, name, case, size=(width, height), inspect=paths.append)
    assert not requests and len(paths) == 1
    assert saves == [(original[:at] + typed + original[at:]).encode(), original.encode()], (name, binary)
    return paths[0], frames


def clipped_notice(frame, path):
    # The usual full-directory substitution cannot see a clipped prefix.
    # Check the complete notice before replacing only that temporary text.
    rows, cursor, state = frame
    notice, styles = rows[-1]
    assert notice.endswith("…") and notice.startswith('✓ "')
    assert notice == f'✓ "{path.parent}'[:len(notice) - 1] + "…", (notice, path)
    return (*rows[:-1], ('✓ "' + "#" * (len(notice) - 4) + "…", styles)), cursor, state


def restored_row(reference, before, target):
    # A saved skip column can blank out the previous short row in Rust.
    # Use its exact text and styles from the same editor before Insert.
    rows, cursor, state = reference
    blank, _ = rows[0]
    first = before[0][0]
    assert blank[:4].strip().isdigit() and not blank[4:].strip()
    assert first[0][:4] == blank[:4] and first[0][5:].strip()
    assert visible_columns(first[0]) == len(blank)
    assert ((first, *rows[1:]), cursor, state) == target


def compare(red, names, ending, strict):
    direct = notices = restored = failed = 0
    for name in names:
        old_path, old = run(red, True, name, ending)
        new_path, new = run(BINARY, False, name, ending)
        before = old[len(f"40G{CASES[name][3]}l")]
        # The final seven inputs are :w, Enter, undo and another write.
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if i in (len(old) - 5, len(old) - 1) and a[0][-1][0] != b[0][-1][0]:
                a = clipped_notice(a, old_path)
                b = clipped_notice(b, new_path)
                notices += 1
            if a == b:
                direct += 1
            elif not strict and i >= len(old) - 4 and a[0][0] != b[0][0]:
                restored_row(a, before, b)
                restored += 1
            else:
                failed += 1
                print(name, i, "cursor", a[1], b[1])
    print(f"{len(names)} histories, {direct} matching frames including {notices} clipped path checks, "
          f"{restored} top-row controls, {2 * len(names)} saves per editor, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--crlf", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    ending = "\r\n" if args.crlf else "\n"
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, ending, args.strict)))
