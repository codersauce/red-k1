"""Compare actual formatter and LSP process selection using local recorders."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, first_launch

FIXTURE = Path(__file__).resolve().parents[1] / "lsp_save_fixture.py"
FORMATTER = """
from pathlib import Path
import sys
data = sys.stdin.buffer.read()
with Path(sys.argv[1]).open("a") as out:
    print(sys.argv[2], file=out)
sys.stdout.buffer.write(data)
"""
INTERPRETER = "#!/bin/demo-runtime "


@dataclass(frozen=True)
class Case:
    file: str
    prefix: str = ""
    syntax: str = ""
    formatter: str = ""
    server: str = ""


CASES = {
    "plain": Case("doc.unknown"),
    "contents": Case("doc.unknown", "# marker\n"),
    "rule": Case("doc.special"),
    "modeline": Case("doc.unknown", "// vim: ft=demo\n"),
    "syntax": Case("doc.unknown", "// vim: syntax=demo\n"),
    "manual": Case("doc.unknown", syntax="demo", formatter="demo"),
    "manual-off": Case("doc.one", syntax="off", formatter="demo", server="demo"),
    "manual-other": Case("doc.one", syntax="other", formatter="demo", server="demo"),
    "manual-reload": Case("doc.unknown", syntax="demo", formatter="demo"),
    "disable-content": Case("doc.unknown", "# marker\n", "off"),
    "explicit": Case("demo.one", "# marker\n", formatter="demo", server="demo"),
    "exact": Case("Firstfile", formatter="demo", server="demo"),
    "upper": Case("FOO.ONE", formatter="demo", server="demo"),
    "unicode": Case("🌊.one", formatter="demo", server="demo"),
    "dotfile": Case(".one"),
    "backup": Case("doc.one.bak"),
    "other-language": Case("doc.oth", "// vim: ft=demo\n", formatter="other", server="other"),
    "interpreter": Case("script", "#!/bin/demo-runtime\n", formatter="demo"),
    "env": Case("script", "#!/usr/bin/env demo-runtime\n", formatter="demo"),
    "numeric": Case("script", "#!/bin/demo-runtime2\n", formatter="demo"),
    "version": Case("script", "#!/bin/demo-runtime3.2.1\n", formatter="demo"),
    "not-version": Case("script", "#!/bin/demo-runtime1tool\n"),
    "interpreter-off": Case("script", "#!/bin/demo-runtime\n", "off", "demo"),
    "interpreter-manual": Case("script", "#!/bin/demo-runtime\n", "other", "other"),
    "interpreter-file": Case("test.one", "#!/bin/other-runtime\n", formatter="demo", server="demo"),
    "builtin-interpreter": Case("script", "#!/bin/bash\n", formatter="bash"),
    "builtin-file": Case("a.rs", "#!/bin/demo-runtime\n", formatter="rust", server="rust"),
    "builtin-modeline": Case("a.rs", "// vim: ft=demo\n", formatter="rust", server="rust"),
    "builtin-off": Case("a.rs", syntax="off", formatter="rust", server="rust"),
    "builtin-manual": Case("doc.unknown", syntax="rust", formatter="rust"),
    "builtin-hint": Case("doc.unknown", "// vim: ft=rust\n"),
    "command-only": Case("doc.rs", formatter="rust"),
    "language-command": Case("doc.rs", formatter="rust"),
    "optional-command": Case("doc.py", formatter="python", server="python"),
    "user-selector": Case("doc.test", server="rust"),
    "user-exclusion": Case("doc.rs", formatter="rust"),
}
# A language-local command inherits the optional server's suffixes only
# when both lists are empty. The formatter has its own path registry.
SELECTORS = {}
for language, suffixes in (("python", ("py", "pyw", "pyi")), ("blood", ("blood",))):
    for kind, rule, target in (
        ("extension", 'extensions=["mysrc"]', "doc.mysrc"),
        ("exact", 'filenames=["Program"]', "Program"),
    ):
        group = f"replace-{language}-{kind}"
        SELECTORS[group] = (language, rule)
        CASES[group] = Case(target, formatter=language, server=language)
        for suffix in suffixes:
            case = f"{group}-{suffix}"
            SELECTORS[case] = (language, rule)
            CASES[case] = Case(f"doc.{suffix}", formatter=language if kind == "exact" else "")

for scalar in ("a", "🌊"):
    for ending in ("\n", "\r\n"):
        for width in (512, 513):
            line = INTERPRETER + scalar * (width - len(INTERPRETER) - len(ending)) + ending
            name = f"limit-{ord(scalar)}-{len(ending)}-{width}"
            CASES[name] = Case("script", line, formatter="demo" if width == 512 else "")


def configuration(root, name):
    commands = [
        '[formatting]\non_save=true\nprovider="external"\ntrim_trailing_whitespace=false',
        '[[filetypes.rules]]\nfiletype="demo"\npattern=".*"\ncontents="^# marker"',
        '[[filetypes.rules]]\nfiletype="demo"\npattern=".*[.]special"',
    ]
    local, rule = SELECTORS.get(name, ("python", ""))
    if rule:
        commands.append(f"[languages.{local}]\n{rule}")
    for language in ("demo", "other", "rust", local, "bash"):
        if language in ("demo", "other"):
            ext = "one" if language == "demo" else "oth"
            commands.append(f'[languages.{language}]\nextensions=["{ext}"]\nshebangs=["{language}-runtime"]')
            if language == "demo":
                commands.append('filenames=["Firstfile"]')
            commands.append(f'[languages.{language}.grammar]\nbuiltin="rust"')
        args = ["-B", "-c", FORMATTER, str(root / "formatters"), language]
        commands.extend((f"[languages.{language}.formatter]", 'name="Local"',
                         f"command={json.dumps(sys.executable)}", f"args={json.dumps(args)}"))
        if language == "bash":
            continue
        if language == "rust" and name != "language-command":
            commands.append("[lsp.servers.rust]")
            if name != "command-only":
                ext = "test" if name in ("user-selector", "user-exclusion") else "rs"
                commands.append(f'language_id="rust"\nfile_extensions=["{ext}"]')
        else:
            commands.append(f"[languages.{language}.lsp]")
        args = ["-B", str(FIXTURE), str(root), "selection", language]
        commands.extend((f"command={json.dumps(sys.executable)}", f"args={json.dumps(args)}"))
    return "\n".join(commands) + "\n"


def run(exe, reference, root, name):
    case = CASES[name]
    source = root / case.file
    before = (case.prefix + "body\n").encode()
    after = (case.prefix + "body!\n").encode()

    def prepare(home, env):
        cfg = home / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text(configuration(home, name))

    with first_launch(exe, reference, home=root, name=case.file, content=before.decode(),
                      prepare=prepare, options=["lsp.enabled=true"], expect_welcome=False) as (ed, _):
        ed.sees("body")
        if case.server:
            log = root / case.server
            ed.wait(lambda: log.exists() and "textDocument/didOpen" in log.read_text(), timeout=8)
        if case.syntax:
            ed.send(":syntax " + case.syntax + "\r")
            ed.sees("syntax: " + case.syntax)
        if name == "manual-reload":
            ed.send(":languages reload\r")
            ed.sees("reloaded")
        ed.send("GA!")
        ed.sees("body!")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":w\r", frame=False)
        ed.wait(lambda: source.read_bytes() == after, timeout=8)
        ed.send("u")
        ed.wait(lambda: "body!" not in ed.screen and "body" in ed.screen)
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: source.read_bytes() == before)

    calls = root / "formatters"
    formatted = calls.read_text().splitlines() if calls.exists() else []
    starts = sorted(f.name.removeprefix("started-") for f in root.glob("started-*"))
    opened = []
    for server in starts:
        for message in (root / server).read_text().splitlines():
            record = json.loads(message)
            if record.get("method") == "textDocument/didOpen":
                doc = record["params"]["textDocument"]
                assert doc["text"] == (case.prefix + "body\n"), (name, doc)
                opened.append(doc["languageId"])
    return formatted, starts, opened


def compare(red, names):
    calls = connections = 0
    for name in names:
        case = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rk-language-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            before = run(red, True, root / "red", name)
            after = run(BINARY, False, root / "port", name)
        # Two silent failures must not count as a match for a valid selector.
        expected = [case.server] if case.server else []
        assert before == after == ([case.formatter] if case.formatter else [], expected, expected), (
            name, case, before, after)
        calls += len(before[0])
        connections += len(before[2])
    print(f"{len(names)} edit, save, undo and forced save sequences matched, with {calls} formatter calls and {connections} server opens.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    options = parser.parse_args()
    compare(options.red.resolve(), options.cases or CASES)
