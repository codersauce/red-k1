"""Check modifier delivery through each of the four owner/client pairings."""

import argparse
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, tmux_rows
from welcome import BINARY, first_launch

FILES, COMMANDS, MESSAGES = "Find Files", "Commands", "Messages · all"
SPACE = {
    3: ("Alt", "FilePicker", FILES),
    4: ("Alt-Shift", "OpenStatuslineManager", "Statusline Layout"),
    5: ("Ctrl", "CommandPalette", COMMANDS),
    6: ("Ctrl-Shift", "OpenMessages", MESSAGES),
    7: ("Ctrl-Alt", "KeyboardShortcuts", "Keyboard shortcuts"),
    8: ("Ctrl-Alt-Shift", "OpenInlineHistory", "Inline history"),
}
CASES = {
    "vim": [],
    "space": [f'keys.normal."{prefix}-Space"="{action}"' for prefix, action, _ in SPACE.values()],
    "vim-delete": [],
    "vim-insert": [],
    "helix-insert": ["editing_model=helix"],
    "custom": ['keys.normal."Ctrl-Shift-p"="OpenMessages"',
               'keys.normal."Ctrl-Shift-j"="CommandPalette"',
               'keys.normal."Alt-Shift-x"="OpenMessages"',
               'keys.normal."Ctrl-Alt-Shift-j"="OpenMessages"'],
}
ALTERNATE = "\x1b[112:80;6u"
STANDARD = "\x1b[112;6u"
ALT_X = "\x1b[120:88;4u"
# Each alternate has an unshifted Rust control and a shifted K1 control.
CONTROLS = {ALTERNATE: ("\x10", STANDARD), ALT_X: ("\x1bx", "\x1b[120;4u")}


DELETE = ("x", "X", "\x1b[88;2u", "\x1b[120:88;2u", "\x1b[120;2u", "\x1b[120;2;88u")
DELETE_CONTROLS = {(phase, stroke): ((phase, "x"), (phase, "X"))
                   for phase in ("write", "undo") for stroke in DELETE[-2:]}


def inputs(case):
    if case == "space":
        for code, (_, _, title) in SPACE.items():
            yield f"\x1b[32;{code}u", title
        return
    target = MESSAGES if case == "custom" else COMMANDS
    yield "\x10", FILES
    yield "\x1b[112;5u", FILES
    yield STANDARD, target
    yield "\x1b[80;6u", target
    yield "\x1b[27;6;112~", target
    yield ALTERNATE, target
    yield "\x1bx", COMMANDS
    if case == "custom":
        yield "\x1b[106;6u", COMMANDS
        yield "\x1b[120;4u", MESSAGES
        yield "\x1b[88;4u", MESSAGES
        yield "\x1bX", MESSAGES
        yield ALT_X, MESSAGES
        yield "\x1b[106;8u", MESSAGES
        yield "\x1b[106;8:1u", MESSAGES


def rendered(ed):
    # Rust emits state changes separately, while K1 repeats the full
    # attributes on each run. Decode the styles at each painted position.
    rows, cursor, native = grid(ed)
    cells = []
    for y, row in enumerate(rows, 1):
        # Cursor color, visibility and autowrap commands follow the row.
        body = ed.ansi_rows[y].replace(b"\x1b[2K", b"")
        raw = re.split(rb"\x1b(?!\[[0-9;]*m)", body, maxsplit=1)[0].decode()
        text, colors = next(tmux_rows(raw + "\n"))
        assert text.rstrip() == row, (y, text, row, body[:120])
        cells.extend((y, x, ch, colors[x]) for x, ch in enumerate(text))
    return rows, cursor, native, cells


SOURCE = "one\ntwo\n"
TYPING = (
    "\x1b[106;4u\x1b[74;4u\x1b[106:74;4u"   # Alt and Shift, j, J, shifted J
    "\x1b[74;6u\x1b[106:74;6u"              # Ctrl and Shift, J both ways
    "\x1b[120;8u\x1b[88;8u\x1b[120:88;8u"   # All three modifiers
    "\x1bX\x1b[112:80;6u"                   # Legacy Alt-X and Ctrl-Shift-P
)
TYPED = "jJJJJxXXXP"


def edits(ed, path, case, *, rust_pair):
    def save(expected):
        before, old = ed.frames, path.read_bytes()
        ed.send(":w!\r", frame=False)
        ed.wait_for_write(path, after=before, previous=old)
        ed.saved(path)
        assert path.read_bytes() == expected.encode(), (case, path.read_bytes())
        settle(ed, .1)

    def undo():
        ed.send("u", frame=False)
        ed.wait(lambda: "one" in ed.lines.get(1, "") and "two" in ed.lines.get(2, "")
                and TYPED not in ed.lines.get(1, ""))
        save(SOURCE)

    if case == "vim-delete":
        frames = {}
        for stroke in DELETE:
            ed.send("0l", frame=False)
            ed.sees("1:2")
            settle(ed, .08)
            current = stroke == "x" or (rust_pair and stroke in DELETE[-2:])
            line = "oe" if current else "ne"
            ed.send(stroke, frame=False)
            ed.wait(lambda: ed.lines.get(1, "").endswith(" " + line))
            save(line + "\ntwo\n")
            frames["write", stroke] = rendered(ed)
            undo()
            frames["undo", stroke] = rendered(ed)
        return frames

    ed.send("i" + TYPING + "!", frame=False)
    ed.sees(TYPED + "!one")
    frames = {"insert": rendered(ed)}
    ed.send("\x1b", frame=False)
    ed.sees("NOR")
    save(TYPED + "!" + SOURCE)
    frames["saved"] = rendered(ed)
    undo()
    frames["restored"] = rendered(ed)
    if case == "helix-insert":
        for chord in ("\x1bJ", "\x1b[74;4u", "\x1b[106:74;4u"):
            ed.send(chord, frame=False)
            ed.sees("one two")
            save("one two\n")
            frames[chord] = rendered(ed)
            undo()
            frames["undo-" + chord] = rendered(ed)
    return frames


def run(root, red, case, *, rust_owner, rust_client):
    def ready(folder):
        if not rust_owner and rust_client:
            # The two programs use different private directories. This
            # temporary client sees only the endpoint created in this trial.
            alias = folder / "config/red/run"
            alias.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            alias.symlink_to(folder / "state/red-k1/run", target_is_directory=True)
        return True

    frames = {}
    flags = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    with first_launch(red if rust_owner else BINARY, rust_owner, client=red if rust_client else BINARY,
                      owner_ready=ready, name="project/example.txt", workspace="project", content=SOURCE, home=root,
                      options=[*flags, *CASES[case]]) as (ed, _):
        ed.send("q", frame=False)
        ed.sees("NOR")
        if case.endswith("-insert") or case == "vim-delete":
            return edits(ed, root / "project/example.txt", case, rust_pair=rust_owner and rust_client)
        titles = dict(inputs(case))
        for chord, title in titles.items():
            before = ed.frames
            ed.send(chord, frame=False)
            expected = titles[CONTROLS[chord][0]] if chord in CONTROLS and rust_client else title
            ed.wait(lambda: ed.frames > before and expected in ed.screen)
            if expected == FILES:
                # The title precedes the background directory results.
                ed.wait(lambda: "Loading files" not in ed.screen and
                        any("one" in row and "│" in row for row in ed.lines.values()))
            settle(ed, .18)
            frames[chord] = rendered(ed)
            ed.send("\x1b", frame=False)
            ed.wait(lambda: expected not in ed.screen and "NORMAL" in ed.screen)
            settle(ed, .06)
    return frames


def check(left, right, aliases, name, strict, *, styled):
    assert left.keys() == right.keys()
    direct = controls = 0
    for stroke in left:
        expected = stroke
        if stroke in aliases:
            plain, shifted = aliases[stroke]
            assert left[stroke] == left[plain], (name, stroke, plain)
            assert right[stroke] == right[shifted], (name, stroke, shifted)
            controls += 1
            if not strict:
                expected = shifted
        else:
            direct += 1
        a, b = left[expected], right[stroke]
        if styled:
            assert not (diff := difference(a, b)), (name, stroke, diff[:230])
        else:
            assert a[:3] == b[:3], (name, stroke, difference(a, b))
    return direct, controls


def compare(red, names, strict):
    styles = targets = direct = controls = saves = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-mod-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "home"
            trials = {}
            for owner, client in ((True, True), (False, True), (True, False), (False, False)):
                trials[owner, client] = run(root, red, name, rust_owner=owner, rust_client=client)
                root.rename(root.with_name(f"results-{int(owner)}-{int(client)}"))
            # Compare both owners through each renderer, including their
            # styled cells. A renderer can set its default paper implicitly.
            # Only the all-Rust pairing treats Shift-x without an alternate
            # as x. The palette difference follows the terminal client.
            for client in (True, False):
                aliases = DELETE_CONTROLS if client and name == "vim-delete" else {}
                exact, separate = check(trials[True, client], trials[False, client], aliases, name, strict, styled=True)
                styles += exact
                targets += separate
            for owner in (True, False):
                aliases = DELETE_CONTROLS if owner and name == "vim-delete" else CONTROLS
                exact, separate = check(trials[owner, True], trials[owner, False], aliases, name, strict, styled=False)
                direct += exact
                controls += separate
            if name.endswith("-insert") or name == "vim-delete":
                saves += sum(stroke != "insert" for frames in trials.values() for stroke in frames)
    print(f"Profiles {len(names)}, {4 * len(names)} attachments, {styles} styled owner matches, {targets} target controls, "
          f"{direct} direct and {controls} control client views, {saves} saves across both clients and owners.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require the reference's alternate-key interpretation too.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
