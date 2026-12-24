"""Submit a configured Lua command at the first frame and after registration."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, Editor, OFFLINE

PLUGIN = """
local red = require("red")
local ready = false
local count = 0
red.on("editor:ready", function()
    ready = true
    red.storage.set("registered", true)
end)
local function show(ctx, args)
    count = count + 1
    red.storage.set("result", {count=count, ready=ready, word=args and args.word or "-"})
    ctx.ui.message("Receipt "..count)
end
red.command {name="ShowReceipt", run=show}
red.command {name="WithWord", args={word="string"}, run=show}
"""
CASES = {
    "early": ["ShowReceipt"],
    "ready": ["ShowReceipt"],
    "twice": ["ShowReceipt", "ShowReceipt"],
    "typed": ["WithWord word=海"],
    "unknown": ["UnknownReceipt"],
    "bad-args": ["ShowReceipt invalid"],
    "helix": ["ShowReceipt"],
}


def run(exe, reference, case):
    with tempfile.TemporaryDirectory(prefix="rk-register-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        cfg = home / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(mode=0o700, parents=True)
        prefs = cfg / "preferences.json"
        prefs.write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        plugin = cfg / "observe.lua"
        plugin.write_text(PLUGIN)
        (cfg / "config.toml").write_text(f"[plugins]\nobserve={json.dumps(str(plugin))}\n")
        doc = home / "sample.txt"
        doc.write_bytes(b"first\nsecond\n")
        flags = [*OFFLINE, "editing_model=helix"] if case == "helix" else OFFLINE
        args = [arg for flag in flags for arg in ("-c", flag)]
        ed = Editor(home, [*args, doc.name], fresh=True, binary=exe)

        def get(key):
            try:
                if reference:
                    return json.loads(prefs.read_bytes())["plugin_storage"]["observe:" + key]
                path = home / f"state/red-k1/plugin-observe.{key}.json"
                return json.loads(path.read_bytes())
            except (KeyError, FileNotFoundError, ValueError):
                return None

        try:
            ed.sees("sample.txt")
            if case == "ready":
                ed.wait(lambda: get("registered") is True)
            rejected = case in ("unknown", "bad-args")
            replies = []
            for n, command in enumerate(CASES[case], 1):
                ed.send(":" + command + "\r", frame=False)
                if rejected:
                    ed.sees("unknown command")
                else:
                    ed.wait(lambda: (get("result") or {}).get("count") == n)
                    ed.sees("Receipt")
                    replies.append(get("result"))
                    word = "海" if case == "typed" else "-"
                    assert replies[-1] == dict(count=n, ready=True, word=word), replies
            ed.wait(lambda: get("registered") is True)
            ed.quit()
            assert get("result") == (None if rejected else replies[-1])
            history = json.loads(prefs.read_bytes())["command_history"]
            assert history == [CASES[case][0], "qa!"], history
            assert doc.read_bytes() == b"first\nsecond\n"
            return replies, history
        finally:
            ed.close()


def compare(red, cases):
    replies = 0
    for case in cases:
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        assert actual == expected, (case, expected, actual)
        replies += len(actual[0])
    print(f"Matched startup histories = {len(cases)}. Matched command receipts = {replies}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
