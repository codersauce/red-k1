"""Pause two inline requests independently and inspect the exact buffer each reply reaches."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inline_jobs import BINARY, ESC, click, difference, first_launch, settle, snapshot

FILES = {"one": ("demo.txt", "first\ntail\n"), "two": ("other.txt", "other\nend\n")}
CASES = {f"{order}-{decision}": (order, decision) for order in ("forward", "reverse", "settled")
         for decision in ("both", "decline", "cancel") if order != "settled" or decision != "cancel"}


def setup(root, env):
    env["PATH"] = f"{root}:/usr/bin:/bin"
    helper = root / "codex"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "inline_provider.py", helper)
    helper.chmod(0o700)
    (root / "other.txt").write_text(FILES["two"][1])


def run(exe, ref, root, order, decision):
    frames = []
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    with first_launch(exe, ref, home=root, options=options, prepare=setup,
                      name="demo.txt", content=FILES["one"][1]) as (ed, _):
        def frame(keys=None, label=None, *, moving=False):
            if keys:
                ed.send(keys, frame=False)
            if label:
                ed.sees(label)
            settle(ed, .17)
            for path, contents in FILES.values():
                assert (root / path).read_bytes() == contents.encode()
            frames.append(snapshot(ed, moving or "Working ·" in ed.screen))

        def start(name):
            frame(" i", "Inline assist")
            ed.send(name + "\r", frame=False)
            ed.wait(lambda: (root / f"{name}.request").exists(), timeout=6)
            frame(label="Preparing inline", moving=True)

        def release(name):
            (root / f"{name}.release").touch()
            path = FILES[name][0]
            frame(label=f"Inline edit ready · [{path}:1]")

        def review(name, latest):
            original = FILES[name][1].splitlines()[0]
            frame(" N" if latest else click(16, 2), "Result ready")
            assert FILES[name][0] in ed.lines[ed.rows - 1], ed.screen
            frame("v", f"+edited {name}")
            assert f"-{original}" in ed.screen
            if decision == "decline" and latest:
                frame("d", "declined")
            else:
                frame("a", "Applied to buffer")
                frame(ESC)

        def copy(name, expected):
            ed.send(f":w {name}-copy.txt\r", frame=False)
            path = root / f"{name}-copy.txt"
            ed.wait(lambda: path.exists() and "written" in ed.lines.get(ed.rows, ""))
            assert path.read_bytes() == expected.encode(), (name, path.read_bytes())

        ed.send("q")
        ed.wait(lambda: "WELCOME" not in ed.screen and "NORMAL" in ed.screen)
        start("one")
        frame(ESC, "Working · one", moving=True)
        if order == "settled":
            release("one")
        frame(":edit other.txt\r", "other.txt")
        start("two")
        if decision == "cancel":
            if order == "reverse":
                frame(ESC, "Working · two", moving=True)
                frame(":edit demo.txt\r", "Working · one", moving=True)
                frame(click(16, 2), "Preparing inline", moving=True)
            cancelled = "one" if order == "reverse" else "two"
            survivor = "two" if order == "reverse" else "one"
            frame("\x03")
            (root / f"{cancelled}.release").touch()
            release(survivor)
            review(survivor, True)
            copy(survivor, f"edited {survivor}\n" + FILES[survivor][1].partition("\n")[2])
        else:
            frame(ESC, "Working · two", moving=True)
            first, last = ("two", "one") if order == "reverse" else ("one", "two")
            if order != "settled":
                release(first)
            release(last)
            review(last, True)
            frame(f":edit {FILES[first][0]}\r", f"Ready · {first}")
            review(first, False)
            frame("u", "Inline edit undone")
            copy(first, FILES[first][1])
            ed.send(f":edit {FILES[last][0]}\r", frame=False)
            ed.sees(FILES[last][0])
            expected = FILES[last][1]
            if decision == "both":
                expected = f"edited {last}\n" + expected.partition("\n")[2]
            copy(last, expected)
        assert sorted(f.name for f in root.glob("*.request")) == ["one.request", "two.request"]
        for name, (path, contents) in FILES.items():
            assert (root / path).read_bytes() == contents.encode()
            request = json.loads((root / f"{name}.request").read_text())
            text = request["input"][0]["text"]
            assert path in text and contents.splitlines()[0] in text
    return frames


def draft_trial(exe, ref, root):
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    frames = []
    with first_launch(exe, ref, home=root, options=options, prepare=setup,
                      name="demo.txt", content=FILES["one"][1]) as (ed, _):
        def step(key, label, moving=False):
            if key:
                ed.send(key, frame=False)
            ed.sees(label)
            settle(ed, .17)
            frames.append(snapshot(ed, moving))

        def restore():
            y = next(y for y, line in ed.lines.items() if "Draft · own draft" in line)
            step(click(16, y), "> own draft")

        ed.send("q")
        ed.wait(lambda: "WELCOME" not in ed.screen and "NORMAL" in ed.screen)
        step(" iown draft", "> own draft")
        step(ESC, "Unsent")
        step("s", "Draft · own draft")
        step(":edit other.txt\r", "other.txt")
        step(" itwo\r", "Preparing inline", True)
        ed.wait(lambda: (root / "two.request").exists())
        step(ESC, "Working · two", True)
        step(":edit demo.txt\r", "Draft · own draft")
        restore()
        (root / "two.release").touch()
        step(None, "Inline edit ready")
        assert "> own draft" in ed.screen
        step(click(ed.lines[ed.rows].index("other.txt") + 2, ed.rows), "Result ready")
        step("d", "declined")
        step(":edit demo.txt\r", "Draft · own draft")
        restore()
        step("!", "own draft!")
        step(ESC, "Unsent")
        step("d", "first")
        assert [p.name for p in root.glob("*.request")] == ["two.request"]
        for path, expected in FILES.values():
            assert (root / path).read_bytes() == expected.encode()
    return frames


def window_trial(exe, ref, root, split):
    """Keep two targets visible, in distinct rows or distinct panes."""
    frames = []
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    with first_launch(exe, ref, home=root, options=options, prepare=setup,
                      name="demo.txt", content=FILES["one"][1]) as (ed, _):
        def step(key, label="", *, moving=False):
            if key:
                ed.send(key, frame=False)
            if label:
                ed.sees(label)
            settle(ed, .17)
            frames.append(snapshot(ed, moving))

        def begin(name):
            step(" i", "Inline assist", moving=name == "two")
            ed.send(name + "\r", frame=False)
            ed.wait(lambda: (root / f"{name}.request").exists())
            step(None, "Preparing inline", moving=True)
            step(ESC, f"Working · {name}", moving=True)

        def save(name, expected):
            target = root / name
            ed.send(f":w {name}\r", frame=False)
            ed.wait(lambda: target.exists() and "written" in ed.lines.get(ed.rows, ""))
            assert target.read_bytes() == expected.encode(), (name, target.read_bytes())

        ed.send("q")
        ed.wait(lambda: "WELCOME" not in ed.screen and "NORMAL" in ed.screen)
        begin("one")
        step(":vsplit other.txt\r" if split else "j", "Working · one", moving=True)
        begin("two")
        (root / "two.release").touch()
        step(None, "Ready · two", moving=True)
        (root / "one.release").touch()
        step(None, "Ready · one")
        assert "Ready · two" in ed.screen and "Ready · one" in ed.screen, ed.screen
        step(" N", "Result ready")
        if split:
            assert ed.screen.count("Ready · one") == (2 if ref else 1), ed.screen
            assert ("Ready · two" in ed.screen) != ref
            step("d", "declined")
            # A reference puts the target in the focused split. K1
            # returns to the split already showing it.
            step(":edit other.txt\r" if ref else "\x17l", "Ready · two")
            assert "other.txt" in ed.lines[ed.rows - 1]
        else:
            step("v", "+edited one")
            step("a", "Applied to buffer")
            step(ESC)
        y, x = next((y, s.index("Ready · two") + 2) for y, s in ed.lines.items() if "Ready · two" in s)
        step(click(x, y), "Result ready" if split else "Source changed")
        step("v", "+edited two")
        assert ("-other" if split else "-tail") in ed.screen
        if split:
            step("a", "Applied to buffer")
            step(ESC)
            save("second-copy.txt", "edited two\nend\n")
            ed.send("\x17h", frame=False)
            ed.wait(lambda: "demo.txt" in ed.lines[ed.rows - 1])
        else:
            step("d", "declined")
            step("u")
        save("first-copy.txt", FILES["one"][1])
        for path, expected in FILES.values():
            assert (root / path).read_bytes() == expected.encode()
    return frames


def check_split(index, old, new):
    # Require the original source pane and the other file to remain visible
    # in K1. Independently check the reference's focused-pane behavior.
    for ref, state in ((True, old), (False, new)):
        lines = state[0]
        middle = 48
        if index in (9, 10):
            assert ("[2/2]" if ref else "[1/2]") in lines[-2], lines
            assert sum(row.count("first") for row in lines) == (2 if ref else 1)
            assert ("other" in lines[3]) != ref
            if index == 9:
                label = next(row for row in lines if "Result ready" in row)
                assert (label.index("Result ready") >= middle) == ref
            else:
                assert "declined" in lines[-1] and "Result ready" not in "\n".join(lines)
        else:
            assert index == 13 and "other.txt" in lines[-2]
            for token in ("Review inline edit", "-other", "+edited two"):
                row = next(line for line in lines if token in line)
                assert (row.index(token) < middle) == ref, lines


def compare_windows(red, strict):
    checked = separate = 0
    for split in (True, False):
        with tempfile.TemporaryDirectory(prefix="rkpair", suffix="xx", dir="/tmp") as directory:
            root = Path(directory).resolve() / "work"
            old = window_trial(red, True, root, split)
            root.rename(root.with_name("reference"))
            new = window_trial(BINARY, False, root, split)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                if split and a != b and i in (9, 10, 13):
                    check_split(i, a, b)
                    separate += 1
                else:
                    assert a == b, (split, i, difference(a, b))
                    checked += 1
    print(f"{checked} matching frames, {separate} independent split checks and three writes per editor.")
    if strict and separate:
        raise SystemExit("The split layout differs during targeted review")


def compare(red, names):
    total = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rkpair", suffix="xx", dir="/tmp") as directory:
            root = Path(directory).resolve() / "work"
            old = run(red, True, root, *CASES[name])
            root.rename(root.with_name("reference"))
            new = run(BINARY, False, root, *CASES[name])
            for index, (a, b) in enumerate(zip(old, new, strict=True)):
                assert a == b, (name, index, difference(a, b))
                total += 1
    print(f"{len(names)} paired requests, {total} styled screens, {2 * len(names)} turns per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--windows", action="store_true")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.draft:
        with tempfile.TemporaryDirectory(prefix="rkpair", suffix="xx", dir="/tmp") as folder:
            root = Path(folder).resolve() / "work"
            old = draft_trial(args.red.resolve(), True, root)
            root.rename(root.with_name("reference"))
            new = draft_trial(BINARY, False, root)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                assert a == b, (i, difference(a, b))
            print(f"{len(old)} draft screens, one requested turn and two unchanged files per editor.")
    elif args.windows:
        compare_windows(args.red.resolve(), args.strict)
    else:
        compare(args.red.resolve(), args.cases or CASES)
