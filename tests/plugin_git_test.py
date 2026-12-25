"""Run Git status through the production editor, plugin and child processes."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from terminal_test import Editor


class GitStatusTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-git-status-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = {"HOME": str(self.root), "PATH": "/usr/bin:/bin"}
        self.file = self.root / "sample.txt"
        self.file.write_text("original\n")
        self.git("init", "-q")
        self.git("add", "sample.txt")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "first")
        (self.root / ".git/info/exclude").write_text("/config/\n/state/\n*.lua\n")
        (self.root / "src").mkdir()
        (self.root / "src/new file.txt").write_text("new file\n")
        self.index = self.git("ls-files", "--stage", "-z")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], env=self.env, cwd=self.root, timeout=10,
        )

    def start(self, *options):
        ed = Editor(self.root, [*options, "-c", "updates.mode=off", "sample.txt"], self.env)
        self.addCleanup(ed.close)
        ed.sees("original")
        return ed

    def test_helix_change_jumps_include_the_live_draft_and_keep_the_index(self):
        self.file.write_bytes(b"original\nfirst\nmiddle\nlast\nend\n")
        self.git("add", "sample.txt")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "-qm", "baseline")
        staged = b"original\nsaved\nmiddle\nlast\nend\n"
        self.file.write_bytes(staged)
        self.git("add", "sample.txt")
        index = self.git("ls-files", "--stage", "-z")
        ed = self.start("-c", "editing_model=helix", "-c", 'disabled_plugins=["git"]',
                        "-c", "completion.auto_trigger=false", "-c", "clipboard.enabled=false")
        ed.send("3jiun", frame=False)
        ed.sees("unlast")
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "NOR" in ed.lines[ed.rows - 1])
        for key, at in (("gg", "1:1"), ("]g", "2:6"), ("]g", "4:7"), ("\x0f", "2:6"), ("\t", "4:7")):
            ed.send(key, frame=False)
            ed.wait(lambda: ed.lines[ed.rows - 1].endswith(" " + at))
        ed.send("d", frame=False)
        ed.wait(lambda: "unlast" not in ed.screen and "[+]" in ed.screen)
        ed.send("u", frame=False)
        ed.sees("unlast")
        ed.send("u", frame=False)
        ed.wait(lambda: "[+]" not in ed.screen and "unlast" not in ed.screen)
        self.assertEqual(self.file.read_bytes(), staged)
        self.assertEqual(self.git("ls-files", "--stage", "-z"), index)
        ed.quit()

    def filtered_file(self):
        marker = self.root / ".git" / "smudge-called"
        self.git("config", "filter.fixture.smudge", "echo invoked >>.git/smudge-called && cat")
        (self.root / ".gitattributes").write_text("sample.txt filter=fixture\n")
        return marker

    def test_helix_change_keys_leave_checkout_filters_idle(self):
        text = b"original\nchanged\n"
        self.file.write_bytes(text)
        marker = self.filtered_file()
        for keys in ("]g", "[g", "]G", "[G", "mig", "mag"):
            with self.subTest(keys=keys):
                ed = self.start("-c", "editing_model=helix", "-c", 'disabled_plugins=["git"]',
                                "-c", "clipboard.enabled=false")
                self.assertNotIn("checkout filter", ed.screen)
                ed.send(keys, frame=False)
                ed.sees("checkout filter")
                self.assertTrue(ed.lines[ed.rows - 1].endswith(" 1:1"))
                self.assertNotIn("[+]", ed.screen)
                self.assertFalse(marker.exists())
                self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
                self.assertEqual(self.file.read_bytes(), text)
                ed.quit()

    def test_helix_git_refusal_stops_a_recorded_delete(self):
        text = b"original\nchanged\n"
        self.file.write_bytes(text)
        ed = self.start("-c", "editing_model=helix", "-c", 'disabled_plugins=["git"]',
                        "-c", "clipboard.enabled=false")
        # Record on an ordinary file and verify the deletion works.
        ed.send("Q]gdQ", frame=False)
        ed.wait(lambda: "changed" not in ed.screen and "[+]" in ed.screen)
        ed.send("ugg", frame=False)
        ed.wait(lambda: "changed" in ed.screen and ed.lines[ed.rows - 1].endswith(" 1:1"))

        marker = self.filtered_file()
        ed.send("q", frame=False)
        ed.sees("checkout filter")
        self.assertIn("original", ed.screen)
        self.assertIn("changed", ed.screen)
        self.assertNotIn("[+]", ed.screen)
        self.assertTrue(ed.lines[ed.rows - 1].endswith(" 1:1"))
        self.assertFalse(marker.exists())
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        self.assertEqual(self.file.read_bytes(), text)
        ed.quit()

    def test_helix_changed_files_without_the_dashboard_plugin(self):
        ed = self.start("-c", "editing_model=helix", "-c", 'disabled_plugins=["git"]')
        ed.send(" gnew file", frame=False)
        ed.sees("Changed files")
        ed.sees("src/new file.txt")
        ed.sees("untracked")
        ed.send("\r", frame=False)
        ed.wait(lambda: "Changed files" not in ed.screen and "src/new file.txt" in ed.screen)
        ed.send("A!", frame=False)
        ed.wait(lambda: "new file!" in ed.screen and ed.lines[ed.rows - 1].startswith(" INS "))
        ed.send("\x1b", frame=False)
        # A Git status redraw can arrive before the standalone Escape is
        # decoded. Sending u in that frame would insert it into the file.
        ed.wait(lambda: ed.lines[ed.rows - 1].startswith(" NOR ") and "new file!" in ed.screen)
        ed.send("u")
        ed.wait(lambda: "new file!" not in ed.screen and "[+]" not in ed.lines[ed.rows - 1])
        ed.send("\x0f", frame=False)
        ed.sees("original")
        ed.quit()
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        self.assertEqual((self.root / "src/new file.txt").read_bytes(), b"new file\n")
        self.assertEqual(self.file.read_bytes(), b"original\n")

    def test_git_override_still_receives_no_command_arguments(self):
        plugins = self.root / "config/red-k1/plugins"
        plugins.mkdir(parents=True)
        (plugins / "git.lua").write_text("""
local red = require("red")
red.command {name = "GitHunkStage", run = function(ctx, ...)
    assert(select("#", ...) == 0)
    ctx.ui.message("Ran custom stage")
end}
""")
        ed = self.start("-c", "key_hints.enabled=false")
        ed.send("v hs", frame=False)
        ed.sees("Ran custom stage")
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        ed.quit()

    def test_a_git_motion_finishes_before_a_following_edit(self):
        from parity.git_jump import run
        from terminal_test import BINARY

        for name in ("burst", "mapped", "nested", "twice", "cancel-edit", "refuse", "external", "other-job"):
            with self.subTest(case=name):
                run(BINARY, False, name, self.root / name)

    def test_dirty_file_gets_a_sign_before_the_first_idle_poll(self):
        self.file.write_bytes(b"original changed\n")
        ed = self.start()
        # The ordinary editor wait expires before the five-second poll.
        # No key, save or dashboard command should be needed to start Git.
        ed.wait(lambda: "~ 1 original changed" in ed.screen)
        ed.quit()
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        self.assertEqual(self.file.read_bytes(), b"original changed\n")

    def test_staged_signs_track_each_working_file_and_clear_after_reset(self):
        from parity.git_sign_positions import trial
        from terminal_test import BINARY

        for case in ("middle", "opposite", "overlap", "split", "clean"):
            with self.subTest(case=case):
                trial(BINARY, False, self.root / case, case)

    def test_both_git_sign_orders_keep_their_own_change_and_staging_colors(self):
        from parity.git_sign_order import trial
        from terminal_test import BINARY

        for case in ("staged-last", "worktree-last-light"):
            with self.subTest(case=case):
                trial(BINARY, False, self.root / case, case)

    def test_a_gutter_color_control_rejects_missing_or_unrelated_edits(self):
        from parity.git_sign_colors import SignChecks, colors

        rgb = colors(False)

        def shot(char="+", fg=rgb["_"], x=0, bold=b"", bg=b"16;16;20"):
            return [f"{char} 2 content"], (5, 1), (5, 1), [(1, x, char, bold, fg, bg)]

        marks = SignChecks()
        correct = shot(fg=rgb["+"])
        self.assertIsNone(marks.check(shot(), correct))
        self.assertTrue(SignChecks(strict=True).check(shot(), correct))
        self.assertTrue(marks.check(shot(), shot(fg=rgb["~"])))
        self.assertTrue(marks.check(shot(), shot(fg=rgb["+"], bold=b"1;")))
        self.assertTrue(marks.check(shot(), shot(fg=rgb["+"], bg=b"0;0;0")))
        self.assertTrue(marks.check(shot(x=2), shot(fg=rgb["+"], x=2)))
        self.assertTrue(marks.check(shot(), shot("┃", rgb["change"])))
        self.assertTrue(marks.check(shot(), (*correct[:3], [])))
        self.assertTrue(marks.check(shot(), (correct[0], (6, 1), *correct[2:])))
        self.assertEqual((marks.screens, marks.cells), (1, 1))
        blank = shot(" ", rgb[" "])
        self.assertTrue(marks.check(shot(), blank))
        self.assertTrue(marks.check(shot(), blank, moves={1: ("+", " ")}))
        self.assertIsNone(marks.check(shot(), blank, moves={2: ("+", " ")}))
        self.assertEqual((marks.screens, marks.cells, marks.positions), (2, 2, 1))

    def test_git_actions_keep_unrelated_changes_on_disk_and_in_the_index(self):
        from parity.git_selected_lines import run
        from terminal_test import BINARY

        for case in ("context-r", "shifted-index", "executable-reset", "eof-s", "added-u", "uneven-r",
                     "hunk-shift-first", "helix-removed-prefix", "hunk-mode-reset", "helix-replacement"):
            with self.subTest(case=case):
                run(BINARY, False, self.root / case, case)

    def hold_git_request(self, phase, *, visual=True, stage=False):
        # Stop one invocation inside this disposable repository. No real
        # Git process, global configuration or repository is intercepted.
        folder = self.root / ".git"
        wrapper = folder / "git"
        wrapper.write_text("""#!/bin/sh
case " $* " in
    *" diff "*" --unified=3 "*) step=diff ;;
    *" apply "*" --check "*) step=check ;;
    *) step=other ;;
esac
if test -f "$HOME/.git/arm-$step"; then
    echo "$step" > "$HOME/.git/waiting"
    i=0
    while test ! -f "$HOME/.git/go"; do
        i=$((i+1))
        test "$i" -lt 600 || exit 1
        sleep .01
    done
fi
exec /usr/bin/git "$@"
""")
        wrapper.chmod(0o700)
        self.env["PATH"] = f"{folder}:{self.env['PATH']}"
        self.file.write_bytes(b"original\nnew row\nlast\n")
        if stage:
            self.git("add", self.file.name)
        ed = self.start("-c", "key_hints.enabled=false", "-c", "clipboard.enabled=false", "-c", "lsp.enabled=false")
        ed.sees(" 2 new row")
        ed.send("jv" if visual else "j", frame=False)
        ed.sees("VISUAL" if visual else "2:1")
        (folder / f"arm-{phase}").touch()
        return ed, folder

    def test_whole_unstage_rechecks_the_worktree_after_git_checks_the_index(self):
        ed, folder = self.hold_git_request("check", visual=False, stage=True)
        staged = self.git("show", ":sample.txt")
        ed.send(" hu", frame=False)
        try:
            ed.wait(lambda: (folder / "waiting").exists())
            other = b"prefix\n" + staged
            self.file.write_bytes(other)
        finally:
            (folder / "go").touch()
        ed.sees("Select the lines again")
        self.assertEqual(self.git("show", ":sample.txt"), staged)
        self.assertEqual(self.file.read_bytes(), other)
        ed.quit()

    def test_whole_stage_does_not_follow_a_late_cursor_change(self):
        ed, folder = self.hold_git_request("diff", visual=False)
        ed.send(" hs", frame=False)
        try:
            ed.wait(lambda: (folder / "waiting").exists())
            ed.send("j", frame=False)
            ed.sees("3:1")
        finally:
            (folder / "go").touch()
        ed.sees("Git target changed")
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        self.assertEqual(self.file.read_bytes(), b"original\nnew row\nlast\n")
        ed.quit()

    def test_visual_stage_does_not_follow_a_late_selection_change(self):
        ed, folder = self.hold_git_request("diff")
        ed.send(" hs", frame=False)
        try:
            ed.wait(lambda: (folder / "waiting").exists())
            ed.send("j", frame=False)
            ed.sees("3:1")
        finally:
            (folder / "go").touch()
        ed.sees("Git selection changed")
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        self.assertEqual(self.file.read_bytes(), b"original\nnew row\nlast\n")
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        ed.quit()

    def replace_during_reset(self, wait_for_reload):
        ed, folder = self.hold_git_request("check")
        ed.send(" hr", frame=False)
        ed.sees("y Reset hunk")
        other = b"new beginning\n" + self.file.read_bytes()
        self.file.write_bytes(other)
        try:
            if wait_for_reload:
                ed.sees(" 1 new beginning")
            ed.send("y", frame=False)
            ed.wait(lambda: (folder / "waiting").exists() or "Select the lines again" in ed.screen)
            self.assertFalse((folder / "waiting").exists(), "stale confirmation reached git apply --check")
            ed.sees("Select the lines again")
        finally:
            (folder / "go").touch()
        self.assertEqual(self.file.read_bytes(), other)
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        ed.quit()

    def test_visual_reset_rejects_a_replaced_file_on_confirmation(self):
        self.replace_during_reset(False)

    def test_visual_reset_rejects_a_reloaded_document_on_confirmation(self):
        self.replace_during_reset(True)

    def test_visual_reset_cannot_relocate_a_patch_after_check(self):
        ed, folder = self.hold_git_request("check")
        ed.send(" hr", frame=False)
        ed.sees("y Reset hunk")
        ed.send("y", frame=False)
        try:
            ed.wait(lambda: (folder / "waiting").exists())
            other = b"new beginning\n" + self.file.read_bytes() * 2
            self.file.write_bytes(other)
        finally:
            (folder / "go").touch()
        ed.sees("Select the lines again")
        self.assertEqual(self.file.read_bytes(), other)
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        ed.quit()

    def test_reloading_stops_an_outstanding_git_request(self):
        control = self.root / ".git"
        wrapper = control / "git"
        wrapper.write_text("""#!/bin/sh
case " $* " in
    *" --ignored=matching "*)
        if test ! -f "$HOME/.git/blocked"; then
            echo $$ > "$HOME/.git/blocked"
            exec sleep 20
        fi
        ;;
esac
exec /usr/bin/git "$@"
""")
        wrapper.chmod(0o700)
        self.env["PATH"] = f"{control}:{self.env['PATH']}"
        (self.root / "status.lua").write_text("""
local red = require("red")
red.command {
    name = "Changes",
    run = function()
        local status = red.workspace.git_status("sample.txt")
        assert(status.error == red.json.null)
        local folder = status.status_index[status.root .. "/src"]
        red.ui.message("folder status " .. folder)
    end,
}
""")
        ed = self.start("-c", "k1_plugin_commands=true")
        ed.send(":PluginLoad status.lua\r", frame=False)
        ed.sees("Loaded status")
        ed.send(":Changes\r", frame=False)
        pid_file = control / "blocked"
        ed.wait(lambda: pid_file.is_file() and pid_file.stat().st_size > 0)
        pid = int(pid_file.read_text())
        ed.send(":PluginLoad status.lua\r", frame=False)
        ed.sees("Loaded status")

        def exited():
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            return False

        ed.wait(exited)
        self.assertNotIn(b"folder status", ed.raw)
        ed.send(":Changes\r", frame=False)
        ed.sees("folder status untracked")
        ed.quit()
        self.assertEqual(self.file.read_bytes(), b"original\n")
        self.assertEqual(self.git("ls-files", "--stage", "-z"), self.index)
