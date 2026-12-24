"""Confirm Ctrl-W dispatch with the next edit, exact saved bytes and undo."""

import argparse
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from helix_routes import check_guard
from helix_windows import ESC, OTHER, SAVE, TEXT, WIN, pane, setup
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch


CONFIG = Path(__file__).resolve().parents[2] / "runtime" / "default_config.toml"
V, H = ":vsplit beta.txt\r", ":split beta.txt\r"
THREE = (V, ":split third.txt\r")
FILE = "[open beta](beta.txt)\nsample notes\n"
OPTIONS = ["key_hints.enabled=false", "formatting.on_save=false", "completion.auto_trigger=false",
           "markdown_images=off"]

# Start each direction with a neighbor on that side. The expected file is
# independent of the filename painted in the status bar or the save notice.
ROUTES = {}


def add(keys, start, target):
    for key in keys:
        assert key not in ROUTES
        ROUTES[key] = start, target


add("h", (V,), "alpha.txt")
add("H", (V,), "beta.txt")
add("l", (V, WIN + "h"), "beta.txt")
add("L", (V, WIN + "h"), "alpha.txt")
add("k", (H,), "alpha.txt")
add("K", (H,), "beta.txt")
add("j", (H, WIN + "k"), "beta.txt")
add("J", (H, WIN + "k"), "alpha.txt")
add(("w", "Ctrl-w"), THREE, "alpha.txt")
add("Wpcq", THREE, "beta.txt")
add("zo", THREE, "third.txt")
add("svd|", ("j2l",), "alpha.txt")
add("+-", (H,), "beta.txt")
add("r<>=_", (V, WIN + ">"), "beta.txt")
add("n", (), "saved.txt")
add("a", (), "alpha.txt")
add("x", (), "index.md")
with CONFIG.open("rb") as src:
    assert set(ROUTES) == set(tomllib.load(src)["keys"]["normal"]["Ctrl-w"])

CASES = {f"pane-{key}": (*start, WIN + (WIN if key == "Ctrl-w" else key)) for key, (start, target) in ROUTES.items()}
CASES["follow"] = (WIN + "x", WIN + "w")


def run(exe, reference, case):
    key = "x" if case == "follow" else case.removeprefix("pane-")
    name = "index.md" if key == "x" else "alpha.txt"
    source = FILE if key == "x" else TEXT
    target = "beta.txt" if case == "follow" else ROUTES[key][1]
    original = {**OTHER, name: source}
    if key == "n":
        original[target] = "\n"
    with first_launch(exe, reference, name=name, content=source, options=OPTIONS, prepare=setup) as (ed, cfg):
        root = cfg.parents[1]
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        path = root / target
        frames = []

        def record():
            settle(ed, .115)
            frames.append((*grid(ed), styled_cells(ed)))

        if key == "a":
            record()
        for step in CASES[case]:
            last, count = pane(ed)
            before = ed.frames
            ed.send(step, frame=False)
            ed.wait(lambda: ed.frames > before)
            if step.startswith(":"):
                file = step.split()[1]
                ed.wait(lambda: file in ed.lines.get(ed.rows - 1, "") and pane(ed)[1] == count + 1)
            elif step.startswith(WIN):
                command = step[1:]
                if command in "svd|nx":
                    ed.wait(lambda: pane(ed)[1] == count + 1)
                elif command in "hjklwWp" or command == WIN:
                    ed.wait(lambda: pane(ed)[0] != last)
                elif command in "cqo":
                    ed.wait(lambda: pane(ed)[1] == (1 if command == "o" else count - 1))
                elif command == "a":
                    ed.sees("AgentOpen" if reference else "Agent unavailable")
                elif command == "r":
                    ed.sees("RESIZE")
            record()

        if key in ("r", "a"):
            if key == "a" and not reference:
                # Keys intended for the missing prompt must not edit the file.
                ed.send("dd", frame=False)
                settle(ed, .12)
                assert (*grid(ed), styled_cells(ed)) == frames[-1]
            if key == "r":
                ed.send("h")
                record()
            ed.send(ESC, frame=False)
            # The original warning remains visible after Esc in the reference.
            if key == "r" or not reference:
                ed.wait(lambda: "NORMAL" in ed.lines.get(ed.rows - 1, "") and not ed.lines.get(ed.rows))
            record()

        body = original[target]
        for edit, text in (("iΩ" + ESC, "Ω" + body), ("u", body)):
            ed.send(edit, frame=False)
            ed.wait(lambda: ("Ω" in ed.screen) == (edit != "u") and "NORMAL" in ed.lines.get(ed.rows - 1, ""))
            record()
            before = ed.frames
            old = path.read_bytes() if path.is_file() else b""
            save = ":w! saved.txt\r" if key == "n" and edit != "u" else SAVE
            ed.send(save, frame=False)
            ed.wait(lambda: path.is_file())
            ed.wait_for_write(path, after=before, previous=old)
            ed.saved(path)
            settle(ed, .12)
            frames.append(saved_grid(ed, path))
            for file, data in original.items():
                assert (root / file).read_bytes() == (text if file == target else data).encode(), (case, file, edit)
        return frames


def compare(red, names, strict):
    same = checked = failed = 0
    for case in names:
        left = run(red, True, case)
        right = run(BINARY, False, case)
        for i, (old, new) in enumerate(zip(left, right, strict=True)):
            if case == "pane-a" and i in (1, 2) and not strict:
                if i == 1:
                    check_guard("AgentOpen", old, new)
                else:
                    assert old == left[1] and new == right[0], "Escape must release the blocked input"
                checked += 1
            elif old == new:
                same += 1
            else:
                failed += 1
                print(case, i, difference(old, new))
    print(f"{len(names)} Vim pane histories, {same} direct grids, {checked} guard checks, "
          f"{2 * len(names)} exact saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
