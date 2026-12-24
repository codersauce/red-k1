"""A Git message command may act on the active commit draft only."""

from pathlib import Path
import tempfile
import unittest

from terminal_test import BINARY


class GitMessageTest(unittest.TestCase):
    def test_reused_slot_cannot_close_or_commit_a_file(self):
        self.check_draft("closed")

    def test_inactive_message_must_be_selected_before_use(self):
        self.check_draft("hidden")

    def check_draft(self, state):
        from parity.git_message_owner import run

        for command in ("cancel", "submit"):
            with self.subTest(command=command), tempfile.TemporaryDirectory(prefix="rk-draft-") as tmp:
                run(BINARY, False, Path(tmp).resolve() / "work", f"{state}-{command}")
