"""Compare docked prompt recall, reverse-search previews and explicit submissions."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_views import pointer
from lua_host import BINARY, difference, frame, settle, with_plugin
from terminal_views import resize_grid, send_step

HISTORY = ["deploy staging", "other task", "deploy prod", "prepare notes\nrun tests",
           "review 東京 é", "deploy staging"]
PLUGIN = r'''
local red = require("red")
local sent = red.array()
red.command {name="Recall",run=function(ctx)
    ctx.ui.create_text_panel("draft", {
        side="left", title="Review", width=WIDTH, composer={rows=3,placeholder="Ask"}
    })
    ctx.ui.update_text_panel("draft", {{id="reply",kind="agent",text="Review changes"}})
    ctx.ui.set_text_panel_composer_history("draft", HISTORY)
    ctx.ui.focus_text_panel_composer("draft")
end}
red.on("panel:event:draft",function(ctx,event)
    if event.action=="submit" then
        table.insert(sent,event.text)
        ctx.storage.set("sent",sent)
        ctx.ui.message("Recorded "..#sent)
    end
end)
'''
UP, DOWN, RIGHT, LEFT, HOME, END = ("\x1b[" + ch for ch in "ABCDHF")
ENTER, ESC, CTRL_R, CTRL_G, UNDO = "\r", "\x1b", "\x12", "\x07", "\x1a"
BS, DELETE = "\x7f", "\x1b[3~"
DRAFT = "unsent note"
RESTORED = "unsent no!te"


def paste(text):
    return "\x1b[200~" + text + "\x1b[201~"


class Case(NamedTuple):
    keys: tuple
    marked: str = RESTORED
    text: str = DRAFT
    width: int = 58
    entries: tuple = tuple(HISTORY)


# Mark the final cursor with ! before explicitly sending to the local recorder.
CASES = {
    "up": Case((UP,), "deploy staging!"),
    "again": Case((UP, UP), "other task!"),
    "restore": Case((UP, UP, DOWN, DOWN)),
    "ctrl-restore": Case(("\x10", "\x10", "\x0e", "\x0e")),
    "no-forward": Case((DOWN,)),
    "detach": Case((UP, LEFT, "X", DOWN), "deploy staginX!g"),
    "undo": Case((UP, UNDO)),
    "scroll-first": Case((UP,) * 6, "review 東京 é!"),
    "select": Case((CTRL_R, "dep", ENTER), "deploy staging!"),
    "older": Case((CTRL_R, "dep", CTRL_R, ENTER), "deploy prod!"),
    "newer": Case((CTRL_R, "dep", UP, DOWN, ENTER), "deploy staging!"),
    "stop-at-oldest": Case((CTRL_R, "dep", UP, UP, ENTER), "deploy prod!"),
    "stop-at-latest": Case((CTRL_R, "dep", DOWN, DOWN, ENTER), "deploy staging!"),
    "empty-up": Case((CTRL_R, UP, UP, ENTER), "other task!"),
    "empty-again": Case((CTRL_R, CTRL_R, ENTER), "deploy staging!"),
    "empty-down": Case((CTRL_R, DOWN, ENTER, ESC)),
    "empty-list": Case((UP, CTRL_R, "d", ENTER, ESC), entries=()),
    "absent": Case((CTRL_R, "absent", ENTER, CTRL_G)),
    "case": Case((CTRL_R, "DEP", ENTER, ESC)),
    "edit-no-match": Case((CTRL_R, "depz", ENTER, BS, ENTER), "deploy staging!"),
    "delete": Case((CTRL_R, "dxep", HOME, RIGHT, DELETE, END, ENTER), "deploy staging!"),
    "insert": Case((CTRL_R, "dp", LEFT, "e", RIGHT, ENTER), "deploy staging!"),
    "delete-at-end": Case((CTRL_R, "prod", DELETE, ENTER), "deploy prod!"),
    "cancel": Case((CTRL_R, "oth", ESC)),
    "ctrl-g": Case((CTRL_R, "oth", CTRL_G)),
    "switch": Case((CTRL_R, "oth", "\t", "\t")),
    "line-preview": Case((CTRL_R, "run", ENTER), "prepare notes\nrun tests!"),
    "wide": Case((CTRL_R, "東京", ENTER), "review 東京 é!"),
    "cluster": Case((CTRL_R, "é", BS, "prod", ENTER), "deploy prod!"),
    "paste": Case((CTRL_R, paste("deploy\r\nstaging"), ENTER), "deploy staging!"),
    "undo-after-accept": Case((CTRL_R, "prod", ENTER, UNDO)),
    "accepted-draft": Case((CTRL_R, "prod", ENTER, UP, DOWN), "deploy prod!"),
    "narrow": Case((CTRL_R, "dep", UP, DOWN, ENTER), "deploy staging!", width=32),
    "wide-panel": Case((CTRL_R, "dep", ENTER), "deploy staging!", width=92),
    "empty-draft": Case((CTRL_R, "dep", ESC), "!", text=""),
    "multiline": Case((UP, UP, DOWN), "o!ne\ntwo", text="one\ntwo"),
    "multiline-down": Case((UP, DOWN), "one\nt!wo", text="one\ntwo"),
    "blank-row": Case((UP, DOWN), "hello\n\nw!ow", text="hello\n\nwow"),
    "paste-query": Case((CTRL_R, paste("prepare notes"), ENTER), "prepare notes\nrun tests!"),
    "restore-unicode": Case((UP, DOWN), "wave 🌊é!ab", text="wave 🌊éab"),
    "submitted": Case((ENTER, UP), DRAFT + "!"),
    "submitted-older": Case((ENTER, UP, UP), "deploy staging!"),
    "submitted-query": Case((ENTER, CTRL_R, "unsent", ENTER), DRAFT + "!"),
    "draft-click": Case((pointer(6, 20), pointer(6, 20, release=True)), "un!sent note"),
    "query-click": Case((CTRL_R, "dp", pointer(21, 20) + pointer(21, 20, release=True), "e", ENTER),
                        "deploy staging!"),
    "preview-click": Case((CTRL_R, "dep", pointer(8, 21), pointer(8, 21, release=True), "lo", ENTER),
                          "deploy staging!"),
    "query-cursor": Case((CTRL_R, "東京", LEFT, DELETE, "京", ENTER), "review 東京 é!"),
    "editor-keys": Case((CTRL_R, "dep", "\x10", "\x0e", UNDO, ENTER), "deploy staging!"),
    "normal-redo": Case((ESC, "0", "x", "u", CTRL_R, "i"), "!nsent note"),
    "wrapped": Case((UP, DOWN), "long text with many words that wrap at width !32",
                    text="long text with many words that wrap at width 32", width=32),
    "empty-query": Case((CTRL_R, "run", BS, BS, BS, ENTER, ESC)),
    "hit-after-miss": Case((CTRL_R, "z", ENTER, CTRL_R, BS, "prod", ENTER), "deploy prod!"),
    "literal": Case((CTRL_R, "^.", ENTER), "this ^. is a literal!", entries=("this ^. is a literal", "line")),
    "after-undo": Case((CTRL_R, "prod", ENTER, UNDO, UP, DOWN)),
    "discard-empty": Case((CTRL_R, UP, UP, ENTER), "last!", entries=("", "  ", "first", "first", "last")),
    "insert-shift": Case(("\x1b[13;2u",), "unsent no\n!te"),
    "insert-alt": Case(("\x1b[13;3u",), "unsent no\n!te"),
    "insert-j": Case(("\n",), "unsent no\n!te"),
    "undo-newline": Case(("\x1b[13;2u", UNDO)),
    "joined-insert": Case((ESC, "0", "iX", "\x1b[13;2u", "Z", ESC, "u", "i"), "!unsent note"),
    "insert-across": Case((LEFT, LEFT), "one!\ntwo", text="one\ntwo"),
    "back-over": Case((LEFT, BS), "one!two", text="one\ntwo"),
    "right-over": Case((LEFT, LEFT, RIGHT), "one\n!two", text="one\ntwo"),
    "move-delete": Case((ESC, "0", "x", "i"), "one\n!wo", text="one\ntwo"),
    "delete-wide": Case((BS, UNDO), "wave 🌊é!ab", text="wave 🌊éab"),
    "word-undo": Case((ESC, "0", "dw", "u", "i"), "!unsent note"),
    "ctrl-u": Case(("\x15",), "one\n!wo", text="one\ntwo"),
    "ctrl-s": Case(("\x13",)),
    "open-line": Case((ESC, "0", "o"), "unsent note\n!"),
    "append-line": Case((ESC, "$", "a"), "one\ntwo!", text="one\ntwo"),
    "paste-lines": Case((paste("A\rB\r\nC\nD"),), "unsent noA\nB\nC\nD!te"),
    "paste-undo": Case((paste("A\rB\r\nC\nD"), UNDO)),
    "click-wrap": Case((pointer(8, 21), pointer(8, 21, release=True)),
                       "long text with many words that! wrap at width 32",
                       text="long text with many words that wrap at width 32", width=32),
    "wrap-newline": Case((UP, DOWN, "\x1b[13;2u"), "long text with many words that wrap at width \n!32",
                         text="long text with many words that wrap at width 32", width=32),
    "height": Case((paste("word " * 13), UNDO)),
    "no-entries": Case((CTRL_R, "dep", CTRL_G), entries=()),
}


def run(exe, rust, home, name, *, keyboard=False):
    keys, marked, text, width, entries = CASES[name]
    missed = name == "query-click" and rust and not keyboard
    if keyboard:
        keys = (CTRL_R, "dp", LEFT, "e", ENTER)
    if missed:
        marked = RESTORED
    history = ("{" + ",".join(json.dumps(s, ensure_ascii=False) for s in entries) + "}"
               if entries else "red.array()")
    plugin = PLUGIN.replace("WIDTH", str(width)).replace("HISTORY", history)
    with with_plugin(exe, rust, home, plugin) as (ed, read):
        resize_grid(ed, 146, 25)
        ed.send(":Recall\r", frame=False)
        ed.sees("Review changes")
        ed.wait(lambda: ed.cursor == (4, 20))
        if text:
            send_step(ed, paste(text))
            ed.sees(text.splitlines()[0][:16])
            send_step(ed, LEFT * 2)
        settle(ed, .15)
        screens = [frame(ed)]
        sent = []
        for i, key in enumerate((*keys, "!", ENTER)):
            if missed and i == len(keys):
                # The click did not move the reference query cursor.
                # Check the failed match before returning to the draft.
                ed.sees("Search prompts: dpe")
                ed.sees("no match")
                assert ed.cursor == (23, 20)
                send_step(ed, ESC)
                ed.sees("Enter send")
            send_step(ed, key)
            if i == len(keys) + 1 or (i == 0 and name.startswith("submitted")):
                sent.append(marked if i else text)
                ed.sees(f"Recorded {len(sent)}")
                assert read("sent") == sent, (name, rust, sent, read("sent"))
            settle(ed, .14)
            assert f"Recorded {len(sent) + 1}" not in ed.screen, (name, i, key)
            screens.append(frame(ed))
        assert read("sent") == sent
        return screens, len(sent)


def compare(red, names, strict):
    total = failed = calls = clicks = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-history-") as d:
            home = Path(d).resolve() / "home"
            expected, count = run(red, True, home, name)
            home.rename(home.with_name("reference"))
            actual, n = run(BINARY, False, home, name)
            assert count == n
            if name == "query-click":
                clicks = sum(a != b for a, b in zip(expected, actual, strict=True))
                home.rename(home.with_name("port"))
                expected, extra = run(red, True, home, name, keyboard=True)
                assert count == extra == 1
            calls += n
            for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
                total += 1
                if diff := difference(a, b):
                    print(name, i, diff)
                    failed += 1
    print(f"{len(names)} history cases, {total - failed}/{total} matching screens, {calls} submissions per editor, "
          f"{int('query-click' in names)} extra keyboard controls, {clicks} original click differences.")
    if failed or (strict and clicks):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
