"""Native grammars must be explicitly approved and immutable when loaded."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from terminal_test import BINARY, Editor, ROOT


class GrammarTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="red-grammar-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.config = self.root / "config/red-k1"
        self.config.mkdir(parents=True)
        self.store = self.config / "trusted-grammars.json"
        self.env = dict(
            HOME=str(self.root),
            XDG_CONFIG_HOME=str(self.root / "config"),
            PATH="/usr/bin:/bin",
        )

    def cli(self, *args, check=True):
        p = subprocess.run(
            [BINARY, *args],
            cwd=self.root,
            env=self.env,
            timeout=15,
            text=True,
            capture_output=True,
        )
        if check:
            self.assertEqual(p.returncode, 0, p.stderr)
        else:
            self.assertNotEqual(p.returncode, 0)
        return p

    def check_problem(self, message):
        result = self.cli("--check-config", check=False)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "Error: configuration validation failed with 1 problem(s)\n")
        self.assertIn("CFG401 error at languages.sample: ", result.stdout)
        self.assertIn(message, result.stdout)
        self.assertTrue(result.stdout.endswith("fallback: skipped the sample language definition\n"))
        return result.stdout

    def fixture(self, trust=False):
        # Compile only the already checksum-pinned parser used by the main build.
        deps = json.loads((ROOT / "vendor/sources.json").read_text())
        dep = next(item for item in deps if item["name"] == "tree-sitter-json")
        src = ROOT / ".cache/sources" / dep["checksum"][:16]
        parser = src / f'tree-sitter-json-{dep["version"]}/src/parser.c'
        mac = sys.platform == "darwin"
        output = self.config / ("example.dylib" if mac else "example.so")
        subprocess.run(
            ["cc", "-dynamiclib" if mac else "-shared", "-fPIC", parser, "-o", output],
            check=True,
            cwd=self.root,
            timeout=60,
        )
        (self.config / "config.toml").write_text(
            '[languages.sample]\nextensions=[".ACME"]\naliases=["custom"]\n'
            'shebangs=["sample-runtime"]\nindent_width=3\n'
            "[languages.sample.grammar]\n"
            f'path="{output.name}"\n'
            'symbol="tree_sitter_json"\nindents=["indent.scm"]\n'
            'highlights=["highlight.scm"]\ntextobjects=["objects.scm"]\n'
            f"trusted={str(trust).lower()}\n"
        )
        (self.config / "highlight.scm").write_text("(number) @comment\n")
        (self.config / "objects.scm").write_text("(object) @function.around\n")
        (self.config / "indent.scm").write_text(
            '["[" "{"] @indent.begin\n["]" "}"] @indent.end\n'
        )
        return output

    def test_explicit_trust_cache_and_revoke(self):
        path = self.fixture()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.check_problem(f"native grammar {path} is not approved")
        self.assertFalse(self.store.exists())
        self.assertIn(digest, self.cli("language", "trust", "sample").stdout)
        self.assertEqual(self.store.stat().st_mode & 0o777, 0o600)
        self.assertEqual(
            json.loads(self.store.read_bytes())["grammars"], {str(path): digest}
        )
        self.cli("--check-config")
        cached = self.config / "grammar-cache" / (digest + path.suffix)
        self.assertEqual(cached.read_bytes(), path.read_bytes())
        self.assertEqual(cached.stat().st_mode & 0o777, 0o500)
        cached.chmod(0o600)
        cached.write_bytes(b"unexpected cache change")
        self.check_problem(f"cached native grammar {cached} does not match its approved digest")
        self.cli("language", "untrust", path)
        self.assertEqual(json.loads(self.store.read_bytes())["grammars"], {})
        self.check_problem(f"native grammar {path} is not approved")

    def test_consent_is_bound_to_the_original_file(self):
        path = self.fixture(trust=True)
        self.cli("--check-config")
        approved = self.store.read_bytes()
        path.write_bytes(b"other bytes")
        self.check_problem(f"native grammar {path} changed since its approval")
        self.assertEqual(self.store.read_bytes(), approved)

    def test_a_reference_cannot_grant_approval_to_a_native_grammar(self):
        source = self.fixture()
        with (self.config / "config.toml").open("a") as file:
            file.write(
                '[languages.view]\nextensions=["viewdoc"]\n[languages.view.grammar]\n'
                'builtin="sample"\ntrusted=true\n'
            )
        (self.root / "test.viewdoc").write_text('{"id": 1}\n')
        (self.root / "main.rs").write_text("fn main() {}\n")

        def languages():
            result = self.cli("language", "detect", "--json", "test.viewdoc", "main.rs")
            return [(item["filetype"], item["highlighter"])
                    for item in map(json.loads, result.stdout.splitlines())]

        blocked = [(None, None), ("rust", "rust")]
        self.assertEqual(languages(), blocked)
        self.assertFalse(self.store.exists())
        self.assertFalse((self.config / "grammar-cache").exists())
        self.cli("language", "trust", source)
        approved = self.store.read_bytes()
        self.assertEqual(languages(), [("view", "view"), ("rust", "rust")])
        self.assertEqual(self.store.read_bytes(), approved)
        self.cli("language", "untrust", source)
        self.assertEqual(languages(), blocked)
        self.assertEqual(json.loads(self.store.read_text())["grammars"], {})

    def test_unapproved_grammar_does_not_claim_an_open_document(self):
        module = self.config / "inert.bin"
        module.write_bytes(b"not a library\n")
        (self.config / "config.toml").write_text(
            '[languages.untrusted]\nextensions=["qexample"]\n'
            '[languages.untrusted.grammar]\npath="inert.bin"\n'
        )
        path = self.root / "one.qexample"
        path.write_bytes(b"text\n")
        ed = Editor(self.root, ["-c", "lsp.enabled=false", path.name], self.env)
        self.addCleanup(ed.close)
        ed.sees("Config: 1 problem")
        ed.send(":ft\r")
        ed.sees("Auto unknown (unknown)")
        ed.send("\x1b")
        ed.wait(lambda: "Auto " not in ed.screen)
        ed.quit()
        self.assertEqual(path.read_bytes(), b"text\n")
        self.assertEqual(module.read_bytes(), b"not a library\n")
        self.assertFalse(self.store.exists())
        self.assertFalse((self.config / "grammar-cache").exists())

    def test_query_error_uses_the_same_column_after_lf_and_crlf(self):
        (self.config / "config.toml").write_text(
            '[languages.sample.grammar]\nbuiltin="json"\nhighlights=["code.scm"]\n'
        )
        query = self.config / "code.scm"
        for rows in (0, 1, 2, 5):
            for eol in (b"\n", b"\r\n"):
                data = (b"; note" + eol) * rows + b"  (bad_name) @function" + eol
                query.write_bytes(data)
                self.check_problem(f"Query error at {rows + 1}:4. Invalid node type bad_name")
                self.assertEqual(query.read_bytes(), data)

    def test_parallel_trust_updates_preserve_all_paths(self):
        files = [self.root / f"test-{n}" for n in range(6)]
        for item in files:
            item.write_text(item.name)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda path: self.cli("language", "trust", path), files))
        data = json.loads(self.store.read_bytes())["grammars"]
        self.assertEqual(set(data), set(map(str, files)))
        self.cli("language", "untrust", files[-1])
        self.assertEqual(len(json.loads(self.store.read_bytes())["grammars"]), 5)
        self.store.write_bytes(b"broken")
        self.cli("language", "trust", files[-1], check=False)
        self.assertEqual(self.store.read_bytes(), b"broken")

    def test_trusted_parser_controls_rendering_and_indentation(self):
        self.fixture(trust=True)
        target = self.root / "demo.acme"
        target.write_text('{"answer": 42}\n')
        self.assertEqual(
            json.loads(self.cli("language", "detect", "--json", target).stdout)[
                "highlighter"
            ],
            "sample",
        )
        spec = self.root / "sample.json"
        spec.write_text(
            json.dumps(
                [
                    dict(
                        name="custom",
                        language="custom",
                        source="{\n\n}",
                        line=1,
                        expected=3,
                        width=3,
                    )
                ]
            )
        )
        self.cli("language", "check-indent", spec)
        (self.config / "themes").mkdir()
        (self.config / "themes/fixture.json").write_text(
            '{"type":"dark","colors":{"descriptionForeground":"#654321"},'
            '"tokenColors":[{"scope":"comment","settings":{"foreground":"#123456","fontStyle":"italic"}}]}'
        )
        e = Editor(self.root, ["-c", "theme=fixture.json", "demo.acme"])
        self.addCleanup(e.close)
        e.sees("answer")
        self.assertRegex(e.raw, rb"\x1b\[0;3;38;2;18;52;86[^\x1b]*42")
        self.assertNotRegex(e.raw, rb"101;67;33[^\x1b]*42")
        e.send("0a\r")
        e.send("\x1b")
        e.quit(":wq\r")
        self.assertEqual(target.read_text(), '{\n   "answer": 42}\n')
        (self.config / "indent.scm").write_text("(object) @indent.typo")
        self.check_problem("unsupported indentation capture @indent.typo")

    def test_empty_query_file_disables_the_inherited_object(self):
        config = self.config / "config.toml"
        config.write_text(
            'disable_ai=true\n[updates]\nmode="off"\n[lsp]\nenabled=false\n'
            '[clipboard]\nenabled=false\n[languages.rust.grammar]\n'
            'builtin="rust"\ntextobjects=["empty.scm"]\n'
        )
        (self.config / "empty.scm").write_bytes(b"")
        source = b"// keep\nfn demo() {}\n"
        path = self.root / "file.rs"
        path.write_bytes(source)
        ed = Editor(self.root, [path.name], self.env)
        self.addCleanup(ed.close)
        ed.sees("// keep")
        ed.send("dak", frame=False)
        ed.wait(lambda: "text object not found" in ed.screen or "[+]" in ed.lines.get(ed.rows - 1, ""))
        self.assertIn("text object not found", ed.screen)
        ed.quit(":wq!\r")
        self.assertEqual(path.read_bytes(), source)

    def test_a_replacement_parser_must_understand_each_inherited_query(self):
        module = self.fixture()
        self.cli("language", "trust", module)
        approved = self.store.read_bytes()
        config = self.config / "config.toml"
        definition = (
            '[languages.rust.grammar]\n'
            f'path="{module.name}"\nsymbol="tree_sitter_json"\n'
        )
        for omitted, override in (
            ("highlight", 'highlights=["highlight.scm"]'),
            ("text-object", 'textobjects=["objects.scm"]'),
            ("indentation", 'indents=["indent.scm"]'),
        ):
            with self.subTest(omitted=omitted):
                config.write_text(definition)
                result = self.cli("--check-config", check=False)
                self.assertIn(f"language `rust` has an invalid {omitted} query", result.stdout)
                self.assertIn(f"Grammar: {module.name}\n\nDetails: ", result.stdout)
                self.assertIn("Invalid node type", result.stdout)
                self.assertEqual(self.store.read_bytes(), approved)
            definition += override + "\n"
        config.write_text(definition)
        self.assertEqual(self.cli("--check-config").stdout, "config ok\n")
        self.assertEqual(self.store.read_bytes(), approved)

    def test_late_query_failure_releases_selectors_until_a_successful_reload(self):
        module = self.fixture()
        config = self.config / "config.toml"
        original = (
            'disable_ai=true\n[updates]\nmode="off"\n[lsp]\nenabled=false\n'
            '[languages.rust]\nextensions=["fixture"]\n'
            f'[languages.rust.grammar]\npath="{module.name}"\nsymbol="tree_sitter_json"\n'
        )
        config.write_text(original)
        self.cli("language", "trust", module)
        approved = self.store.read_bytes()
        for path in ("first.fixture", "second.fixture", "plain.txt"):
            (self.root / path).write_text('{"answer":42}\n')
        # Visiting another file must not stage a native grammar.
        ed = Editor(self.root, ["plain.txt"], self.env)
        self.addCleanup(ed.close)
        ed.sees("plain.txt")
        self.assertFalse((self.config / "grammar-cache").exists())
        ed.send(":e first.fixture\r", frame=False)
        ed.sees("first.fixture")
        ed.sees("Config: 1 problem")
        self.assertNotIn(" rust ", ed.lines[ed.rows - 1])
        ed.send(":e second.fixture\r", frame=False)
        ed.sees("second.fixture")
        self.assertNotIn(" rust ", ed.lines[ed.rows - 1])
        ed.send(":config-diagnostics\r", frame=False)
        ed.sees("languages.rust")
        ed.sees("invalid highlight query")
        ed.send("\x1b", frame=False)
        ed.wait(lambda: "Configuration diagnostics" not in ed.screen)
        config.write_text(original + 'highlights=["highlight.scm"]\ntextobjects=["objects.scm"]\nindents=["indent.scm"]\n')
        ed.send(":languages reload\r", frame=False)
        ed.sees("reloaded 1 configured language")
        ed.wait(lambda: " rust " in ed.lines[ed.rows - 1])
        ed.quit()
        self.assertEqual(approved, self.store.read_bytes())
        for path in ("first.fixture", "second.fixture", "plain.txt"):
            self.assertEqual((self.root / path).read_bytes(), b'{"answer":42}\n')

    def test_partial_compatibility_does_not_enable_a_package_object_query(self):
        # The JSON parser recognizes comments but cannot load the full
        # C++ text-object query. Explicit, compatible rules still work.
        module = self.fixture()
        config = self.config / "config.toml"
        base = (
            'disable_ai=true\n[updates]\nmode="off"\n[lsp]\nenabled=false\n'
            '[clipboard]\nenabled=false\n[languages.cpp]\nextensions=["unit"]\n'
            f'[languages.cpp.grammar]\npath="{module.name}"\nsymbol="tree_sitter_json"\n'
            'highlights=["highlight.scm"]\n'
        )
        config.write_text(base)
        (self.config / "objects.scm").write_text("(comment) @comment.outer\n")
        self.cli("language", "trust", "cpp")
        trust = self.store.read_bytes()
        target = self.root / "demo.unit"
        source = b'// keep\n{"n":42}\n'
        target.write_bytes(source)
        ed = Editor(self.root, [target.name], self.env)
        self.addCleanup(ed.close)
        ed.sees("// keep")
        ed.send("dak", frame=False)
        ed.sees("text object not found")
        ed.send(":w!\r", frame=False)
        ed.saved(target)
        self.assertEqual(target.read_bytes(), source)
        config.write_text(base + 'textobjects=["objects.scm"]\n')
        ed.send(":languages reload\r", frame=False)
        ed.sees("reloaded 1 configured language")
        ed.send("dak", frame=False)
        ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: target.read_bytes() == b'\n{"n":42}\n')
        ed.send("u", frame=False)
        ed.sees("// keep")
        ed.quit(":wq!\r")
        self.assertEqual(target.read_bytes(), source)
        self.assertEqual(self.store.read_bytes(), trust)

    def test_helix_queries_use_the_explicitly_approved_grammar_after_reloading(self):
        module = self.fixture()
        (self.config / "config.toml").write_text(
            'editing_model="helix"\ndisable_ai=true\n[updates]\nmode="off"\n'
            '[lsp]\nenabled=false\n[clipboard]\nenabled=false\n'
            '[languages.json.grammar]\n'
            f'path="{module.name}"\nsymbol="tree_sitter_json"\n'
            'textobjects=["objects.scm"]\n'
        )
        digest = hashlib.sha256(module.read_bytes()).hexdigest()
        self.assertFalse(self.store.exists())
        self.assertIn(digest, self.cli("language", "trust", "json").stdout)
        before = self.store.read_bytes()
        target = self.root / "sample.json"
        original = b'{"one":1,"two":2}\n'
        target.write_bytes(original)
        ed = Editor(self.root, [target.name], self.env)
        self.addCleanup(ed.close)
        ed.sees(" NOR ")
        for _ in range(2):
            ed.send("gh", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith("1:1"))
            ed.send("]e", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith("1:8"))
            ed.send("d", frame=False)
            ed.sees('{,"two":2}')
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: target.read_bytes() == b'{,"two":2}\n')
            ed.send("u", frame=False)
            ed.sees(original.decode().rstrip())
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: target.read_bytes() == original)
            ed.send(":languages reload\r", frame=False)
            ed.sees("reloaded 1 configured language")
        ed.quit()
        self.assertEqual(self.store.read_bytes(), before)
        self.assertEqual(target.read_bytes(), original)

    def test_bundled_alias_needs_no_native_permission(self):
        (self.config / "config.toml").write_text(
            '[languages.sample]\nfilenames=["SPECIAL"]\n[languages.sample.grammar]\nbuiltin="json"\n'
        )
        (self.root / "SPECIAL").write_text("{}")
        info = self.cli("language", "detect", "--json", "SPECIAL")
        self.assertEqual(json.loads(info.stdout)["highlighter"], "sample")
        self.assertFalse(self.store.exists())
