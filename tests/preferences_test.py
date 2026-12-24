"""Check non-blocking history writes and private lock errors in the K1 editor."""

import json
import unittest

from parity.terminal_views import rendered
from parity.window_preferences import BINARY, choice, open_editor, prepare, read, windows, writer


def submitted(ed, location):
    ed.send("\r", frame=False)
    rendered(ed, lambda: " NORMAL " in ed.screen and location in ed.lines.get(ed.rows - 1, "")
             and "Find Files" not in ed.screen)


class PreferenceTest(unittest.TestCase):
    def test_editor_keeps_taking_input_and_merges_after_the_writer_finishes(self):
        with windows(BINARY, False, 1, {"search_history": ["zero"]}) as (prefs, editors):
            ed, = editors
            with writer(prefs):
                for word, location in [("alpha", "2:1"), ("beta", "3:1")]:
                    prepare(ed, "search", word)
                    submitted(ed, location)
                prepare(ed, "command", "4")
                submitted(ed, "4:1")
                prepare(ed, "picker", "alpha")
                submitted(ed, "alpha.txt")
                # Recall must work even before the accepted query reaches disk.
                ed.send("\x10new\x1b[104;5u", frame=False)
                rendered(ed, lambda: choice(ed, "alpha"))
                ed.send("\x1b", frame=False)
                ed.wait(lambda: "Find Files" not in ed.screen)
                latest = read(prefs)
                self.assertEqual(latest["search_history"], ["zero"])
                latest.update(search_history=["late"], plugin_storage={"peer": {"x": 17}})
                prefs.write_text(json.dumps(latest))
            ed.wait(lambda: read(prefs).get("command_history") == ["4"])
            saved = read(prefs)
            self.assertEqual(saved["search_history"], ["late", "alpha", "beta"])
            self.assertEqual(saved["picker_history"]["find_files"], ["alpha"])
            self.assertEqual(saved["plugin_storage"]["peer"], {"x": 17})
            ed.quit()

            again = open_editor(BINARY, prefs.parent, prefs.parents[2] / "window-0")
            try:
                again.sees(" NORMAL ")
                for keys, expected in (("/\x1b[A", "/beta"), (":\x1b[A\x1b[A", ":4")):
                    again.send(keys, frame=False)
                    rendered(again, lambda: again.lines.get(again.rows) == expected)
                    again.send("\x1b", frame=False)
                    rendered(again, lambda: " NORMAL " in again.lines.get(again.rows - 1, ""))
                again.send("\x10\x1b[104;5u", frame=False)
                rendered(again, lambda: choice(again, "alpha"))
                again.send("\x1b", frame=False)
                again.wait(lambda: "Find Files" not in again.screen)
                again.quit()
            finally:
                again.close()

    def test_unsafe_lock_never_schedules_a_retry(self):
        with windows(BINARY, False, 1, {"search_history": ["zero"]}) as (prefs, editors):
            ed, = editors
            lock = prefs.with_name(".preferences.lock")
            lock.touch()
            lock.chmod(0o644)
            prepare(ed, "search", "alpha")
            submitted(ed, "2:1")
            lock.chmod(0o600)
            prepare(ed, "search", "beta")
            submitted(ed, "3:1")
            ed.quit()
            self.assertEqual(read(prefs)["search_history"], ["zero", "beta"])

    def test_busy_writer_cannot_stall_quit_indefinitely(self):
        with windows(BINARY, False, 1, {"command_history": ["zero"]}) as (prefs, editors):
            ed, = editors
            with writer(prefs):
                ed.quit()
                self.assertEqual(read(prefs)["command_history"], ["zero"])

    def test_damaged_profile_and_symlink_target_are_untouched(self):
        for case in ("symlink", "invalid", "shape", "utf8"):
            with self.subTest(case=case), windows(BINARY, False, 1, {}) as (prefs, editors):
                ed, = editors
                if case == "symlink":
                    target = prefs.with_name("outside.json")
                    prefs.rename(target)
                    prefs.symlink_to(target.name)
                else:
                    prefs.write_bytes({
                        "invalid": b'{"incomplete":',
                        "shape": b'{"search_history":{"future":1},"command_history":false}',
                        "utf8": b'{"search_history":["\xff"]}',
                    }[case])
                original = prefs.read_bytes()
                prepare(ed, "search", "alpha")
                submitted(ed, "2:1")
                ed.quit()
                self.assertEqual(prefs.is_symlink(), case == "symlink")
                self.assertEqual(prefs.read_bytes(), original)
