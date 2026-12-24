"""Check the Git draft's owner after closing, replacing and switching buffers."""

import argparse
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_sign_colors import SignChecks
from git_commit import BINARY, ESC, OPEN, SOURCE, WRITE, first_launch, git, settle, stage_commit, working_files
from terminal_views import saved_grid


CASES = {f"{state}-{action}": (state, action)
         for state in ("closed", "hidden", "split", "active") for action in ("submit", "cancel")}
DRAFT = "[Git Commit].gitcommit"
ORIGINAL = b"ordinary\n"
EDITED = b"ordinary only in notes\n"
SUBJECT = "Draft from the message editor"


def run(exe, reference, root, name, plugin=None):
    state, action = CASES[name]
    notes = root / "other.txt"

    def prepare(folder, env):
        stage_commit(folder, env)
        notes.write_bytes(ORIGINAL)
        if reference and plugin:
            # An older host can also be run with a reviewed newer Git plugin.
            destination = folder / "config/red/plugins"
            destination.mkdir(parents=True)
            shutil.copy2(plugin / "git.lua", destination)
            shutil.copytree(plugin / "git", destination / "git")

    frames = []
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    with first_launch(exe, reference, options=options, content=SOURCE, name="sample.rs", home=root,
                      prepare=prepare, enable_plugins=("git",)) as (ed, _):
        def head():
            return git(root, ed.env, "rev-parse", "HEAD")

        def index():
            return git(root, ed.env, "ls-files", "--stage", "-z")

        def status():
            return ed.lines.get(ed.rows - 1, "")

        def command():
            ed.send(":GitSubmitMessage\r" if action == "submit" else ":GitCancelMessage\r", frame=False)

        def record():
            settle(ed, .16)
            frames.append(saved_grid(ed, notes))
            assert working_files(root) == original_files and not (root / DRAFT).exists()
            assert index() == staged

        def write(expected):
            prior, previous = ed.frames, notes.read_bytes()
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(notes, after=prior, previous=previous)
            ed.saved(notes)
            assert notes.read_bytes() == expected
            record()

        original_files = working_files(root)
        initial, staged = head(), index()
        ed.send("q", frame=False)
        ed.wait(lambda: "WELCOME TO RED" not in ed.screen and "sample.rs" in status())
        ed.send(OPEN, frame=False)
        ed.wait(lambda: "Staged" in ed.screen and "Hunk 1 of 1" in ed.screen)
        ed.send("c", frame=False)
        ed.sees("Write message")
        ed.send(WRITE, frame=False)
        ed.wait(lambda: DRAFT in status())
        record()
        if state != "closed":
            ed.send("i" + SUBJECT, frame=False)
            ed.sees(SUBJECT)
            ed.send(ESC, frame=False)
            ed.wait(lambda: "NORMAL" in status())
            record()
        if state == "closed":
            ed.send(":bd!\r", frame=False)
            ed.wait(lambda: "sample.rs" in status() and DRAFT not in ed.screen)
        if state != "active":
            ed.send(":vsplit other.txt\r" if state == "split" else ":e other.txt\r", frame=False)
            ed.wait(lambda: "other.txt" in status() and "ordinary" in ed.screen)
            ed.send("A only in notes", frame=False)
            ed.sees(EDITED.decode().strip())
            ed.send(ESC, frame=False)
            ed.wait(lambda: "NORMAL" in status() and "[+]" in status())
            record()
            command()
            ed.sees("no longer open" if state == "closed" else "Switch to the Git commit message")
            record()
            assert head() == initial and notes.read_bytes() == ORIGINAL
            assert "other.txt" in status() and "[+]" in status() and EDITED.decode().strip() in ed.screen
            write(EDITED)
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in status() and "only in notes" not in ed.screen)
            write(ORIGINAL)
            if state == "closed":
                assert head() == initial
                return frames
            ed.send("\x17h" if state == "split" else ":bp\r", frame=False)
            ed.wait(lambda: DRAFT in status() and SUBJECT in ed.screen)
            record()
        command()
        if action == "submit":
            ed.sees("Commit created successfully")
            assert git(root, ed.env, "log", "-1", "--format=%s").decode().strip() == SUBJECT
            assert git(root, ed.env, "rev-parse", "HEAD^") == initial
        else:
            ed.wait(lambda: "sample.rs" in status() and DRAFT not in ed.screen)
        # Closing a scratch buffer and publishing the Git results for its
        # replacement can span separate frames. Cancel keeps the staged edit.
        if action == "cancel" or not reference:
            prefix = "┃ 2" if action == "cancel" else "  2"
            ed.wait(lambda: ed.lines.get(2, "").startswith(prefix + "     fresh();"))
        record()
        assert (head() != initial) == (action == "submit")
        assert notes.read_bytes() == ORIGINAL
    return frames


def compare(red, cases, plugin, strict=False):
    marks = SignChecks(strict)
    seen = failed = 0
    for name in cases:
        with tempfile.TemporaryDirectory(prefix="rk-git-owner-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "work"
            before = run(red, True, root, name, plugin)
            root.rename(root.with_name("reference"))
            after = run(BINARY, False, root, name)
            for i, (a, b) in enumerate(zip(before, after, strict=True)):
                seen += 1
                submitted = name.endswith("-submit") and not name.startswith("closed-") and i == len(before) - 1
                if message := marks.check(a, b, moves={2: ("┃", " ")} if submitted else None):
                    print(name, i, message)
                    failed += 1
    marks.report()
    print(f"{len(cases)} Git draft cases, {seen-failed}/{seen} styled screens with index and working-file checks.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--reference-plugins", type=Path, help="Use this trusted local plugins directory on the Rust side")
    parser.add_argument("--strict", action="store_true", help="fail on all raw differences")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.reference_plugins, args.strict)
