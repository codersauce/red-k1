"""Check the events sent to an ordinary Lua subscriber by a mapped string picker."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, settle, with_plugin
from mapped_pickers import action

PLUGIN = r'''local red = require("red")
local events = red.array()
for _, event in ipairs({"changed","query","selected","cancelled","action"}) do
    red.on("picker:"..event..":823", function(ctx, value)
        events[#events+1] = {event, value or "(empty)"}
    end)
end
red.command {name="PickerTrace", run=function(ctx)
    ctx.storage.set("seen", events)
    ctx.ui.message("Recorded "..#events)
end}'''

OPEN, ESC, NEXT, ENTER = "\x1b[24~", "\x1b", "\x0e", "\r"
PLAIN, LIVE = action(), action(True)
SPECIAL = action(items='["xa","x\\ta","x\\na"]')
COMPACT = action(True, opts='initial_selection="beta",presentation="compact"')
ALPHA = ["selected", "alpha"]
CANCEL = ["cancelled", None]
CASES = {
    "select": (PLAIN, [OPEN, ENTER], [ALPHA]),
    "move": (PLAIN, [OPEN, NEXT, ENTER], [["selected", "beta"]]),
    "filter": (PLAIN, [OPEN, NEXT, "al", ENTER], [ALPHA]),
    "escape": (PLAIN, [OPEN, ESC], []),
    "live-filter": (LIVE, [OPEN, NEXT, "a", "l", ENTER],
                    [["changed", "beta"], ["changed", "alpha"], ALPHA]),
    "no-match": (LIVE, [OPEN, "z", ENTER, ESC], [CANCEL]),
    "clear": (LIVE, [OPEN, "z", "\x7f", ESC], [["changed", "alpha"], CANCEL]),
    "compact": (COMPACT, [OPEN, NEXT, ESC], [["changed", "gamma"], CANCEL]),
    "picked": ('{Picked=["beta",823]}', [OPEN], [["selected", "beta"]]),
    "recall": (PLAIN, [OPEN, "ga", ENTER, OPEN, "\x1b[104;5u", ENTER],
               [["selected", "gamma"], ["selected", "gamma"]]),
    "plain": (SPECIAL, [OPEN, ENTER], [["selected", "xa"]]),
    "tab": (SPECIAL, [OPEN, NEXT, ENTER], [["selected", "x\ta"]]),
    "newline": (SPECIAL, [OPEN, NEXT, NEXT, ENTER], [["selected", "x\na"]]),
}


def run(exe, reference, home, name):
    binding, steps, expected = CASES[name]
    options = ("keys.normal.F12=" + binding, "completion.auto_trigger=false")
    with with_plugin(exe, reference, home, PLUGIN, options=options) as (ed, read):
        for step in steps:
            ed.send(step, frame=False)
            if step == OPEN and name != "picked":
                ed.sees("Pick mine")
                if binding == SPECIAL:
                    labels = [line.split("│")[1].strip().removeprefix("› ")
                              for line in ed.screen.splitlines() if line.count("│") == 2]
                    visible = ["xa"] * 3 if reference else ["xa", '"x\\ta"', '"x\\na"']
                    assert labels[:3] == visible, (name, labels)
            elif step in (ESC, ENTER) and not (name == "no-match" and step == ENTER):
                ed.wait(lambda: "Pick mine" not in ed.screen)
            else:
                settle(ed, 0.13)
        ed.send(":PickerTrace\r", frame=False)
        ed.sees("Recorded")
        events = read("seen")
        assert events == expected, (name, events, expected)
        cfg = home / ("config/red" if reference else "config/red-k1")
        prefs = json.loads((cfg / "preferences.json").read_bytes())
        history = prefs.get("picker_history", {}).get("picker:823", [])
        assert history == {"recall": ["ga"], "live-filter": ["al"], "filter": ["al"]}.get(name, []), (name, history)
        return events, history


def compare(red, names):
    count = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-events-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            expected = run(red, True, root / "rust", name)
            assert run(BINARY, False, root / "k1", name) == expected, name
            count += len(expected[0])
    print(f"{len(names)} picker histories and {count} subscriber events per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
