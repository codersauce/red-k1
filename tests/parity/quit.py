"""Check last-pane actions, unsaved edits and clean exits against Rust Red."""

import argparse
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, Editor, first_launch
from replay import CONFIG
from terminal_views import capture, difference, grid, styled_cells

ESC, CTRL_W = "\x1b", "\x17"
CLOSE, SPLIT, OPEN = ":close\r", ":vsplit two.txt\r", ":edit two.txt\r"
EDIT = ("iX", ESC)
NEXT = ("iY", ESC)
F6, F7 = ESC+"[17~", ESC+"[18~"
OPTIONS = ["key_hints.enabled=false", "formatting.on_save=false", "completion.auto_trigger=false",
           "keys.normal.F6=CloseWindow", "keys.normal.F7={Quit=false}"]
FIRST, SECOND = b"first\nsecond\n", b"second\n"
ORIGINAL = (FIRST, SECOND)
WRITTEN = (b"X"+FIRST, b"Y"+SECOND)
ACTIVE = (FIRST, b"Y"+SECOND)

# Failed quits must leave both panes and the original focus intact.
GRIDS = {
    "single": (CLOSE, "l", "j", CTRL_W+"c", CTRL_W+"q", F6, ":close!\r"),
    "clean": (SPLIT, CLOSE, ":b#\r", ":vsplit\r", CTRL_W+"q", ":split\r", F6),
    "modified": (*EDIT, ":q\r", ":quit\r", ":qa\r", ":quitall\r", F7, "u"),
    "shared": (":vsplit\r", *EDIT, ":q\r", CTRL_W+"w", ":quit\r", CLOSE, "u"),
    "source": (*EDIT, SPLIT, ":q\r", ":quit\r", ":qall\r", CTRL_W+"w", "u", CLOSE),
    "hidden": (*EDIT, OPEN, ":q\r", ":quitall\r", ":b#\r", "u"),
    "both": (*EDIT, SPLIT, *NEXT, ":q\r", ":qa\r", F7, ":buffers\r", "u", CTRL_W+"w", "u"),
    "write-other": (*EDIT, SPLIT, *NEXT, ":wq\r", CTRL_W+"w", "u"),
    "exit-clean": (*EDIT, SPLIT, ":x\r", ":xit\r", ":exit\r", ":x!\r", CTRL_W+"w", "u"),
    "exit-dirty": (*EDIT, SPLIT, *NEXT, ":xit\r", CTRL_W+"w", "u"),
    "exit-force": (*EDIT, SPLIT, *NEXT, ":x!\r", CTRL_W+"w", "u"),
}
for label, action in (("close", CLOSE), ("bang", ":close!\r"), ("action", F6), ("key", CTRL_W+"c")):
    GRIDS["hide-"+label] = (SPLIT, *EDIT, action, ":q\r", ":b#\r", "u")


def history(exe, reference, home, name):
    with first_launch(exe, reference, name="one.txt", content=FIRST.decode(), home=home, options=OPTIONS) as (ed, _):
        (home / "two.txt").write_bytes(SECOND)
        frames = capture(ed, GRIDS[name], lambda view: (*grid(view), styled_cells(view)))
        expected = ACTIVE if name in ("write-other", "exit-dirty", "exit-force") else ORIGINAL
        assert contents(home) == expected, (name, contents(home))
        return frames


class Exit(NamedTuple):
    steps: tuple
    command: str
    saved: tuple
    guard: str = ""


EXITS = {
    "close-all": Exit((":vsplit\r",), ":q\r", ORIGINAL),
    "quit": Exit((SPLIT,), ":quit\r", ORIGINAL),
    "mapped-quit": Exit((SPLIT,), F7, ORIGINAL),
    "quit-bang": Exit((SPLIT, *NEXT), ":q!\r", ORIGINAL),
    "write-quit": Exit((SPLIT, *NEXT), ":wq\r", ACTIVE),
    "write-force": Exit((SPLIT, *NEXT), ":wq!\r", ACTIVE),
    "xit": Exit((SPLIT, *NEXT), ":x\r", ACTIVE),
    "exit": Exit((SPLIT,), ":exit\r", ORIGINAL),
    "force-xit": Exit((SPLIT, *NEXT), ":xit!\r", ACTIVE),
    "save-all": Exit((*EDIT, SPLIT, *NEXT), ":wqa\r", WRITTEN),
    "discard-all": Exit((*EDIT, SPLIT, *NEXT), ":qa!\r", ORIGINAL),
}
for label, action in (("split", SPLIT), ("hidden", OPEN)):
    EXITS["guard-write-"+label] = Exit((*EDIT, action, *NEXT), ":wq!\r", ACTIVE, "unwritten changes")
    EXITS["guard-quit-"+label] = Exit((*EDIT, action, *NEXT), ":q!\r", ORIGINAL, "Other buffers have unsaved")

CASES = {**GRIDS, **EXITS}


def contents(home):
    return tuple((home / name).read_bytes() for name in ("one.txt", "two.txt"))


def standalone(exe, reference, home, name):
    # Standalone exits check the editor's status directly. A session client
    # can observe a broken pipe after the owner has already quit.
    case = EXITS[name]
    cfg = home / "config" / ("red" if reference else "red-k1")
    cfg.mkdir(parents=True)
    (cfg / "config.toml").write_text(CONFIG)
    (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
    (home / "one.txt").write_bytes(FIRST)
    (home / "two.txt").write_bytes(SECOND)
    args = ["-c", "key_hints.enabled=false", "-c", "keys.normal.F7={Quit=false}", "one.txt"]
    env = {"XDG_DATA_HOME": str(home / "data"), "XDG_CACHE_HOME": str(home / "cache")}
    ed = Editor(home, args, env, fresh=True, binary=exe)
    try:
        ed.wait(lambda: b"\x1b[?u" in ed.raw or b"NORMAL" in ed.raw, timeout=8)
        if b"\x1b[?u" in ed.raw:
            ed.send(b"\x1b[?1;2c", frame=False)
        ed.sees("NORMAL")
        ed.pump_for(.1)
        for step in case.steps:
            ed.raw = b""
            ed.send(step)
            ed.pump_for(.09)
            if step.startswith(":vsplit"):
                ed.wait(lambda: b"[2/2]" in ed.raw)
        if reference or not case.guard:
            ed.quit(case.command)
            saved = contents(home)
            assert saved == case.saved, (name, saved)
            return saved, ()
        ed.send(case.command, frame=False)
        ed.sees(case.guard)
        saved = contents(home)
        assert saved == case.saved, (name, saved)
        # Recover the actual edits through the editor, including a hidden
        # file. A notice alone cannot prove that its bytes were retained.
        ed.quit(":wqa\r")
        recovered = contents(home)
        assert recovered == WRITTEN, (name, recovered)
        return saved, recovered
    finally:
        ed.close()


def compare(red, names, strict):
    grids = exits = guards = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-q-", dir="/tmp") as tmp:
            # Use the same absolute paths in every unwritten-buffer notice.
            home = Path(tmp).resolve() / "here"
            run = history if name in GRIDS else standalone
            old = run(red, True, home, name)
            home.rename(home.with_name("before"))
            new = run(BINARY, False, home, name)
            if name in GRIDS:
                for i, (a, b) in enumerate(zip(old, new, strict=True)):
                    if reason := difference(a, b):
                        print(name, i, repr(GRIDS[name][i]), reason)
                        failures += 1
                    else:
                        grids += 1
            elif old == new:
                exits += 1
            elif EXITS[name].guard and old == (new[0], ()) and new[1] == WRITTEN and not strict:
                guards += 1
            else:
                failures += 1
                print(name, old, new)
    print(f"{grids} matched screens, {exits} matching exits, {guards} protected quits, {failures} differences.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require discarding unsaved edits in other documents")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
