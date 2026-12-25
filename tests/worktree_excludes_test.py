"""Run the editor's file picker and content worker against the same checkout."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from parity.workspace_content import k1
from parity.worktree_excludes import setup
from terminal_test import BINARY


class ExcludeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="red-scan-")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.work = self.home / "work"
        self.env = {"HOME": str(self.home), "PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1"}
        self.work.mkdir()

    def check_workers(self, expected, *, ignored=False):
        options = json.dumps(dict(ignored=ignored, hidden=False))
        request = dict(generation=1, query="", selected=0, keep="", replacing=False)
        command = [BINARY, "--file-picker-worker", options]
        result = subprocess.run(command, input=(json.dumps(request) + "\n") * 8, text=True,
                                capture_output=True, check=True, env=self.env, cwd=self.work, timeout=10)
        page = json.loads(result.stdout.splitlines()[-1])
        self.assertTrue(page["done"])
        self.assertFalse(page["error"])
        self.assertEqual(sorted(page["paths"]), expected)
        found = k1(self.work, self.env, dict(pattern="needle", regex=False, ignored=ignored))
        self.assertEqual(sorted(entry["path"] for entry in found["matches"]), expected)

    def test_worktree_exclusions_reach_both_workers(self):
        for fixture in ("linked", "relative", "separate"):
            with self.subTest(layout=fixture):
                with tempfile.TemporaryDirectory(dir=self.home) as root:
                    self.work = Path(root) / "project"
                    setup(self.work, "one", fixture)
                    self.check_workers(["one/kept"])
                    self.check_workers(["one/kept", "one/listed"], ignored=True)

    def test_an_inaccessible_child_does_not_hide_its_siblings(self):
        closed = self.work / "closed"
        closed.mkdir()
        (closed / "other-match.txt").write_text("needle\n")
        (self.work / "public-match.txt").write_text("needle\n")
        # Permit chdir so the worker itself encounters the failed listing.
        closed.chmod(0o100)
        self.addCleanup(closed.chmod, 0o700)
        try:
            os.listdir(closed)
        except PermissionError:
            pass
        else:
            self.skipTest("the current user can list search-only directories")
        self.check_workers(["public-match.txt"])
        request = dict(generation=1, query="", selected=0, keep="", replacing=False)
        scan = subprocess.run(
            [BINARY, "--file-picker-worker", '{"hidden":false,"ignored":false}'],
            input=json.dumps(request) + "\n", text=True, capture_output=True, env=self.env, cwd=closed, timeout=10,
        )
        self.assertEqual(scan.returncode, 1, scan.stderr)
        self.assertIn("failed to walk", json.loads(scan.stdout)["error"])

    def test_blocked_checkout_stays_selectable_without_reading_metadata(self):
        setup(self.work, "one", "share")
        # The share spelling names a local scratch folder in this Unix
        # test. A mistaken read of its commondir must not stall either walk.
        common = self.home / "metadata/commondir"
        common.unlink()
        os.mkfifo(common)
        self.check_workers([])
        self.check_workers(["one/kept", "one/listed"], ignored=True)
        self.work /= "one"
        self.check_workers(["kept", "listed"])
