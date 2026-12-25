"""Inspect the position belonging to each cursor event across a mapped switch."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, settle, with_plugin
from mapped_files import CASES as FILES, ESC, F6, TARGET

PLUGIN = """
local red = require("red")
local moves = red.array()
red.on("cursor:moved", function(_, event)
    local info = red.snapshot.info()
    local viewport = red.snapshot.viewport()
    local windows = red.snapshot.windows()
    local sample = {
        event = event, column = info.cx, line = info.cy + info.vtop,
        cursor = viewport.cursor, file = viewport.file,
    }
    for _, b in ipairs(info.buffers) do
        if b.active then
            sample.active = b.name
            sample.byte = b.column
        end
    end
    for _, w in ipairs(windows.windows) do
        if w.active then
            sample.window = w.window_id
            sample.index = w.buffer_index
        end
    end
    table.insert(moves, sample)
end)
red.command {name="ShowTrace",run=function(ctx)
    ctx.storage.set("history", moves)
    ctx.ui.message("Stored "..#moves)
end}
"""

CASES = {
    name + suffix: (name, bool(suffix))
    for name in ("current", "vertical", "horizontal", "position-3-2",
                 "location-current-utf-16-3", "location-vertical-utf-16-3")
    for suffix in ("", "-burst")
}


PANES = {
    "cycle": "\x17w",
    "left": "\x17h",
    "close": "\x17c",
    "ex-close": ":close\r",
    "next": ":bn\r",
    "alternate": ":b#\r",
}
CASES.update({key: ("", False) for key in PANES})


def run(exe, reference, root, case):
    name, burst = CASES[case]

    def setup(work, _config):
        (work / "dest.txt").write_text(TARGET)

    options = ["completion.auto_trigger=false"]
    if name:
        options.append("keys.insert.F6=" + FILES[name][0])
    with with_plugin(exe, reference, root, PLUGIN, setup=setup, options=options) as (ed, stored):
        if case in PANES:
            ed.send(":vs dest.txt\r", frame=False)
            ed.sees("target file")
            ed.send("l" + PANES[case], frame=False)
            ed.wait(lambda: (ed.cursor is not None and ed.cursor[0] < ed.cols // 2) or
                    ed.lines.get(1, "").count("untouched") == 2)
        else:
            if burst:
                ed.send("iπ" + F6, frame=False)
            else:
                ed.send("iπ", frame=False)
                ed.sees("πuntouched")
                settle(ed, 0.15)
                ed.send(F6, frame=False)
            ed.sees("target file")
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
        ed.send(":ShowTrace\r", frame=False)
        ed.sees("Stored ")
        moves = stored("history")
        assert (root / "work/dest.txt").read_text() == TARGET
        for move in moves:
            event = move["event"]
            assert event["window_id"] == move["window"]
            assert event["buffer_index"] == move["index"]
            assert (event["x"], event["y"]) == (move["column"], move["line"])
            assert event["lsp_character"] == move["cursor"]["lsp_character"]
        first = moves[0]
        if case in PANES:
            causes = [move["event"]["cause"] for move in moves]
            assert causes[:3] == ["SplitVerticalWithFile", "Command", "MoveRight"], (case, causes)
            assert moves[2]["active"].endswith("dest.txt")
            assert moves[-1]["active"].endswith("sample.txt")
        else:
            assert first["event"]["cause"] == "InsertCharAtCursorPos", (case, first)
            assert first["active"].endswith("sample.txt") and first["byte"] == len("π".encode())
            assert moves[-1]["active"].endswith("dest.txt")
        return moves


def compare(red, names):
    count = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-move-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "live"
            before = run(red, True, root, name)
            root.rename(root.with_name("reference"))
            after = run(BINARY, False, root, name)
            assert len(before) == len(after), (
                name, [m["event"]["cause"] for m in before], [m["event"]["cause"] for m in after],
            )
            for a, b in zip(before, after, strict=True):
                assert a == b, (name, a, b)
                count += 1
    print(f"{len(names)} file switches, {count} events with three cursor snapshots each.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
