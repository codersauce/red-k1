"""Pause a local inline response and compare the real background result controls."""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inline_applied import click, prepare
from inline_pending import SOURCE, ESC, BINARY, first_launch, settle, grid, styled_cells, difference

SPIN = re.compile("[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]")
APPLY, DECLINE = ESC + "[17~", ESC + "[15~"
ROUTES = {
    "latest": [" N", "v", "a", "u"],
    "notice": ["notice", "d"],
    "card": ["card", "d"],
    "move": ["j", "card", "v", "a", ESC],
    "command": [":InlineLast\r", "v", ESC, "d"],
    "mapped": [APPLY, DECLINE, " N", APPLY, "d"],
    "hidden": [" N", ESC, "card", "d"],
    "cancel": ["cancel"],
    "history": ["\r", "d"],
    "tabs": ["v", "v", "v", "v", "v", "\r", "d"],
}
CASES = {f"{scope}-{route}": (scope, route) for scope in ("line", "wider") for route in ROUTES}


def pause(root, env):
    prepare(root, env)
    (root / "hold-inline").touch()


def snapshot(ed, moving):
    rows, cursor, native = grid(ed)
    styles = styled_cells(ed)
    if moving:
        assert SPIN.search(ed.screen)
        rows = [SPIN.sub("⠋", line) for line in rows]
        styles = [(y, x, SPIN.sub("⠋", c), *rest) for y, x, c, *rest in styles]
    return rows, cursor, native, styles


def trial(binary, reference, home, scope, route):
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false",
               'keys.normal.F6="ApplyPendingInlineAssist"', 'keys.normal.F5="RejectPendingInlineAssist"']
    prompt = "wider" if scope == "wider" else "replace the color line"
    frames = []
    with first_launch(binary, reference, home=home, options=options, name="demo.txt",
                      content=SOURCE, prepare=pause) as (ed, _):
        def capture(keys, *, label=None, moving=False):
            if keys:
                ed.send(keys, frame=False)
            if label:
                ed.sees(label)
            settle(ed, .17)
            assert (home / "demo.txt").read_bytes() == SOURCE.encode()
            frames.append(snapshot(ed, moving))

        ed.send("q")
        ed.wait(lambda: "WELCOME" not in ed.screen and "NORMAL" in ed.screen)
        ed.send(" i", frame=False)
        ed.sees("Inline assist")
        ed.send(prompt + "\r", frame=False)
        ed.wait(lambda: (home / "provider.pending").exists())
        capture(None, label="Preparing inline result", moving=True)
        if route == "cancel":
            capture("\x03")
            (home / "release").touch()
            capture(None)
        else:
            if route in ("history", "tabs"):
                capture("H", label="Waiting for an answer", moving=True)
            else:
                capture(ESC, label="Working ·", moving=True)
            (home / "release").touch()
            capture(None, label="Inline edit ready")
            for key in ROUTES[route]:
                if key == "card":
                    y = next(y for y, line in ed.lines.items() if "Space H" in line and y < ed.rows)
                    key = click(16, y)
                elif key == "notice":
                    key = click(ed.lines[ed.rows].index("demo.txt") + 2, ed.rows)
                capture(key)
        assert "NORMAL" in ed.screen and "Enter review" not in ed.screen, (scope, route, ed.screen)
        expected = SOURCE
        if route == "move":
            expected = "red\nblue\nthird\n" if scope == "wider" else "Edited\nsecond\nthird\n"
        ed.send(":w verified.txt\r", frame=False)
        target = home / "verified.txt"
        ed.wait(lambda: target.exists() and "written" in ed.lines.get(ed.rows, ""))
        assert target.read_bytes() == expected.encode(), (scope, route, target.read_bytes())
        messages = (home / "provider.events").read_text().splitlines()
        assert sum(json.loads(row).get("method") == "turn/start" for row in messages) == 1
    return frames


def reopening(binary, reference, home, early, history):
    """Use the same two events in opposite orders, with default auto-apply."""
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    with first_launch(binary, reference, home=home, options=options, name="demo.txt",
                      content=SOURCE, prepare=pause) as (ed, _):
        ed.send("q")
        ed.wait(lambda: "WELCOME" not in ed.screen and "NORMAL" in ed.screen)
        ed.send(" ireplace the color line\r", frame=False)
        ed.wait(lambda: (home / "provider.pending").exists())
        ed.sees("Preparing inline result")
        ed.send(ESC, frame=False)
        ed.sees("Working ·")
        if not early:
            (home / "release").touch()
            ed.sees("Inline edit ready")
        if history:
            ed.send(" H", frame=False)
            ed.sees("Inline history")
            ed.send("\r", frame=False)
        else:
            ed.send(click(16, 2), frame=False)
        if early:
            ed.sees("Preparing inline result")
            (home / "release").touch()
        auto = reference and early
        ed.sees("Applied to buffer (unsaved)" if auto else "Result ready · not applied")
        assert ("[+]" in ed.screen) == auto, ed.screen
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Inline assist ·" not in ed.screen)
        ed.send(":w reopened.txt\r", frame=False)
        copy = home / "reopened.txt"
        ed.wait(lambda: copy.exists() and "written" in ed.lines.get(ed.rows, ""))
        assert copy.read_bytes() == (b"Edited\nsecond\nthird\n" if auto else SOURCE.encode()), ed.screen
        assert (home / "demo.txt").read_bytes() == SOURCE.encode()
        events = (home / "provider.events").read_text().splitlines()
        assert sum(json.loads(row).get("method") == "turn/start" for row in events) == 1
        return copy.read_bytes()


def compare_timing(red):
    differences = []
    for early in (False, True):
        for history in (False, True):
            with tempfile.TemporaryDirectory(prefix="rkjob", dir="/tmp") as folder:
                base = Path(folder).resolve()
                old = reopening(red, True, base / "old", early, history)
                new = reopening(BINARY, False, base / "new", early, history)
                if old != new:
                    differences.append((early, history))
    assert differences == [(True, False), (True, True)], differences
    print("Four reopening orders, two matching and two independently checked writes per editor.")


def compare(red, cases):
    total = 0
    for name in cases:
        with tempfile.TemporaryDirectory(prefix="rkjob", suffix="xx", dir="/tmp") as folder:
            root = Path(folder).resolve() / "work"
            old = trial(red, True, root, *CASES[name])
            root.rename(root.with_name("reference"))
            new = trial(BINARY, False, root, *CASES[name])
            for i, (ref, port) in enumerate(zip(old, new, strict=True)):
                assert ref == port, (name, i, difference(ref, port))
                total += 1
    print(f"{len(cases)} background histories, {total} styled screens and {len(cases)} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--timing", action="store_true")
    args = parser.parse_args()
    if args.timing:
        compare_timing(args.red.resolve())
    else:
        compare(args.red.resolve(), args.cases or CASES)
