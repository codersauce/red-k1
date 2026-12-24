"""Compare Syntax results, the automatic highlighter, filter input and the accepted choice."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

ESC, ENTER = "\x1b", "\r"
UP, DOWN, NEXT, PREV = ESC + "[A", ESC + "[B", "\x0e", "\x10"
PAGE, BACK, HELP = ESC + "[6~", ESC + "[5~", ESC + "OP"
OPEN, SHORT, FT = ":syntax\r", ":syn\r", ":ft\r"
DEFAULT = "fn sample() {}\nlet word = 1;\n"
WALK = [OPEN, DOWN, NEXT, UP, PREV, "s", "t", "\x7f", ESC]
SELECT = [FT, "lua", ENTER, FT, ESC, ":syntax off\r", ":syntax auto\r"]
SAVE = ":w!\r"
CUSTOM = """[languages.demo]
aliases = ["special"]
extensions = ["note"]
comment = "; %s"
indent_width = 3
[languages.demo.grammar]
builtin = "rust"
"""


def click(x, y):
    return f"{ESC}[<0;{x};{y}M{ESC}[<0;{x};{y}m"


CASES = {
    "select": SELECT,
    "short": [SHORT, "toml", ENTER, SHORT, "auto", ENTER],
    "off": [OPEN, DOWN, ENTER, OPEN, ENTER],
    "walk": WALK,
    "helix": SELECT,
    "light": WALK,
    "top": WALK,
    "wide": WALK,
    "narrow": WALK,
    "small": WALK,
    "tiny": [FT, "lua", ESC],
    "resize": [OPEN, (67, 15), DOWN, "mar", (134, 39), ESC],
    "page": [OPEN, PAGE, PAGE, BACK, "\x04", "\x15", "\x06", "\x02", ESC],
    "scroll": [OPEN] + [DOWN] * 27 + [UP, ESC],
    "wheel": [FT, ESC + "[<65;39;10M", ESC + "[<64;39;10M", ESC],
    "click": [OPEN, click(20, 9), ESC],
    "cancel": [OPEN, "rust", "\x03"],
    "no-match": [OPEN, "nosuchsyntax", ENTER, ESC],
    "fuzzy": [OPEN, "j", "s", DOWN, ENTER, OPEN, "pyt", ENTER],
    "query": [OPEN, "m", "ark", "\x15", "tsx", DOWN, ENTER],
    "unknown": [FT, "bash", ENTER, OPEN, ESC],
    "fallback": WALK,
    "modeline": SELECT,
    "two-names": [FT, ESC, ":syntax conf\r", FT, ESC, ":syntax off\r", FT, ESC, ":syntax auto\r"],
    "shebang": [SHORT, "off", ENTER, OPEN, ENTER],
    "plain": [FT, "json", ENTER, OPEN, ENTER],
    "alias": [":syntax rs\r", ":syntax JS\r", ":ft py\r", ":syn md\r", ":syntax .toml\r"],
    "invalid": [":syntax nonexistent\r", ":syntax first second\r", ":ft off\r", ":syntax unknown\r"],
    "mapped": [ESC + "[17~", "lua", ENTER, ESC + "[17~", ESC],
    "custom": [FT, "demo", ENTER, ":syntax special\r", FT, "off", ENTER, ":syntax auto\r"],
    "custom-file": [OPEN, "demo", ENTER, "gcc", SAVE, "u", SAVE],
    "comments": [OPEN, "lua", ENTER, "gcc", SAVE, "u", SAVE, FT, "auto", ENTER, "gcc", SAVE, "u", SAVE],
    "dirty": ["iZ", ESC, FT, "toml", ENTER, FT, ESC, "u", SAVE],
    "help": [OPEN, "py", HELP, ESC, ESC],
}
FILES = {
    "unknown": ("doc.unknown", "ordinary bytes\n"),
    "fallback": ("doc.unknown", "# comment\n"),
    "modeline": ("script", "# vim: set ft=rust :\nfn main() {}\n"),
    "two-names": ("main.rs", "# vim: set syn=toml:\nlet x = 1;\n"),
    "shebang": ("script", "#!/usr/bin/env python3\npass\n"),
    "plain": ("notes.txt", "hello\n"),
    "custom-file": ("doc.note", DEFAULT),
}
OPTIONS = {
    "helix": ["editing_model=helix"],
    "light": ["theme=red-light.json"],
    "top": ["picker.input_position=top"],
    "mapped": ["keys.normal.F6=OpenSyntaxPicker"],
}
DIMENSIONS = {"wide": (171, 45), "narrow": (57, 21), "small": (42, 13), "tiny": (25, 8)}


RULE = """[[filetypes.rules]]
pattern = ".*"
contents = "^# marker"
fallback_only = true
filetype = "demo"

[languages.demo]
comment = "; %s"
indent_width = 7

[languages.demo.grammar]
builtin = "conf"
"""

# Both commands edit the second line. Inspect each save and its undo,
# including the bytes selected by the comment and indentation rules.
EDIT = ["j", "gcc", SAVE, "u", SAVE, ">>", SAVE, "u", SAVE, FT, ESC]
SETTINGS = {"custom": CUSTOM, "custom-file": CUSTOM}
for name, file, text, config, command in (
    ("rust-off", "sample.rs", DEFAULT, "", "off"),
    ("rust-syn", "main.rs", "# vim: set syn=toml:\nlet x = 1;\n", "", ""),
    ("rust-ft", "main.rs", "# vim: set ft=python:\nlet x = 1;\n", "", ""),
    ("only-syn", "main.data", "# vim: set syn=toml:\nlet x = 1;\n", "", ""),
    ("content", "notes", "# marker\nfont = 'hi'\n", RULE, ""),
    ("content-off", "notes", "# marker\nfont = 'hi'\n", RULE, "off"),
    ("custom-off", "source.note", DEFAULT, CUSTOM, "off"),
    ("manual", "source.rs", DEFAULT, CUSTOM, "demo"),
    ("manual-py", "source.py", DEFAULT, CUSTOM, "demo"),
    ("manual-lua", "source.rs", DEFAULT, CUSTOM, "lua"),
    ("shebang-off", "main", "#!/usr/bin/env python\nline\n", "", "off"),
    ("hint-auto", "main.py", "#!/usr/bin/env python\n# vim:ft=rust:\n", "", "auto"),
):
    case = "edit-" + name
    FILES[case] = (file, text)
    SETTINGS[case] = config
    CASES[case] = ([f":syntax {command}\r"] if command else []) + EDIT

for label, file, text, choice in (
    ("off-rust", "main.rs", "let first = 2;\nlet next = 3;\n", ":syntax off\r"),
    ("syntax-rust", "main.rs", "# vim: set syn=toml:\nlet next = 2;\n", ""),
    ("ft-rust", "main.rs", "# vim: set ft=python:\nlet next = 2;\n", ""),
    ("manual", "main.rs", "fn f() {}\nline\n", ":syntax python\r"),
    ("off-lua", "main.lua", "print(3)\nline\n", ":syntax off\r"),
    ("switch", "main.lua", "print(3)\nline\n", ":syntax rust\r:syntax off\r"),
    ("unknown", "demo.xyz", "hello\nsnow\n", ""),
    ("syntax", "doc.unnamed", "# vim: set syn=lua:\nplain\n", ""),
    ("off-bash", "example", "#!/bin/bash\necho 1\n", ":syntax off\r"),
):
    for action, key in (("comment", "\x03"), ("indent", ">")):
        case = f"helix-{label}-{action}"
        FILES[case] = (file, text)
        OPTIONS[case] = ["editing_model=helix"]
        CASES[case] = ([choice] if choice else []) + ["j", key, SAVE, "u", SAVE]

# Exercise syntax, language-specific comment edits and undo with the same associations as the CLI.
BASH = '[languages.bash]\nextensions=["mysh"]\n'
PYTHON = '[languages.python]\nshebangs=["pyx"]\n'
for name, file, first, config in (
    ("hidden", "sample.sh", "echo foo", BASH),
    ("profile", ".zshrc", "echo foo", BASH),
    ("override", "sample.mysh", "echo foo", BASH),
    ("provider", "sample.zsh", "echo foo", BASH + '[languages.zsh.grammar]\nbuiltin="bash"\n'),
    ("shell-fallback", "sample.sh", "#!/usr/bin/env pwsh", BASH),
    ("backup", "sample.py.bak", "print(3)", '[languages.python]\nextensions=["myp"]\n'),
    ("interpreter", "runme", "#!/usr/bin/env python3.12", PYTHON),
    ("version", "runme", "#!/usr/bin/env pyx3.12", PYTHON),
    ("custom-alias", "example", "# vim: set ft=note :", '[languages.python]\naliases=["Note"]\n'),
    ("plain", "example", "# vim: set ft=pyi :", ""),
    ("no-grammar", "example.jjs", "const x = 42;", '[languages.js]\nextensions=["jjs"]\n'),
    ("renamed", "example.jsx", "let x = 2;", '[languages.jsx]\nextensions=["custom"]\n'),
):
    case = "replace-" + name
    FILES[case] = (file, first + "\nplain\n")
    SETTINGS[case] = config
    CASES[case] = [FT, ESC, "j", "gcc", SAVE, "u", SAVE, ":syntax off\r", FT, ESC, ":syntax auto\r"]

for label, file, before, added, options in (
    ("first", "script", "body\n", "O#!/usr/bin/env python3", []),
    ("last", "notes", "line one\nline two\n", "Go# vim: set ft=lua:", []),
    ("last-off", "notes", "line one\nline two\n", "Go# vim: set ft=lua:", ["filetypes.modelines=0"]),
    ("extension", "file.rs", DEFAULT, "O// vim: set ft=python:", []),
    ("syntax", "file.rs", DEFAULT, "O// vim: set syn=toml:", []),
    ("override", "file.rs", DEFAULT, "O// vim: set syn=toml:", []),
    ("long-tail", "file.rs", "fn x() {}\n" * 2200, "Go// vim: set ft=lua:", []),
    ("ignore", "test.py", "# vim: ft=rust\nline\n", "0d$", []),
):
    case = "change-" + label
    FILES[case] = (file, before)
    OPTIONS[case] = ["completion.auto_trigger=false", *options]
    start = [":syntax json\r"] if label == "override" else []
    CASES[case] = start + [added, ESC, FT, ESC, SAVE, "u", FT, ESC, SAVE]


def check_first_label(ed, text):
    # Inspect the first complete insertion even if the next redraw arrives
    # in the very same read. A late change to Lua must not hide a stale label.
    visible = []

    def observe():
        if not visible and text in ed.screen:
            visible.append(ed.lines[ed.rows - 1])

    ed.wait(lambda: bool(visible), observe=observe)
    assert " lua " in visible[0], (text, visible[0])


def run(exe, reference, home, name):
    file, content = FILES.get(name, ("example.rs", DEFAULT))
    source = home / file
    frames, saves = [], []

    def setup(root, env):
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text(SETTINGS.get(name, ""))

    opts = ["formatting.on_save=false", "key_hints.enabled=false", *OPTIONS.get(name, [])]
    with first_launch(exe, reference, name=file, content=content, options=opts,
                      prepare=setup, home=home, expect_welcome=False) as (ed, _):
        ed.sees(content.splitlines()[0])
        resize_grid(ed, *DIMENSIONS.get(name, (96, 26)))
        for step in ["", *CASES[name]]:
            if isinstance(step, tuple):
                resize_grid(ed, *step)
            elif step:
                before = ed.frames
                closing = step == ESC and "╭ Syntax " in ed.screen and HELP not in CASES[name]
                ed.send(step, frame=False)
                if step in (OPEN, SHORT, FT):
                    ed.sees("Syntax")
                elif closing:
                    ed.wait(lambda: "╭ Syntax " not in ed.screen)
                elif step.startswith((":syntax ", ":syn ", ":ft ")) and name != "invalid":
                    # A redraw of Normal mode can precede the command. Wait for
                    # the reply, then compare its value and the new highlighting.
                    ed.wait(lambda: ed.frames > before and ed.lines.get(ed.rows, "").startswith("syntax: "))
                if name == "change-long-tail" and step.startswith("Go"):
                    check_first_label(ed, step[2:])
                elif name.startswith("change-") and step.startswith(("Go", "O")):
                    # Red may draw several prefixes of this one write. Wait
                    # for the input only, without assuming its filetype.
                    ed.sees(step[2:] if step.startswith("Go") else step[1:])
                if step == SAVE:
                    ed.saved(source)
                    saves.append(source.read_bytes())
            settle(ed, 0.14)
            frames.append((*grid(ed), styled_cells(ed)))
    return frames, saves


def compare(red, cases):
    total = failures = saved = 0
    for name in cases:
        with tempfile.TemporaryDirectory(prefix="rk-syntax-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            before, expected = run(red, True, home, name)
            home.rename(home.with_name("reference"))
            after, actual = run(BINARY, False, home, name)
            assert expected == actual, (name, expected, actual)
            saved += len(actual)
            for i, (a, b) in enumerate(zip(before, after, strict=True)):
                total += 1
                if diff := difference(a, b):
                    failures += 1
                    print(name, i, repr((["", *CASES[name]])[i]), diff, flush=True)
    print(f"{total-failures}/{total} styled syntax frames, {saved} exact saves across {len(cases)} workflows.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
