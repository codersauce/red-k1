"""Check the exact Explore jump destination with ASCII and Unicode identifiers."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import resize_grid, saved_grid
from welcome import BINARY, first_launch

CASES = {
    f"{mode}-{case}": (mode, symbol) for mode in ("vim", "helix")
    for case, symbol in (("ascii", "call"), ("accent", "écho"), ("wide", "猫乙"))
}


def check(exe, reference, mode, symbol):
    prefix = " o" if mode == "helix" else " e"
    call, definition = f"    {symbol}();", f"fn {symbol}() {{}}"
    original = f"fn main() {{\n{call}\n}}\n{definition}\n"
    recognized = not reference or symbol.isascii()
    position = "4:4" if recognized else "2:5"
    changed = (original.replace(definition, definition.replace(symbol, "Q" + symbol[1:])) if recognized
               else original.replace(call, call.replace(symbol, "Q" + symbol[1:])))
    opts = [f"editing_model={mode}", "formatting.on_save=false", "key_hints.enabled=false"]
    with first_launch(exe, reference, name="main.rs", content=original, options=opts) as (ed, cfg):
        path = cfg.parents[1] / "main.rs"
        ed.send("q", frame=False)
        ed.sees("NOR")
        resize_grid(ed, 152, 29)
        ed.send(":explore on\r", frame=False)
        ed.sees("Explore")
        ed.send("j4l", frame=False)
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith("2:5"))
        ed.sees(f"{symbol}  call" if recognized else "No name under the cursor")
        ed.send(prefix + "d", frame=False)
        ed.sees("→ " + symbol if recognized else "point at a name to jump to its definition")
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(position))
        settle(ed, .1)
        if mode == "vim":
            assert ed.cursor == ((8, 4) if recognized else (9, 2)), ed.cursor
        screens = [saved_grid(ed, path)]
        for step, expected in (("rQ", changed), ("u", original)):
            previous = path.read_bytes()
            before = ed.frames
            ed.send(step + ":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=previous)
            ed.saved(path)
            assert path.read_bytes() == expected.encode(), (step, path.read_bytes())
            settle(ed, .1)
            screens.append(saved_grid(ed, path))
        return screens


def compare(red, cases, strict):
    same = separate = 0
    for case in cases:
        mode, symbol = CASES[case]
        original = check(red, True, mode, symbol)
        current = check(BINARY, False, mode, symbol)
        if symbol.isascii():
            assert original == current, case
            same += 1
        else:
            assert original != current, case
            separate += 1
    print(f"{same} direct and {separate} independent jump checks. {len(cases) * 2} exact saves per editor.")
    if strict and separate:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="fail when the reference skips Unicode")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
