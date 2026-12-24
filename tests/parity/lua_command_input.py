"""Send a command and its following input before the Lua worker finishes."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, difference, frame, settle, with_plugin
from panel_selection import ORIGINAL, ESC, OUT
from terminal_views import resize_grid

PLUGIN = r'''
local red = require("red")
red.command {
    name = "ShowReplies",
    run = function()
        red.ui.create_text_panel("results", {
            side = "left", width = 42, title = "Notes",
            header_actions = {{id = "first", key = "Alt-u", label = "First"}}
        })
        red.ui.update_text_panel("results", {
            {id = "a", kind = "user", text = "Question one"},
            {id = "b", kind = "user", text = "Question two"}
        })
        red.ui.focus_panel("results")
    end,
}

local function report(ctx, message)
    ctx.storage.set("reply", message)
    ctx.ui.message(message)
end
red.command {name="ObserveNoop", run=function(ctx)
    local source = ctx.buffers.text()
    ctx.storage.set("stamp", source.text)
    ctx.ui.message("done")
end}
red.command {name="ObservePopup", run=function(ctx)
    ctx.ui.picker {
        title="Choose",
        items={{id="a",label="alpha"},{id="b",label="beta"}},
        selected=function(item) report(ctx, "chosen " .. item.id) end
    }
end}
red.command {name="ObservePrompt", run=function(ctx)
    ctx.ui.open_composer("Review", "", red.array(), {
        submitted=function(text) report(ctx, "input " .. text) end,
        cancelled=function() report(ctx, "cancelled") end
    })
end}
red.command {name="ObserveField", run=function(ctx)
    ctx.ui.open_input("Which entry?", "", {
        submitted=function(text) report(ctx, "entry " .. text) end
    })
end}
red.command {name="OtherTarget", run=function(ctx)
    ctx.buffers.open_name("other.txt")
end}
red.command {name="ObserveBackground",run=function(ctx)
    ctx.ui.create_text_panel("inactive", {side="left",width=42,title="Log"})
    ctx.ui.update_text_panel("inactive", {{id="log",kind="text",text="ordinary output"}})
end}

red.command {
    name = "BrokenReader",
    run = function(ctx)
        ctx.ui.create_text_panel("notes", {title="Starting", side="left", width=42})
        ctx.ui.update_text_panel("notes", {{id="row", kind="text", text="Waiting"}})
        error("Could not focus reader", 0)
    end
}
'''

CASES = {
    "burst": ("ShowReplies", "x"),
    "title": ("ShowReplies", "x"),
    "ready": ("ShowReplies", "x"),
    "query": ("ShowReplies", "/Question\rn"),
    "paste": ("ShowReplies", "/\x1b[200~Question\x1b[201~\rn"),
    "repeat": ("ObserveNoop", ":ShowReplies\r/Question\rn"),
    "unchanged": ("ObserveNoop", "x"),
    "type": ("ObserveNoop", "ihello"),
    "log": ("ObserveBackground", "x"),
    "picker": ("ObservePopup", "be"),
    "prompt": ("ObservePrompt", "hello"),
    "choose": ("ObservePopup", "be\r"),
    "send": ("ObservePrompt", "hello\r"),
    "cancel": ("ObservePrompt", "hello\x03"),
    "input": ("ObserveField", "choice\r"),
    "broken": ("BrokenReader", "x"),
    "switched": ("OtherTarget", "x"),
    "dismissed": ("ObserveField", "result\rx"),
    "after-menu": ("ObservePopup", "be\rx"),
    "after-cancel": ("ObservePrompt", "hello\x03x"),
}
FRESH = {
    "switched": "another", "dismissed": "entry result",
    "after-menu": "chosen b", "after-cancel": "cancelled",
}
PROTECTED = {"broken", *FRESH}
CASES.update({f"fresh-{name}": CASES[name] for name in FRESH})
REPLIES = {
    "choose": "chosen b", "input": "entry choice", "send": "input hello", "cancel": "cancelled",
    "dismissed": "entry result", "after-menu": "chosen b", "after-cancel": "cancelled",
}
OTHER = "another\n"


def trial(exe, rust, home, name):
    fresh = name.startswith("fresh-")
    name = name.removeprefix("fresh-")
    command, keys = CASES[name]
    file = home / "work/sample.txt"

    def setup(work, cfg):
        (work / "other.txt").write_text(OTHER)

    files = ["sample.txt", "other.txt"] if name == "switched" else None
    with with_plugin(exe, rust, home, PLUGIN, content=ORIGINAL, files=files, setup=setup) as (ed, read):
        resize_grid(ed, 132, 25)
        invocation = f":{command}\r"
        if name in ("title", "ready"):
            ed.send(invocation, frame=False)
            if name == "title":
                ed.sees("First")
            else:
                ed.wait(lambda: ed.cursor == (4, 5))
            ed.send(keys, frame=False)
        elif fresh:
            assert keys.endswith("x")
            ed.send(invocation + keys[:-1], frame=False)
            ed.sees(FRESH[name])
            assert "[+]" not in ed.screen
            ed.send("x", frame=False)
            ed.sees("[+]")
        else:
            ed.send(invocation + keys, frame=False)
        if name == "broken":
            ed.sees("Could not focus reader")
        elif name == "switched":
            ed.sees("other.txt")
            ed.sees("nother" if rust or fresh else "another")
        elif name in REPLIES:
            assert read("reply") == REPLIES[name]
        elif name == "picker":
            ed.sees("/ be")
        elif name == "prompt":
            ed.sees("Review")
            ed.sees("hello")
        elif name in ("log", "unchanged", "type"):
            ed.sees("[+]")
        elif name in ("query", "paste", "repeat"):
            ed.wait(lambda: "n/N · 2/2" in ed.lines.get(1, "") and ed.cursor == (4, 10))
        else:
            ed.wait(lambda: "First" in ed.screen and ed.cursor == (4, 5))
        settle(ed, .18)
        shot = frame(ed)
        if name in ("query", "paste", "repeat", "burst", "ready", "title"):
            ed.send(OUT, frame=False)
            ed.wait(lambda: ed.cursor == (48, 1))
        elif name in ("picker", "prompt", "type"):
            ed.send("\x03" if name == "prompt" else ESC, frame=False)
            ed.wait(lambda: " NORMAL " in ed.screen and "Review" not in ed.screen and "Choose" not in ed.screen)
        changed = fresh or name in ("log", "unchanged", "type") or (name in PROTECTED and rust)
        assert ("[+]" in ed.screen) == changed, (name, ed.screen)
        assert file.read_text() == ORIGINAL
        other = home / "work/other.txt"
        assert other.read_text() == OTHER
        original = ORIGINAL
        if name == "switched":
            file = other
            original = OTHER
        expected = "hello" + original if name == "type" else original[1:] if changed else original
        badge = "[1 needs attention · :messages]" if name == "broken" else ""
        for undo, value in enumerate((expected, original)):
            if undo:
                ed.send("u", frame=False)
                ed.wait(lambda: not ed.lines.get(ed.rows, "").startswith("✓ "))
            previous, count = file.read_bytes(), ed.frames
            ed.send(":w!\r", frame=False)
            if value.encode() != previous:
                ed.wait_for_write(file, after=count, previous=previous)
            ed.saved(file, badge=badge)
            assert file.read_bytes() == value.encode(), (name, file.read_bytes(), value)
        assert (home / "work/sample.txt").read_text() == ORIGINAL
        assert other.read_text() == OTHER
        return shot


def compare(red, cases, strict):
    protected = 0
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-open-order-") as tmp:
            home = Path(tmp).resolve() / "home"
            a = trial(red, True, home, name)
            home.rename(home.with_name("original"))
            b = trial(BINARY, False, home, name)
            if name in PROTECTED and not strict:
                sample = "another" if name == "switched" else "one"
                assert a[0][0] == "  1 " + sample[1:] and b[0][0] == "  1 " + sample
                assert a[1:3] == b[1:3] == ((5, 1), None)
                assert "[+]" in a[0][-2] and "[+]" not in b[0][-2]
                protected += 1
            else:
                assert not (diff := difference(a, b)), (name, diff)
    print(f"{len(cases)} Lua commands, {len(cases)-protected} matching screens, "
          f"{protected} protected inputs, {2*len(cases)} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
