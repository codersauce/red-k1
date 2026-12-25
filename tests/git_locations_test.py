"""Keep implicit Git discovery on the project share. Use no network mounts."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from parity.git_locations import BLOCKED, OFFLINE, project
from terminal_test import BINARY, Editor


class RepositoryAccessTest(unittest.TestCase):
    def setup_case(self, name):
        directory = tempfile.TemporaryDirectory(prefix="red-repo-")
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        self.env = {"PATH": str(self.root), "HOME": str(self.root), "GIT_CONFIG_NOSYSTEM": "1"}
        self.trace = self.root / "git.calls"
        self.work = project(self.root, name)

    def worker(self, *args):
        return subprocess.run([BINARY, *args], cwd=self.work, env=self.env, input=b"",
                              capture_output=True, timeout=10)

    def test_status_probe_never_fingerprints_a_rejected_repository(self):
        for case in (*BLOCKED, "bare"):
            with self.subTest(case=case):
                self.setup_case(case)
                result = self.worker("--git-status-worker", "demo.txt")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), {"root": "", "fingerprint": ""})
                self.assertFalse(self.trace.exists())

    def test_explore_walks_files_but_cannot_review_a_foreign_repository(self):
        self.setup_case("share-common")
        source = self.work / "local.rs"
        source.write_text("fn local_function() {}\n")
        walk = self.worker("--explore-worker", "project", "")
        self.assertEqual(walk.returncode, 0, walk.stderr)
        self.assertIn(b"local_function", walk.stdout)
        review = self.worker("--explore-worker", "review", "main")
        self.assertNotEqual(review.returncode, 0)
        self.assertIn(b"Cannot verify", review.stderr)
        self.assertFalse(self.trace.exists())

    def test_git_navigation_checks_the_folder_it_will_enter(self):
        # The status line can query the enclosing checkout. A change
        # motion would run in the child that has its own HEAD and objects.
        self.setup_case("bare")
        flags = [*OFFLINE, "editing_model=helix", 'statusline.left=["mode","filename"]',
                 'statusline.right=["position"]']
        ed = Editor(self.work, [*[v for f in flags for v in ("-c", f)], "demo.txt"], self.env)
        self.addCleanup(ed.close)
        ed.sees("demo.txt")
        ed.send("]g", frame=False)
        ed.sees("Cannot verify")
        self.assertFalse(self.trace.exists())
        ed.quit()
        self.assertEqual((self.work / "demo.txt").read_bytes(), b"abc\n")
