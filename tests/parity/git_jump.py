"""Hold a local Git navigation diff and check exactly when a dependent edit runs."""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import BASE, ESC, SOURCE, git, prepare, settle
from git_sign_colors import SignChecks
from lua_host import frame
from welcome import BINARY, first_launch

# The signs use --no-prefix. Gate only the zero-context navigation diff.
GATE = """#!/bin/sh
case " $* " in
    *" status "*)
        if test -e "$HOME/.git/hold-status"; then
            echo "$$" > "$HOME/.git/status-pid"
            i=0
            while test ! -e "$HOME/.git/go"; do
                i=$((i+1))
                test "$i" -lt 1200 || exit 1
                sleep .01
            done
            $REAL "$@"
            result=$?
            echo "$result" > "$HOME/.git/status-finished"
            exit "$result"
        fi
        ;;
    *" --no-prefix "*) ;;
    *" diff "*"--unified=0 "*)
        if test -f "$HOME/.git/arm"; then
            echo "$$" > "$HOME/.git/pid"
            echo "$*" > "$HOME/.git/blocked"
            i=0
            while test ! -e "$HOME/.git/go"; do
                i=$((i+1))
                test "$i" -lt 1200 || exit 1
                sleep .01
            done
            if test -e "$HOME/.git/refuse"; then exit 9; fi
            $REAL "$@"
            result=$?
            echo "$result" > "$HOME/.git/finished"
            exit "$result"
        fi
        ;;
esac
exec $REAL "$@"
"""
CASES = {
    "burst": "]hx", "pause": "]h", "after": "]h", "macro": "@a", "nested": "@b",
    "previous": "[h", "boundary": "@a", "escape": "]h", "move": "]h",
    "cancel-edit": "]hx", "mapped": "\x1b[17~", "twice": "]h]hx", "command": ":GitHunkNext\rx",
}
TARGET = SOURCE.replace("    fresh", "   fresh")
CALLER = SOURCE.replace("fn main", "fnmain")
BRACE = SOURCE.replace("}", "")


def run(exe, reference, name, root):
    path = root / "sample.rs"
    gate = root / ".git"
    last = name in ("previous", "boundary")
    macro = name in ("macro", "nested", "boundary")
    editing = name not in ("move", "escape", "other-job")
    cancelled = name in ("escape", "cancel-edit", "other-job")

    def setup(home, env):
        prepare(home, env, "one")
        assert not git(home, env, "remote")
        wrapper = gate / "git"
        program = shlex.quote(shutil.which("git", path=env["PATH"]))
        wrapper.write_text(GATE.replace("$REAL", program))
        wrapper.chmod(0o700)
        env["PATH"] = f'{gate}:{env["PATH"]}'

    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false",
               'keys.normal.F6=[{PluginCommand="GitHunkNext"},"DeleteCurrentLine"]']
    with first_launch(exe, reference, home=root, prepare=setup, enable_plugins=("git",), options=options) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        ed.send(":e sample.rs\r", frame=False)
        ed.wait(lambda: ed.lines.get(2, "").startswith("~"), timeout=10)
        if macro:
            ed.send(":register a ]hx\r")
            if name == "nested":
                ed.send(":register b @a\r")
        ed.send("2j" if last else "2l", frame=False)
        ed.sees("3:1" if last else "1:3")
        settle(ed, .1)
        first = frame(ed)
        origin = (5, 3) if last else (7, 1)
        assert first[1] == origin and "[+]" not in ed.screen
        if name == "other-job":
            (gate / "hold-status").touch()
            ed.send(":GitRefresh\r", frame=False)
            ed.wait((gate / "status-pid").exists)
            other = int((gate / "status-pid").read_text())
        (gate / "arm").touch()
        try:
            keys = {"external": "]hx", "refuse": "]hx", "other-job": "]h"}
            ed.send(keys[name] if name in keys else CASES[name], frame=False)
            ed.wait((gate / "blocked").exists, timeout=8)
            if name == "refuse":
                (gate / "refuse").touch()
            if name == "external":
                path.write_bytes(b"header\n" + SOURCE.encode())
            if name == "pause" and not reference:
                ed.sees("Esc cancels")
            if cancelled or name in ("pause", "previous", "move"):
                ed.send(ESC if cancelled else "l" if name == "move" else "x", frame=False)
            if cancelled and not reference:
                pid = int((gate / "pid").read_text())

                def stopped():
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        return True
                    return False

                ed.wait(stopped)
                if name == "other-job":
                    assert other != pid
                    os.kill(other, 0)
            early = reference and editing and name != "after"
            if early:
                ed.sees("[+]")
            settle(ed, .15)
            assert ("[+]" in ed.screen) == early, (name, ed.screen)
            prior = origin
            if reference and name == "move":
                prior = (8, 1)
            if reference and name == "mapped":
                prior = (5, 1)
            if name != "external":
                assert ed.cursor == prior, (name, ed.cursor)
                assert path.read_text() == SOURCE
        finally:
            (gate / "go").touch()

        if name == "other-job":
            ed.wait((gate / "status-finished").exists)
            assert (gate / "status-finished").read_text().strip() == "0"
        if name in ("external", "refuse"):
            ed.sees("Git target changed" if name == "external" else "Could not read Git changes")
            if name == "external":
                ed.sees("header")
            settle(ed, .24)
            assert "[+]" not in ed.screen and "    fresh();" in ed.screen, ed.screen
            assert path.read_text() == ("header\n" if name == "external" else "") + SOURCE
            assert git(root, ed.env, "show", ":sample.rs") == BASE.encode()
            return
        if not cancelled or reference:
            ed.wait((gate / "finished").exists, timeout=8)
        if name == "boundary" or (name == "twice" and not reference):
            ed.sees("No more Git hunks to move to")
        elif cancelled and not reference:
            ed.wait(lambda: ed.cursor == origin)
        else:
            col = 6 if name == "move" and not reference else 5
            ed.wait(lambda: ed.cursor == (col, 2), timeout=8)
        if name == "after":
            ed.send("x", frame=False)
        expected = SOURCE
        if editing:
            if reference and name != "after":
                expected = BRACE if last else CALLER
            elif name not in ("boundary", "cancel-edit", "twice"):
                expected = TARGET
            if name == "mapped":
                expected = SOURCE.removeprefix("fn main() {\n") if reference else SOURCE.replace("    fresh();\n", "")
        if expected != SOURCE:
            ed.sees("[+]")
        settle(ed, .24)
        assert ("[+]" in ed.screen) == (expected != SOURCE)
        finish = frame(ed)
        if cancelled and not reference:
            assert finish[1] == origin
        assert path.read_text() == SOURCE
        ed.send(":w!\r", frame=False)
        ed.saved(path)
        assert path.read_text() == expected, (name, path.read_bytes())
        if expected != SOURCE:
            # At long temporary paths both write notices clip at the
            # same filename. Observe the restored buffer before saving it.
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in ed.screen and all(ed.lines[i].endswith(text)
                                                       for i, text in enumerate(SOURCE.splitlines(), 1)))
            ed.send(":w!\r", frame=False)
            ed.saved(path)
            assert path.read_text() == SOURCE
        assert git(root, ed.env, "show", ":sample.rs") == BASE.encode()
        assert git(root, ed.env, "show", "HEAD:sample.rs") == BASE.encode()
        return first, finish, 1 + int(expected != SOURCE)


def compare(red, cases, strict):
    marks = SignChecks(strict)
    shared = controls = old_saves = new_saves = 0
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-jg-") as tmp:
            root = Path(tmp).resolve() / "r"
            before, end, n = run(red, True, name, root)
            old_saves += n
            root.rename(root.with_name("original"))
            now, final, n = run(BINARY, False, name, root)
            new_saves += n
            assert not (diff := marks.check(before, now)), (name, diff)
            shared += 1
            if name == "after" or strict:
                assert not (diff := marks.check(end, final)), (name, diff)
                shared += 1
            else:
                assert end[:2] != final[:2], name
                controls += 1
    marks.report()
    print(f"{len(cases)} delayed Git jumps, {shared} shared screens, {controls} separate targets, "
          f"{old_saves} Rust saves and {new_saves} K1 saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
