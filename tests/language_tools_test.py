"""Exercise language tools and digest-bound approval through the CLI and TUI."""

import hashlib
import json
import os
from pathlib import Path
import pty
import subprocess
import tempfile
import time
import unittest

from language_tool_fixture import demo_pack, enable_profiles
from parity.package_terminal import terminal
from terminal_test import BINARY, Editor


def confirm_setup(editor):
    # Red ignores Enter for 350 ms to absorb the opening key burst.
    time.sleep(0.4)
    editor.send("\r")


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
        self.pack, self.binary = demo_pack(self.root)
        self.manifest = self.pack / "red-plugin.toml"
        self.tools = self.pack / "red-tools.toml"
        self.recipe = self.tools.read_text()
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

    def test_disabled_pack_cannot_supply_file_associations(self):
        # .demo is already recognized as Maxima by the default detector.
        data = self.manifest.read_text().replace('extensions=["demo"]', 'extensions=["qexample"]')
        self.manifest.write_text(data)
        source = self.source.with_suffix(".qexample")
        source.write_bytes(self.source.read_bytes())

        def detected():
            return json.loads(self.exec_red("language", "detect", "--json", source).stdout)["filetype"]

        self.assertEqual(detected(), "demo")
        cfg = self.root / "config/red-k1/config.toml"
        cfg.write_text('disabled_plugins=["demo"]\n')
        self.assertEqual(self.status()["status"], "disabled")
        self.assertIsNone(detected())
        ed = Editor(self.root, ["-c", "formatting.on_save=false", source.name], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":ft\r")
        ed.sees("Auto unknown (unknown)")
        ed.send("\x1b")
        ed.wait(lambda: "Auto " not in ed.screen)
        ed.send("gcc")
        ed.send(":w!\r", frame=False)
        ed.saved(source)
        self.assertEqual(source.read_bytes(), b"example\n")
        self.assertFalse((self.root / "ran").exists())

    def check_selected_tool(self, profile):
        # This fixture only asks for status. Do not run the file under test.
        target = self.root / "selected tool"
        store = self.root / "config/red-k1/language-tools.json"
        data = bytes(range(256)) * 513 + b"\r\nend"
        target.write_bytes(data)
        target.chmod(0o700)
        chosen = self.status("--locate", target, "--yes")
        self.assertEqual(chosen["path"], str(target))
        raw = json.loads(store.read_bytes())
        record, = raw.values()
        tool = record["active"]
        if profile:
            tool = tool["nodes"]["demo"]
        digest = hashlib.sha256(data).hexdigest()
        self.assertEqual(tool["sha256"], digest)
        self.assertFalse((self.root / "demo-lsp").exists())

        # Equal sizes and a matching prefix cannot authorize a replacement.
        target.write_bytes(data[:-1] + b"!")
        self.assertEqual(self.status()["status"], "altered")
        target.write_bytes(data)
        self.assertEqual(self.status(), chosen)
        old = store.read_bytes()
        for invalid in (self.root, self.source, self.root / "missing" / "subdir"):
            result = self.exec_red("language", "tools", "demo", "--locate", invalid, "--yes", check=False)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(store.read_bytes(), old)

        # Older K1 selections carried a path but no digest. Never bless
        # whichever file happens to be at that path on the next startup.
        del tool["sha256"]
        store.write_text(json.dumps(raw))
        self.assertEqual(self.status()["status"], "altered")
        self.assertEqual(self.status("--locate", target, "--yes")["status"], chosen["status"])
        self.assertIn(digest, store.read_text())

    def test_selected_tool_is_bound_to_the_complete_file(self):
        self.check_selected_tool(profile=False)

    def test_selected_profile_primary_is_bound_to_the_complete_file(self):
        self.profiles()
        self.check_selected_tool(profile=True)

    def test_tool_report_uses_the_project_before_a_file_exists(self):
        missing = self.root / "new" / "nested" / "source.demo"
        report = self.status("--file", missing)
        self.assertEqual(report["project"], str(self.root))
        self.assertFalse(missing.parent.exists())
        missing.parent.mkdir(parents=True)
        (missing.parent.parent / "build.demo").touch()
        report = self.status("--file", missing)
        self.assertEqual(report["project"], str(missing.parent.parent))
        self.assertFalse(missing.exists())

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
        forgotten = self.status("--forget", "--yes")
        self.assertEqual(forgotten["status"], "outside_path")
        self.assertFalse(forgotten["can_rollback"])
        denied = self.exec_red("language", "tools", "demo", "--rollback", "--yes", check=False)
        self.assertNotEqual(denied.returncode, 0)
        self.assertFalse(self.status()["can_forget"])
        self.assertTrue(self.binary.exists())

    def test_project_and_explicit_override(self):
        a = self.root / "a"
        a.mkdir()
        # Give the nested project a distinct marker. Without it both
        # files share the server's working-directory selection.
        (a / "build.demo").touch()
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

    def test_language_commands_inspect_without_enabling_a_server(self):
        ed = Editor(self.root, ["file.demo", "-c", 'keys.normal.F6={PluginManagerSelect="servers:demo"}'], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(" ?:LspSetup")
        ed.sees("Set up language server")
        ed.send("\r")
        ed.sees("Enable Demo language support?")
        ed.send("\x1b")
        ed.wait(lambda: "Enable Demo language support?" not in ed.screen)
        for keys in (" ?language tools\r", "\x1b[17~"):
            ed.send(keys)
            ed.sees("Found outside PATH")
            ed.sees("demo-lsp")
            ed.send("\x1b")
            ed.wait(lambda: "Language tools" not in ed.screen)
        ed.send(":LspSetup nonexistent\r")
        ed.sees("No server needs setup.")
        self.assertFalse(self.status()["can_forget"])
        self.assertFalse((self.root / "ran").exists())
        self.assertEqual(self.source.read_bytes(), b"example\n")
        ed.quit()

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
            ed.sees("Found outside PATH")
            ed.send("demo\r")
            ed.sees("Enable Demo language support?")
            ed.sees("Nothing to download.")
            ed.sees("Enter Use this server")

        select()
        ed.send("\x1b")
        self.assertFalse(self.status()["can_forget"])
        select()
        self.tools.write_text(self.recipe.replace("2.1.0", "2.2.0"))
        confirm_setup(ed)
        ed.sees("Tool source changed")
        self.assertFalse(self.status()["can_forget"])
        select()
        confirm_setup(ed)
        ed.wait(lambda: (self.root / "ran").exists())
        self.assertEqual(self.status()["installed"], "v2.2.0")

    def test_terminal_tool_selection_accepts_only_an_explicit_yes(self):
        args = ["language", "tools", "demo", "--locate", self.binary, "--json"]
        for reply in (b"\r", b"\x04", b"no\r", b"yep\r", b"yEs\r"):
            with self.subTest(reply=reply):
                code, output, asked = terminal(self.root, BINARY, args, reply)
                self.assertTrue(asked)
                accepted = reply == b"yEs\r"
                self.assertEqual(code, 0 if accepted else 1)
                self.assertEqual(self.status()["can_forget"], accepted)
                if not accepted:
                    self.assertIn(b"\x1b[1;31mError:\x1b[0m Cancelled", output)
        self.assertFalse((self.root / "ran").exists())

    def test_interactive_install_reports_the_inactive_grammar_and_how_to_approve_it(self):
        self.exec_red("plugin", "remove", "demo")
        self.manifest.write_text(self.manifest.read_text() + '[languages.demo.grammar]\npath="native.bin"\n')
        native = self.pack / "native.bin"
        native.write_bytes(b"plain text fixture")
        trust = self.root / "config/red-k1/trusted-grammars.json"
        code, output, _ = terminal(self.root, BINARY, ["plugin", "install", "--path", self.pack])
        self.assertEqual(code, 0)
        self.assertIn(b"Native code left inactive.", output)
        self.assertIn(b"red-k1 language trust demo", output)
        self.assertIn(b"Installed \x1b[1mdemo\x1b[0m", output)
        self.assertFalse(trust.exists())
        self.exec_red("language", "trust", "demo")
        self.assertEqual(json.loads(trust.read_bytes())["grammars"], {
            str(native): hashlib.sha256(native.read_bytes()).hexdigest(),
        })
        code, output, _ = terminal(self.root, BINARY, ["plugin", "update", "demo"])
        self.assertEqual(code, 0)
        self.assertNotIn(b"Native code left inactive.", output)
        self.exec_red("language", "untrust", "demo")
        self.assertEqual(json.loads(trust.read_bytes())["grammars"], {})
        self.assertFalse((self.root / "ran").exists())

    def test_each_new_or_changed_native_grammar_needs_explicit_approval(self):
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
        self.assertFalse(trust.exists())
        interactive("update", "demo")
        interactive("update", "--all")
        self.assertFalse(trust.exists())
        interactive("update", "demo", "--trust-native-grammars")
        before = trust.read_bytes()
        self.assertEqual(
            json.loads(before)["grammars"][str(grammar)],
            hashlib.sha256(grammar.read_bytes()).hexdigest(),
        )
        grammar.write_bytes(b"changed")
        interactive("update", "demo")
        interactive("update", "--all")
        self.exec_red("plugin", "update", "demo")
        self.exec_red("plugin", "update", "--all")
        self.assertEqual(trust.read_bytes(), before)
        p = self.exec_red("--check-config", check=False)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(p.stderr, "Error: configuration validation failed with 1 problem(s)\n")
        self.assertIn("CFG401 error at languages.demo: ", p.stdout)
        self.assertIn(f"native grammar {grammar} changed since its approval", p.stdout)
        self.assertEqual(trust.read_bytes(), before)
        self.exec_red("plugin", "update", "demo", "--trust-native-grammars")
        self.assertEqual(
            json.loads(trust.read_text())["grammars"][str(grammar)],
            hashlib.sha256(grammar.read_bytes()).hexdigest(),
        )
        self.exec_red("language", "untrust", str(grammar))
        interactive("update", "demo")
        self.assertNotIn(str(grammar), json.loads(trust.read_text())["grammars"])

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
        unchanged = self.exec_red("language", "tools", "demo", "--update", "--yes", check=False)
        self.assertNotEqual(unchanged.returncode, 0)
        self.assertIn("Action unavailable", unchanged.stderr)
        self.assertEqual(self.status()["path"], one["path"])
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
        ed.send(":LspUpdate demo\r")
        ed.sees("demo · lsp · demo-lsp")
        ed.send("\r")
        ed.sees("Use recommended version")
        ed.send("recommended\r")
        ed.sees("y Apply")
        ed.send("y")
        ed.wait(lambda: (self.root / "downloading").exists())
        ed.send(":LspStatus\r")
        ed.sees("Cancel tool operation")
        ed.send("\r")
        ed.wait(lambda: not list((self.root / "config/red-k1").glob(".cancel-*")))
        ed.send(":messages\r")
        ed.sees("cancelled")
        self.assertEqual(self.status()["path"], str(self.binary))
        self.assertEqual(list((self.root / "data/red-k1/language-tools").iterdir()), [])

    def test_package_review_defaults_to_skipping_new_and_changed_native_code(self):
        self.exec_red("plugin", "remove", "demo")
        with self.manifest.open("a") as manifest:
            manifest.write('[languages.demo.grammar]\npath="native.so"\n')
        library = self.pack / "native.so"
        library.write_bytes(b"test input, not executable code")
        cfg = self.root / "config/red-k1"
        trust = cfg / "trusted-grammars.json"
        (self.root / "unrelated.txt").write_text("untouched\n")

        def open_manager():
            ed = Editor(self.root, ["unrelated.txt"], self.env)
            self.addCleanup(ed.close)
            ed.sees("untouched")
            ed.send(":plugins\r")
            ed.sees("Add custom source")
            return ed

        ed = open_manager()
        ed.send("custom\r")
        ed.sees("owner/repo")
        ed.send("./pack\r")
        ed.sees("Skip approval")
        confirm_setup(ed)
        ed.sees("Installed")
        self.assertTrue((cfg / "plugins/demo/.red-install.json").is_file())
        self.assertFalse(trust.exists())
        ed.send("\x1b")
        ed.quit()

        self.exec_red("plugin", "update", "demo", "--trust-native-grammars")
        old = trust.read_bytes()
        library.write_bytes(b"local rebuild")
        ed = open_manager()
        ed.send("demo\r")
        ed.sees("Check for updates")
        ed.send("update\r")
        ed.sees("Approve 1 updated grammar.")
        confirm_setup(ed)
        ed.sees("Updated")
        self.assertEqual(trust.read_bytes(), old)
        self.assertEqual((self.root / "unrelated.txt").read_bytes(), b"untouched\n")
        ed.send("\x1b")
        ed.quit()

    def test_native_source_change_between_review_and_install(self):
        self.exec_red("plugin", "remove", "demo")
        self.manifest.write_text(
            self.manifest.read_text() + '[languages.demo.grammar]\npath="native.so"\n'
        )
        grammar = self.pack / "native.so"
        grammar.write_bytes(b"fixture (never loaded)")
        second = self.pack / "second.so"
        second.write_bytes(b"second grammar")
        with self.manifest.open("a") as manifest:
            manifest.write('[languages.aux.grammar]\npath="second.so"\n')
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":plugins\r")
        ed.sees("Add custom source")
        ed.send("custom\r")
        ed.sees("owner/repo")
        ed.send("./pack\r")
        ed.sees("Skip approval")
        second.write_bytes(b"changed during preview")
        confirm_setup(ed)
        ed.sees("Package changed")
        self.assertFalse((self.root / "config/red-k1/trusted-grammars.json").exists())
        self.assertFalse(
            (self.root / "config/red-k1/plugins/demo/.red-install.json").exists()
        )

    def profiles(self):
        enable_profiles(self.tools, self.binary, self.env)

    def test_profile_dependency_order_and_project_selection(self):
        self.profiles()
        report = self.status("--profile", "other", "--file", self.source, "--yes")
        self.assertEqual(report["active_profile"], "other")
        self.assertEqual(report["command"], "alt-lsp")
        (other,) = [p for p in report["profiles"] if p["name"] == "other"]
        self.assertEqual(other["enabled"], [])
        self.assertEqual(
            [r["id"] for r in other["requirements"] if r["required"]],
            ["sdk", "sdk-extra", "alternative"],
        )
        self.assertEqual(self.status()["active_profile"], "default")
        self.assertFalse((self.root / "alt-lsp").exists())
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.wait(lambda: (self.root / "alt-lsp").exists())
        self.assertFalse((self.root / "helper-lsp").exists())
        ed.quit()
        report = self.status("--file", self.source, "--profile", "off", "--yes")
        self.assertEqual(report["status"], "disabled")
        self.assertEqual(
            self.status("--file", self.source, "--rollback", "--yes")["active_profile"],
            "other",
        )
        invalid = self.exec_red(
            "language", "tools", "demo", "--json", "--file", self.source,
            "--optional", "helper", "--yes", check=False,
        )
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("--profile <PROFILE>", invalid.stderr)
        unchanged = self.status("--file", self.source)
        self.assertEqual(unchanged["active_profile"], "other")
        self.assertEqual(next(p for p in unchanged["profiles"] if p["name"] == "other")["enabled"], [])
        report = self.status("--file", self.source, "--profile", "other", "--optional", "helper", "--yes")
        self.assertEqual(
            next(p for p in report["profiles"] if p["name"] == "other")["enabled"],
            ["helper"],
        )

    def test_invalid_profiles_never_hide_the_manifest(self):
        self.profiles()
        raw = self.tools.read_text()
        for dep in ("missing", "alternative"):
            self.tools.write_text(
                raw.replace('requires=["sdk"]', f'requires=["{dep}"]')
            )
            report = self.status()
            self.assertNotIn("active_profile", report)
            self.assertIn("Ignoring", report["instructions"])
            self.assertEqual(report["command"], "demo-lsp")
        self.tools.write_text(raw)
        self.binary.with_name("sdk-extra").unlink()
        result = self.exec_red(
            "language", "tools", "demo", "--profile", "other", "--yes", check=False
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.status()["active_profile"], "default")

    def test_missing_optional_companion_keeps_primary_usable(self):
        self.profiles()
        self.binary.with_name("helper-lsp").unlink()
        report = self.status("--profile", "other", "--optional", "helper", "--yes")
        self.assertEqual(report["active_profile"], "other")
        self.assertIn("Skipped optional helper", report["instructions"])
        other = next(p for p in report["profiles"] if p["name"] == "other")
        self.assertEqual(other["enabled"], [])

    def test_rust_glancer_explicit_configuration_preserves_options_and_repairs_only_its_toolchain(
        self,
    ):
        self.profiles()
        cfg = self.root / "config/red-k1/config.toml"
        text = """[lsp.servers.rust]
command="rust-glancer"
args=["lsp"]
language_id="rust"
file_extensions=["rs"]
root_markers=["Cargo.toml",".git"]
[lsp.servers.rust.initialization_options.diagnostics]
onSave=true
"""
        cfg.write_text(text)
        self.binary.with_name("rust-glancer").symlink_to(self.binary)
        rustup = self.binary.with_name("rustup")
        rustup.write_text("""#!/bin/sh
echo "$@" >> "$HOME/actions"
dir="$RUSTUP_HOME/toolchains/$5/lib/rustlib/src/rust/library/core/src"
mkdir -p "$dir" && touch "$dir/lib.rs"
""")
        rustup.chmod(0o755)
        rust = self.root / ".rustup"
        rust.mkdir()
        (rust / "settings.toml").write_text(
            'default_host_triple="x86_64-unknown-linux-gnu"\ndefault_toolchain="stable"\n'
        )
        for name in ("stable", "nightly"):
            tools = rust / ("toolchains/" + name + "-x86_64-unknown-linux-gnu/bin")
            tools.mkdir(parents=True)
            (tools / "rustc").write_text("")
        (self.root / "rust-toolchain.toml").write_text(
            '[toolchain]\nchannel="nightly"\n'
        )

        def report(*args):
            return json.loads(
                self.exec_red("language", "tools", "rust", "--json", *args).stdout
            )[0]

        result = report()
        self.assertEqual(result["active_profile"], "glancer")
        self.assertEqual(result["status"], "component_missing")
        self.assertFalse(result["can_locate"])
        self.assertFalse((self.root / "actions").exists())
        result = report("--install", "--yes")
        self.assertEqual(result["command"], "rust-glancer")
        self.assertEqual(
            (self.root / "actions").read_text(),
            "component add rust-src --toolchain nightly-x86_64-unknown-linux-gnu\n",
        )
        self.assertEqual(cfg.read_text(), text)
        (self.root / "rust-toolchain.toml").unlink()
        self.assertEqual(report()["status"], "component_missing")
        self.assertFalse((self.root / "ran").exists())

    def test_profile_picker_includes_optional_and_can_cancel(self):
        self.profiles()
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":LspInstall demo\r")
        ed.sees("demo · lsp · demo-lsp")
        ed.send("\r")
        ed.sees("Profiles and prerequisites")
        ed.send("profiles\r")
        ed.sees("other")
        ed.send("other\r")
        ed.sees("[ ] helper")
        ed.send("helper\r")
        ed.sees("[x] helper")
        ed.send("Use profile\r")
        ed.sees("Use other for demo")
        ed.sees("sdk · Keep")
        ed.sees("helper · Keep")
        ed.send("\x1b")
        ed.sees("Profiles and prerequisites")
        ed.send("\x1b")
        ed.wait(lambda: "Profiles and prerequisites" not in ed.screen)
        self.assertEqual(self.status()["active_profile"], "default")
        self.assertFalse((self.root / "alt-lsp").exists())
        self.assertFalse((self.root / "helper-lsp").exists())
        ed.quit()

    def test_profile_validation_and_stale_launch(self):
        self.profiles()
        raw = self.tools.read_text()
        invalid = [
            raw.replace('command="demo-lsp"', 'command="demo-lsp"\nargs=["--other"]'),
            raw.replace('companions=["helper"]', 'companions=["alternative"]'),
            raw.replace('companions=["helper"]', 'companions=["helper","helper"]'),
            raw.replace(
                'command="sdk"',
                'command="sdk"\nmethod="rustup-component"\ncomponent="rust-src"\nscope="project-toolchain"',
            ),
        ]
        for data in invalid:
            self.tools.write_text(data)
            report = self.status()
            self.assertNotIn("active_profile", report)
            self.assertIn("Ignoring", report["instructions"])
        self.tools.write_text(raw)
        self.status("--profile", "other", "--yes")
        self.tools.write_text(
            raw.replace('command="alt-lsp"', 'command="alt-lsp"\nargs=["new"]')
        )
        report = self.status()
        self.assertEqual(report["active_profile"], "default")
        self.assertIn("changed", report["instructions"])
        self.assertFalse((self.root / "ran").exists())

    def test_opening_enter_cannot_enable_a_server_before_review(self):
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("DEMO server found")
        ed.send(":LspSetup\r\r", frame=False)
        ed.sees("Enter Use this server")
        ed.send("\x1b")
        ed.wait(lambda: "Enable Demo language support?" not in ed.screen)
        self.assertFalse(self.status()["can_forget"])
        self.assertFalse((self.root / "ran").exists())

    def test_setup_footer_clicks_follow_the_wrapped_actions(self):
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("DEMO server found")

        def click(label):
            ed.sees(label)
            row, text = next((y, text) for y, text in ed.lines.items() if label in text)
            col = text.index(label) + 2
            ed.send(f"\x1b[<0;{col};{row}M\x1b[<0;{col};{row}m")

        ed.send(":LspSetup\r")
        ed.sees("Use this server")
        ed.resize(36, 18)
        ed.wait(lambda: any("More options" in line and "Use this server" not in line
                            for line in ed.lines.values()))
        click("Not now")
        ed.wait(lambda: "More options" not in ed.screen)
        self.assertFalse(self.status()["can_forget"])
        self.assertFalse((self.root / "ran").exists())
        ed.send(":LspSetup\r")
        click("More options")
        ed.sees("Locate executable")
        ed.send("\x1b")
        ed.send(":LspSetup\r")
        ed.sees("Use this server")
        time.sleep(0.4)
        click("Use this server")
        ed.wait(lambda: self.status()["can_forget"])
        # Approval is persisted before the editor starts the server. Let
        # the fixture write its launch marker before removing its home.
        ed.wait(lambda: (self.root / "ran").is_file())
        ed.quit()

    def test_setup_hint_click_advanced_and_stale_candidate(self):
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("DEMO server found")
        self.assertIn("NORMAL", ed.screen)
        x = ed.lines[ed.rows].index("[Enable]") + 3
        ed.send(f"\x1b[<0;{x};{ed.rows}M")
        ed.sees("Enable Demo language support?")
        ed.sees("demo-lsp v2.1.0")
        ed.sees("Red found demo-lsp v2.1.0 (recommended).")
        ed.sees("Esc Not now")
        ed.sees("Tab More options")
        ed.send("\t")
        ed.sees("Locate executable")
        self.assertNotIn("Install recommended version", ed.screen)
        ed.send("\x1b")
        ed.send(":LspSetup\r")
        ed.sees("Nothing to download.")
        self.binary.write_text("#!/bin/sh\nsleep 1\n")
        confirm_setup(ed)
        ed.sees("Server changed")
        self.assertFalse(self.status()["can_forget"])
        ed.send(":LspSetup demo\r")
        ed.sees("Nothing to download.")
        self.assertNotIn("v2.1.0", ed.screen)
        confirm_setup(ed)
        ed.wait(lambda: self.status()["can_forget"])
        ed.wait(lambda: "NORMAL" in ed.screen and "reloaded" in ed.screen)
        self.assertNotIn("[Enable]", ed.screen)

    def test_setup_offers_a_choice_and_reviews_downloads(self):
        extra = self.root / ".cargo/bin/demo-lsp"
        extra.parent.mkdir(parents=True)
        extra.write_bytes(self.binary.read_bytes())
        extra.chmod(0o755)
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("example")
        ed.send(":LspSetup\r")
        ed.sees("Enter Choose a server")
        confirm_setup(ed)
        ed.sees("Enter to use this server")
        ed.send("\x1b")
        ed.sees("NORMAL")
        self.binary.unlink()
        extra.unlink()
        ed.send(":LspSetup\r")
        ed.sees("Enter Install missing tools")
        confirm_setup(ed)
        ed.sees("https://github.com/demo/lsp/releases/")
        ed.sees("y Apply")
        ed.send("\x1b")
        self.assertFalse(self.status()["can_forget"])

    def test_messages_can_open_setup_but_disabled_servers_stay_quiet(self):
        ed = Editor(self.root, ["file.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("[Enable]")
        ed.send(":messages\r")
        ed.sees("Press Enter to set up")
        ed.send("\r")
        ed.sees("Use this server")
        ed.send("\x1b")
        ed.wait(lambda: "NORMAL" in ed.screen and "[Enable]" not in ed.screen)
        self.assertFalse(self.status()["can_forget"])
        ed.quit()
        disabled = Editor(self.root, ["-c", "lsp.enabled=false", "file.demo"], self.env)
        self.addCleanup(disabled.close)
        disabled.sees("example")
        self.assertNotIn("[Enable]", disabled.screen)
        disabled.send(":LspSetup\r")
        disabled.sees("No server needs setup")
        self.assertFalse((self.root / "ran").exists())
        disabled.quit()
