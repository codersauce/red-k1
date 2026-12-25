"""Record the callbacks responsible for clearing search highlights in an attached editor."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from welcome import BINARY, first_launch


PLUGIN = r"""
local red = require("red")
local changes = red.array()
for _, event in ipairs({"cursor:moved", "mode:changed", "buffer:changed", "editor:resize",
                        "search:highlighted", "search:cleared"}) do
    red.on(event, function(ctx, data)
        changes[#changes + 1] = {
            event = event, cause = data.cause, from = data.from, to = data.to,
            mode = data.mode, term = data.term, source = data.source, direction = data.direction,
            size = event == "editor:resize" and data or nil
        }
        if event ~= "editor:resize" then ctx.storage.set("changes", changes) end
    end)
end
"""
# Make the attached client resize while the initial listener is registering.
STARTUP = """
red.on("editor:ready", function(ctx)
    for i = 1, %d do ctx.storage.set("warm", i) end
end)
"""
CASES = {
    "history": ["x", "G$", "u", "l"],
    "history-redo": ["x", "G$", "u", "G$", "\x12", "l"],
    "search-undo": ["x", "/one\r", "u", "l"],
    "substitute": ["j", ":%s/one/X/g\r", "u"],
    "substitute-cursor": ["G$", ":%s/one/Q/g\r", "u"],
    "substitute-visual": ["v", "j", ":s/one/W/g\r", "u", "l"],
    "substitute-lines": ["V", "j", ":", "s/one/X/gc", "\r", "a", "u"],
    "substitute-block": ["\x16", "j", ":s/one/W/g\r", "u", "l"],
    "substitute-confirm": [":%s/one/XYZ/gc\r", "n", "y", "a", "u"],
    "substitute-last": ["G$", ":%s/one/X/gc\r", "l", "u"],
    "substitute-quit": ["G$", ":%s/one/X/gc\r", "q", "x"],
    "substitute-cancel": ["G$", ":%s/one/X/gc\r", "n", "\x1b", "x"],
    "substitute-final": ["G$", ":%s/one/W/gc\r", "n", "y", "a", "u", "l"],
    "substitute-shrink": [":%s/one/t/gc\r", "n", "n", "n", "n", "l", "u"],
    "loading": ["/", "on", "\x1b", "x"],
    "early-edit": ["/", "on", "\x1b", "x"],
    "first": ["*", "x"],
    "renew": ["*", "x", "n", "x"],
    "after-motion": ["l", "*", "x"],
    "repeat": ["*", "n", "x"],
    "left": ["*", "h", "l", "x"],
    "resize": ["l", (86, 19), "*", "x"],
    "two-sizes": ["*", (82, 22), "x"],
    "repeat-resize": ["l", "*", (80, 17), "n", "x"],
    "same-point": ["*", "dd"],
    "typing": ["/", "o", "n", "e", "\r", "x"],
    "preview": ["/", "o", "n", "e", "\x07", "\r", "x"],
    "jump": ["*", "gg", "x"],
    "abort": ["/", "on", "\x1b", "x"],
    "new-line": ["j", "*", "x"],
    "operator": ["d/", "one", "\r"],
    "change": ["c/", "one", "\r", "X", "\x1b"],
    "cancel-operator": ["d/", "one", "\x1b", "x"],
    "word-then-operator": ["*", "d/", "one", "\r"],
    "typed-repeat": ["/one\r", "gg", "0", "c/", "\r", "X", "\x1b"],
    "pending-replace": ["/one\r", "r", "Z"],
    "pending-find": ["/one\r", "f", "e", "x"],
    "pending-format": ["/one\r", "gq", "\x1b", "x"],
    "pending-match": ["/one\r", "%", "x"],
    "pending-repeat": ["/one\r", ".", "x"],
    "pending-undo": ["/one\r", "u", "x"],
    "case-toggle": ["*", "0", "n", "~"],
    "manual-repeat": ["l", "/one\r", "2n", "x"],
    "explicit": ["/one\r", ":noh\r", "x"],
    "explicit-twice": ["l", "*", "0", ":noh\r", ":nohlsearch\r", "x"],
    "insert": ["*", "i", "X", "\x1b"],
}


# The client starts at 96 × 26. Equal dimensions do not cause a resize
# or leave a pending viewport motion for the next search to publish.
SAME_SIZE = ("explicit", "explicit-twice", "pending-find", "loading", "early-edit")
for source in SAME_SIZE:
    CASES["same-size-" + source] = CASES[source]


def run(exe, reference, name):
    early_edit = name.endswith("early-edit")
    count = 260 if early_edit else 48 if name.endswith("loading") else 0
    owner_size = (96, 26) if name.startswith("same-size-") else (80, 24)

    def setup(root, env):
        script = root / "observe.lua"
        script.write_text(PLUGIN + (STARTUP % count if count else ""))
        config = root / ("config/red" if reference else "config/red-k1")
        config.mkdir(parents=True, exist_ok=True)
        (config / "config.toml").write_text(f"[plugins]\nobserve={json.dumps(str(script))}\n")

    def early(saved):
        assert 1 <= saved["plugin_storage"]["observe:warm"] <= count, saved

    flags = ["key_hints.enabled=false", "completion.auto_trigger=false"]
    with first_launch(exe, reference, content="one only someone one more\none two one\n",
                      prepare=setup, expect_welcome=False, options=flags, owner_size=owner_size,
                      check_early_prefs=early) as (ed, config):
        ed.sees("NORMAL")
        if not early_edit:
            settle(ed, 0.2)
        for step in CASES[name]:
            if isinstance(step, tuple):
                ed.resize(*step)
            else:
                ed.send(step, frame=False)
            settle(ed, 0.2)
        def read():
            if reference:
                return json.loads((config / "preferences.json").read_bytes())["plugin_storage"]["observe:changes"]
            path = config.parents[1] / "state/red-k1/plugin-observe.changes.json"
            return json.loads(path.read_bytes())

        if count:
            # Trigger the edit before waiting. Finish only after the last
            # callback has persisted the complete sequence.
            def recorded():
                try:
                    events = read()
                except (KeyError, FileNotFoundError, ValueError):
                    return False
                return events and events[-1]["event"] == "buffer:changed"

            ed.wait(recorded)
            if reference:
                done = json.loads((config / "preferences.json").read_bytes())["plugin_storage"]["observe:warm"]
            else:
                done = json.loads((config.parents[1] / "state/red-k1/plugin-observe.warm.json").read_bytes())
            assert done == count, (name, done)
        return read()


def check_selected_match(old, new):
    # Ctrl-G picked column 17. Enter in Red jumps back to 13 before
    # the edit. K1 must stay at 17 and tell the plugin where x ran.
    first, chosen = {"x": 13, "y": 0}, {"x": 17, "y": 0}
    assert old[2] == {"event": "cursor:moved", "cause": "FindNext", "mode": "Search",
                      "from": first, "to": chosen}
    assert old[5] == {"event": "cursor:moved", "cause": "CommitSearch", "mode": "Normal",
                      "from": chosen, "to": first}
    assert old[6] == {"event": "buffer:changed"}
    assert old[7] == {"event": "cursor:moved", "cause": "NotifyPlugins", "mode": "Normal",
                      "from": {"x": 0, "y": 0}, "to": first}
    assert new == [*old[:5], old[6], {**old[7], "to": chosen}, *old[8:]]


def compare(red, names, strict=False):
    callbacks = failed = controlled = 0
    for name in names:
        old = run(red, True, name)
        new = run(BINARY, False, name)
        if name.startswith("same-size-"):
            assert all(event["event"] != "editor:resize" for event in old), (name, old)
        else:
            assert old[0] == {"event": "editor:resize", "size": [96, 26]}, (name, old)
        assert any(event["event"] == "buffer:changed" for event in old), (name, old)
        if name.endswith(("loading", "early-edit")):
            events = [e.get("cause", e["event"]) for e in old if e["event"] != "editor:resize"]
            assert events == ["EnterSearch", "CancelSearch", "CancelSearch", "buffer:changed"], (name, old)
        if old != new and name == "preview" and not strict:
            check_selected_match(old, new)
            controlled += 1
        elif old != new:
            print(name, "Red", old, "\nK1", new)
            failed += 1
        callbacks += len(old)
    if controlled:
        print(f"Checked {controlled} manual preview with a different commit and edit location.")
    print(f"{len(names)} searches, {callbacks} reference events, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="report the raw search preview callback sequence")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
