"""Command-line bindings across the editor, panels, workspaces, queries and drafts."""

import argparse
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, difference, frame, settle, with_plugin
from panel_selection import ESC, PLUGIN
from terminal_views import resize_grid, saved_grid, send_step
from tree_panel import PLUGIN as TREE

ROOM = """
red.command {name="Room",run=function()
    red.ui.open_workspace("alias-jobs", {title="Jobs"})
    red.ui.update_workspace("alias-jobs", {
        header={{text="Alias check"}},
        rows={{id="1",selectable=true,segments={{text="One"}}},
              {id="2",selectable=true,segments={{text="Two"}}}},
        detail={{{text="Read me"}}}
    })
end}
red.command {name="ReadReplies",run=function()
    red.ui.create_text_panel("replies", {title="Answers",side="left",width=42})
    red.ui.update_text_panel("replies", {{id="1",kind="agent",text="one; two; three"}})
    red.ui.focus_panel("replies")
end}
"""
TEXT = "one; two; three\nsecond\nthird green\n"
ENTER = '{EnterMode="Command"}'
MAP = '";"=' + ENTER + '\n"!"=' + ENTER
F6 = "\x1b[17~"
DRAFT = "keep; this; draft"


class Case(NamedTuple):
    surface: str
    keys: tuple
    command_at: tuple
    mapping: str = MAP
    helix: bool = False


CASES = {
    "file": Case("file", (";", "x", ESC), (0, 1)),
    "insert": Case("file", ("i", ";", "!", ESC), ()),
    "file-find": Case("file", ("f", ";", ";", ESC), (2,)),
    "file-visual": Case("file", ("v", "j", ";", ESC), (2,)),
    "file-lines": Case("file", ("V", "j", ";", ESC), (2,)),
    "file-block": Case("file", ("\x16", "j", ";", ESC), (2,)),
    "range-char": Case("file", ("v", "j", ";", "s/e/E/g\r"), (2,)),
    "range-line": Case("file", ("V", "j", ";", "s/e/E/g\r"), (2,)),
    "range-block": Case("file", ("\x16", "j", ";", "s/e/E/g\r"), (2,)),
    "reader-override": Case("reader", ("v", ";"), (), MAP + '\n[keys.visual]\n";"="Refresh"'),
    "reader-fold": Case("reader", (";", ESC), (0,), '";"=[3,[' + ENTER + ',' + ENTER + ']]'),
    "reader-target": Case("reader", ("t", "!", "!", ESC), (2,)),
    "reader-jump": Case("reader", ("[", ";", ";", ESC), (2,)),
    "reader-letters": Case("reader", ("f", "x", ESC), (0, 1), '"f"=' + ENTER),
    "reader-function": Case("reader", (F6, "x", ESC), (0, 1), '"F6"=' + ENTER),
    "row-typing": Case("row", ("/", "j", "j", ESC, "j", ESC), (4,), '"j"=' + ENTER),
    "room-j": Case("room", ("j", ESC), (0,), '"j"=' + ENTER),
    "room-space": Case("room", (" ", ESC), (0,), '"Space"=' + ENTER),
    "composer-space": Case("composer", (" ", ESC, " ", ESC), (2,), '" "=' + ENTER),
    "composer-count": Case("composer", (ESC, "2", ";"), ()),
    "composer-mode": Case("composer", (ESC, "f", ":", ":", ESC), (3,)),
    "composer-repeat": Case("composer", (ESC, "0", "f", ";", ";"), (), ""),
    "row": Case("row", (";", "x", ESC, "!", ESC), (0, 1, 3)),
    "row-j": Case("row", ("j", ESC), (0,), '"j"=' + ENTER),
    "row-off": Case("row", (":",), (), '":"=[]'),
    "row-search": Case("row", ("/", ";", "!", ESC), ()),
    "reader": Case("reader", (";", ";", ESC), (0, 1)),
    "reader-off": Case("reader", (":",), (), '":"=[]'),
    "reader-space": Case("reader", (" ", ESC), (0,), '" "=' + ENTER),
    "reader-repeat": Case("reader", (";", ESC), (0,), '";"=[2,' + ENTER + ']'),
    "reader-list": Case("reader", (";", ESC), (0,), '";"=[' + ENTER + ',' + ENTER + ']'),
    "reader-zero": Case("reader", (";",), (), '";"=[0,' + ENTER + ']'),
    "reader-mixed": Case("reader", (";",), (), '";"=[' + ENTER + ',"Refresh"]'),
    "reader-find": Case("reader", ("f", ";", ";", ESC), (2,)),
    "reader-default": Case("reader", ("f", ";", ";"), (), ""),
    "reader-colon": Case("reader", ("f", ":", ":"), (2,)),
    "reader-search": Case("reader", ("/", ";", "\r", "n", ";", ESC), (4,)),
    "reader-visual": Case("reader", ("v", ";", ESC), (1,)),
    "reader-lines": Case("reader", ("V", ";", ESC), (1,)),
    "reader-veto": Case("reader", ("v", ";", ":"), (), MAP + '\n[keys.visual]\n";"=[]\n":"=[]'),
    "reader-specific": Case("reader", ("V", ";", ESC), (1,), MAP + '\n[keys.visual]\n";"=[]\n[keys.visual_line]\n";"=' + ENTER),
    "helix-reader": Case("reader", (";", ESC), (0,), helix=True),
    "composer-insert": Case("composer", (";", "!"), ()),
    "composer-normal": Case("composer", (ESC, ";", ";", ESC, "A", " end"), (1, 2)),
    "composer-find": Case("composer", (ESC, "0", "f", ";", ";", ESC), (4,)),
    "composer-replace": Case("composer", (ESC, "0", "r", ";", ";", ESC), (4,)),
    "composer-delete": Case("composer", (ESC, "0", "d", ";"), ()),
    "composer-visual": Case("composer", (ESC, "0", "v", "l", ";", ESC), (4,)),
    "room": Case("room", (";", "x", ESC, "!", ESC), (0, 1, 3)),
    "room-filter": Case("room", ("/", ";", ESC, ";", ESC), (3,)),
    "room-pending": Case("room", ("g", ";"), ()),
    "room-off": Case("room", (":",), (), '":"=[]'),
}


def run(exe, rust, home, name):
    surface, keys, expected, mapping, helix = CASES[name]
    options = ["completion.auto_trigger=false"]
    if helix:
        options.append("editing_model=helix")
    plugin = TREE.replace("MODE", '"title"') if surface == "row" else PLUGIN + ROOM
    commands = {"row": "OpenObjects", "reader": "ReadReplies", "room": "Room", "composer": "PanelCompose"}
    settings = "[keys.normal]\n" + mapping + "\n"
    direct = '":"=[]' in mapping.split("[keys.visual]")[0]
    if direct:
        settings += 'F6={PluginCommand="' + commands[surface] + '"}\n'
    with with_plugin(exe, rust, home, plugin, settings=settings, options=options, content=TEXT) as (ed, _):
        resize_grid(ed, 132, 25)
        if surface != "file":
            ed.send(F6 if direct else f":{commands[surface]}\r", frame=False)
            ed.sees({"reader": "Answers", "row": "Second branch", "room": "Jobs", "composer": "Ask"}[surface])
            if surface == "reader":
                ed.wait(lambda: ed.cursor == (2, 3))
            elif surface == "composer":
                send_step(ed, ":PanelPrompt\r")
                ed.sees("Enter send")
                send_step(ed, DRAFT)
                ed.sees(DRAFT)
            settle(ed, .15)
        shots = [frame(ed)]
        for i, key in enumerate(keys):
            send_step(ed, key)
            if name in ("row-search", "row-typing") and i in (1, 2):
                ed.sees("/" + "".join(keys[1:i+1]))
            if key == ESC and i - 1 in expected:
                ed.wait(lambda: not ed.lines.get(ed.rows, "").startswith(":"))
            settle(ed, .14)
            snap = frame(ed)
            entered = snap[0][-1].startswith(":")
            assert entered == (i in expected), (name, i, key, snap[0][-1], snap[0][-2][:18])
            if entered:
                assert snap[1] and snap[1][1] == 25
            shots.append(snap)
        path = home / "work/sample.txt"
        assert path.read_text() == TEXT
        if name.startswith("range-"):
            assert shots[3][0][-1] == ":'<,'>"
            for expected_text in ("onE; two; thrEE\nsEcond\nthird green\n", TEXT):
                if expected_text == TEXT:
                    send_step(ed, "u")
                    ed.wait(lambda: ed.lines[1].endswith("three") and "[+]" in ed.screen)
                    shots.append(frame(ed))
                previous, count = path.read_bytes(), ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait_for_write(path, after=count, previous=previous)
                ed.saved(path)
                assert path.read_bytes() == expected_text.encode()
                shots.append(saved_grid(ed, path))
        return shots


def compare(red, names):
    count = failed = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-command-alias-") as tmp:
            home = Path(tmp).resolve() / "home"
            a = run(red, True, home, name)
            home.rename(home.with_name("reference"))
            b = run(BINARY, False, home, name)
            for i, (before, after) in enumerate(zip(a, b, strict=True)):
                count += 1
                if problem := difference(before, after):
                    failed += 1
                    print(name, i, problem)
    saves = 2 * sum(name.startswith("range-") for name in names)
    print(f"{len(names)} command-entry histories, {count - failed}/{count} matching styled screens, "
          f"{saves} saves per editor.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
