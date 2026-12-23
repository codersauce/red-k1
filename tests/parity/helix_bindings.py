"""Check that Vim user bindings do not intercept Helix input or save files."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_views import ESC, WIN, painted
from mapped_files import F6
from mapped_selection import ACTIONS
from terminal_views import capture, difference
from welcome import BINARY, first_launch


TEXT = "abc def\nabc other\nlast\n"
CASES = {}
for kind, action in {**ACTIONS, "write": "ForceSave", "undo": "Undo",
                     "line": "DeleteCurrentLine", "move": "MoveRight"}.items():
    for mode, start in (("normal", []), ("insert", ["iX"]), ("visual", ["vl"])):
        sequence = ["iZ", ESC, "jl", *start, F6]
        if mode == "insert":
            sequence.append("Y")
        sequence.extend((ESC, "i!", ESC, "u", "U"))
        CASES[f"{mode}-{kind}"] = (f'keys.{mode}.F6="{action}"', sequence)

CASES.update({
    "counted": ('keys.normal.l="DeleteCharAtCursorPos"', ["2", "l", "i!", ESC]),
    "motion": ('keys.normal.j="DeleteWord"', ["l", "j", "i!", ESC]),
    "selection": ('keys.visual.l="Delete"', ["v", "l", "cZ", ESC]),
    "insert-key": ('keys.insert.q="DeleteCurrentLine"', ["li", "q", "Z", ESC]),
    "insert-left": ('keys.insert.Left="InsertNewLine"', ["liZ", ESC + "[D", "Y", ESC]),
    "nested": ('keys.normal.g.g="DeleteCurrentLine"', ["j", "g", "g", "i!", ESC]),
    "prefix": ('keys.normal."Ctrl-w".v="DeleteWord"', [WIN, "v", "i!", ESC, WIN, "o"]),
    "prefix-select": ('keys.normal."Ctrl-w".s="DeleteWord"', ["vl", WIN, "s", ESC, WIN, "o"]),
    "space": ('keys.normal." ".v="DeleteCurrentLine"', [" ", "v", ESC]),
    "native": ('keys.normal."Ctrl-w"="DeleteCurrentLine"', [WIN, "s", WIN, "o"]),
    "replace": ('keys.normal.j="DeleteWord"', ["r", "j", "l", "r", "j", "u"]),
    "macro": ('keys.normal.l="DeleteCurrentLine"', ["Q", "l", "Q", "q", ESC]),
})

# The next movement extends a selection only when the window command
# preserves Select mode. Check the actual delete and its undo as well.
for direction, prefix in (("row", "s"), ("column", "v")):
    for label, enter in (("forward", "vl"), ("reverse", "llvh"), ("many", "Cvj")):
        CASES[f"{direction}-{label}"] = (
            f'keys.normal."Ctrl-w".{prefix}="Delete"', [enter, WIN, prefix, "l", "d", "u", ESC, WIN, "o"])
    across = "k" if prefix == "s" else "h"
    for label, command in (("move", across), ("cycle", "w"), ("only", "o"), ("close", "q"),
                           ("rotate", "t"), ("swap", across.upper()), ("edge", "e" + across)):
        CASES[f"{direction}-{label}"] = (
            'keys.normal.F6="Delete"', [WIN + prefix, "jvl", WIN, command, "l", "d", "u", ESC, WIN, "o"])
    CASES[f"{direction}-new"] = (
        'keys.normal.F6="Delete"', ["vl", WIN + "n", prefix, ESC, WIN + "q", "j", "d", "u"])
CASES["no-comments"] = ('keys.normal." ".x="Paste"', [" v", ESC, " x", ESC])
CASES["native-count"] = ('keys.normal."Ctrl-w".t="Delete"', ["2", WIN, "s", WIN + "t", WIN + "o"])
CASES["mode-confirm"] = ('keys.insert.Enter="Delete"', ["li", "\r", "X", ESC, "u"])
CASES["remove"] = ('keys.insert.Backspace="InsertNewLine"', ["li", "\x7f", "X", ESC, "u"])
CASES["printable-copy"] = ('keys.normal.u="Yank"', ["ia", ESC, "u", "U", "u"])


SECOND = "xyz delta\nthere\n"
OTHER_TARGETS = set()
for label, move in (
    ("next", "gn"), ("previous", "gp"), ("alternate", "ga"), ("modified", "gm"),
    ("back", "\x0f"), ("forward", "\x0f\t"), ("first-buffer", ":buffer 1\r"),
    ("command-next", ":bnext\r"), ("command-previous", ":bprevious\r"),
    ("edit", ":edit demo.txt\r"), ("split", ":split\r"), ("split-open", ":vsplit demo.txt\r"),
):
    name = "document-" + label
    CASES[name] = ('keys.normal.F6="Delete"', [":edit right.txt\r", "vl", move, "l", "d", "u", ESC])
    if label in ("modified", "forward", "split"):
        OTHER_TARGETS.add(name)
for key in ("gn", "gp", "ga", "gm"):
    CASES["single-" + key] = ('keys.normal.F6="ForceSave"', ["vl", key, "l", "d", "u", ESC])
for command in ("h", "w", "q"):
    CASES["pair-" + command] = (
        'keys.normal.F6="Delete"', [WIN + "v", ":edit right.txt\r", "vl", WIN + command, "l", "d", "u", ESC])
for side, move in (("right", "l"), ("left", "h")):
    CASES["alternate-" + side] = (
        'keys.normal.F6="Delete"', [WIN + "v", "jvl", WIN + "h", "j", WIN + move, "l", "d", "u", ESC])


def prepare(root, _):
    (root / "demo.txt").write_text(TEXT)
    (root / "right.txt").write_text(SECOND)


def run(binary, reference, name):
    binding, keys = CASES[name]
    opts = ["editing_model=helix", "key_hints.enabled=false", "completion.auto_trigger=false",
            "clipboard.enabled=false", "formatting.on_save=false", binding]
    with first_launch(binary, reference, options=opts, name="sentinel", startup_args=["demo.txt"],
                      prepare=prepare) as (ed, config):
        paths = [config.parents[1] / file for file in ("demo.txt", "right.txt")]
        target = paths[int(name in OTHER_TARGETS)]
        writes = []

        def save():
            ed.send(":w!\r")
            ed.saved(target)
            writes.append(tuple(p.read_bytes() for p in paths))

        steps = iter(keys)
        initial = tuple(p.read_bytes() for p in paths)

        def snapshot(owner):
            step = next(steps)
            frame = painted(owner, prompts=True)
            # A Vim ForceSave binding must never write a Helix draft.
            prior = writes[-1] if writes else initial
            assert tuple(p.read_bytes() for p in paths) == prior, (name, step, owner.screen)
            if step == "d":
                save()
            return frame

        frames = capture(ed, keys, snapshot)
        save()
        return frames, writes


def compare(red, names):
    matched = saves = failed = 0
    for name in names:
        controls, files = run(red, True, name)
        frames, actual = run(BINARY, False, name)
        for i, (left, right) in enumerate(zip(controls, frames, strict=True)):
            diff = difference(left, right)
            if diff:
                print(name, i, diff)
                failed += 1
            else:
                matched += 1
        if files != actual:
            print(name, "file", files, actual)
            failed += 1
        else:
            saves += len(files)
    print(f"{len(names)} histories, {matched} styled screens, {saves} saves, {failed} differences.")
    return failed == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES):
        raise SystemExit(1)
