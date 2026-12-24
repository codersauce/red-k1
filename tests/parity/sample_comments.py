"""Follow the keys advertised by the sample annotation, then check the file."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import styled_cells
from welcome import BINARY, first_launch

TEXT = b"fn run() {}\nsecond\n"
F6 = "\x1b[17~"
F7 = "\x1b[18~"
# The text is randomly chosen. Reject an unrecognized card or a replacement
# that leaves the previous sample in place.
SAMPLES = (
    "Consider handling", "This is a good place", "The happy path",
    "This longer sample", "Could this be expressed",
)
KEYS = {"Space C": " C", "Space V": " V", "Space X": " X", "F6": F6, "F7": F7}
CLEAR = {
    "clear-character": ("vll", "VISUAL", (7, 1), b"fnrun() {}\nsecond\n"),
    "clear-line": ("Vj", "V-LINE", (5, 2), b"fn run() {}\necond\n"),
    "clear-reverse": ("jVk", "V-LINE", (5, 1), b"n run() {}\nsecond\n"),
    "clear-block": ("\x16jl", "V-BLOCK", (6, 2), b"fn run() {}\nscond\n"),
}
CASES = {
    "vim": ("vim", "", "line 1", "NORMAL", "1:1"),
    "character": ("vim", "vj", "lines 1–2", "NORMAL", "1:1"),
    "lines": ("vim", "Vj", "lines 1–2", "NORMAL", "1:1"),
    "reverse": ("vim", "jVk", "lines 1–2", "NORMAL", "1:1"),
    "helix": ("helix", "", "line 1", "NOR 1/1", "1:1"),
    "select": ("helix", "vj", "line 2", "SEL 1/1", "2:1"),
    "remap": ("vim", "", "line 1", "NORMAL", "1:1"),
    "no-clear": ("vim", "", "line 1", "NORMAL", "1:1"),
    "helix-vim-settings": ("helix", "", "line 1", "NOR 1/1", "1:1"),
}

CASES.update({name: CASES["vim"] for name in CLEAR})


def sample(rows):
    row, = (row for row in rows if "╭───" in row)
    prefix, = (text for text in SAMPLES if text in row)
    return prefix


def notice(scope, replace, clear):
    hint = f"sample comment · {scope} · {replace} replace"
    return hint + (f" · {clear} clear" if clear else "")


def trial(exe, reference, name):
    mode, prefix, scope, status, position = CASES[name]
    helix = mode == "helix"
    remap = name in ("remap", "no-clear", "helix-vim-settings")

    def prepare(root, env):
        folder = root / ("config/red" if reference else "config/red-k1")
        folder.mkdir(parents=True)
        data = '[keys.normal]\nF6="AddSampleInlineComment"\n'
        if name != "no-clear":
            data += 'F7="ClearInlineComments"\n'
        data += '[keys.normal." "]\nC="DeleteCurrentLine"\nX="DeleteCurrentLine"\n'
        (folder / "config.toml").write_text(data)

    replace = "Space V" if helix else "F6" if remap else "Space C"
    clear = "Space X" if helix or not remap else "F7" if name == "remap" else ""
    expected = notice(scope, replace, clear)
    shown = notice(scope, "Space C", "Space X") if reference else expected
    opts = [f"editing_model={mode}", "key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, content=TEXT.decode(), options=opts, name="main.rs",
                      prepare=prepare if remap else None, expect_welcome=not remap) as (ed, cfg):
        path = cfg.parents[1] / "main.rs"
        if not remap:
            ed.send("q", frame=False)
        ed.sees("NOR")
        saves = 0

        def save(want):
            nonlocal saves
            before = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.frames > before and "written" in ed.lines.get(ed.rows, ""))
            ed.saved(path)
            assert path.read_bytes() == want, (name, path.read_bytes())
            saves += 1

        def check():
            ed.wait(lambda: ed.lines.get(ed.rows) == shown)
            line = ed.lines[ed.rows - 1]
            assert line.startswith(f" {status} ") and line.endswith(position), (name, line)
            cells = [cell for cell in styled_cells(ed) if cell[0] == ed.rows][:len(shown)]
            assert all(c[4:6] == (b"216;216;222", b"16;16;20") for c in cells)
            return sample(ed.screen.splitlines())

        ed.send(prefix + KEYS[replace], frame=False)
        first = check()
        # Test the advertised replacement using the shown label, including
        # what it actually does to a disposable file in the reference.
        if name in ("helix", "remap"):
            label = ed.lines[ed.rows].split(" · ")[2].removesuffix(" replace")
            ed.send(KEYS[label], frame=False)
            settle(ed, 0.15)
            if shown != expected:
                save(b"/* f */n run() {}\nsecond\n" if helix else b"second\n")
                ed.send("u", frame=False)
                settle(ed, 0.15)
                save(TEXT)
            else:
                assert check() != first
        else:
            ed.send(KEYS[replace], frame=False)
            settle(ed, 0.15)
            assert check() != first
        if name in CLEAR:
            keys, selected_mode, caret, changed = CLEAR[name]
            ed.send(keys, frame=False)
            ed.sees(selected_mode)
        if clear:
            ed.send(KEYS[clear], frame=False)
            ed.wait(lambda: "╭───" not in ed.screen and "sample comment" not in ed.screen)
        if name in CLEAR:
            ed.wait(lambda: "NORMAL" in ed.screen and ed.cursor == caret)
            assert path.read_bytes() == TEXT
            ed.send("x", frame=False)
            ed.sees("[+]")
            save(changed)
            ed.send("u", frame=False)
            ed.wait(lambda: "fn run() {}" in ed.screen and "second" in ed.screen)
        if name == "select":
            ed.send("\x1b", frame=False)
            ed.sees("NOR")
        save(TEXT)
        return shown, saves


def compare(red, names, strict):
    different = saves = 0
    for name in names:
        old, attempts = trial(red, True, name)
        current, checks = trial(BINARY, False, name)
        saves += attempts + checks
        if current != old:
            different += 1
            if strict:
                print(name, old, current, sep="\n")
    print(f"{len(names)} sample annotation workflows, {different} corrected hints, {saves} checked saves across both editors.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
