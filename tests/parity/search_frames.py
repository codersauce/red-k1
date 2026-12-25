"""Compare the first render for each request without waiting for a later plugin redraw."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

TEXT = "foo bar foo bar"
HISTORIES = {
    "clear": ("w*0rZ", "Zoo bar foo bar"),
    "repeat": ("w*nrZ", "foo Zar foo bar"),
    "opposite": ("w*NrZ", "foo Zar foo bar"),
    "next": ("w*0\x0en\x1bnrZ", "foo bar foo Zar"),
    "back": ("w*0\x0en\x1bNrZ", "foo Zar foo bar"),
    "prompt": ("/bar\r0\x0en\x1bnrZ", "foo bar foo Zar"),
    "two": ("w*0\x0e\x0e\x1bnrZ", "foo bar foo Zar"),
    "insert": ("/bar\riX\x1b", "foo Xbar foo bar"),
    "new-search": ("/bar\rl/foo\rrZ", "foo bar Zoo bar"),
    "earlier": ("w#0rX", "Xoo bar foo bar"),
    "replace": ("/bar\rnNrX", "foo Xar foo bar"),
    "hidden": ("/bar\r:noh\rnNrZ", "foo Zar foo bar"),
    "remapped": ("w*znrZ", "foo bar foo bZr"),
    "word": ("*0nrZ", "foo bar Zoo bar"),
    "find": ("/bar\rfrrZ", "foo baZ foo bar"),
    "blocked": ("/bar\rjrZ", "foo Zar foo bar"),
    "toggle": ("w*~", "foo bar foo Bar"),
    "wait-delete": ("/bar\rdl", "foo ar foo bar"),
}

FLAGS = ("clipboard.enabled=false", "completion.enabled=false")
DISABLED = 'disabled_plugins=["git","session_restore","barbecue","fidget","inlay_hints","indent_guides","cool_search"]'
CASES = {f"{mode}-{name}": (mode, name) for mode in ("stock", "off", "custom") for name in HISTORIES}



# A clear from the preceding viewport change can overtake the next
# action in Red. Only its first reply may differ. Keep the same cursor
# and verify the next edit and its undo against the original run.
REPEATS = ("2n", "3n", "2N", "3N")
NOTICES = ("u", ";", ",", "%", "g%", ".")
for key in (*REPEATS, *NOTICES):
    HISTORIES[key] = ("/bar\r" + key + "lrZ", "foo bar foo bZr" if key.startswith("3") else "foo bZr foo bar")
    CASES["startup-" + key] = ("startup", key)


def check_startup(red, name, command, case, left, written):
    index = len("/bar\r" + command)
    if command in REPEATS:
        # Repeating n or N by hand must put the same colors on the hit.
        keys = "/bar\r" + int(command[0]) * command[1] + "lrZ"
        control = Case((keys,), case.saved, TEXT, flags=case.flags)
        frames, events, files = trial(red, True, name, control)
        expected = frames[len(keys) - 3]
        # The native caret takes its color from the current hit.
        assert left[index][1] == expected[1], name
        before = left[index][2]
        after = expected[2]
        assert before | {"color": after["color"]} == after
        assert before["color"] != after["color"], name
    else:
        # Disabling just the bundled listener keeps the command's
        # message. Take only that last row, including its exact style.
        control = Case(case.steps, case.saved, TEXT, flags=(*case.flags, DISABLED))
        frames, events, files = trial(red, True, name, control)
        rows, cursor, state = left[index]
        notice = frames[index][0][-1]
        assert not rows[-1][0].strip() and notice[0].strip(), name
        expected = (*rows[:-1], notice), cursor, state
    assert not events and written == files
    left[index] = expected


def run(red, names, strict):
    total = controls = 0
    with tempfile.TemporaryDirectory(prefix="rk-highlight-") as home:
        plugin = Path(home) / "override.lua"
        plugin.write_text('local red = require("red")\nred.on("cursor:moved", function() end)\n')
        for name in names:
            mode, command = CASES[name]
            keys, expected = HISTORIES[command]
            flags = list(FLAGS)
            if command == "remapped":
                flags.append('keys.normal.z.n="MoveRight"')
            if mode == "off":
                flags.append(DISABLED)
            if mode == "custom":
                flags.append("plugins.cool_search=" + json.dumps(str(plugin)))
            case = Case((keys,), expected, TEXT, flags=flags)
            left, events, written = trial(red, True, name, case)
            right, effects, files = trial(BINARY, False, name, case)
            assert not events and not effects, name
            assert written == files == [expected.encode(), TEXT.encode()], (name, written, files)
            if mode == "startup" and not strict and left != right:
                check_startup(red, name, command, case, left, written)
                controls += 1
            for i, (old, new) in enumerate(zip(left, right, strict=True)):
                assert old == new, (name, i, old[1], new[1])
                total += 1
    print(f"{len(names)} histories, {total - controls} direct frames, {controls} controls and {len(names) * 2} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Include the original delayed clears")
    args = parser.parse_args()
    run(args.red.resolve(), args.cases or CASES, args.strict)
