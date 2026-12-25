"""Check undo branches, including a live insertion that has no history node yet."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from mapped_files import F6, ESC
from terminal_views import difference, grid, send_step, styled_cells
from welcome import BINARY, first_launch

INITIAL = b"abc\ndef\n"
MODES = {"normal": "", "insert": "i", "visual": "vl", "visual_line": "V", "visual_block": "\x16jl"}
CASES = {}
for op in ("Undo", "Redo"):
    for mode in MODES:
        CASES[f"{mode}-{op}"] = (op, mode, "", "Y" if mode == "insert" else "")
    CASES[f"target-{op}"] = (op, "insert", "", "Y")
    for start, tail in (("X", ""), ("X", "Y"), ("雪", "β")):
        CASES[f"insert-{op}-{start}{tail}"] = (op, "insert", start, tail)


def run(binary, ref, root, name, *, finish=False):
    op, mode, start, tail = CASES[name]
    flags = ["formatting.on_save=false", "key_hints.enabled=false", "completion.auto_trigger=false",
             f'keys.{mode}.F6="{op}"']
    if mode == "insert":
        flags.append(f'keys.normal.F6="{op}"')
    source = root / "work.txt"
    frames, disk = [], []
    with first_launch(binary, ref, home=root, name="sentinel", startup_args=["work.txt"],
                      prepare=lambda *_: source.write_bytes(INITIAL), options=flags) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def step(keys, *, capture=False):
            if keys:
                send_step(ed, keys)
                settle(ed, 0.13)
            if capture:
                frames.append((*grid(ed), styled_cells(ed)))

        step("A!")
        step(ESC)
        if op == "Redo":
            step("u")
        step("j0" + MODES[mode] + start, capture=True)
        if finish:
            # The reference control closes the edit before traversing the
            # tree. Redo at a new tip stays after the character just typed.
            step(ESC)
            if op == "Undo":
                step(F6)
                step("i", capture=True)
            else:
                step("a")
                step(F6, capture=True)
        else:
            step(F6, capture=True)
        if tail:
            step(tail, capture=True)
        step(ESC, capture=True)
        assert source.read_bytes() == INITIAL
        target = name.startswith("target-")
        for key in (("x", "u") if target else ("", "u", "u", "\x12", "\x12")):
            if key:
                step(key, capture=True)
            ed.send(":w!\r")
            ed.saved(source)
            disk.append(source.read_bytes())
        if target:
            expected = [b"Ybc\ndef\n", b"Yabc\ndef\n"] if op == "Undo" else [b"abcY\ndef\n", b"abcY!\ndef\n"]
            assert disk == expected, (name, disk)
    return frames, disk


def compare(red, names, strict):
    same = corrected = saves = alternate = failed = 0
    for name in names:
        op, mode, start, tail = CASES[name]
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-mapped-") as temp:
            root = Path(temp).resolve()
            raw, original = run(red, True, root / "raw", name)
            frames, actual = run(BINARY, False, root / "k1", name)
            expected, target = raw, original
            if start and not strict:
                expected, target = run(red, True, root / "control", name, finish=True)
                # Corroborate the control with independent bytes. Every
                # history node must preserve the two untouched lines.
                for data in target:
                    assert data.startswith(b"abc") and data.endswith(b"def\n") and data.count(b"\n") == 2, data
                assert target[2] == INITIAL
                assert original != target, "Review the correction if the reference changes"
            for i, (a, b) in enumerate(zip(expected, frames, strict=True)):
                diff = difference(a, b)
                if diff:
                    print(name, i, diff)
                    failed += 1
                elif start and not strict:
                    corrected += 1
                else:
                    same += 1
            for i, (a, b) in enumerate(zip(target, actual, strict=True)):
                if a != b:
                    print(name, i, "file", a, b)
                    failed += 1
                elif start and not strict:
                    alternate += 1
                else:
                    saves += 1
    print(f"{len(names)} histories, {same} shared screens, {corrected} control screens, "
          f"{saves} direct saves, {alternate} control saves, {failed} differences.")
    return failed == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
