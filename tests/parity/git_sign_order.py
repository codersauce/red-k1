"""Release the two Git sign jobs in both orders on the same mixed file."""

import argparse
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import BASE, SOURCE, git, prepare, settle
from git_sign_colors import SignChecks, colors
from lua_host import frame
from welcome import BINARY, first_launch

WORK = SOURCE + "// new line\n"
CASES = {"staged-last": True, "worktree-last": False, "staged-last-light": True, "worktree-last-light": False}
GATE = """#!/bin/sh
case " $* " in
    *" --unified=0 "*)
        case " $* " in *" --cached "*) job=staged ;; *) job=worktree ;; esac
        if test "$job" = "$DELAYED"; then
            echo "$job" > "$HOME/.git/blocked"
            i=0
            while test ! -e "$HOME/.git/go"; do
                i=$((i+1))
                test "$i" -lt 1200 || exit 1
                sleep .01
            done
        fi
        $REAL "$@"
        status=$?
        echo "$status" > "$HOME/.git/$job-done"
        exit "$status"
        ;;
esac
exec $REAL "$@"
"""


def trial(exe, reference, home, name):
    staged_last = CASES[name]
    light = name.endswith("-light")
    palette = colors(light)
    control = home / ".git"
    path = home / "sample.rs"

    def setup(root, env):
        prepare(root, env, "one")
        git(root, env, "add", path.name)
        path.write_text(WORK)
        with (control / "info/exclude").open("a") as ignore:
            ignore.write("/demo.txt\n")
        assert not git(root, env, "remote")
        # Only the disposable editor sees this wrapper.
        command = shlex.quote(shutil.which("git", path=env["PATH"]))
        wrapper = control / "git"
        wrapper.write_text(GATE.replace("$REAL", command).replace("$DELAYED", "staged" if staged_last else "worktree"))
        wrapper.chmod(0o700)
        env["PATH"] = f'{control}:{env["PATH"]}'

    options = ["key_hints.enabled=false", "theme=red-light.json" if light else "theme=red.json"]
    with first_launch(exe, reference, home=home, options=options, prepare=setup, enable_plugins=("git",)) as (ed, _):
        def check(rows):
            settle(ed, .12)
            shot = frame(ed)
            actual = {y: (c, fg) for y, x, c, _, fg, _ in shot[3] if x == 0 and c in "+┃"}
            assert actual == rows, (name, actual, rows)
            assert path.read_bytes() == WORK.encode()
            assert git(home, ed.env, "show", ":sample.rs") == SOURCE.encode()
            assert git(home, ed.env, "show", "HEAD:sample.rs") == BASE.encode()
            return shot

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        # A real file-open event starts the two jobs without depending
        # on the periodic repository status refresh.
        ed.send(":e sample.rs\r", frame=False)
        ed.sees("sample.rs")
        try:
            ed.wait((control / "blocked").exists, timeout=10)
            if not staged_last and not reference:
                # An index result alone cannot place a staged mark in a
                # working file. It has to wait for the line mapping.
                ed.wait((control / "staged-done").exists, timeout=10)
                assert (control / "staged-done").read_text().strip() == "0"
                first = check({})
            else:
                line = 4 if staged_last else 2
                glyph = "+" if staged_last else "┃"
                ed.wait(lambda: ed.lines.get(line, "").startswith(glyph), timeout=10)
                single = ("_" if staged_last else "▁") if reference else "+"
                first = check({line: (glyph, palette[single])})
        finally:
            (control / "go").touch()
        ed.wait(lambda: ed.lines.get(2, "").startswith("┃") and ed.lines.get(4, "").startswith("+"), timeout=10)
        legacy = "▁" if staged_last else "_"
        both = check({2: ("┃", palette[legacy if reference else "change"]),
                      4: ("+", palette[legacy if reference else "+"])})
        return first, both


def compare(red, names, strict):
    marks = SignChecks(strict)
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-signs-") as tmp:
            root = Path(tmp).resolve() / "project"
            old = trial(red, True, root, name)
            root.rename(root.with_name("reference"))
            new = trial(BINARY, False, root, name)
        for step, (a, b) in enumerate(zip(old, new, strict=True)):
            moves = {2: ("┃", " ")} if step == 0 and not CASES[name] else {}
            assert not (diff := marks.check(a, b, light=name.endswith("-light"), moves=moves)), (name, diff)
    assert marks.cells == 3 * len(names)
    marks.report()
    print(f"{len(names)} job orders and themes, {2 * len(names)} working file, index and HEAD checks per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
