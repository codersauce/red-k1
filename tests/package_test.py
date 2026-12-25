"""Exercise local installs without modifying the checkout or the user's config."""

import hashlib
import io
import json
import tarfile
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from terminal_test import BINARY, Editor, ROOT


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-pkg-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(self.root),
            "XDG_CONFIG_HOME": str(self.root / "config"),
            "XDG_STATE_HOME": str(self.root / "state"),
        }
        self.dir = self.root / "config/red-k1/plugins"
        self.lua = self.root / "external"
        self.lua.mkdir()
        shutil.copy(ROOT / "tests/panel.lua", self.lua / "init.lua")
        self.manifest = self.lua / "red-plugin.toml"
        self.manifest.write_text(
            'schema_version = 1\n[plugin]\nid="hello-panel"\nname="Hello"\n'
            'version="0.1.0"\nred_api="^0.23.0"\nentry="init.lua"\n'
            '[activation]\ncommands=["HelloPanel"]\n'
            '[keymaps.normal]\n"Space H"="HelloPanel"\n'
        )
        (self.root / "file.txt").write_text("first\n")

    def cli(self, *args, check=True):
        return subprocess.run(
            [BINARY, "plugin", *args],
            check=check,
            env=self.env,
            cwd=self.root,
            timeout=15,
            capture_output=True,
            text=True,
        )

    def editor(self):
        e = Editor(self.root, ["file.txt"])
        self.addCleanup(e.close)
        e.sees("NORMAL")
        return e

    def test_install_without_bindings_preserves_builtin_window_and_motion_prefixes(self):
        manifest = self.manifest.read_text().split("[keymaps.normal]")[0]
        self.manifest.write_text(manifest)
        self.cli("install", "--path", self.lua)
        (self.root / "other.txt").write_text("left\nright\n")
        ed = self.editor()
        ed.send(":vs other.txt\r", frame=False)
        ed.sees("[2/2]")
        ed.send("\x17h", frame=False)
        ed.sees("[1/2]")
        ed.send("\x17l", frame=False)
        ed.sees("[2/2]")
        ed.send("G", frame=False)
        ed.sees("2:1")
        ed.send("gg", frame=False)
        ed.sees("1:1")
        ed.send("i!", frame=False)
        ed.sees("!left")
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        ed.quit(":wqa!\r")
        self.assertEqual((self.root / "file.txt").read_text(), "first\n")
        self.assertEqual((self.root / "other.txt").read_text(), "!left\nright\n")

    def catalog(
        self, *, bad_path=None, link=False, wrong_size=False, wrong_digest=False, grammar=None, wrong_grammar=False
    ):
        # Transfer fixtures are local. Use the production gzip and archive reader.
        curl = self.root / "curl"
        curl.write_text(
            '#!/bin/sh\ncase "$@" in\n'
            '*test-catalog.json) cat "$HOME/catalog.json" ;;\n'
            '*) cat "$HOME/package.tgz" ;;\nesac\n'
        )
        curl.chmod(0o755)
        self.env["PATH"] = f"{self.root}:/usr/bin:/bin"
        name = "language-test"
        archive = self.root / "package.tgz"
        with tarfile.open(archive, "w:gz", format=tarfile.USTAR_FORMAT) as stream:

            def add(path, data):
                info = tarfile.TarInfo(path)
                info.size = len(data)
                stream.addfile(info, io.BytesIO(data))

            if grammar is not None:
                add("parser.bin", grammar)
            parser = b'path="parser.bin"' if grammar is not None else b'builtin="json"'
            add(
                "red-plugin.toml",
                b'[plugin]\nid="language-test"\nname="Language"\nversion="1.2.3"\n'
                b'red_api="^0.23.0"\n[languages.demo]\nextensions=["demo"]\n'
                b'[languages.demo.grammar]\n' + parser + b'\n',
            )
            add("LICENSE", b"example")
            if bad_path:
                add(bad_path, b"rejected")
            if link:
                info = tarfile.TarInfo("other")
                info.type = tarfile.SYMTYPE
                info.linkname = "../outside"
                stream.addfile(info)
        payload = archive.read_bytes()
        artifact = dict(
            url="https://github.com/example/demo/releases/download/test/file.tar.gz",
            sha256="0" * 64 if wrong_digest else hashlib.sha256(payload).hexdigest(),
            size=len(payload) + int(wrong_size),
        )
        if grammar is not None:
            artifact["grammars"] = {"demo": "0" * 64 if wrong_grammar else hashlib.sha256(grammar).hexdigest()}
        package = dict(
            id=name,
            name="Language",
            version="1.2.3",
            license="MIT",
            red_api="^0.23.0",
            resolved_commit="1" * 40,
            tier="curated",
            description="demo",
            repository="example/demo",
            source_path="pack",
            languages=["demo"],
            artifacts={
                platform: artifact
                for platform in ("aarch64-apple-darwin", "x86_64-unknown-linux-gnu")
            },
        )
        (self.root / "catalog.json").write_text(
            json.dumps(dict(schema_version=1, packages=[package]))
        )
        self.env["RED_PLUGIN_CATALOG_URL"] = (
            "https://github.com/example/demo/test-catalog.json"
        )

    def dismiss_manager(self, ed):
        # A catalog update can paint another picker frame before the terminal
        # decodes Escape. Wait for the editor before sending the next command.
        ed.send("\x1b")
        ed.wait(lambda: "Language packs" not in ed.screen and "NORMAL" in ed.lines.get(ed.rows - 1, ""))

    def manager(self):
        (self.root / "active.demo").write_text("{}\n")
        ed = Editor(self.root, ["-c", "lsp.enabled=false", "active.demo"], self.env)
        self.addCleanup(ed.close)
        ed.sees("NORMAL")
        ed.send(":plugins\r")
        ed.sees("Language packs")
        return ed

    def native_release(self, grammar, **options):
        self.catalog(grammar=grammar, **options)
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("language-test\r", frame=False)
        ed.sees("Inspect grammar digests")
        default = next(line for line in ed.lines.values() if "Install without native highlighting" in line)
        self.assertIn("›", default)
        return ed

    def test_catalog_default_installs_without_native_trust(self):
        grammar = b"inert catalog grammar"
        ed = self.native_release(grammar)
        ed.send("\r", frame=False)
        ed.sees("Installed Language")
        self.assertEqual((self.dir / "language-test/parser.bin").read_bytes(), grammar)
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_catalog_review_checks_the_chosen_release_and_actual_bytes(self):
        grammar = b"example bytes"
        ed = self.native_release(grammar)
        digest = hashlib.sha256(grammar).hexdigest()
        trust = self.dir.parent / "trusted-grammars.json"
        directory = self.dir / "language-test"
        ed.send("inspect\r", frame=False)
        ed.sees("Approve and install")
        ed.sees(digest)
        ed.pump_for(.41)
        ed.send("\r", frame=False)
        ed.sees("Inspect grammar digests")
        self.assertFalse(directory.exists() or trust.exists())
        ed.send("with syntax\ry", frame=False)
        ed.sees(digest)
        ed.sees("example/demo @ " + "1" * 40)
        ed.pump_for(.41)
        self.assertFalse(directory.exists() or trust.exists())
        ed.send("y", frame=False)
        ed.sees("Installed Language")
        parser = directory / "parser.bin"
        self.assertEqual(parser.read_bytes(), grammar)
        self.assertEqual(json.loads(trust.read_bytes())["grammars"], {str(parser): digest})
        self.dismiss_manager(ed)
        ed.quit()

    def test_catalog_review_declines_a_changed_release_or_wrong_grammar(self):
        for changed in (True, False):
            with self.subTest(changed=changed):
                ed = self.native_release(b"inert catalog grammar", wrong_grammar=not changed)
                ed.send("with syntax\r", frame=False)
                ed.sees("Approve and install")
                if changed:
                    file = self.root / "catalog.json"
                    data = json.loads(file.read_bytes())
                    data["packages"][0]["resolved_commit"] = "f" * 40
                    file.write_text(json.dumps(data))
                ed.pump_for(.41)
                ed.send("y", frame=False)
                ed.sees("Catalog entry changed" if changed else "Catalog grammar digest mismatch")
                self.assertFalse((self.dir / "language-test").exists())
                self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
                self.dismiss_manager(ed)
                ed.quit()

    def test_manager_installs_catalog_and_reloads_the_language(self):
        self.catalog()
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("curated\r")
        ed.sees("Install language pack")
        ed.send("\r")
        ed.sees("Language definitions reloaded.")
        record = self.dir / "language-test/.red-install.json"
        self.assertEqual(json.loads(record.read_text())["source"]["kind"], "catalog")
        self.dismiss_manager(ed)
        self.assertIn("demo", ed.lines[25])
        ed.quit()

    def test_manager_rejects_changed_release_after_choosing(self):
        self.catalog()
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("language-test\r")
        ed.sees("No native grammar approval required")
        file = self.root / "catalog.json"
        changed = json.loads(file.read_text())
        changed["packages"][0]["resolved_commit"] = "a" * 40
        file.write_text(json.dumps(changed))
        ed.send("\r")
        ed.sees("Catalog entry changed")
        self.assertFalse((self.dir / "language-test").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def installed_grammar(self):
        self.catalog()
        self.manifest.write_text(
            '[plugin]\nid="local-grammar"\nname="Local grammar"\nversion="0.1.0"\nred_api="^0.23.0"\n'
            '[languages.extra]\nextensions=["extra"]\n'
            '[languages.extra.grammar]\npath="grammar.so"\n'
        )
        native = self.lua / "grammar.so"
        native.write_bytes(b"fixture text, not a binary")
        self.cli("install", "--path", self.lua, "--no-trust-native-grammars")
        return native, self.dir.parent / "trusted-grammars.json"

    def grammar_shortcut(self):
        binding = 'keys.normal.F6={PluginManagerTrustConsent="local-grammar"}'
        ed = Editor(self.root, ["-c", binding, "-c", "lsp.enabled=false", "file.txt"], self.env)
        self.addCleanup(ed.close)
        ed.sees("NORMAL")
        ed.send("\x1b[17~y", frame=False)
        ed.sees("Approve exact bytes")
        ed.pump_for(.45)
        ed.sees("Current SHA-256")
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
        return ed

    def test_mapped_catalog_page_only_uses_the_loaded_release(self):
        self.catalog()
        binding = 'keys.normal.F6={PluginManagerSelect="catalog:language-test"}'
        ed = Editor(self.root, ["-c", binding, "-c", "lsp.enabled=false", "file.txt"], self.env)
        self.addCleanup(ed.close)
        ed.sees("NORMAL")
        ed.send("\x1b[17~", frame=False)
        ed.sees("no longer in the catalog")
        ed.send(":plugins\r", frame=False)
        ed.sees("1 pack")
        self.dismiss_manager(ed)

        # The shortcut must show what we loaded, then verify the release
        # again before installing it, even when the ID hasn't changed.
        file = self.root / "catalog.json"
        changed = json.loads(file.read_text())
        changed["packages"][0]["version"] = "1.2.4"
        file.write_text(json.dumps(changed))
        ed.send("\x1b[17~", frame=False)
        ed.sees("example/demo · Curated · v1.2.3 · demo · No missing commands")
        self.assertFalse((self.dir / "language-test").exists())
        ed.send("\r", frame=False)
        ed.sees("Catalog entry changed")
        self.assertFalse((self.dir / "language-test").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_manager_confirmation_only_covers_the_displayed_grammar(self):
        native, trust = self.installed_grammar()
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("local-grammar\r")
        ed.sees("Approve native grammar")
        ed.send("approve\ry", frame=False)
        ed.sees("Current SHA-256")
        ed.sees(hashlib.sha256(native.read_bytes()).hexdigest())
        ed.pump_for(.45)
        self.assertFalse(trust.exists())
        native.write_bytes(b"changed between review and confirmation")
        ed.send("y")
        ed.sees("Package or grammar changed after review")
        self.assertFalse(trust.exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_review_rejects_a_replaced_manifest_even_if_the_grammar_is_unchanged(self):
        _, trust = self.installed_grammar()
        ed = self.grammar_shortcut()
        self.manifest.write_text(self.manifest.read_text().replace("Local grammar", "Replacement"))
        ed.send("y", frame=False)
        ed.sees("Package or grammar changed after review")
        self.assertFalse(trust.exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_review_click_approves_only_the_displayed_file(self):
        native, trust = self.installed_grammar()
        ed = self.grammar_shortcut()
        digest = hashlib.sha256(native.read_bytes()).hexdigest()
        ed.sees(digest)
        ed.resize(40, 18)
        ed.wait(lambda: any("Approve exact bytes" in line and "Confirm" not in line for line in ed.lines.values()))
        row, text = next((n, line) for n, line in ed.lines.items() if "Approve exact bytes" in line)
        col = text.index("Approve exact bytes") + 2
        ed.send(f"\x1b[<0;{col};{row}M\x1b[<0;{col};{row}m", frame=False)
        ed.wait(trust.exists)
        self.assertEqual(json.loads(trust.read_bytes())["grammars"], {str(native): digest})
        ed.resize(106, 26)
        ed.sees("Approved native grammars")
        ed.sees("Language packs")
        self.dismiss_manager(ed)
        ed.quit()
        self.assertEqual((self.root / "file.txt").read_text(), "first\n")

    def test_finished_install_does_not_replace_a_new_command(self):
        self.catalog()
        curl = self.root / "curl"
        curl.write_text(curl.read_text().replace(
            '*) cat "$HOME/package.tgz"',
            '*) touch "$HOME/downloading"; while [ ! -e "$HOME/ready" ]; do sleep 0.05; done; cat "$HOME/package.tgz"',
        ))
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("curated language-test\r")
        ed.sees("Install language pack")
        ed.send("\r")
        ed.wait(lambda: (self.root / "downloading").exists(), timeout=10)
        ed.send(":file draft")
        ed.sees(":file draft")
        (self.root / "ready").touch()
        ed.wait(lambda: (self.dir / "language-test/.red-install.json").exists(), timeout=10)
        ed.wait(lambda: "demo" in ed.lines[25] and ":file draft" in ed.screen)
        ed.send("-still-typing")
        ed.sees(":file draft-still-typing")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":messages\r")
        ed.sees("Installed Language")
        ed.send("\x1b")
        ed.quit()

    def test_manager_unavailable_target_and_prior_api(self):
        self.catalog()
        data = json.loads((self.root / "catalog.json").read_text())
        package = data["packages"][0]
        package["red_api"] = "^0.19.0"
        package["artifacts"] = {"unsupported": next(iter(package["artifacts"].values()))}
        (self.root / "catalog.json").write_text(json.dumps(data))
        ed = self.manager()
        ed.sees("1 pack")
        ed.sees("Unavailable on this platform")
        ed.send("language-test\r")
        ed.sees("Language pack `language-test` is unavailable for")
        ed.sees("Add custom source")
        self.assertFalse((self.dir / "language-test").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_manager_reports_unavailable_api_without_installing(self):
        self.catalog()
        file = self.root / "catalog.json"
        data = json.loads(file.read_text())
        data["packages"][0]["red_api"] = "^99.0.0"
        file.write_text(json.dumps(data))
        ed = self.manager()
        ed.sees("Requires Red API ^99.0.0")
        ed.send("language-test\r")
        ed.sees("requires Red API `^99.0.0`")
        ed.sees("Add custom source")
        self.assertFalse((self.dir / "language-test").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_manager_shows_missing_tools_without_executing_them(self):
        self.catalog()
        file = self.root / "catalog.json"
        data = json.loads(file.read_text())
        tool = self.root / "present-tool"
        tool.write_text('#!/bin/sh\ntouch "$HOME/executed"\n')
        tool.chmod(0o755)
        data["packages"][0]["requirements"] = [
            dict(command="present-tool", purpose="Available command"),
            dict(command="absent-lsp", purpose="Language server"),
            dict(command="no-fmt", purpose="Formatting", optional=True),
        ]
        file.write_text(json.dumps(data))
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("absent-lsp\r")
        ed.sees("Missing absent-lsp required, no-fmt optional")
        ed.resize(51, 17)
        ed.wait(lambda: any("Missing absent-lsp required, no-fmt optional" in row and "Curated" not in row
                            for row in ed.lines.values()))
        self.assertFalse((self.root / "executed").exists())
        ed.sees("Back to language packs")
        ed.send("back\r")
        ed.sees("Language packs")
        self.assertFalse((self.dir / "language-test").exists())
        self.dismiss_manager(ed)
        ed.quit()

    def test_manager_cancel_never_installs_or_prompts_again(self):
        self.catalog()
        ed = self.manager()
        ed.sees("1 pack")
        ed.send("curated\r")
        ed.sees("Install language pack")
        ed.sees("example/demo · Curated · v1.2.3 · demo · No missing commands")
        ed.sees("Back to language packs")
        ed.send("back\r")
        ed.sees("Language packs")
        self.dismiss_manager(ed)
        ed.send("iTyped")
        ed.sees("Typed{}")
        self.assertFalse((self.dir / "language-test").exists())
        ed.send("\x1b")
        ed.quit()

    def test_manager_distinguishes_catalog_upgrades_from_local_id_collisions(self):
        self.catalog()
        self.cli("install", "--catalog", "language-test")
        catalog = self.root / "catalog.json"
        data = json.loads(catalog.read_text())
        data["packages"][0]["version"] = "1.12.0"
        catalog.write_text(json.dumps(data))
        ed = self.manager()
        ed.sees("1 pack")
        ed.sees("Curated · v1.2.3 → v1.12.0")
        self.dismiss_manager(ed)
        ed.quit()
        self.cli("remove", "language-test")
        self.manifest.write_text(
            '[plugin]\nid="language-test"\nname="Local"\nversion="0.1.0"\nred_api="^0.23.0"\n'
            '[languages.local]\nextensions=["local"]\n'
        )
        self.cli("install", "--path", self.lua)
        ed = self.manager()
        ed.sees("1 pack")
        ed.sees("Custom · v0.1.0 · Enabled")
        ed.sees("Custom v0.1.0 installed")
        self.assertNotIn("→ v1.12.0", ed.screen)
        ed.send("curated\r")
        ed.sees("Replaces custom install")
        ed.resize(34, 16)
        ed.wait(lambda: any("Replaces custom install" in row and "Curated" not in row for row in ed.lines.values()))
        ed.resize(96, 26)
        ed.send("back\r")
        ed.sees("Custom · v0.1.0 · Enabled")
        self.assertIn("0.1.0", self.cli("list").stdout)
        self.dismiss_manager(ed)
        ed.quit()

    def test_catalog_matches_uppercase_grammar_hash_without_granting_trust(self):
        grammar = b"still just text"
        self.catalog(grammar=grammar)
        file = self.root / "catalog.json"
        data = json.loads(file.read_bytes())
        for artifact in data["packages"][0]["artifacts"].values():
            artifact["grammars"]["demo"] = hashlib.sha256(grammar).hexdigest().upper()
        file.write_text(json.dumps(data))
        self.cli("install", "--catalog", "language-test", "--no-trust-native-grammars")
        self.assertEqual((self.dir / "language-test/parser.bin").read_bytes(), grammar)
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())

    def test_catalog_update_fails_closed_on_bad_archives(self):
        self.catalog()
        self.assertIn("language-test", self.cli("catalog").stdout)
        self.cli("install", "--catalog", "language-test")
        folder = self.dir / "language-test"
        record = folder / ".red-install.json"
        self.assertEqual((folder / "LICENSE").read_bytes(), b"example")
        original = record.read_bytes()
        for scenario in (
            dict(bad_path="../outside"),
            dict(bad_path=str(self.root / "absolute")),
            dict(grammar=b"mismatch", wrong_grammar=True),
            dict(bad_path="LICENSE"),
            dict(bad_path=".red-install.json"),
            dict(link=True),
            dict(wrong_digest=True),
            dict(wrong_size=True),
        ):
            with self.subTest(scenario=scenario):
                self.catalog(**scenario)
                failed = self.cli("update", "language-test", check=False)
                self.assertNotEqual(failed.returncode, 0)
                self.assertEqual(record.read_bytes(), original)
                self.assertFalse((self.dir / "outside").exists())
                self.assertFalse((self.root / "absolute").exists())
                self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
                self.assertFalse(list(self.dir.glob(".red-stage-*")))
        self.catalog()
        self.cli("update", "language-test")
        self.cli("remove", "language-test")
        self.assertFalse(folder.exists())

    def test_verified_artifact_and_failed_update(self):
        self.catalog()
        artifact = self.root / "package.tgz"
        artifact.write_bytes(b"fixture grammar")
        checksum = hashlib.sha256(artifact.read_bytes()).hexdigest()
        machine = (
            "aarch64-apple-darwin"
            if sys.platform == "darwin"
            else "x86_64-unknown-linux-gnu"
        )
        self.manifest.write_text(
            '[plugin]\nid="lang"\nname="Test"\nversion="0.1.0"\nred_api="^0.23.0"\n'
            f"[languages.custom.grammar.targets.{machine}]\n"
            'url="https://github.com/example/demo/release"\n'
            f'sha256="{checksum}"\n'
        )
        self.cli("install", "--path", self.lua)
        (dest,) = (self.lua / ".red/grammars" / machine).glob("custom.*")
        self.assertEqual(dest.read_bytes(), b"fixture grammar")
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
        artifact.write_bytes(b"different bytes")
        result = self.cli("update", "lang", "--trust-native-grammars", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(dest.read_bytes(), b"fixture grammar")
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())

    def test_local_lifecycle_and_activation(self):
        self.assertEqual(self.cli("list").stdout, "No external plugins installed.\n")
        self.cli("install", "--path", self.lua)
        record = self.dir / "hello-panel/.red-install.json"
        self.assertEqual(json.loads(record.read_text())["package_root"], str(self.lua))
        e = self.editor()
        e.send(" H")
        e.dismiss_panel("Hello from a package")
        e.quit()
        self.assertEqual((self.root / "file.txt").read_bytes(), b"first\n")
        self.cli("disable", "hello-panel")
        self.assertEqual(self.cli("update", "--all").stdout, "")
        self.manifest.write_text(self.manifest.read_text().replace("0.1.0", "0.2.0"))
        self.assertIn(
            "Updated hello-panel to 0.2.0", self.cli("update", "hello-panel").stdout
        )
        self.assertFalse(json.loads(record.read_text())["enabled"])
        self.assertIn("disabled", self.cli("list").stdout)
        e = self.editor()
        e.send(":HelloPanel\r")
        e.sees('× unknown command "HelloPanel"')
        e.quit()
        self.cli("enable", "hello-panel")
        self.assertIn("enabled", self.cli("list").stdout)
        self.cli("remove", "hello-panel")
        self.assertTrue(self.manifest.exists())
        self.assertFalse(record.exists())

    def test_rejected_commands_cannot_change_an_installed_package_or_purge_its_data(self):
        self.cli("install", "--path", self.lua)
        record = self.dir / "hello-panel/.red-install.json"
        state = self.dir.parent / "plugin-data/hello-panel/draft"
        state.parent.mkdir(parents=True)
        state.write_bytes(b"keep")
        original = record.read_bytes()
        self.manifest.write_text(self.manifest.read_text().replace("0.1.0", "0.2.0"))
        for args in (
            ("remove", "hello-panel", "--purge", "--purge"),
            ("remove", "--purge", "hello-panel", "extra"),
            ("remove", "hello-panel", "--purge=false"),
            ("disable", "hello-panel", "--bad", "--help"),
            ("update", "--all", "hello-panel"),
            ("update", "--all", "--all"),
            ("update", "--trust-native-grammars", "hello-panel", "--no-trust-native-grammars"),
            ("install", "--path", self.lua, "--catalog", "demo"),
        ):
            with self.subTest(args=args):
                result = self.cli(*args, check=False)
                self.assertEqual(result.returncode, 2, result)
                self.assertEqual(result.stdout, "")
                self.assertTrue(result.stderr.startswith("error:"), result)
                self.assertEqual(record.read_bytes(), original)
                self.assertEqual(state.read_bytes(), b"keep")

        # A literal ID after the separator must never become a bulk operation.
        self.assertEqual(self.cli("update", "--", "--all", check=False).returncode, 1)
        self.assertEqual(record.read_bytes(), original)
        self.cli("remove", "--purge", "--", "hello-panel")
        self.assertFalse(record.exists())
        self.assertFalse(state.exists())
        self.assertTrue(self.manifest.exists())

    def test_rejected_update_preserves_the_record(self):
        self.cli("install", "--path", self.lua)
        record = self.dir / "hello-panel/.red-install.json"
        saved = record.read_bytes()
        text = self.manifest.read_text()
        for old, new in [
            ("init.lua", "../bad.lua"),
            ("hello-panel", "other"),
            ("0.23.0", "0.25.0"),
        ]:
            self.manifest.write_text(text.replace(old, new))
            result = self.cli("update", "hello-panel", check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(record.read_bytes(), saved)
        self.manifest.write_text(text)
        (self.lua / "init.lua").write_text("syntax error !")
        self.assertNotEqual(
            self.cli("update", "hello-panel", check=False).returncode, 0
        )
        self.assertEqual(record.read_bytes(), saved)

    def test_installed_rpc_and_data_purge(self):
        rpc = self.root / "rpc"
        shutil.copytree(ROOT / "tests/rpc-hello", rpc)
        self.cli("install", "--path", rpc)
        self.assertIn("JSON-RPC", self.cli("list").stdout)
        e = self.editor()
        # A file:saved subscription does not start this plugin on launch.
        # Its first invocation must run once the worker is ready.
        e.send(":RpcStorage\r")
        e.sees("Persistent RPC count: 1")
        e.send(":w\r")
        e.saved(self.root / "file.txt")
        e.send(":RpcLastEvent\r")
        e.sees("Last RPC event: file:saved")
        e.quit()
        self.cli("remove", "rpc-hello")
        self.cli("install", "--path", rpc)
        e = self.editor()
        e.send(":RpcStorage\r")
        e.sees("Persistent RPC count: 2")
        e.quit()
        self.cli("remove", "--purge", "rpc-hello")
        self.assertFalse(
            list((self.root / "state/red-k1").glob("plugin-rpc-hello.*.json"))
        )
        self.assertTrue((rpc / "plugin.py").exists())

    def test_language_pack_uses_local_queries_and_cannot_self_approve(self):
        self.manifest.write_text(
            '[plugin]\nid="sample-language"\nname="Sample"\nversion="0.1.0"\nred_api="^0.23.0"\n'
            '[languages.extra]\nextensions=["extra"]\n[languages.extra.grammar]\nbuiltin="json"\nindents=["indent.scm"]\n'
        )
        (self.lua / "indent.scm").write_text('"{" @indent.begin\n"}" @indent.end')
        self.cli("install", "--path", self.lua)
        (self.root / "test.extra").write_text("{}\n")
        (self.dir.parent / "config.toml").write_text("[languages.extra]\ntabstop=2\n")
        result = subprocess.run(
            [BINARY, "language", "detect", "--json", "test.extra"],
            cwd=self.root,
            env=self.env,
            text=True,
            capture_output=True,
            check=True,
        )
        self.assertEqual(json.loads(result.stdout)["highlighter"], "extra")
        self.manifest.write_text(self.manifest.read_text() + "trusted=true\n")
        self.assertNotEqual(
            self.cli("update", "sample-language", check=False).returncode, 0
        )
        self.assertFalse((self.dir.parent / "trusted-grammars.json").exists())
