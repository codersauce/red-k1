"""Compare LF/CRLF rows and in-line controls in the current Red editor."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import BINARY, first_launch, settle
from terminal_views import difference, saved_grid

BREAKS = {"lf": "\n", "crlf": "\r\n", "cr": "\r", "vt": "\v", "ff": "\f",
          "nel": "\u0085", "ls": "\u2028", "ps": "\u2029"}
HIDDEN = ("\r", "\v", "\f", "\u0085")
SAVE = ":w\r"


def actions(end):
    # A real second row distinguishes one embedded character from a line ending.
    source = f"one{end}two\nthree\nfour\n"
    boundary = end.endswith("\n")
    return {
        "vim": (source, ("$", "x"), source.replace("one", "on") if boundary else source.replace("two", "tw")),
        "helix": (source, ("j", "l", "rZ"), source.replace("two", "tZo") if boundary else source.replace("three", "tZree")),
        "first": (source, ("dd",), "two\nthree\nfour\n" if boundary else "three\nfour\n"),
        "next": (source, ("j", "dd"), source.replace("two\n", "") if boundary else source.replace("three\n", "")),
    }


CASES = {f"{op}-{kind}": (op, end) for kind, end in BREAKS.items() for op in actions(end)}


def run(exe, reference, home, op, end, visible=False):
    source, keys, expected = actions(end)[op]
    mode = "helix" if op == "helix" else "vim"
    if op == "vim" and end == "\r\n" and reference:
        # Rust #549. Use a second path to the intended final visible letter.
        if visible:
            # After deletion, return to the remaining letter instead of CR.
            keys = ("ll", "xh")
        else:
            expected = source
    path = home / "sample.txt"
    options = ["key_hints.enabled=false", "formatting.on_save=false", f"editing_model={mode}"]
    frames, writes = [], []
    with first_launch(exe, reference, home=home, name=path.name, content=source, options=options) as (ed, _):
        ed.send("q")
        ed.wait(lambda: "Take the guided tour" not in ed.screen)
        settle(ed, 0.13)
        frames.append(saved_grid(ed, path))
        for step in (*keys, SAVE, "u", SAVE):
            before = ed.frames
            ed.send(step, frame=False)
            if step == SAVE:
                previous = writes[-1] if writes else source.encode()
                if expected != source:
                    ed.wait_for_write(path, after=before, previous=previous)
                else:
                    ed.wait(lambda: ed.frames > before and "written" in ed.lines.get(ed.rows, ""))
                ed.saved(path)
                writes.append(path.read_bytes())
            settle(ed, 0.14)
            frames.append(saved_grid(ed, path))
    assert writes == [expected.encode(), source.encode()], (op, end, writes)
    return frames, writes


def visible_grid(raw, marker, mode, count=1):
    # Rust #548. Check the original file before comparing a visible surrogate.
    # Keep the original status and save notice, including the byte count.
    if raw[0][0] == marker[0][0]:
        return raw
    line = marker[0][0]
    assert line.count("·") == count
    assert raw[0][0] == line.replace("·", " " if mode == "helix" else "")
    assert raw[0][1:-1] == marker[0][1:-1], (raw[0][1:-1], marker[0][1:-1])
    cells = [(y, x, ch, flags, b"142;142;157" if ch == "·" else fg, bg)
             for y, x, ch, flags, fg, bg in marker[3] if y == 1]
    return [line, *raw[0][1:]], *marker[1:3], cells + [c for c in raw[3] if c[0] > 1]


def compare(red, names, strict=False):
    shared = corrected = writes = saved_differences = 0
    for name in names:
        op, end = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rk-lines-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "home"
            old, original = run(red, True, home, op, end)
            home.rename(home.with_name("rust"))
            expected, target = old, original
            if op == "vim" and end == "\r\n":
                expected, target = run(red, True, home, op, end, visible=True)
                assert original[0] != target[0] and old[0] == expected[0]
                home.rename(home.with_name("target"))
            elif end in HIDDEN:
                markers, _ = run(red, True, home, op, "·")
                expected = [visible_grid(a, b, op) for a, b in zip(old, markers, strict=True)]
                home.rename(home.with_name("visible"))
            actual, files = run(BINARY, False, home, op, end)
            assert target == files, (name, target, files)
            writes += len(files)
            saved_differences += sum(a != b for a, b in zip(original, files, strict=True))
            for i, (raw, a, b) in enumerate(zip(old, expected, actual, strict=True)):
                assert a == b, (name, i, difference(a, b))
                if raw == b:
                    shared += 1
                else:
                    corrected += 1
                    if strict:
                        print(name, i, difference(raw, b))
    print(f"{shared} shared grids, {corrected} corrected grids, {writes} saves including undo, "
          f"{saved_differences} original saves differ.")
    if strict and (corrected or saved_differences):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Report original cursor and marker differences.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
