"""Exercise completion permissions with disposable language servers."""

from pathlib import Path
import tempfile
import unittest

from terminal_test import BINARY


class CompletionCommandTest(unittest.TestCase):
    def test_only_the_selected_server_receives_the_command_after_the_edit(self):
        from parity.completion_commands import CASES, run

        for name in ("vim-pair", "helix-pair", "vim-automatic", "helix-typed", "helix-tab"):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="rk-cmd-") as tmp:
                _, _, commands = run(BINARY, False, CASES[name], Path(tmp).resolve() / "work")
                self.assertEqual(len(commands), int(name in ("vim-pair", "helix-pair", "helix-tab")))

    def test_failed_or_replaced_choices_do_not_grant_a_command(self):
        from parity.completion_commands import Case, run

        for reply in ("wrong-text", "wrong-token", "error", "malformed", "bad-edit", "hold-type"):
            with self.subTest(reply=reply), tempfile.TemporaryDirectory(prefix="rk-cmd-") as tmp:
                _, _, commands = run(BINARY, False, Case(False, reply), Path(tmp).resolve() / "work")
                self.assertEqual(commands, [])
