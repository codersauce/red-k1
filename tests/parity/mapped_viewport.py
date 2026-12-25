"""Check viewport mappings and the edit immediately after a consumed count."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import BINARY, ESC, difference, run

F6 = ESC + "[17~"
F7 = ESC + "[18~"
TEXT = "".join(f"   row {n:03} a b c\n" for n in range(1, 81))
LONG = "".join(f"row {n:03} " + "0123456789" * 22 + "\n" for n in range(1, 81))
CASES = {}
BOTTOM = {}


def add(name, action, start="40G3jll", *, source=TEXT, margin=0, wrap=False, size=None, visual=False):
    mode = "visual" if visual else "normal"
    binding = action if action.startswith("{") else f'"{action}"'
    options = [f"keys.{mode}.F6={binding}", f"scrolloff={margin}", f"wrap={str(wrap).lower()}"]
    edit = "d" if visual else ("i!", "INSERT")
    steps = ([] if size is None else [size]) + [start, F6, edit, (ESC, "NORMAL")]
    CASES[name] = source, steps, options


for key in ("MoveToViewportTop", "MoveToViewportBottom", "HalfPageDown", "HalfPageUp",
            "ScrollLineUp", "ScrollLineDown"):
    add(key, f"{{{key}=0}}")
    add(key + "-three", f"{{{key}=3}}")
    add(key + "-prefix", f"{{{key}=4}}", "40G3jll2")
    add(key + "-visual", f"{{{key}=2}}", "40G3jllv", visual=True)
    add(key + "-small", f"{{{key}=2}}", size=(32, 9), margin=1)
for key in ("MoveToViewportMiddle", "MoveLineToViewportCenter", "PageUp", "PageDown",
            "ScrollViewLeft", "ScrollViewRight", "ScrollViewHalfPageLeft", "ScrollViewHalfPageRight",
            "ScrollCursorToViewStart", "ScrollCursorToViewEnd"):
    add(key, key)
    add(key + "-prefix", key, "40G3jll2")
    add(key + "-horizontal", key, "40G115l3", source=LONG, size=(43, 12))
    add(key + "-wrapped", key, "40G45l2", source=LONG, size=(38, 14), wrap=True)


# Both older references accept this action but leave an already visible
# line in place. Count from the observed viewport to a known screen row.
# A separate binding scrolls that many rows without moving the caret.
def bottom(label, target, scroll, start="40G3jll", **options):
    name = "bottom-" + label
    add(name, "MoveLineToViewportBottom", start, **options)
    BOTTOM[name] = target
    if scroll:
        direction = "Up" if scroll > 0 else "Down"
        CASES[name][2].append(f"keys.normal.F7={{ScrollLine{direction}={abs(scroll)}}}")


bottom("plain", 24, 8)
bottom("prefix", 24, 8, "40G3jll8")
bottom("margin", 21, 5, margin=3)
bottom("start", 7, 0, "7Gll")
bottom("end", 24, 0, "Gll")
bottom("short", 4, 0, "4Gll", source="".join(TEXT.splitlines(True)[:7]))
bottom("tiny", 6, 2, "40Gll", size=(34, 8))
bottom("clipped", 12, 5, "40Gll", size=(38, 14), source=LONG)
bottom("wrapped", 12, 10, "40G45l", size=(38, 14), source=LONG, wrap=True)
bottom("wrapped-margin", 11, 2, "40G45l", size=(38, 14), source=LONG, wrap=True, margin=1)
bottom("wide", 22, -2, "40G45l", source=LONG, wrap=True, margin=2)


def compare(red, names, strict):
    frames = repeats = writes = failures = controls = 0
    for name in names:
        text, keys, options = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rk-view-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            def capture(exe, reference, steps):
                return run(exe, reference, home, name, (text, steps), overrides=options, wait_for_edit=True)

            before, saved = capture(red, True, keys)
            home.rename(home.with_name("rust"))
            actual, files = capture(BINARY, False, keys)
            assert files == saved, (name, "file or undo mismatch")
            if ("i!", "INSERT") in keys:
                assert files[0].count(b"!") == 1, (name, "count leaked into the next edit")
            writes += len(files)
            repeat = False
            if name in BOTTOM:
                index = keys.index(F6)
                assert actual[index][1][1] == BOTTOM[name], (name, actual[index][1])
                if not strict and before[index] != actual[index]:
                    initial, raw = before[index - 1], before[index]
                    assert raw[0][:-1] == initial[0][:-1] and raw[1] == initial[1], name
                    assert raw[2] is None
                    if name == "bottom-prefix":
                        assert initial[2] == initial[1] and initial[0][-1].strip() == "8"
                    else:
                        assert initial[2] is None and not initial[0][-1]
                    assert raw[0][-1] == "" and actual[:index] == before[:index], name
                    home.rename(home.with_name("port"))
                    steps = [F7 if key == F6 else key for key in keys]
                    before, extra = capture(red, True, steps)
                    assert extra == files
                    controls += 1
                    repeat = True
            for i, (a, b) in enumerate(zip(before, actual, strict=True)):
                if diff := difference(a, b):
                    print(name, i, diff)
                    failures += 1
                elif repeat and i >= index:
                    repeats += 1
                else:
                    frames += 1
    print(f"{len(names)} histories, {frames} direct screens, {repeats} control screens, "
          f"{writes} saves, {controls} extra runs, {failures} differences.")
    return failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
