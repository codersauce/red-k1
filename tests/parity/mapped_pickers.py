"""Compare mapped string pickers, their return modes, saved files and undo."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import Case, Mouse, Paste, trial
from welcome import BINARY

ITEMS = '["alpha","beta","gamma","alpine"]'


def action(live=False, title="Pick mine", items=ITEMS, id=823, opts=""):
    args = f'[{json.dumps(title,ensure_ascii=False)},{items},{id}' + (',{' + opts + '}' if live else '') + ']'
    return '{' + ('OpenLivePicker' if live else 'OpenPicker') + '=' + args + '}'


F12 = "<F12>"
CASES = {}


def sample(
    name,
    query="",
    *,
    live=False,
    title="Pick mine",
    rows=ITEMS,
    id=823,
    options="",
    mode="normal",
    start="",
    tail="\x1b",
    raw=None,
):
    action_value = raw or action(live, title, rows, id, options)
    cfg = ("clipboard.enabled=false", "completion.auto_trigger=false", f"keys.{mode}.F12=" + action_value)
    seq = query if isinstance(query, tuple) else (query,)
    assert name not in CASES, name
    saved = "QXYabcdef\nsecond\n" if mode == "insert" else "Qabcdef\nsecond\n"
    undone = "Qabcdef\nsecond\n" if mode == "insert" else "abcdef\nsecond\n"
    CASES[name] = Case(("iQ\x1b", start, F12, *seq, tail), saved, "abcdef\nsecond\n", undone, flags=cfg)


for live in (False, True):
    for tag, query in [
        ("escape", ""),
        ("choose", "\r"),
        ("down", "\x0e\r"),
        ("filter", "b\r"),
        ("filter-cancel", "ga"),
        ("fast", "alp\r"),
        ("empty", "z\r"),
        ("type", "a"),
        ("miss-then-edit", "zi"),
        ("history", ("alp\r", F12, "\x1b")),
        ("paste", (Paste("alp"), "\r")),
        ("space", "a b"),
        ("unicode", "字"),
        ("digits", "3"),
        ("twice", "\x0e\x0e"),
        ("back", "a\x0e"),
        ("down-clear", "a\x0ez"),
        ("end", "\x0e" * 7),
        ("move", "\x0e\x0e\x0e"),
        ("move-filter", "\x0e\x0ev"),
    ]:
        sample(("live-" if live else "pick-") + tag, query, live=live)
for tag, opts in [
    ("select", 'initial_selection="beta"'),
    ("none", 'initial_selection="missing"'),
    ("compact", 'initial_selection="beta",presentation="compact"'),
    ("compact-missing", 'initial_selection="nope",presentation="compact"'),
    ("compact-empty", 'presentation="compact"'),
    ("explicit-default", 'presentation="default"'),
]:
    sample(tag, "\x0ea\r", live=True, options=opts)
for tag, rows in [
    ("no", "[]"),
    ("blanks", '["","a","","b"]'),
    ("dups", '["aaa","a","aaa","bb"]'),
    ("wide", '["👋 walk","résumé","é","你好"]'),
    ("path", '["src/api/kernel.rs","src/lib.rs","other-kernel.rs"]'),
    ("numbers", '["file9","file2","file1"]'),
    ("long", json.dumps(["long-label/" * 11, "short"])),
    ("many", json.dumps([f"row-{i}" for i in range(33)])),
    ("single", '["only"]'),
]:
    sample(tag + "-items", "a\r", rows=rows)
sample("negative", "\x0e", id=-5)
sample("zero", "\r", id=0)
sample("no-title", "a", title="")
sample("strange-title", "a", title="Üser 例")
sample("insert-escape", "", mode="insert", start="aX", tail="\x1bY\x1b")
sample("insert-choose", "g\r", mode="insert", start="aX", tail="Y\x1b")
for mode, key in (("visual", "v"), ("visual_line", "V"), ("visual_block", "\x16")):
    sample(mode + "-escape", "", mode=mode, start=key + "l", tail="\x1b\x1b")
    sample(mode + "-choose", "a\r", mode=mode, start=key + "l")
sample('picked', '', raw='{Picked=["alpha",823]}')

for live, style in [
    (False, ""),
    (True, 'initial_selection="gamma"'),
    (True, 'presentation="compact",initial_selection="gamma"'),
]:
    key = "normal" if not live else "compact" if "compact" in style else "initial"
    for target, desc in [
        ("beta", "b"),
        ("alpha", "alpha"),
        ("ignorecase", "B"),
        ("miss", "z"),
        ("prefix", "al"),
        ("spaces", " alp"),
        ("blank", " "),
        ("dot", "."),
        ("repeated", "\x0e\x0e"),
        ("paste-literal", (Paste("e"), "\r")),
        ("paste-line", (Paste("a\nlp"), "\r")),
        ("paste-combined", (Paste("a"), "l", "\r")),
    ]:
        q = desc if isinstance(desc, tuple) else desc + "\r"
        sample(key + "-" + target, q, live=live, options=style)
    for token in ("click", "double", "blank", "outside", "empty-query", "cancel", "filter-click"):
        x, y = (56, 6) if key == "compact" else (18, 4)
        if token == "blank":
            y += 3
        if token == "outside":
            x = 2
        click = (Mouse("Down", x, y), Mouse("Up", x, y))
        q = (("l",) if token == "filter-click" else ("z",) if token == "empty-query" else ()) + click * (
            2 if token == "double" else 1
        )
        if token == "click":
            q += ("\r",)
        sample(key + "-mouse-" + token, q, live=live, options=style)
for tag, title, data, query in [
    ("file", "Files", ["kernel", "src/kernel.rs", "k/e/r.nel", "KERNEL", "kernel.rs"], "kernel"),
    ("exact", "Symbols", ["abc", "ab", "a", "b", "a", "ABC"], "a"),
    ("similar", "Choice", ["src/lib.rs", "vendor/src/foo.rs", "lib.rs", "foo/lib.rs", "src/lib.rs"], "lib"),
    ("title", "好 🌊", ["好", "👋🏻 hello", "alpha", "好球"], "好"),
    ("wide", "全角", ["界", "小明", "章", "日 🌈"], "界"),
    ("emptyitem", "Pick", ["z", "", "c", "a"], ""),
    ("case", "Pick", ["beta", "Beta", "BETA", "beTa"], "B"),
    ("combining", "Composed", ["e\u0301", "é", "e"], "e"),
    ("huge", "Tall", ["item" + str(i) for i in range(720)], "item701"),
    ("paths", "Files", ["aa", "a/abc", "a/foo", "b/foo", "lib/foo", "foo.rs", "foo"], "fo"),
    ("dup", "Items", ["", "", "a", "a", "b"], "a"),
    ("slashes", "Items", ["a/long", "b/long", "a/long/foo", "a/long/foo.txt", "foo"], "a/f"),
    ("stripped", "Items", ["    ", "a", "b ", "b"], "b"),
    ("wide-title", "㊙" * 55, ["a", "b", "c"], "b"),
    ("with-tab", "Tile", ["x\ta", "x\tb", "y\nz"], "x"),
    ("quoted", "Picker: α", ['"alpha"', "β\\y", "😀"], "β"),
]:
    sample("filter-" + tag, query + "\r", title=title, rows=json.dumps(data, ensure_ascii=False))
for tag, curs in [
    ("normal", "steady_bar"),
    ("insert", "steady_underscore"),
    ("visual", "blinking_bar"),
    ("visual_line", "blinking_block"),
    ("visual_block", "steady_block"),
]:
    which = "pick-down" if tag == "normal" else tag + "-choose"
    CASES["appearance-" + tag] = replace(CASES[which], flags=(*CASES[which].flags, f'cursor.{tag}="{curs}"'))


def run(exe, reference, name, case):
    views, events, saves = trial(exe, reference, name, case)
    assert not events, (name, events)
    assert saves == [case.saved.encode(), case.undone.encode()], (name, saves)
    return views


def compare(red, names, strict):
    frames = separate = differences = 0
    for name in names:
        case = CASES[name]
        left = run(red, True, name, case)
        right = run(BINARY, False, name, case)
        if not strict and name == "filter-with-tab" and left != right:
            # Quote the reference labels explicitly. No control bytes should
            # disappear from the selected value or split it over multiple rows.
            rows = json.dumps([json.dumps(x) for x in ("x\ta", "x\tb", "y\nz")])
            other = replace(
                case, flags=(*case.flags[:-1], "keys.normal.F12=" + action(title="Tile", items=rows))
            )
            assert right == run(red, True, name, other)
            control = True
        else:
            control = False
        for i, (x, y) in enumerate(zip(left, right, strict=True)):
            if x == y:
                frames += 1
            elif control:
                assert i in (4, 5) and x[1:] == y[1:]
                assert x[0][:3] + x[0][6:] == y[0][:3] + y[0][6:]
                separate += 1
            else:
                print(
                    name,
                    i,
                    [j for j, (p, q) in enumerate(zip(x[0], y[0], strict=True)) if p != q],
                    x[1:],
                    y[1:],
                )
                differences += 1
    print(
        f"{len(names)} histories, {frames} direct frames, {separate} control frames, {len(names)*2} saves per editor, {differences} differences."
    )
    return differences


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument(
        "--strict", action="store_true", help="report raw differences including hidden controls"
    )
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
