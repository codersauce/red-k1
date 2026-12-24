"""Apply only language settings and keep buffers, selections and undo intact."""

from pathlib import Path
import tempfile
import unittest

from terminal_test import Editor


class LanguageReloadTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="rk-languages-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.settings = self.root / "config/red-k1/config.toml"
        self.settings.parent.mkdir(parents=True)

    def start(self, name, *flags):
        editor = Editor(self.root, ["-c", "lsp.enabled=false", *flags, name])
        self.addCleanup(editor.close)
        editor.sees("NORMAL")
        return editor

    def test_embedded_language_changes_only_after_successful_reload(self):
        path = self.root / "notes.md"
        original = b"```demo\nconst value = true;\n```\n"
        path.write_bytes(original)
        self.settings.write_text(
            'editing_model="helix"\nmarkdown_conceal=false\ndisable_ai=true\n'
            '[updates]\nmode="off"\n[clipboard]\nenabled=false\n'
            '[languages.markdown.grammar]\ninjections="snippet.scm"\n'
        )
        query = self.settings.with_name("snippet.scm")
        query.write_text('((fenced_code_block (code_fence_content) @injection.content) '
                         '(#set! injection.language "javascript"))\n')
        ed = Editor(self.root, ["-c", "lsp.enabled=false", path.name])
        self.addCleanup(ed.close)
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NOR "))
        query.write_text("(no_such_node) @injection.content")
        ed.send(":languages reload\r", frame=False)
        ed.sees("Language reload failed")
        ed.send("2G7l\x1b[111;3ud", frame=False)
        ed.sees("const  = true;")
        ed.send("u", frame=False)
        ed.sees("const value = true;")
        query.write_bytes(b"")
        ed.send(":languages reload\r", frame=False)
        ed.sees("reloaded 1 configured language")
        ed.send("gg2G7l\x1b[111;3ud", frame=False)
        ed.wait(lambda: "const" not in ed.screen and "```demo" in ed.screen)
        ed.send("u", frame=False)
        ed.sees("const value = true;")
        ed.quit(":wq!\r")
        self.assertEqual(path.read_bytes(), original)

    def test_filetype_callback_reload_is_atomic_and_keeps_the_draft(self):
        path = self.root / "build.settings"
        path.write_text("source\n")
        rule = "[[filetypes.rules]]\nfiletype='toml'\npattern='(build)[.]settings'\ncallback="
        self.settings.write_text(rule + """'return captures[1]=="build"'""")
        ed = self.start(path.name)
        ed.wait(lambda: " toml " in ed.lines[25])
        ed.send("A!", frame=False)
        ed.sees("source!")
        ed.send("\x1b")
        ed.wait(lambda: "NORMAL" in ed.lines[25] and " toml " in ed.lines[25])
        self.settings.write_text(rule + "'if then'")
        ed.send(":languages reload\r")
        ed.sees("Language reload failed")
        self.assertIn(" toml ", ed.lines[25])
        self.settings.write_text(rule + """'return contents=="source!" and "lua" or true'""")
        ed.send(":languages reload\r")
        ed.wait(lambda: " lua " in ed.lines[25])
        ed.sees("source!")
        ed.send("u")
        ed.wait(lambda: " toml " in ed.lines[25] and "source!" not in ed.screen)
        ed.quit()
        self.assertEqual(path.read_bytes(), b"source\n")

    def test_shebang_controls_unsaved_source_and_invalid_reload_is_atomic(self):
        path = self.root / "script"
        path.write_bytes(b"first\n")
        ed = self.start("script")
        ed.send("O#!/bin/custom")
        ed.sees("#!/bin/custom")
        ed.send("\x1b")
        ed.sees("NORMAL")
        rule = "[languages.custom]\nshebangs=['custom']\ncomment='# %s'\nindent_width=2\n"
        self.settings.write_text(rule)
        ed.send(":languages reload\r")
        ed.sees("reloaded 1 configured language")
        ed.wait(lambda: "custom" in ed.lines[25])
        self.settings.write_text("not valid [[\n")
        ed.send(":languages reload\r")
        ed.sees("Language reload failed")
        ed.send("jgcc")
        ed.sees("# first")
        ed.send("u")
        self.settings.write_text(rule.replace("['custom']", "['other']"))
        ed.send(":languages reload\r")
        ed.sees("reloaded 1 configured language")
        self.assertNotIn("custom", ed.lines[25])
        ed.sees("#!/bin/custom")
        ed.quit()
        self.assertEqual(path.read_bytes(), b"first\n")

    def test_invalid_language_keeps_the_entire_live_registry_until_a_successful_retry(self):
        path = self.root / "source.qexample"
        path.write_bytes(b"text\n")
        original = '[languages.owned]\nextensions=["qexample"]\ncomment="; %s"\n'
        update = original.replace("; %s", "// %s")
        self.settings.write_text(original)
        ed = self.start(path.name, "-c", "formatting.on_save=false")
        ed.sees("owned")
        ed.send("A draft")
        ed.sees("text draft")
        ed.send("\x1b")
        ed.sees("NORMAL")

        def save(previous, expected):
            self.assertEqual(path.read_bytes(), previous)
            ed.send(":w!\r", frame=False)
            # The warning badge can clip the count on a long temporary path.
            ed.wait(lambda: ed.lines.get(ed.rows, "").startswith('✓ "') and path.read_bytes() != previous)
            self.assertEqual(path.read_bytes(), expected)

        # Both a valid hyphenated name and an invalid identifier produce
        # quoted diagnostic keys. Neither may replace the other definitions.
        previous = b"text\n"
        for name, error in (("app_source", "indent_width=0"), ("app-source", "indent_width=0"),
                            ('"bad.name"', ""), ("c-sharp", "indent_width=0")):
            candidate = update + f"[languages.{name}]\n{error}\n"
            self.settings.write_text(candidate)
            ed.send(":languages reload\r")
            ed.sees("Language reload failed")
            ed.sees("1 needs attention")
            ed.send("0gcc")
            ed.sees("; text draft")
            save(previous, b"; text draft\n")
            ed.send("u")
            ed.wait(lambda: "; text draft" not in ed.screen and "text draft" in ed.screen)
            self.assertEqual(self.settings.read_text(), candidate)
            save(b"; text draft\n", b"text draft\n")
            previous = b"text draft\n"

        self.settings.write_text(update)
        ed.send(":languages reload\r")
        ed.sees("reloaded 1 configured language")
        self.assertNotIn("needs attention", ed.screen)
        ed.send("0gcc")
        ed.sees("// text draft")
        save(previous, b"// text draft\n")
        ed.send("u")
        ed.wait(lambda: "// text draft" not in ed.screen and "text draft" in ed.screen)
        save(b"// text draft\n", b"text draft\n")
        ed.send("u")
        ed.wait(lambda: "draft" not in ed.screen and "text" in ed.screen)
        save(b"text draft\n", b"text\n")
        ed.quit()

    def test_explicit_file_and_cli_flags_win_across_reloads(self):
        config = self.root / "custom.toml"
        config.write_text("[languages.rust]\nshiftwidth=2\n")
        path = self.root / "main.rs"
        path.write_text("fn old() {}\n")
        ed = self.start(path.name, "--config-file", str(config), "-c", "languages.rust.shiftwidth=3")
        config.write_text(
            'theme="red-light.json"\nline_numbers=false\n[languages.rust]\nshiftwidth=6\ncomment="-- %s"\n'
        )
        for _ in range(4):
            ed.send(":languages reload\r")
            ed.sees("reloaded 1 configured language")
            ed.send(">>")
            # The guide occupies the first of the three indentation cells.
            ed.sees("1 │  fn old")
            ed.send("u")
        ed.send("gcc")
        ed.sees("-- fn old")
        ed.send("oextra")
        ed.sees("-- extra")
        ed.send("\x1b")
        ed.quit()
        self.assertEqual(path.read_text(), "fn old() {}\n")

    def test_wrapping_comment_ranges_preserve_tabs_blank_lines_and_crlf(self):
        path = self.root / "doc.html"
        original = b"\talpha\r\n\t\tbeta\r\n\r\n\tgamma"
        path.write_bytes(original)
        ed = self.start(path.name)
        ed.send("4gcc")
        ed.sees("<!-- alpha -->")
        ed.sees("<!--    beta -->")
        ed.sees("<!---->")
        ed.send(":w!\r")
        ed.saved(path)
        self.assertEqual(
            path.read_bytes(),
            b"\t<!-- alpha -->\r\n\t<!-- \tbeta -->\r\n\t<!---->\r\n\t<!-- gamma -->",
        )
        ed.send("4gcc")
        ed.wait(lambda: "<!--" not in ed.screen)
        ed.quit(":wq\r")
        self.assertEqual(path.read_bytes(), original)

    def test_reload_drops_removed_rules_and_preserves_explicit_syntax(self):
        path = self.root / "settings.other"
        path.write_text("line\n")
        self.settings.write_text("[languages.first]\nextensions=['other']\ncomment='-- %s'\n")
        ed = self.start(path.name)
        ed.wait(lambda: "first" in ed.lines[25])
        ed.send(":syntax rust\r")
        ed.sees("syntax: rust")
        self.settings.write_text("[languages.second]\nextensions=['other']\ncomment='* %s *'\n")
        ed.send(":languages reload\r")
        ed.sees("reloaded 1 configured language")
        self.assertIn("rust", ed.lines[25])
        ed.send(":syntax auto\r")
        ed.wait(lambda: "second" in ed.lines[25])
        ed.send("gcc")
        ed.sees("* line *")
        ed.send("u")
        self.settings.write_text("")
        ed.send(":languages reload\r")
        ed.sees("reloaded 0 configured languages")
        self.assertNotIn("second", ed.lines[25])
        ed.quit()
