"""Check the visible target of a Vim put after changing indentation."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

SOURCE = """fn update() {
    if ready() {
        if again() {
            go();
        }
    }
    x();
    y();
}
"""
CASES = {
    f"{direction}-{key}-{ending}": (start, dest, key, sep)
    for direction, start, dest in (("out", 3, 6), ("in", 6, 3))
    for key in ("p", "P")
    for ending, sep in (("lf", "\n"), ("crlf", "\r\n"))
}


def trial(exe, reference, home, case):
    start, dest, key, sep = CASES[case]
    original = SOURCE.replace("\n", sep)
    lines = SOURCE.splitlines()
    padding = " " * (4 if dest == 6 else 12)
    word = lines[start].lstrip()
    lines[dest] = padding + word
    pasted = sep.join([*lines, ""])
    lines[dest] = padding + word[1:]
    deleted = sep.join([*lines, ""])
    path = home / "main.rs"
    options = ["key_hints.enabled=false", "formatting.on_save=false", "clipboard.enabled=false"]
    frames, writes = [], []
    with first_launch(exe, reference, home=home, name=path.name, content=original, options=options) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        keys = f"{start + 1}G0yy{dest + 1}G0V{key}"
        previous = original.encode()
        for action, expected in ((keys, pasted), ("x", deleted), ("u", pasted), ("u", original)):
            ed.send(action, frame=False)
            ed.wait(lambda: ed.lines.get(dest + 1, "").endswith(expected.splitlines()[dest]))
            settle(ed, 0.14)
            if action == keys:
                x, y = ed.cursor
                assert y == dest + 1 and ed.lines[y][x - 1] == word[0], (case, x, y, ed.lines[y])
            frames.append(saved_grid(ed, path))
            before = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=previous)
            ed.saved(path)
            previous = path.read_bytes()
            assert previous == expected.encode(), (case, action, previous)
            writes.append(previous)
            frames.append(saved_grid(ed, path))
    return frames, writes


def compare(red, names):
    total = saves = failed = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-put-") as directory:
            home = Path(directory).resolve() / "editor"
            frames, edits = trial(red, True, home, name)
            home.rename(home.with_name("rust"))
            after, files = trial(BINARY, False, home, name)
            assert edits == files
            saves += len(files)
            for i, (a, b) in enumerate(zip(frames, after, strict=True)):
                total += 1
                if message := difference(a, b):
                    failed += 1
                    print(name, i, message)
    print(f"{total - failed}/{total} paste and follow-up grids, {saves} exact saves including both undo steps.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
