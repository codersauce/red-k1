"""Check language-based trimming at the actual destination, plus each undo."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, first_launch


@dataclass(frozen=True)
class Case:
    file: str
    trim: bool
    syntax: str = ""
    header: str = ""
    target: str = ""
    options: str = ""
    body: str = "alpha  \nbeta \t  \r\nend  "
    force: bool = False
    linked: str = ""


EXCLUDE = "formatting.trim_trailing_whitespace_exclude"
DISABLED = "formatting.trim_trailing_whitespace=false\n"
CASES = {
    "md": Case("sample.md", False),
    "md-off": Case("sample.md", False, "off"),
    "git-off": Case("COMMIT_EDITMSG", False, "off"),
    "git-manual": Case("MERGE_MSG", False, "python"),
    "md-rust": Case("sample.md", False, "rust"),
    "rust-md": Case("sample.rs", True, "markdown"),
    "md-syn": Case("sample.markdown", False, header="# vim: set syn=rust :\n"),
    "rs-syn": Case("file.rs", True, header="# vim: set syn=markdown :\n"),
    "rs-ft": Case("file.rs", True, header="# vim: set ft=markdown :\n"),
    "unknown-md": Case("file.unregistered", False, "markdown"),
    "unknown-syn": Case("file.unregistered", True, header="# vim: set syn=markdown :\n"),
    "unknown-ft": Case("file.unregistered", False, header="# vim: set ft=markdown :\n"),
    "no-ext": Case("sample", False, "markdown"),
    "plain": Case("file.rs", True),
    "case": Case("another.rs", False, "off", options=f'{EXCLUDE}=["RUST"]\n'),
    "explicit": Case("data.qexample", False, "off",
                     options=f'{EXCLUDE}=["example"]\n[languages.example]\nextensions=["qexample"]\n'),
    "custom-grammar": Case("data.qexample", False, "lua",
                           options=f'{EXCLUDE}=["example"]\n[languages.example]\nextensions=["qexample"]\n'
                                   '[languages.example.grammar]\nbuiltin="rust"\n'),
    "replaced": Case("file.rs", False, "markdown", options='[languages.rust]\nextensions=["mine"]\n'),
    "new-md": Case("old.rs", False, target="new.md"),
    "new-rust": Case("old.md", True, target="new.rs"),
    "new-md-off": Case("old.rs", False, "off", target="new.markdown"),
    "new-unknown": Case("old.md", False, target="new.unknown-file"),
    "new-unknown-manual": Case("old.rs", False, "markdown", target="new.unknown-file"),
    "explicit-rule": Case("data.qexample", False, "rust",
                          options='[[filetypes.rules]]\nfiletype="markdown"\npattern="data[.]qexample"\n'),
    "rule-no-text": Case("data.qexample", True, "rust",
                         options='[[filetypes.rules]]\nfiletype="markdown"\npattern="data[.]qexample"\ncontents="^$"\n'),
    "rule-fallback": Case("data.qexample", True, "rust",
                          options='[[filetypes.rules]]\nfiletype="markdown"\npattern=".*"\nfallback_only=true\n'),
    "empty-list": Case("notes.md", True, options=EXCLUDE + "=[]\n"),
    "disabled": Case("main.rs", False, options=DISABLED),
    "force": Case("file.rs", False, force=True),
    "opt-out": Case("notes.rs", False, options="formatting.on_save=false\n"),
    "link-md": Case("manual.md", False, "off", linked="source.rs"),
    "link-rust": Case("source.rs", True, "markdown", linked="manual.md"),
    "link-ext": Case("example.md", False, linked="source.unknown"),
    "link-target": Case("example.unknown", True, linked="source.md"),
    "uppercase": Case("readme.MD", False, "off"),
    "keep-nonbreaking": Case("app.rs", True, body="alpha \u00a0 \t\nbeta \u2003\t\r\nend \u202f  "),
    "crlf": Case("app.rs", True, body="alpha \r\n \t\r\nend  \r\n"),
    "utf8": Case("file.rs", True, body="α\u0301🌊  \nbeta \t\r\n"),
    "no-final": Case("file.rs", True, body="alpha \t"),
    "spaces": Case("file.rs", True, body="alpha\n  \n   \t\r\n"),
}


def trimmed(text):
    result = []
    for part in text.split("\n"):
        cr = "\r" if part.endswith("\r") else ""
        result.append(part.removesuffix(cr).rstrip(" \t") + cr)
    return "\n".join(result)


def run(exe, reference, case):
    content = case.header + case.body
    inserted = "!" + content
    expected = (trimmed(inserted) if case.trim else inserted).encode()
    settings = 'formatting.provider="lsp"\n'
    if "formatting.on_save" not in case.options:
        settings += 'formatting.on_save=true\n'

    def prepare(root, env):
        directory = root / "config" / ("red" if reference else "red-k1")
        directory.mkdir(parents=True)
        (directory / "config.toml").write_text(settings + case.options)
        if case.linked:
            (root / case.file).rename(root / case.linked)
            (root / case.file).symlink_to(case.linked)

    with first_launch(exe, reference, name=case.file, content=content, prepare=prepare,
                      expect_welcome=False) as (ed, directory):
        home = directory.parents[1]
        source = home / case.file
        target = home / (case.target or case.file)
        ed.sees(content.splitlines()[0].rstrip())
        if case.syntax:
            ed.send(f":syntax {case.syntax}\r")
            ed.sees("syntax: " + case.syntax)
        ed.send("ggI!")
        ed.sees("!" + content.splitlines()[0].rstrip())
        ed.send("\x1b")
        ed.sees("NORMAL")
        assert source.read_bytes() == content.encode()
        save = ":w!" if case.force else ":w"
        ed.send(save + (" " + case.target if case.target else "") + "\r", frame=False)
        ed.wait(lambda: target.exists() and target.read_bytes().startswith(b"!"))
        result = [target.read_bytes()]
        for _ in range(2 if result[0] != inserted.encode() else 1):
            # After undo a previous save notice may still be visible.
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: target.read_bytes() != result[-1])
            ed.wait(lambda: ed.lines.get(ed.rows, "").endswith(f"{target.stat().st_size}B written"))
            if not case.linked:
                ed.saved(target)
            result.append(target.read_bytes())
        if case.linked:
            assert source.is_symlink() and (home / case.linked).read_bytes() == content.encode()
        if case.target:
            assert source.read_bytes() == content.encode()
        restored = [expected] + ([inserted.encode()] if case.trim else []) + [content.encode()]
        assert result == restored, (case.file, case.target, result, restored)
        return result


def compare(red, names):
    count = 0
    for name in names:
        case = CASES[name]
        try:
            before = run(red, True, case)
            after = run(BINARY, False, case)
        except Exception as e:
            raise AssertionError(name) from e
        assert before == after, (name, before, after)
        count += len(before)
    print(f"{len(names)} save and undo workflows matched, with {count} exact file checks.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
