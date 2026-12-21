"""Exercise language tools and digest-bound approval through the CLI and TUI."""

import hashlib
import json
import os
from pathlib import Path
import pty
import subprocess
import tempfile
import unittest

from terminal_test import BINARY, Editor


class LanguageToolsTest(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(tmp).resolve()
        self.env = dict(
            HOME=tmp,
            PATH="/usr/bin:/bin",
            XDG_CONFIG_HOME=tmp + "/config",
            XDG_DATA_HOME=tmp + "/data",
            XDG_STATE_HOME=tmp + "/state",
            RED_PLUGIN_CATALOG_URL="file:///invalid",
        )
        self.pack = self.root / "pack"
        self.pack.mkdir()
        self.manifest = self.pack / "red-plugin.toml"
        self.manifest.write_text(
            '[plugin]\nid="demo"\nname="Demo"\nred_api="^0.12.0"\nversion="0.1.0"\n'
            '[languages.demo]\nextensions=["demo"]\ncomment="// %s"\n'
            '[languages.demo.lsp]\ncommand="demo-lsp"\nroot_markers=["build.demo"]\n'
        )
        self.binary = self.root / ".local/bin/demo-lsp"
        self.binary.parent.mkdir(parents=True)
        self.binary.write_text('#!/bin/sh\ntouch "$HOME/ran"\n')
        self.binary.chmod(0o755)
        self.tools = self.pack / "red-tools.toml"
        hash_ = hashlib.sha256(self.binary.read_bytes()).hexdigest()
        self.recipe = 'schema_version=1\n[languages.demo.lsp]\nmethod="archive"\nversion="v2.1.0"\nversion_scheme="semver"\n'
        for target in (
            "aarch64-apple-darwin",
            "x86_64-apple-darwin",
            "x86_64-unknown-linux-gnu",
        ):
            self.recipe += (
                f"[languages.demo.lsp.targets.{target}]\n"
                'url="https://github.com/demo/lsp/releases/download/v2.1.0/server.tar.gz"\n'
                f'sha256="{hash_}"\nexecutable="server"\nexecutable_sha256="{hash_}"\n'
            )
        self.tools.write_text(self.recipe)
        self.exec_red("plugin", "install", "--path", self.pack)
        self.source = self.root / "file.demo"
        self.source.write_text("example\n")

    def exec_red(self, *args, check=True):
        p = subprocess.run(
            [BINARY, *args],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            timeout=10,
        )
        if check:
            self.assertEqual(p.returncode, 0, (p.stdout, p.stderr))
        return p

    def status(self, *args):
        return json.loads(
            self.exec_red("language", "tools", "demo", "--json", *args).stdout
        )[0]

    def test_inspection_never_executes_and_selection_needs_confirmation(self):
        report = self.status()
        self.assertEqual(report["status"], "outside_path")
        self.assertIn(str(self.binary), report["candidates"])
        self.assertNotEqual(
            self.exec_red(
                "language", "tools", "demo", "--locate", self.binary, check=False
            ).returncode,
            0,
        )
        report = self.status("--locate", self.binary, "--yes")
        self.assertEqual(report["installed"], "v2.1.0")
        self.assertEqual(report["status"], "up_to_date")
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(self.status("--forget", "--yes")["status"], "outside_path")
        self.assertEqual(self.status("--rollback", "--yes")["status"], "up_to_date")

    def test_project_and_explicit_override(self):
        a = self.root / "a"
        a.mkdir()
        report = self.status(
            "--file", a / "file.demo", "--locate", self.binary, "--yes"
        )
        self.assertEqual(report["path"], str(self.binary))
        self.assertIsNone(self.status("--file", self.source)["path"])
        cfg = self.root / "config/red-k1/config.toml"
        cfg.write_text('[lsp.servers.demo]\ncommand="/usr/bin/true"\n')
        report = self.status("--file", a / "file.demo")
        self.assertEqual(report["status"], "overridden")
        self.assertFalse(report["can_locate"])

    def test_unknown_and_unsafe_recipes_preserve_local_support(self):
        for data in [
            "schema_version = 100",
            self.recipe.replace('executable="server"', 'executable="../server"'),
        ]:
            self.tools.write_text(data)
            self.assertIsNone(self.status()["compatible"])
            self.assertTrue(self.status()["can_locate"])
            self.assertNotEqual(
                self.exec_red(
                    "language", "tools", "demo", "--install", "--yes", check=False
                ).returncode,
                0,
            )
        self.tools.unlink()
        self.assertEqual(
            self.status("--locate", self.binary, "--yes")["status"], "found"
        )

    def test_tools_picker_cancel_stale_choice_and_retry(self):
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":languages reload\r")
        ed.sees("reloaded")
        ed.send("gcc")
        ed.sees("// example")
        ed.send("u")
        ed.wait(lambda: "// example" not in ed.screen)

        def select():
            ed.send(":LspStatus\r")
            ed.sees("outside_path")
            ed.send("\r")
            ed.sees("Use this installation")
            ed.send("Use this\r")
            ed.sees("y Approve")

        select()
        ed.send("\x1b")
        self.assertFalse(self.status()["can_forget"])
        select()
        self.tools.write_text(self.recipe.replace("2.1.0", "2.2.0"))
        ed.send("y")
        ed.sees("Tool source changed")
        self.assertFalse(self.status()["can_forget"])
        select()
        ed.send("y")
        ed.wait(lambda: (self.root / "ran").exists())
        self.assertEqual(self.status()["installed"], "v2.2.0")

    def test_interactive_approval_and_preservation_of_refusal(self):
        self.exec_red("plugin", "remove", "demo")
        self.manifest.write_text(
            self.manifest.read_text() + '[languages.demo.grammar]\npath="native.so"\n'
        )
        grammar = self.pack / "native.so"
        grammar.write_bytes(b"fixture (never loaded)")
        trust = self.root / "config/red-k1/trusted-grammars.json"

        def interactive(*args):
            master, slave = pty.openpty()
            try:
                subprocess.run(
                    [BINARY, "plugin", *args],
                    stdin=slave,
                    stdout=slave,
                    stderr=slave,
                    env=self.env,
                    cwd=self.root,
                    timeout=10,
                    check=True,
                )
            finally:
                os.close(slave)
                os.close(master)

        interactive("install", "--path", self.pack, "--no-trust-native-grammars")
        self.assertFalse(trust.exists())
        interactive("update", "demo")
        self.assertFalse(trust.exists())
        self.exec_red("plugin", "remove", "demo")
        interactive("install", "--path", self.pack)
        self.assertEqual(
            json.loads(trust.read_text())["grammars"][str(grammar)],
            hashlib.sha256(grammar.read_bytes()).hexdigest(),
        )
        grammar.write_bytes(b"changed")
        p = self.exec_red("--check-config", check=False)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("changed", p.stderr)

    def test_managed_upgrade_repair_and_rollback(self):
        # Keep this test offline. Only the transfer/probe process is a fixture.
        # The host computes its real selection, receipt and cache identity.
        import sys

        worker = self.root / "python3"
        worker.write_text(
            f"#!{sys.executable}\n"
            + """
import hashlib, json, pathlib, sys
spec = json.load(sys.stdin)
if spec['action'] == 'check':
    print(json.dumps({'version':'v4.0.0'}))
    sys.exit()
dest = pathlib.Path(spec['directory']) / 'demo-lsp'
dest.write_bytes(spec['version'].encode())
dest.chmod(0o755)
print(json.dumps({'executable':'demo-lsp','sha256':hashlib.sha256(dest.read_bytes()).hexdigest()}))
"""
        )
        worker.chmod(0o755)
        self.env["PATH"] = f"{self.root}:/usr/bin:/bin"
        self.tools.write_text(
            self.recipe.replace(
                'method="archive"', 'method="archive"\nupstream={github="demo/lsp"}'
            )
        )
        one = self.status("--install", "--yes")
        self.assertEqual(one["installed"], "v2.1.0")
        self.assertEqual(one["status"], "up_to_date")
        self.assertEqual(self.status("--update", "--yes")["path"], one["path"])
        checked = self.status("--check-updates")
        self.assertEqual(checked["latest"], "v4.0.0")
        self.assertIsNotNone(checked["upstream_checked_at"])
        self.tools.write_text(self.tools.read_text().replace("2.1.0", "2.2.0"))
        self.assertEqual(self.status()["status"], "upgrade_available")
        two = self.status("--update", "--yes")
        self.assertNotEqual(one["path"], two["path"])
        Path(two["path"]).write_text("changed")
        self.assertEqual(self.status()["status"], "altered")
        self.assertEqual(self.status("--rollback", "--yes")["path"], one["path"])
        self.assertEqual(self.status("--update", "--yes")["status"], "up_to_date")

    def test_local_formatter_precedes_saved_selection(self):
        with self.manifest.open("a") as f:
            f.write('[languages.demo.formatter]\ncommand="demo-format"\n')
        self.status("--role", "formatter", "--locate", self.binary, "--yes")
        project = self.root / "node_modules/.bin/demo-format"
        project.parent.mkdir(parents=True)
        project.write_bytes(self.binary.read_bytes())
        project.chmod(0o755)
        result = self.status("--role", "formatter", "--file", self.source)
        self.assertEqual(result["source"], "project")
        self.assertEqual(result["path"], str(project))
        self.assertFalse(result["can_locate"])
        self.assertFalse((self.root / "ran").exists())

    def test_cancel_download_preserves_the_active_choice(self):
        self.binary.write_text("#!/bin/sh\nsleep 10\n")
        self.status("--locate", self.binary, "--yes")
        self.env["PATH"] = f"{self.root}:/usr/bin:/bin"
        worker = self.root / "python3"
        worker.write_text('#!/bin/sh\ntouch "$HOME/downloading"\nsleep 8\n')
        worker.chmod(0o755)
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":LspUpdate\r")
        ed.sees("demo-lsp")
        ed.send("\r")
        ed.sees("Use recommended version")
        ed.send("recommended\r")
        ed.sees("y Approve")
        ed.send("y")
        ed.wait(lambda: (self.root / "downloading").exists())
        ed.send(":LspStatus\r")
        ed.sees("Cancel tool operation")
        ed.send("\r")
        ed.wait(lambda: not list((self.root / "config/red-k1").glob(".cancel-*")))
        ed.send(":messages\r")
        ed.sees("cancelled")
        self.assertEqual(self.status()["path"], str(self.binary))
        self.assertEqual(list((self.root / "data/red-k1/tools").iterdir()), [])

    def test_native_source_change_between_review_and_install(self):
        self.exec_red("plugin", "remove", "demo")
        self.manifest.write_text(
            self.manifest.read_text() + '[languages.demo.grammar]\npath="native.so"\n'
        )
        grammar = self.pack / "native.so"
        grammar.write_bytes(b"fixture (never loaded)")
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":plugins\r")
        ed.sees("Add custom source")
        ed.send("custom\r")
        ed.sees("owner/repo")
        ed.send("./pack\r")
        ed.sees("Install with syntax highlighting")
        grammar.write_bytes(b"changed during preview")
        ed.send("\r")
        ed.sees("Package changed")
        self.assertFalse((self.root / "config/red-k1/trusted-grammars.json").exists())
        self.assertFalse(
            (self.root / "config/red-k1/plugins/demo/.red-install.json").exists()
        )
