"""Follow Git hunks and compare cursor history, signs, index contents and exact saves."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_sign_colors import SignChecks
from git_dashboard import BASE, ESC, SOURCE, first_sign, git, prepare, settle
from terminal_views import saved_grid
from welcome import BINARY, first_launch

MULTI = "fn main() {\n    fresh();\n" + "    bar();\n" * 9 + "    fresh();\n}\n"
CASES = {
    "multiple": ["]h", "]h", "]h", "[h", "[h", "\x0f", "\t"],
    "boundary": ["[h", ESC, "]h", "]h", ESC, "\x0f", "\t"],
    "delete": ["2l", "]h", "x", ":w!\r", "u", ":w!\r"],
    "clean": ["]h", "[h", ESC],
    "commands": [":GitHunkNext\r", ":GitHunkPrevious\r", ":GitHunkNext\r"],
    "disabled": ["]h", "[h", ESC, " hs", " hu"],
    "keys": ["j", " hs", " hu"],
    "dirty": ["j", "iUNSAVED", ESC, " hs", " hu"],
    "stage": ["j", ":GitHunkStage\r", ":GitHunkUnstage\r"],
    "empty": ["j", "]h", "[h", ESC],
    "idle": ["poll"],
}


def command_boundary(ed):
    # A second command can produce the same warning. Observe the
    # intervening command line even when one read contains both redraws.
    warning = "No more Git hunks to move to"
    cleared = warning not in ed.screen

    def observe():
        nonlocal cleared
        if warning not in ed.screen:
            cleared = True

    ed.wait(lambda: cleared and warning in ed.screen, observe=observe)


def run(exe, reference, case):
    text = MULTI if case == "multiple" else SOURCE

    def setup(root, env):
        prepare(root, env, case if case in ("empty", "clean") else "one")
        if case == "multiple":
            source = root / "sample.rs"
            source.write_text(text.replace("fresh", "old"))
            git(root, env, "add", source.name)
            git(root, env, "commit", "-qm", "Two changes")
            source.write_text(text)

    frames, index, saved = [], [], []
    with first_launch(
        exe,
        reference,
        options=["key_hints.enabled=false"],
        content=text,
        name="sample.rs",
        prepare=setup,
        enable_plugins=() if case == "disabled" else ("git",),
    ) as (ed, cfg):
        root = cfg.parents[1]
        path = root / "sample.rs"
        ed.send("q")
        ed.wait(lambda: "Take the guided tour" not in ed.screen)
        if case not in ("clean", "empty", "disabled", "idle"):
            first_sign(ed)
        expected_rows = [1, 2, 12, 12, 2, 2, 12, 2] if case == "multiple" else []
        for i, step in enumerate(["", *CASES[case]]):
            if step == "poll":
                ed.wait(lambda: ed.lines.get(2, "").startswith("~"), timeout=10)
            elif step:
                ed.send(step, frame=False)
            if step == ":w!\r":
                ed.saved(path)
                saved.append(path.read_bytes())
                ed.wait(lambda: ed.lines.get(2, "").startswith("~"))
            elif case in ("keys", "stage") and step != "j" and step:
                marker = "┃" if step in (" hs", ":GitHunkStage\r") else "~"
                ed.wait(lambda: ed.lines.get(2, "").startswith(marker))
            elif step == " hs" and case == "dirty":
                ed.sees("Git rejected the selected patch")
            # Git navigation is asynchronous. Wait for the specific reply
            # before taking a picture or sending the edit it should target.
            if expected_rows:
                ed.wait(lambda: ed.cursor and ed.cursor[1] == expected_rows[i])
                if i in (3, 5):
                    ed.sees("No more Git hunks to move to")
            elif (case, i) in (("delete", 2), ("boundary", 3), ("commands", 1), ("empty", 1)):
                ed.wait(lambda: ed.cursor == (5, 2))
            elif case == "commands" and i in (2, 3):
                command_boundary(ed)
            elif ((case == "boundary" and i in (1, 4)) or (case == "clean" and i in (1, 2))
                  or (case == "empty" and i in (2, 3))):
                ed.sees("No more Git hunks to move to")
            elif case == "dirty" and step == " hu":
                ed.sees("No Git hunk under cursor")
            if step or case != "idle":
                settle(ed, 0.4 if not step or str(step).startswith(":") else 0.24)
            index.append(git(root, ed.env, "ls-files", "--stage", "-z"))
            if case in ("keys", "stage"):
                staged = step in (" hs", ":GitHunkStage\r")
                assert git(root, ed.env, "show", ":sample.rs") == (SOURCE if staged else BASE).encode()
            else:
                assert index[-1] == index[0], (case, step)
            assert path.read_bytes() == (saved[-1] if saved else text.encode())
            frames.append(saved_grid(ed, path))
        if case == "multiple":
            assert [f[1][1] for f in frames] == expected_rows
        if case == "delete":
            assert saved == [SOURCE.replace("    fresh", "   fresh").encode(), SOURCE.encode()]
        if case == "dirty":
            assert "UNSAVED" in ed.screen
    return frames, index, saved


def compare(red, cases, strict=False):
    marks = SignChecks(strict)
    total = passed = writes = 0
    for name in cases:
        before, original, saved = run(red, True, name)
        after, index, actual = run(BINARY, False, name)
        assert original == index and saved == actual, name
        writes += len(saved)
        for i, (old, new) in enumerate(zip(before, after, strict=True)):
            total += 1
            diff = marks.check(old, new)
            if diff:
                print(f"{name} {i} {diff}")
            else:
                passed += 1
    marks.report()
    print(f"{passed}/{total} styled Git hunk frames, {total} indexes and {writes} saves matched.")
    return passed == total


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="fail on all raw differences")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
