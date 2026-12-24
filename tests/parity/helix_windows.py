"""Compare Helix window shortcuts, focus, saved text and undo through two real clients."""

import argparse
import re
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

WIN = "\x17"
TEXT = "alpha one\nbravo two\ncharlie three\ndelta four\necho five\n"
OTHER = {
    "beta.txt": "beta pane\nline2\nrow 3\na second longer row\n",
    "third.txt": "thïrd pane\nπψ\nlast\n",
    "fourth.txt": "fourth pane\necho\ntail\n",
}
V = WIN + "v"
S = WIN + "s"
E = ":e beta.txt\r"
T = ":e third.txt\r"
F = ":e fourth.txt\r"
OUT = WIN + "o"
ESC = "\x1b"
SAVE = ":w!\r"
V2 = (V, E)
H2 = (S, E)
V3 = (*V2, S, T)
H3 = (*H2, V, T)
GRID = (*V3, WIN + "h", S, F)
ROUTES = {
    "v-split": (*V2, WIN + "h", WIN + "l", WIN + "w", OUT),
    "v-split-controls": (WIN + "\x16", E, WIN + "\x08", WIN + "\x0c", WIN + WIN, WIN + "\x0f"),
    "h-split": (*H2, WIN + "k", WIN + "j", WIN + "w", WIN + "q"),
    "h-split-controls": (WIN + "\x13", E, WIN + "\x0b", WIN + "\x0a", WIN + WIN, WIN + "\x11"),
    "arrows": (*V3, WIN + ESC + "[A", WIN + ESC + "[D", WIN + ESC + "[C", WIN + ESC + "[B", OUT),
    "rotary": (*H3, WIN + "t", WIN + "\x14", WIN + "w", WIN + "w", WIN + "w", WIN + "q", OUT),
    "vertical-neighbor": (*V3, *[WIN + c for c in "hlkjlhljwh"], OUT),
    "horizontal-neighbor": (*H3, *[WIN + c for c in "kljhkjwjkl"], OUT),
    "all-sides": (*GRID, *[WIN + c for c in "kljlhkjw"], OUT),
    "switch-side": (*V3, *[WIN + c for c in "HKLJwhjHtw"], OUT),
    "edge": (*GRID, *[WIN + "e" + k for k in "hjkl"], OUT),
    "transpose": (*GRID, WIN + "t", WIN + "w", WIN + "t", WIN + "L", WIN + "t", WIN + "w", OUT),
    "resize": (*V3, (51, 17), WIN + "t", WIN + "H", (101, 35), WIN + "L", OUT),
    "new": (
        WIN + "ns",
        "iNew horizontal",
        ESC,
        WIN + "n\x16",
        "iNew vertical",
        ESC,
        WIN + "n\x13",
        WIN + "nv",
        OUT,
    ),
    "close": (*GRID, *[WIN + c for c in "wqwqwq"], WIN + "v", OUT),
    "history": (*H3, WIN + "w", "ga", "gm", "gn", "gp", WIN + "t", WIN + "w", "ga", WIN + "L", OUT),
    "selection": ("vll", V, ESC, "j", "vll", ESC, WIN + "w", WIN + "L", WIN + "t", WIN + "w", OUT),
    "multi": ("%", "s[a-e]\r", V, "j", WIN + "w", WIN + "H", WIN + "w", OUT),
    "cancel": (WIN, ESC, WIN + "e", ESC, WIN + "n", ESC, WIN + "v", WIN + "n", ESC, OUT),
    "ctrl-o": (*V3, WIN + "\x0f", WIN + "v", WIN + "q"),
}
ROUTES["swapped"] = (*V3, WIN + "H", WIN + "K", WIN + "t", WIN + "w", WIN + "l")
ROUTES["bottom"] = (*V3, WIN + "j", WIN + "L", WIN + "ej", WIN + "h", WIN + "k")
ROUTES["cycle"] = (*GRID, WIN + "w", WIN + "w", WIN + "H", WIN + "t", WIN + "l")
ROUTES["narrow"] = (*GRID, (44, 14), WIN + "h", WIN + "t", WIN + "H", WIN + "k", (96, 26))
ROUTES["mixed"] = (*H3, WIN + "H", WIN + "h", WIN + "v", WIN + "q", WIN + "w")
ROUTES["shared"] = ("jll", WIN + "v", "j", WIN + "t", WIN + "w", WIN + "L")
ROUTES["outer"] = (*GRID, WIN + "el", WIN + "w", WIN + "q", WIN + "w")

FILES = {
    "row": ("beta.txt\n", (WIN + "f",)),
    "column": ("beta.txt\n", (WIN + "F",)),
    "second": ("not-a-link\nthird.txt\n", ("j", WIN + "f", WIN + "t", WIN + "w", WIN + WIN)),
    "quote": ('source="beta.txt"\n', ("8l", WIN + "F", WIN + "H")),
    "selected": ("beta.txt\n", ("x", WIN + "F")),
    "two-rows": ("beta.txt\nthird.txt\n", ("%", "s[^\\n]+\r", WIN + "f", WIN + "t")),
    "two-columns": ("beta.txt\nthird.txt\n", ("%", "s[^\\n]+\r", WIN + "F", WIN + "H")),
    "duplicate": ("third.txt\nthird.txt\n", ("%", "s[^\\n]+\r", WIN + "F", WIN + "L", WIN + "w")),
    "trim": ("  beta.txt  \n", ("x", WIN + "f", WIN + "J")),
    "unicode": ("猫.txt\n", (WIN + "F", WIN + "w", WIN + "w")),
    "many": (
        "third.txt\nbeta.txt\nfourth.txt\n",
        ("%", "s[^\\n]+\r", WIN + "f", WIN + "ek", WIN + "J", WIN + "k"),
    ),
    "space": ("a\\ b.txt\n", ("l", WIN + "f", WIN + "k", WIN + "j")),
    "dot": ("./beta.txt\n", (WIN + "F", WIN + "el", WIN + "w")),
    "leading": ("βeta (third.txt)\n", ("5l", WIN + "F", WIN + "w")),
    "adjacent": ("[beta.txt](third.txt)\n", ("gl", WIN + "f")),
    "line-break": ("beta.txt\r\nthird.txt\r\n", ("j", WIN + "F")),
    "current": ("alpha.txt\n", (WIN + "f", "2l", WIN + "k", WIN + "t", WIN + "w")),
}
OTHER.update({"猫.txt": "Snow gato\n", "a b.txt": "space inside the filename\n"})

TARGETS = {
    "alpha.txt": "all-sides cancel current dot duplicate history leading many mixed multi selection shared swapped switch-side transpose v-split vertical-neighbor",
    "beta.txt": "bottom column cycle h-split h-split-controls narrow quote rotary row selected trim v-split-controls",
    "third.txt": "adjacent arrows ctrl-o horizontal-neighbor outer resize second two-columns two-rows line-break",
    "fourth.txt": "close edge",
    "a b.txt": "space",
    "猫.txt": "unicode",
}
DESTINATION = {case: name for name, names in TARGETS.items() for case in names.split()}
assert set(DESTINATION) == (set(ROUTES) | set(FILES)) - {"new"}
CASES = {}
for name in [*ROUTES, *FILES]:
    text, steps = FILES[name] if name in FILES else (TEXT, ROUTES[name])
    for label, prefix in (("ctrl", WIN), ("leader", " w")):
        keys = [prefix + k[1:] if isinstance(k, str) and k.startswith(WIN) else k for k in steps]
        CASES[f"{label}-{name}"] = (name, text, keys)


def setup(root, _env):
    for name, body in OTHER.items():
        (root / name).write_text(body)


def expected(name, source):
    # Preserve all sibling files. In the shared-pane cases the restored
    # selection starts after the second character on line two.
    if name in ("shared", "selection"):
        return source.replace("bravo", "brΩavo")
    if name == "multi":
        return "alpha one\nΩbravΩo twΩo\nΩchΩarlie three\nΩdeΩlta ΩfourΩ\nΩeΩchoΩ five\nΩ"
    if name in ("duplicate", "many"):
        return "".join("Ω" + line for line in source.splitlines(keepends=True))
    at = {"current": 2, "leading": 5}.get(name, 0)
    return source[:at] + "Ω" + source[at:]


def pane(ed):
    status = ed.lines.get(ed.rows - 1, "")
    match = re.search(r"\[(\d+)/(\d+)\]$", status)
    return tuple(map(int, match.groups())) if match else (1, 1)


def press(ed, step):
    if isinstance(step, tuple):
        ed.resize(*step)
    else:
        previous, count = pane(ed)
        ed.send(step, frame=False)
        # A focus change and its repaint can arrive in different frames.
        # Require the action to finish before comparing the whole grid.
        key = step[len(WIN) :] if step.startswith(WIN) else step[2:] if step.startswith(" w") else ""
        if step in (E, T, F):
            name = step.removeprefix(":e ").removesuffix("\r")
            # Enter can arrive in a later frame than the last command
            # character. Only compare the pane once the file is active.
            ed.wait(lambda: name in ed.lines.get(ed.rows - 1, "")
                    and " NOR " in ed.lines[ed.rows - 1])
        elif key in ("q", "\x11"):
            ed.wait(lambda: pane(ed)[1] == count - 1)
        elif key in ("o", "\x0f"):
            ed.wait(lambda: pane(ed)[1] == 1)
        elif key in ("s", "v", "\x13", "\x16", "ns", "nv", "n\x13", "n\x16"):
            ed.wait(lambda: pane(ed)[1] == count + 1)
        elif key in ("f", "F"):
            ed.wait(lambda: pane(ed)[1] > count)
        elif count > 1 and key in ("h", "j", "k", "l", "w", WIN):
            ed.wait(
                lambda: pane(ed)[0] != previous
                or ed.lines.get(ed.rows, "").endswith(("above", "below", "the right", "the left"))
            )
    settle(ed, 0.14)


def trial(exe, ref, case):
    name, text, keys = case
    opts = ["editing_model=helix", "key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, ref, name="alpha.txt", content=text, options=opts, prepare=setup) as (ed, cfg):
        root = cfg.parents[1]
        original = {"alpha.txt": text, **OTHER}
        ed.send("q")
        ed.sees("NOR")
        frames = []
        for step in keys:
            press(ed, step)
            frames.append((*grid(ed), styled_cells(ed)))

        if name != "new":
            if ed.cols != 96:
                ed.resize(96, 26)
                settle(ed, 0.22)
            target = DESTINATION[name]
            path = root / target
            changed = expected(name, original[target])
            assert changed != original[target]
            for edit, body in (("iΩ" + ESC, changed), ("u", original[target])):
                ed.send(edit, frame=False)
                if edit != "u":
                    ed.sees("Ω")
                settle(ed, 0.16)
                frames.append((*grid(ed), styled_cells(ed)))
                ed.send(SAVE, frame=False)
                ed.wait(
                    lambda: ed.lines.get(ed.rows, "").startswith("✓ ") and path.read_bytes() == body.encode()
                )
                ed.saved(path)
                frames.append(saved_grid(ed, path))
                for other, contents in original.items():
                    want = body if other == target else contents
                    assert (root / other).read_bytes() == want.encode(), (name, other)
        return frames


def compare(red, names):
    total = failed = saves = 0
    for name in names:
        case = CASES[name]
        before = trial(red, True, case)
        after = trial(BINARY, False, case)
        if case[0] != "new":
            saves += 2
        for i, (a, b) in enumerate(zip(before, after, strict=True)):
            total += 1
            if reason := difference(a, b):
                failed += 1
                print(name, i, reason)
    print(f"{total-failed}/{total} styled Helix pane screens, {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
