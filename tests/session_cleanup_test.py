"""K1-specific protection for session stores outside the normal resume path."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from uuid import UUID

from parity.ownership import checkpoint, configure
from parity.session_cleanup import DAY, retention
from terminal_test import BINARY


class SessionCleanupTest(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory(prefix="rk-cleanup-", dir="/tmp")
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.env = {
            "HOME": str(self.root), "PATH": "/usr/bin:/bin",
            "XDG_STATE_HOME": str(self.root / "state"),
            "XDG_CONFIG_HOME": str(self.root / "config"),
        }
        self.now = int(time.time())

    def test_startup_sweeps_only_finished_sessions(self):
        retention(self.root, BINARY, False)

    def sweep(self):
        subprocess.run([BINARY, "--session-cleanup-worker"], cwd=self.root, env=self.env,
                       check=True, timeout=10, capture_output=True)

    def seed(self, base, index):
        name = str(UUID(int=index, version=4))
        file = checkpoint(self.root, base, name, index, dirty=False)
        os.utime(file, (self.now - index * DAY,) * 2)
        return file

    def test_uncertain_snapshots_and_links_stay_untouched(self):
        state = configure(self.root, False)
        newest = [self.seed(state, i) for i in range(1, 21)]
        protected = []
        for i, reason in enumerate(("missing", "type", "content", "previous", "future", "index",
                                    "newer", "hardlink", "symlink", "lock", "public-file", "public-folder"), 40):
            file = self.seed(state, i)
            doc = json.loads(file.read_bytes())
            buffer = doc["buffers"][0]
            if reason == "missing":
                del buffer["dirty"]
            elif reason == "type":
                buffer["dirty"] = "false"
            elif reason == "content":
                buffer["saved_contents"] = "other text\n"
            elif reason == "previous":
                previous = file.with_name("previous.json")
                previous.write_text("{")
                previous.chmod(0o600)
            elif reason == "future":
                doc["version"] += 1
            elif reason == "index":
                doc["current_buffer_index"] = 2
            elif reason == "newer":
                previous = file.with_name("previous.json")
                previous.write_text(json.dumps(dict(doc, generation=doc["generation"] + 1)))
                previous.chmod(0o600)
            file.write_text(json.dumps(doc))
            os.utime(file, (self.now - i * DAY,) * 2)
            if reason == "hardlink":
                os.link(file, self.root / "also-saved")
            elif reason == "symlink":
                outside = file.rename(self.root / "elsewhere")
                file.symlink_to(outside)
            elif reason == "lock":
                file.with_name("owner.lock").symlink_to(self.root / "elsewhere")
            elif reason == "public-file":
                file.chmod(0o644)
            elif reason == "public-folder":
                file.parent.chmod(0o755)
            protected.append(file)
        old = self.seed(state, 80)
        previous = old.with_name("previous.json")
        doc = json.loads(old.read_bytes())
        doc["buffers"][0]["dirty"] = True
        doc["generation"] -= 1
        previous.write_text(json.dumps(doc))
        previous.chmod(0o600)

        def snapshot():
            return {p: (p.stat().st_ino, p.read_bytes()) for file in newest + protected
                    for p in file.parent.iterdir()}

        before = snapshot()
        for _ in range(2):
            self.sweep()
            self.assertFalse(old.parent.exists())
            self.assertEqual(snapshot(), before)
            for file in protected:
                self.assertTrue(file.exists())

    def test_imported_and_project_state_are_never_candidates(self):
        state = configure(self.root, False)
        rust = self.root / "config/red"
        for i in range(1, 25):
            self.seed(rust, i + 40)
            self.seed(state, i + 80)
        project = (state / "sessions").rename(state / "workspace-sessions")
        before = {p: p.read_bytes() for p in self.root.rglob("latest.json")}
        self.assertEqual(len(before), 48)
        self.sweep()
        self.assertFalse((state / "sessions").exists())
        (state / "sessions").symlink_to(rust / "sessions", target_is_directory=True)
        self.sweep()
        self.assertTrue(project.is_dir())
        self.assertEqual({p: p.read_bytes() for p in before}, before)
