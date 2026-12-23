"""Check which file receives an edit after a command in a macro or mapping."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, first_launch
from git_dashboard import settle
from terminal_views import capture, difference, grid, styled_cells

SOURCE = b"[first](other.md)\nsecond\nthird\n"
OTHER = b"target\nkeep\n"
F6 = "\x1b[17~"
QUIT = "The following buffers have unwritten changes"
MISSING = "Cannot open linked file"
NO_PANE = "! no window below"
CASES = {
    "link": ("gx", MISSING),
    "split": ("<C-w>x", MISSING),
    "buffer": (":b 88<CR>", "No buffer matching"),
    "pane": ("<C-w>j", NO_PANE),
    "mapped-pane": ('"MoveWindowDown"', NO_PANE),
    "quit": (":q<CR>", QUIT),
    "mapped-link": ('"FollowLink"', MISSING),
    "mapped-split": ('"FollowLinkInSplit"', MISSING),
    "mapped-quit": ("{Quit=false}", QUIT),
}


def run(exe, reference, home, name, found):
    command, message = CASES[name]
    mapped = name.startswith("mapped-")
    options = ["key_hints.enabled=false", "formatting.on_save=false", "markdown_link_split_focus=target"]
    keys = ["iX", "\x1b"] if message == QUIT else []
    if message == NO_PANE and found:
        keys.extend([":split other.md\r", "\x17k"])
    if mapped:
        options.append(f'keys.normal.F6=[{command},"DeleteCurrentLine"]')
        keys.append(F6)
    else:
        keys.extend([f":register a {command}dd\r", "@a"])
    with first_launch(exe, reference, name="from.md", content=SOURCE.decode(), home=home, options=options) as (ed, _):
        source = home / "from.md"
        other = home / "other.md"
        if found:
            other.write_bytes(OTHER)
        views = capture(ed, keys, lambda v: (*grid(v), styled_cells(v)))
        guarded = not reference and not found
        if guarded:
            assert message in ed.lines[ed.rows], (name, ed.screen)

        # A failed quit starts with an earlier, unrelated edit. Check its
        # own undo step independently of any deletion the macro performed.
        before = b"X" + SOURCE if message == QUIT else SOURCE
        if found:
            expected = [b"keep\n", OTHER]
        elif guarded:
            expected = [before, SOURCE]
        else:
            expected = [b"second\nthird\n", before]
            if before != SOURCE:
                expected.append(SOURCE)
        path = other if found else source
        results = []
        for i, data in enumerate(expected):
            if i:
                ed.send("u", frame=False)
                settle(ed, .15)
            ed.send(":w!\r", frame=False)
            ed.saved(path)
            results.append(path.read_bytes())
            assert results[-1] == data, (name, i, results[-1], data)
            if found:
                assert source.read_bytes() == SOURCE
            else:
                assert not other.exists()
        return views, results


def compare(red, names, strict):
    checked = guarded = matches = fails = 0
    for name in names:
        variants = (False, True) if CASES[name][1] in (MISSING, NO_PANE) else (False,)
        for found in variants:
            with tempfile.TemporaryDirectory(prefix="rk-m-", dir="/tmp") as tmp:
                home = Path(tmp).resolve() / "work"
                old, before = run(red, True, home, name, found)
                home.rename(home.with_name("red"))
                new, after = run(BINARY, False, home, name, found)
                checked += len(after)
                for i, (a, b) in enumerate(zip(old, new, strict=True)):
                    if not found and not strict and i == len(old)-1:
                        assert before[0] != after[0] and before[-1] == after[-1]
                        guarded += 1
                    elif reason := difference(a, b):
                        print(name, "present" if found else "absent", i, reason)
                        fails += 1
                    else:
                        matches += 1
    print(f"{matches} matched screens, {guarded} guarded commands, {checked} file checks, {fails} differences.")
    if fails:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require editing to continue after a refusal")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
