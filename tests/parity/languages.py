"""Reload changed language definitions over a dirty project without an LSP."""

import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, first_launch
from language_tool_fixture import demo_pack

RULE = """[languages.buildspec]
extensions = ["build"]
filenames = ["Buildfile"]
comment = "# %s"
indent_width = 2

[languages.buildspec.grammar]
builtin = "rust"
"""


def run(exe, reference):
    with first_launch(exe, reference, name="Buildfile", content="fn main() {}\n") as (ed, config):
        ed.send("q")
        ed.send(":languages\r")
        ed.sees("usage: languages reload")
        ed.send(":languages reload\r")
        ed.sees("reloaded 0 configured languages")
        ed.send("A // draft")
        ed.sees("// draft")
        ed.send("\x1b")
        ed.sees("NORMAL")
        settings = config / "config.toml"
        settings.write_text(RULE)
        ed.send(":languages reload\r")
        ed.sees("reloaded 1 configured language")
        ed.sees("buildspec")
        ed.sees("fn main() {} // draft")
        ed.send("0gcc")
        ed.sees("# fn main() {} // draft")
        ed.send("u")
        ed.wait(lambda: "# fn" not in ed.screen)
        ed.send(">>")
        ed.sees("   fn main() {} // draft")
        ed.send("u")
        ed.sees("fn main() {} // draft")
        settings.write_text(RULE.replace("indent_width = 2", "indent_width = 0"))
        ed.send(":languages reload\r")
        ed.sees("Language reload failed")
        ed.sees("buildspec")
        ed.send("gcc")
        ed.sees("# fn main() {} // draft")
        ed.send("u")
        settings.write_text(RULE.replace("buildspec", "updated") + "\n[languages.alt]\nextensions=['alt']\n")
        ed.send(":languages reload\r")
        ed.sees("reloaded 2 configured languages")
        ed.sees("updated")
        ed.sees("fn main() {} // draft")
        ed.send("u")
        ed.wait(lambda: "// draft" not in ed.screen)


def filetype_reload(exe, reference):
    with first_launch(exe, reference, name="build.newtype", content="line\n") as (ed, config):
        ed.send("q")
        ed.send("A flag")
        ed.sees("line flag")
        ed.send("\x1b")
        ed.sees("NORMAL")
        settings = config / "config.toml"
        # Only the unsaved buffer matches. A rejected expression must leave
        # its active language and the undo chain intact.
        rule = '[[filetypes.rules]]\nfiletype="lua"\npattern="build[.]newtype"\ncontents="flag"\n'
        for source, marker, comment in (
            (rule, "reloaded 0 configured languages", "--"),
            (rule.replace("build[.]newtype", "["), "Language reload failed", "--"),
            (rule.replace("lua", "python"), "reloaded 0 configured languages", "#"),
        ):
            settings.write_text(source)
            ed.send(":languages reload\r")
            ed.sees(marker)
            ed.send("0gcc")
            ed.sees(f"{comment} line flag")
            ed.send("u")
            ed.wait(lambda: f"{comment} line" not in ed.screen and "line flag" in ed.screen)
            assert settings.read_text() == source
        ed.send("u")
        ed.wait(lambda: "line flag" not in ed.screen)


def selector_reload(exe, reference):
    # The extension wins until it is replaced. The unsaved first line
    # then supplies the language. Restoring the extension reverses this.
    options = ["formatting.on_save=false", "key_hints.enabled=false"]
    with first_launch(exe, reference, name="task.sh", content="plain\n", options=options) as (ed, config):
        ed.send("q")
        ed.sees("plain")
        settings = config / "config.toml"
        source = config.parents[1] / "task.sh"
        ed.send("O#!/usr/bin/env lua")
        ed.sees("#!/usr/bin/env lua")
        ed.send("\x1b")
        ed.sees("NORMAL")

        def inspect(expected):
            ed.send(":ft\r")
            ed.sees("Auto " + expected)
            ed.send("\x1b")
            ed.wait(lambda: "Auto " not in ed.screen and "plain" in ed.screen)

        inspect("sh (extension)")
        for value, language, marker in (
            ('extensions=["custom"]', "lua (shebang)", "--"),
            ('filenames=["MyShell"]', "sh (extension)", "#"),
            ('extensions=["custom"]', "lua (shebang)", "--"),
        ):
            settings.write_text("[languages.bash]\n" + value + "\n")
            ed.send(":languages reload\r")
            ed.sees("reloaded 1 configured language")
            inspect(language)
            ed.send("Ggcc")
            ed.sees(marker + " plain")
            ed.send("u")
            ed.wait(lambda: marker + " plain" not in ed.screen and "plain" in ed.screen)
            assert source.read_bytes() == b"plain\n"
        ed.send("u")
        ed.wait(lambda: "#!/usr/bin/env lua" not in ed.screen and "plain" in ed.screen)
        inspect("unknown (unknown)")
        assert source.read_bytes() == b"plain\n"


def package_comments(exe, reference):
    def prepare(root, env):
        pack, _ = demo_pack(root)
        subprocess.run([exe, "plugin", "install", "--path", pack], cwd=root, env=env,
                       input=b"", capture_output=True, check=True, timeout=12)
        settings = root / "config" / ("red" if reference else "red-k1") / "config.toml"
        settings.write_text("show_whats_new=false\n")

    with first_launch(exe, reference, name="file.demo", content="example\n",
                      options=["formatting.on_save=false"], expect_welcome=False, prepare=prepare,
                      extra_env={"RED_PLUGIN_CATALOG_URL": "file:///invalid"}) as (ed, config):
        ed.sees("example")
        source = config.parents[1] / "file.demo"
        # Maxima owns the stock filetype. The pack's extension can still
        # supply a comment unless the user or a manual syntax overrides it.
        ed.send(":ft\r")
        ed.sees("Auto maxima (extension)")
        ed.send("\x1b")
        ed.wait(lambda: "Auto " not in ed.screen)
        for syntax, marker in (("auto", "//"), ("auto", ";"), ("lua", "--"), ("off", ";")):
            if marker == ";":
                (config / "config.toml").write_text('[commenting.languages]\ndemo="; %s"\n')
                ed.send(":languages reload\r")
                ed.sees("reloaded 1 configured language")
            ed.send(f":syntax {syntax}\r")
            ed.sees("syntax: " + syntax)
            ed.send("gcc")
            ed.sees(marker + " example")
            ed.send(":w!\r", frame=False)
            ed.saved(source)
            assert source.read_bytes() == f"{marker} example\n".encode()
            ed.send("u")
            ed.wait(lambda: marker + " example" not in ed.screen and "example" in ed.screen)
            ed.send(":w!\r", frame=False)
            ed.saved(source)
            assert source.read_bytes() == b"example\n"
        assert not (source.parent / "ran").exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    run(args.red.resolve(), True)
    filetype_reload(args.red.resolve(), True)
    selector_reload(args.red.resolve(), True)
    package_comments(args.red.resolve(), True)
    print("Reference passed.", flush=True)
    run(BINARY, False)
    filetype_reload(BINARY, False)
    selector_reload(BINARY, False)
    package_comments(BINARY, False)
    print("Both sessions matched language reload, rejection, replacement, comment style and undo.")
