"""Check document edits, undo order and missing targets during Helix macro replay."""

import argparse
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from helix_parents import file_options
from terminal_views import difference, saved_grid, send_step
from welcome import BINARY, first_launch


MISSING = "Macro stopped because the motion found no target"
PAIR = "Surround pair not found around all cursors"


class Case(NamedTuple):
    macro: str
    source: str
    recording: tuple
    replay: tuple
    start: str = "l"
    move: str = "j"
    failure: str = MISSING


TEXT = "(abc)\nnext\n(def)\n"
REMOVE = ("abc\nnext\n(def)\n", "bc\nnext\n(def)\n")
INSIDE = ("()\nnext\n(def)\n",)
MISSED = ("()\nnxt\n(def)\n",)
CASES = {
    "remove": Case("mdmd", TEXT, REMOVE, ("bc\next\n(def)\n",), failure=PAIR),
    "explicit": Case("md(d", TEXT, REMOVE, ("bc\next\n(def)\n",), failure=PAIR),
    "inside": Case("mimd", TEXT, INSIDE, MISSED),
    "inside-explicit": Case("mi(d", TEXT, INSIDE, MISSED),
    "around": Case("mamd", TEXT, ("\nnext\n(def)\n",), ("\next\n(def)\n",)),
    "matching": Case("mmd", "(abc)\nnext\n", ("(abc\nnext\n",), ("(abc\nnext",), start=""),
    "find": Case("fcd", TEXT, INSIDE, MISSED),
    "backwards": Case("Fad", TEXT, INSIDE, MISSED, start="3l"),
    "till": Case("tcd", TEXT, ("(c)\nnext\n(def)\n",), ("(c)\nnxt\n(def)\n",)),
    "unicode": Case("f🌊d", "(ab🌊)\nnext\n", ("()\nnext\n",), ("()\nnxt\n",)),
    "search": Case("/lab\rd", "(lab)\nnext\n", ("()\nnext\n",), ("()\nnxt\n",)),
    "next": Case("nd", "(lab)\nnext\n", ("()\nnext\n",), ("()\nnxt\n",), start="/lab\rggl"),
    "function": Case("mafd", "fn abc() {}\nnext\nmore\n", ("\nnext\nmore\n",), ("\next\nmore\n",)),
    "forward": Case("]fd", "a\nfn abc() {}\nnext\nmore\n", ("a\n\nnext\nmore\n",),
                    ("a\n\nnext\nore\n",), move="2j"),
    "valid": Case("mdmd", TEXT, REMOVE, ("bc\nnext\ndef\n", "bc\nnext\nef\n"), move="2j", failure=""),
    "same": Case("mimd", "(abc)\n(e)\n", ("()\n(e)\n",), ("()\n()\n",), failure=""),
    "across-lines": Case("Tad", TEXT, ("(a)\nnext\n(def)\n",), ("(at\n(def)\n",),
                         start="3l", failure=""),
}


def run(exe, rust, root, name):
    case = CASES[name]
    options = ["key_hints.enabled=false", "completion.auto_trigger=false",
               "formatting.on_save=false", "editing_model=helix"]
    path = root / "example.rs"
    protected = not rust and bool(case.failure)
    frames, saves = [], []
    with first_launch(exe, rust, home=root, name=path.name, content=case.source, options=options,
                      prepare=file_options("rs")["prepare"], expect_welcome=False) as (ed, _):
        ed.sees(case.source.splitlines()[0])
        ed.sees("NOR")

        def capture():
            settle(ed, .10)
            frames.append(saved_grid(ed, path))

        def save(text):
            ed.send(":w!\r", frame=False)
            ed.saved(path)
            assert path.read_bytes() == text.encode(), (name, path.read_bytes(), text)
            saves.append(text)
            capture()

        for keys in (case.start, "Q", case.macro, "Q"):
            if keys:
                send_step(ed, keys)
                capture()
        ed.sees("Recorded to register")
        save(case.recording[-1])
        send_step(ed, case.move)
        capture()
        mark = len(frames)
        ed.send("q", frame=False)
        if protected:
            ed.sees(case.failure)
            assert "[+]" not in ed.screen
        else:
            ed.wait(lambda: "[+]" in ed.screen)
        capture()
        if protected:
            before, after = frames[mark - 1], frames[-1]
            assert before[0][:-1] == after[0][:-1] and before[1:3] == after[1:3], name
            # Below the document only the notice may change.
            assert ([cell for cell in before[3] if cell[0] < ed.rows] ==
                    [cell for cell in after[3] if cell[0] < ed.rows]), name
        history = (case.source, *case.recording, *(() if protected else case.replay))
        save(history[-1])
        for text in reversed(history[:-1]):
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in ed.screen)
            save(text)
    return frames, saves, mark


def compare(red, names, strict):
    direct = separate = different = 0
    writes = [0, 0]
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-hx-") as tmp:
            root = Path(tmp).resolve() / "work"
            old, original, mark = run(red, True, root, name)
            root.rename(root.with_name("rust"))
            new, actual, start = run(BINARY, False, root, name)
            assert mark == start
            writes[0] += len(original)
            writes[1] += len(actual)
            if original != actual:
                assert CASES[name].failure
                different += 1
                separate += len(new) - mark
                old, new = old[:mark], new[:mark]
            for i, (before, after) in enumerate(zip(old, new, strict=True)):
                assert not (diff := difference(before, after)), (name, i, diff)
                direct += 1
    print(f"{len(names)} macros, {direct} matched screens, {separate} K1 guard screens, "
          f"{writes[0]} Rust and {writes[1]} K1 saves, {different} different edit histories.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
