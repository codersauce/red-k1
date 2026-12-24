"""Drive action bindings in the same modes and check the edit, register and redo."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from line_endings import visible_grid
from mapped_files import ESC, F6
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

SOURCE = "zero one\nabc def\nxyz\n"
MODES = {"normal": "", "insert": "iX", "visual": "vl", "visual_line": "V", "visual_block": "\x16lj"}
ACTIONS = {
    "delete": "DeleteCharAtCursorPos",
    "backspace": "DeletePreviousChar",
    "word": "DeleteWord",
    "tab": "InsertTab",
    "newline": "InsertNewLine",
    "above": "InsertLineAtCursor",
    "below": "InsertLineBelowCursor",
}
CASES = {}


def add(name, action, steps, *, mode="normal", text=SOURCE, options=()):
    CASES[name] = (ACTIONS[action], mode, text, steps, options)


for kind in ACTIONS:
    for model, enter in MODES.items():
        steps = ["j0ll"]
        if enter:
            steps.append(enter)
        steps.append(F6)
        if model == "insert" or kind in ("above", "below"):
            steps.append("Y")
        if model != "normal" or kind in ("above", "below"):
            steps.append(ESC)
        add(kind + "-" + model, kind, steps, mode=model)


# An asymmetric selection exposes any attempt to use the ordinary
# Visual-mode binding. The endpoint may precede or follow the anchor.
for kind in ("delete", "word", "backspace", "newline", "tab"):
    add("reverse-" + kind, kind, ["j04l", "vhh", F6, ESC], mode="visual")
    add("count-" + kind, kind, ["j0l", "2", F6])
    add("prefix-" + kind, kind, ["j0", F6])
    add("tail-" + kind, kind, ["j$", F6])
    add("emoji-" + kind, kind, ["j0l", F6], text="one\nπ👋é字 xyz\nlast\n")
    add("combining-" + kind, kind, ["j02l", F6], text="one\nπ👋é字 xyz\nlast\n")
    add("empty-" + kind, kind, ["j", F6], text="one\n\nlast\n")
    add("crlf-" + kind, kind, ["j", "0", F6], text="one\r\ntwo\r\nlast\r\n")
    add("insert-more-" + kind, kind, ["j0ll", "iX", F6, "Y", "Z", ESC], mode="insert")
    add("insert-start-" + kind, kind, ["ji", F6, "Y", ESC], mode="insert")
    add("insert-end-" + kind, kind, ["jA", F6, "Y", ESC], mode="insert")
    add("repeat-" + kind, kind, ["jl", F6, "j0", "."])
    add("register-" + kind, kind, ["yiw", "j0l", F6, "Gp"])
for kind in ("backspace", "tab"):
    for opt in (("softtabstop=3",), ("expandtab=false", "shiftwidth=4"),
                ("softtabstop=-1", "shiftwidth=5"), ("vartabstop=[3,5]",)):
        add(f"whitespace-{kind}-{len(CASES)}", kind, ["j03l", F6], text="test\n\t   sample\n",
            options=opt)
for kind in ("above", "below"):
    add("indent-" + kind, kind, ["j", F6, "Z", ESC], text="one\n    hello\n")
    add("open-tail-" + kind, kind, ["G", F6, "Z", ESC], text="one\ntwo")
    add("open-crlf-" + kind, kind, ["gg", F6, "X", ESC], text="one\r\ntwo\r\n")
    add("open-insert-" + kind, kind, ["j0", "iX", F6, "Y", "Z", ESC], mode="insert")
    add("open-reverse-" + kind, kind, ["j03l", "vhh", F6, "Y", ESC], mode="visual")


JOINS = {"crlf-backspace": "\r\n"}
for label, ending in (("lf", "\n"), ("crlf", "\r\n"), ("cr", "\r")):
    for mode, keys in (("normal", ["j0", F6, "x"]), ("insert", ["j0i", F6, "X", ESC]),
                       ("plain", ["j0i", "\x7f", "X", ESC])):
        case = f"join-{label}-{mode}"
        add(case, "backspace", keys, text=ending.join(["one", "two", "last", ""]),
            mode="normal" if mode == "normal" else "insert")
        if label == "crlf":
            JOINS[case] = ending

for kind in ACTIONS:
    add("insert-repeat-" + kind, kind, ["j0l", "iX", F6, "Y", ESC, "j0", "."], mode="insert")
for kind in ("delete", "backspace", "tab", "newline", "word"):
    add("select-edit-" + kind, kind, ["j04l", "vhh", F6, "d", ESC], mode="visual")
add("insert-paste-word", "word", ["j0l", "iX", F6, "\x1b[200~abc\x1b[201~", ESC], mode="insert")
add("insert-backspace-word", "word", ["j0l", "iX", F6, "\x7f", ESC], mode="insert")
add("insert-delete-word", "word", ["j0l", "iX", F6, "\x1b[3~", ESC], mode="insert")


for mode, enter in MODES.items():
    steps = ["j0l"]
    if enter:
        steps.append(enter)
    steps.append("\x1b[3~")
    if enter:
        steps.append(ESC)
    add("physical-delete-" + mode, "delete", steps, mode=mode)
    add("explicit-delete-" + mode, "delete", steps, mode=mode,
        options=[f"keys.{mode}.Delete=DeleteCharAtCursorPos"])
add("physical-delete-end", "delete", ["jA", "\x1b[3~", ESC], mode="insert")
for label, arrow in (("left", "D"), ("right", "C"), ("up", "A"), ("down", "B"), ("home", "H"), ("end", "F")):
    add("after-word-" + label, "word", ["j0l", "iX", F6, "\x1b[" + arrow, "Z", ESC], mode="insert")
add("after-word-delete", "word", ["j0l", "iX", F6, "Y", "\x1b[3~", "Z", ESC], mode="insert")
add("after-word-dot", "word", ["j0l", "iX", F6, "Y", "Z", ESC, "j0", "."], mode="insert")
for kind in ("above", "below"):
    add("count-" + kind, kind, ["j0l", "2", F6, "Z", ESC])
for kind in ("tab", "newline"):
    add("repeat-action-" + kind, kind, ["j0ll", "i", F6, ESC, "j0", "."], mode="insert")
    add("repeat-nested-" + kind, kind, ["j0ll", "i", "\x1b[18~", F6, ESC, "j0", "."],
        mode="insert", options=[f'keys.insert.F7.F6="{ACTIONS[kind]}"'])


# Printable bindings also go through Red's Vim engine. They need not
# have the same mode transitions or count semantics as a function key.
for kind, action in ACTIONS.items():
    for mode, prefix in (("normal", "j0l2"), ("visual", "j0lvh"), ("insert", "j0liX")):
        keys = [prefix, "Q"]
        if mode == "insert" or kind in ("above", "below"):
            keys.append("Y")
        if mode != "normal" or kind in ("above", "below"):
            keys.append(ESC)
        add(f"letter-{mode}-{kind}", kind, keys, mode=mode, options=[f"keys.{mode}.Q={action}"])


def visible_break(frame):
    # The following d removes this separator and the c under the cursor.
    # Only the ordinary space after ab gets the selection background.
    plain = (2, 6, " ", b"", b"216;216;222", b"16;16;20")
    marked = (2, 6, " ", b"", b"217;217;223", b"95;95;103")
    assert frame[0][1:3] == ["  2 ab", "  3 c def"] and frame[3].count(plain) == 1
    return (*frame[:3], [marked if c == plain else c for c in frame[3]])


def run(binary, reference, home, name, case, *, line_break=None, resume_at=None):
    action, mode, source, steps, settings = case
    if line_break:
        source = source.replace(line_break, "\n")
    target = home / "work.txt"
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false",
               "formatting.trim_trailing_whitespace=false", f'keys.{mode}.F6="{action}"', *settings]
    frames, saves = [], []
    with first_launch(binary, reference, home=home, name="sentinel", startup_args=[target.name],
                      prepare=lambda *_: target.write_bytes(source.encode()), options=options) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def take(key):
            if mode == "insert" and key in (F6, "Q"):
                ed.wait(lambda: "INSERT" in ed.lines.get(ed.rows - 1, ""))
            if isinstance(key, tuple):
                key, visible = key
                ed.send(key, frame=False)
                ed.sees(visible)
            else:
                ed.send(key, frame=False)
            if key == ESC:
                ed.wait(lambda: "NORMAL" in ed.lines.get(ed.rows - 1, ""))
            settle(ed, 0.16)
            frames.append((*grid(ed), styled_cells(ed)))

        for i, key in enumerate(steps):
            if i == resume_at:
                # Re-enter Insert at the same boundary before a motion
                # or forward deletion which the reference would ignore.
                position = ed.cursor
                for alt in (ESC, "a"):
                    ed.send(alt, frame=False)
                    settle(ed, 0.12)
                assert ed.cursor == position and "INSERT" in ed.lines[ed.rows - 1], name
            take(key)
        assert target.read_bytes() == source.encode(), name
        ed.wait(lambda: "NORMAL" in ed.lines.get(ed.rows - 1, ""))
        for change in ("", "u", "\x12"):
            if change:
                take(change)
            ed.send(":w!\r")
            ed.saved(target)
            saves.append(target.read_bytes())
    return frames, saves


def input_control(red, home, name, before, old):
    expected, files = before.copy(), old

    if name.startswith("join-cr-"):
        # Bare carriage returns now stay on one row. Check the raw bytes
        # through undo and redo, then use visible markers for their cells.
        original = CASES[name][2].encode()
        changed = original[1:] if name.endswith("-normal") else b"X" + original
        assert old == [changed, original, changed]
        action, mode, text, steps, settings = CASES[name]
        marked = (action, mode, text.replace("\r", "·"), steps, settings)
        rows, saved = run(red, True, home, name, marked)
        assert saved == [s.replace(b"\r", "·".encode()) for s in old]
        expected = [visible_grid(raw, row, "vim", 3) for raw, row in zip(before, rows, strict=True)]
    if name in JOINS:
        ending = JOINS[name]
        expected, control = run(red, True, home, name, CASES[name], line_break=ending)
        files = [data.replace(b"\n", ending.encode()) for data in control]
        assert expected != before, "Review join behavior if upstream changes"
        if name.startswith("join-"):
            if name.endswith("-normal"):
                direct, target = b"oneto", b"onewo"
            else:
                direct, target = b"onetXwo", b"oneXtwo"
            suffix = ending.encode() + b"last" + ending.encode()
            assert old[0] == direct + suffix and files[0] == target + suffix
    if (name.startswith("after-word-") and name != "after-word-dot") or name == "insert-delete-word":
        resume = 4 if name == "after-word-delete" else 3
        expected, files = run(red, True, home, name, CASES[name], resume_at=resume)
        assert old != files, "Recheck input after the word action"
    if name in ("reverse-newline", "select-edit-newline"):
        expected[2] = visible_break(before[2])
        if name == "select-edit-newline":
            assert old[:2] == [b"zero one\nab def\nxyz\n", b"zero one\nab\nc def\nxyz\n"]
    return expected, files


def compare(red, names, strict, cases=CASES, control=input_control):
    matched = saves = corrected = adjusted = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-bound-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            before, old = run(red, True, root / "rust", name, cases[name])
            after, new = run(BINARY, False, root / "k1", name, cases[name])
            expected, files = (before, old) if strict else control(red, root / "control", name, before, old)
            for i, (left, right) in enumerate(zip(expected, after, strict=True)):
                diff = difference(left, right)
                if diff:
                    print(name, i, diff)
                    failures += 1
                elif left != before[i]:
                    corrected += 1
                else:
                    matched += 1
            for i, (left, right) in enumerate(zip(files, new, strict=True)):
                if left != right:
                    print(name, "file", i, left, right)
                    failures += 1
                elif left != old[i]:
                    adjusted += 1
                else:
                    saves += 1
    print(f"{len(names)} actions, {matched} matching screens, {corrected} corrections, "
          f"{saves} matching saves, {adjusted} control saves, {failures} differences.")
    return failures == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
