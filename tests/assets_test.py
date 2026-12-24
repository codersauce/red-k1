"""Exercise embedded assets with no checkout in the process's working directory."""

import json
import stat
from pathlib import Path
import subprocess
import tempfile
import unittest

from cli_report import capture
from terminal_test import BINARY, Editor, ROOT


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="rka")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.user = self.root / "config/red-k1"
        self.runtime = self.root / "external"
        self.env = dict(
            HOME=temp.name,
            XDG_CONFIG_HOME=str(self.user.parent),
            RED_RUNTIME=str(self.runtime),
            PATH="/usr/bin:/bin",
        )

    def cli(self, *args, check=True):
        return subprocess.run(
            [BINARY, *args],
            env=self.env,
            cwd=self.root,
            check=check,
            timeout=10,
            capture_output=True,
            text=True,
        )

    def test_runtime_listing_and_precedence(self):
        first = self.cli("--runtime-files").stdout
        self.assertEqual(first.count("embedded\n"), 147)
        settings = {"colors": {"editor.background": "#182736"}, "tokenColors": []}
        path = self.runtime / "themes/red.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(settings))
        self.cli("--eject", "red.json")
        override = self.user / "themes/red.json"
        self.assertEqual(override.read_bytes(), path.read_bytes())
        override.write_text('{"colors":{"editor.background":"#183858"},"tokenColors":[]}')
        self.assertNotEqual(self.cli("--eject", "red.json", check=False).returncode, 0)
        self.assertRegex(
            self.cli("--runtime-files").stdout,
            r"red\.json +user +\(shadows runtime, embedded\)",
        )
        app = Editor(self.root, [], self.env)
        self.addCleanup(app.close)
        app.wait(lambda: app.frames > 0)
        self.assertIn(b"24;56;88", app.raw)
        app.quit()
        self.cli("--eject-force", "themes/red.json")
        self.assertEqual(override.read_bytes(), path.read_bytes())

    def test_runtime_reports_style_each_stream_independently(self):
        path = self.runtime / "themes/red.json"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"{}")

        def report(*args, terminals):
            return capture([BINARY, *args], self.root, self.env, terminals)

        code, out, err = report("--eject", "red.json", terminals=(1,))
        self.assertEqual((code, err), (0, b""))
        self.assertIn(b"\x1b[32m" + "✓".encode() + b"\x1b[0m Ejected \x1b[1m", out)
        code, out, err = report("--eject", "red.json", terminals=(2,))
        self.assertEqual((code, out), (1, b""))
        self.assertTrue(err.startswith(b"\x1b[1;31mError:\x1b[0m "))
        code, out, err = report("--runtime-files", terminals=(1,))
        self.assertEqual((code, err), (0, b""))
        self.assertIn(b"\x1b[1;36muser\x1b[0m", out)
        self.assertIn(b"\x1b[2m(shadows runtime, embedded)\x1b[0m", out)
        self.assertNotIn(b"\x1b", report("--runtime-files", terminals=(2,))[1])
        self.assertNotIn(b"\x1b", report("--eject", "red.json", terminals=(1,))[2])

    def test_module_closure_and_legacy_spelling(self):
        self.cli("--eject", "plugins/neotree.hk")
        plugin = self.user / "plugins"
        for original in (ROOT / "runtime/plugins").glob("neotree*/**/*.lua"):
            relative = original.relative_to(ROOT / "runtime/plugins")
            self.assertEqual((plugin / relative).read_bytes(), original.read_bytes())
        self.assertTrue((plugin / "neotree/navigation.lua").exists())
        self.assertTrue((plugin / "neotree.lua").exists())
        (plugin / "neotree.lua").rename(plugin / "neotree.hk")
        self.assertRegex(
            self.cli("--runtime-files").stdout,
            r"neotree\.hk +user +\(shadows embedded\)",
        )

    def test_preflight_leaves_existing_modules_untouched(self):
        module = self.user / "plugins/git/commands.lua"
        module.parent.mkdir(parents=True)
        module.write_text("-- local\n")
        self.assertNotEqual(self.cli("--eject", "git.lua", check=False).returncode, 0)
        self.assertEqual(module.read_text(), "-- local\n")
        self.assertFalse((self.user / "plugins/git.lua").exists())
        self.assertEqual(list(module.parent.iterdir()), [module])

    def test_preflight_leaves_no_empty_directories_on_module_conflict(self):
        source = self.runtime / "plugins/demo"
        for name in ("a", "b", "z"):
            (source / name).mkdir(parents=True)
            (source / name / "file.lua").write_bytes(b"return 1")
        (source.parent / "demo.lua").write_bytes(b"return {}")
        target = self.user / "plugins/demo"
        for name in ("a", "b", "z"):
            with self.subTest(name=name):
                conflict = target / name / "file.lua"
                conflict.parent.mkdir(parents=True)
                conflict.write_bytes(b"keep")
                self.assertEqual(self.cli("--eject", "demo.lua", check=False).returncode, 1)
                self.assertEqual(conflict.read_bytes(), b"keep")
                self.assertEqual(set(target.rglob("*")), {conflict.parent, conflict})
                self.assertFalse((target.parent / "demo.lua").exists())
                conflict.unlink()
                conflict.parent.rmdir()

    def test_export_does_not_follow_an_ancestor_of_an_existing_module_directory(self):
        source = self.runtime / "plugins/demo/branch/z.lua"
        source.parent.mkdir(parents=True)
        source.write_text("return 9")
        (self.runtime / "plugins/demo.lua").write_text("return {}")
        outside = self.root / "outside"
        target = outside / "branch/z.lua"
        target.parent.mkdir(parents=True)
        plugins = self.user / "plugins"
        plugins.mkdir(parents=True)
        (plugins / "demo").symlink_to(outside, target_is_directory=True)
        for existing in (False, True):
            if existing:
                target.write_bytes(b"keep")
            for command in ("--eject", "--eject-force"):
                with self.subTest(existing=existing, command=command):
                    result = self.cli(command, "demo.lua", check=False)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(list(plugins.iterdir()), [plugins / "demo"])
                    self.assertTrue((plugins / "demo").is_symlink())
                    self.assertEqual(list(outside.iterdir()), [target.parent])
                    self.assertEqual(list(target.parent.iterdir()), [target] if existing else [])
                    if existing:
                        self.assertEqual(target.read_bytes(), b"keep")

    def test_force_replaces_only_the_chosen_entry_and_preserves_permissions(self):
        source = self.runtime / "themes/demo.json"
        source.parent.mkdir(parents=True)
        source.write_bytes(b'{"name":"new"}')
        owner = self.root / "original"
        owner.write_bytes(b"keep")
        owner.chmod(0o640)
        target = self.user / "themes/demo.json"
        target.parent.mkdir(parents=True)
        target.hardlink_to(owner)
        self.cli("--eject-force", "demo.json")
        self.assertEqual(owner.read_bytes(), b"keep")
        self.assertFalse(owner.samefile(target))
        self.assertEqual(target.read_bytes(), source.read_bytes())
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o640)
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_export_above_the_language_server_edit_limit(self):
        source = self.runtime / "plugins/large.lua"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"--" + b"z" * (16 * 1024 * 1024))
        self.cli("--eject", "large.lua")
        target = self.user / "plugins/large.lua"
        self.assertEqual(target.read_bytes(), source.read_bytes())
        source.write_bytes(b"return {}")
        self.cli("--eject-force", "large.lua")
        self.assertEqual(target.read_bytes(), source.read_bytes())

    def test_rejects_escape_and_symlink_destinations(self):
        destination = self.user / "themes"
        destination.mkdir(parents=True)
        other = self.root / "other"
        other.write_text("unchanged")
        (destination / "red.json").symlink_to(other)
        for name in [
            "red.json",
            "../red.json",
            "plugins/../git.lua",
            "themes/sub/red.json",
            "/absolute.json",
            "themes/git.lua",
            "../../.ssh/foo.lua",
        ]:
            with self.subTest(name=name):
                self.assertNotEqual(
                    self.cli("--eject-force", name, check=False).returncode, 0
                )
        self.assertEqual(other.read_text(), "unchanged")
