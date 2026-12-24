"""Regression checks for input arriving while a configured Lua command opens a view."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

from parity.lua_command_input import BINARY, ORIGINAL, PLUGIN, resize_grid, trial, with_plugin
from parity.line_sync import replay


class CommandInputTest(unittest.TestCase):
    def test_bursts_resolve_focus_before_interpreting_the_next_key(self):
        for name in ("burst", "title", "paste", "repeat", "broken", "switched",
                     "fresh-switched", "dismissed", "fresh-dismissed", "picker", "send"):
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix="rk-command-") as tmp:
                trial(BINARY, False, Path(tmp).resolve() / "home", name)

    def test_deferred_letters_keep_each_document_version_and_completion_prefix(self):
        with tempfile.TemporaryDirectory(prefix="rk-command-") as tmp:
            root = Path(tmp).resolve() / "home"
            log, notes = root / "changes", root / "notes.json"
            fixture = Path(__file__).resolve().with_name("service_fixture.py")
            options = ["lsp.enabled=true", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
                       f"lsp.servers.rust.args={json.dumps([str(fixture), str(log), str(notes)])}"]

            def setup(work, config):
                notes.write_text("[]")

            def changes():
                if not log.exists():
                    return []
                return [msg["params"] for line in log.read_bytes().split(b"\n")[:-1]
                        if line and (msg := json.loads(line)).get("method") == "textDocument/didChange"]

            with with_plugin(BINARY, False, root, PLUGIN, name="sample.rs",
                             content=ORIGINAL, setup=setup, options=options) as (ed, _):
                resize_grid(ed, 132, 25)
                ed.wait(lambda: log.exists() and "textDocument/didOpen" in log.read_text(), timeout=10)
                ed.send(":ObserveNoop\rihello", frame=False)
                ed.sees("helloone")
                ed.wait(lambda: len(changes()) >= 5)
                ed.pump_for(.18)
                text = ORIGINAL
                versions = []
                for item in changes():
                    text = replay(text, item["contentChanges"])
                    versions.append((item["textDocument"]["version"], text))
                self.assertEqual(versions, [(i + 1, "hello"[:i] + ORIGINAL) for i in range(1, 6)])
                self.assertEqual(ed.lines[2], "  2 two")
                self.assertEqual((root / "work/sample.rs").read_text(), ORIGINAL)
