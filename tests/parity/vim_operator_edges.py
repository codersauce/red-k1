"""Compare Vim motion failures and successful edits in isolated protocol v5 sessions."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, SAVE, Case, trial

FLAGS = ("clipboard.enabled=false", "completion.auto_trigger=false")
CASES = {}


def add(name, source, steps, expected):
    assert name not in CASES
    CASES[name] = Case((*steps, "\x1b"), expected, source, flags=FLAGS)


# Each triple gives the expected delete, change and uppercase results.
# None means there is no next row in that direction.
for label, text, prefix, up, down in (
    ("first", "abc\ndef\n", "l", None, ("", "\n", "ABC\nDEF\n")),
    ("last", "abc\ndef\n", "Gl", ("", "\n", "ABC\nDEF\n"), ("abc", "abc\n\n", "abc\nDEF\n")),
    ("only", "abc", "l", None, None),
    ("terminated", "abc\n", "l", None, ("", "\n", "ABC\n")),
    ("blank", "\n", "", None, ("", "\n", "\n")),
    ("middle", "abc\ndef\nghi", "jl", ("ghi", "\nghi", "ABC\nDEF\nghi"),
     ("abc", "abc\n", "abc\nDEF\nGHI")),
):
    for direction, results, motions in (("down", down, ("j", "2j", "<Down>")),
                                       ("up", up, ("k", "2k", "<Up>"))):
        for i, op in enumerate(("d", "c", "gU")):
            for j, motion in enumerate(motions):
                add(f"{label}-{direction}-{op}-{j}", text, (prefix, op, motion),
                    text if results is None else results[i])

for action in ("d", "c", "y"):
    for label, key in (("left", "h"), ("backspace", "<BS>"), ("start", "0"), ("first", "^"),
                       ("word", "b"), ("bad", "Z"), ("bad-object", "iZ"), ("missing-object", "i("),
                       ("repeat", "n"), ("reverse", "N"), ("unset", "'Z"), ("bar", "|")):
        add(f"blocked-{action}-{label}", "word\n", (action, key), "word\n")

for kind, forward, backward in (("sentence", ")", "("), ("paragraph", "}", "{")):
    for op in ("d", "c", "y"):
        add(f"blocked-{op}-{kind}", "one.\nTwo!\n", (op, backward), "one.\nTwo!\n")
    for op in ("d", "c"):
        add(f"trailing-{op}-{kind}", "one two\nmore\n", ("w", op, forward), "one ")
        add(f"counted-{op}-{kind}", "one.\nTwo!\n", (op, "2", forward), "")
        add(f"final-{op}-{kind}", "end", ("$", op, forward), "en")

for name, source, steps, saved in (
    ("space", "á🌊b", ("d2 ",), "b"),
    ("backspace", "á🌊b", ("l", "d", "<BS>"), "🌊b"),
    ("change-space", "á🌊b", ("c2 ", "X"), "Xb"),
    ("yank-space", "á🌊b", ("y2 ", "P"), "á🌊á🌊b"),
    ("change-back", "abc\ndef", ("jcb", "X"), "X\ndef"),
    ("delete-back", "one two\nthree", ("jdb",), "one \nthree"),
    ("delete-indented", "  one\nthree", ("jdB",), "three"),
    ("yank-back", "abc\ndef", ("jyb", "P"), "abc\nabc\ndef"),
    ("blank-right", "a\n\nb", ("jcl", "X"), "a\nX\nb"),
    ("missing-char", "abc", ("d;",), "abc"),
    ("missing-reverse", "abc", ("c,",), "abc"),
    ("empty", "", ("dw",), ""),
):
    add(name, source, steps, saved)


# A change counts word ends, including the one beneath the cursor.
# A blank row can stop w but cannot end a word for cw.
for ending, nl in (("lf", "\n"), ("crlf", "\r\n")):
    for gap, rows in (("single", nl), ("twice", nl * 2), ("spaces", " \t" + nl)):
        for label, initial, start, before in (("first", "first", "", ""), ("end", "first", "4l", "firs"),
                                               ("one", "λ", "", ""), ("mark", "é", "", "")):
            source = initial + nl + rows + "\tsecond third"
            for move in ("w", "W"):
                for pattern, tail in (("c2", " third"), ("2c", " third"), ("c3", "")):
                    add(f"change-end-{ending}-{gap}-{label}-{pattern}{move}", source,
                        (start + pattern + move, "X"), before + "X" + tail)


# Exercise the portable Rust examples through the configured editor too.
# Its status, selection colors, actual saves and undo history are observable.
CURSORS = {}
for source, histories in json.loads(Path(__file__).with_name("source_actions.json").read_bytes()).items():
    path, function = source.split(":")
    if path != "tests/editing.rs" or not function.startswith(("vim_parity_", "vim_operator_motions_")):
        continue
    for number, example in enumerate(histories, 1):
        name = f"source-{function}-{number}"
        actions = example["keys"]
        assert all(key == "<Esc>" or len(key) == 1 for key in actions)
        keys = "".join("\x1b" if key == "<Esc>" else key for key in actions)
        final = {k: v for step, fields in example["checks"] if step == len(actions) for k, v in fields.items()}
        CASES[name] = Case((keys,), final["text"], example["initial"], flags=FLAGS)
        if "x" in final:
            CURSORS[name] = [4 + final["x"], final["y"]]

# These two upstream tests use line_end_delete_key_config. The ordinary
# keymap can bind D to diagnostics, so confine the change to these runs.
LINE_END = (*FLAGS, "keys.normal.D={DeleteToLineEnd=1}")
for original, keys, saved in (
    ("one two\nthree four\nfive", "w2D", "one \nfive"),
    ("one two\nthree four\nfive", "w2CX\x1b", "one X\nfive"),
    ("  one two\nnext", "SX\x1b", "  X\nnext"),
    ("one two", "w2sX\x1b", "one Xo"),
    ("one two", "wX", "onetwo"),
    ("one two", "wY$p", "one twotwo"),
    ("abc", "xp", "bac"),
    ("abc", "xuU", "bc"),
    ("one two\nthree four", "wCX\x1bjw.", "one X\nthree X"),
    ("one two\nthree four", "wDjw.", "one \nthree "),
):
    CASES["shortcut-" + keys.replace("\x1b", "-esc-")] = Case((keys,), saved, original, flags=LINE_END)

# Check the intermediate file after one undo, then undo to the original.
INTERMEDIATE = {
    "d}.": "\ntwo\n\nthree",
    "das.": "Two! Three? End",
    "xp": "bc",
    "wCX\x1bjw.": "one X\nthree four",
    "wDjw.": "one \nthree four",
}


def compare(red, names):
    total = checks = 0
    for name in names:
        case = CASES[name]
        expected = [case.saved.encode(), case.original.encode()]
        if len(case.steps) == 1 and case.steps[0] in INTERMEDIATE:
            expected.insert(1, INTERMEDIATE[case.steps[0]].encode())
            case = replace(case, steps=(*case.steps, SAVE, "u"))
        original, events, stored = trial(red, True, name, case)
        frames, effects, saves = trial(BINARY, False, name, case)
        assert not events and not effects, name
        assert saves == stored == expected, (name, stored, saves, expected)
        checks += len(saves)
        if name in CURSORS:
            assert original[len(case.steps[0])][1] == CURSORS[name], name
        for i, (a, b) in enumerate(zip(original, frames, strict=True)):
            assert a == b, (name, i, a[1], b[1], a[0][-1][0].strip(), b[0][-1][0].strip())
            total += 1
    print(f"{len(names)} operator histories, {total} styled frames and {checks} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
