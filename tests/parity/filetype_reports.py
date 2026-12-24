"""Compare filetype reports without loading a grammar or opening a terminal."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import tempfile

TESTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TESTS))
from terminal_test import BINARY


def rule(filetype="rust", pattern=".*", **options):
    fields = dict(filetype=filetype, pattern=pattern, **options)
    return "[[filetypes.rules]]\n" + "".join(
        f"{k}={json.dumps(v, ensure_ascii=False)}\n" for k, v in fields.items()
    )


def configured():
    settings = {
        "basename": rule("rust", ".*[.]tmp"),
        "exact": rule("toml", "doc[.]foo"),
        "relative": rule("toml", "a/doc[.]foo"),
        "absolute": rule("rust", "/.*a/doc[.]foo"),
        "content": rule("python", contents="flag"),
        "whole": rule("ruby", contents=r"\Aone\ntwo\z"),
        "multiline": rule("python", contents="(?m)^two$"),
        "utf8": rule("rust", contents="🌊"),
        "tie": rule("python") + rule("lua"),
        "late": rule("toml", priority=-2) + rule("rust", priority=-1),
        "fallback": rule("python", fallback_only=True),
        "conditional": rule("json", priority=30, contents="hello") + rule("toml", fallback_only=True),
        "priority": rule("lua", priority=-1) + rule("python", priority=1) + rule("rust", priority=9999),
        "layers": rule("lua", priority=-1) + rule("python", priority=1)
                  + rule("rust", priority=9999, fallback_only=True),
        "minimum": rule("rust", priority=-(2**31)),
        "relative-priority": rule("rust", priority=-(2**31)) + rule("python", priority=1 - 2**31),
        "regex": rule("ruby", r"(?:doc|some)\.(tmp|py)", contents="(?i)HEllo"),
        "backup": rule("cpp", ".*[.]py"),
        "shebang": rule("cpp", ".*[.]tmp", contents=r"\A#!"),
        "boolean": "[filetypes.preferences]\nc_syntax_for_h=true\n",
        "modelines-off": "[filetypes]\nmodelines=0\n",
        "modelines-max": "[filetypes]\nmodelines=100\n",
        "ignore": '[filetypes.preferences]\nft_ignore_pat=".*"\n',
        "anchored": rule("rust", "^doc[.]foo$", contents=r"\w+"),
        "ignore-extension": '[filetypes.preferences]\nft_ignore_pat="tmp$"\n' + rule("toml", priority=-50),
    }
    files = {
        "file.tmp": "flag hello\n", "doc.py": "# hello\n", "foo.h": "",
        "README": "# vim: set ft=rust :\n", "a/doc.foo": "one\r\ntwo\r\n",
        "a/note.foo": "one\r\ntwo\r\n\r\n", "doc.foo": "one\rtwo",
        "some.tmp": "#!/usr/bin/env python\n", "backup.py~": "--\n", "doc.conf": "# hello\n",
        "shebang": "#!/usr/bin/env fish\n", "foo.unknown_type": "# vim: filetype=toml",
        "doc.rs": "# vim: syntax=toml\n", ".bashrc": "# comment\n", "Makefile": "#!/bin/python\n",
    }
    for n in (99, 100, 101):
        files[f"{n}.tmp"] = "line\r\n" * (n - 1) + "flag\n"
    for n in (16379, 16380, 16381, 16383, 16384):
        files[f"{n}.tmp"] = "a" * n + "🌊flag\n"
        files[f"flag-{n}.tmp"] = "a" * n + "flag\n"
    files["exact.tmp"] = "a" * 16383 + "\nflag\n"
    return settings, files


def line_boundaries():
    files = {}
    bodies = (
        "one|two", "one|two|", "one|two||", "# vim: set ft=sql :|abc",
        "line|" * 120 + "# vim: set ft=lua :|",
        "line|" * 2200 + "# vim: set ft=rust :|",
        "line|" * 2200 + "# vim: set ft=ruby :|" + "x|" * 6,
        "#! /usr/bin/python3|x", "line|# vim: set ft=rust :|line|# vim: set ft=toml :|",
    )
    for i, sep in enumerate(("\n", "\r\n", "\r", "\v", "\f", "\x85", "\u2028", "\u2029")):
        for j, body in enumerate(bodies):
            files[f"{i}-{j}.sample"] = body.replace("|", sep)
    return {
        "default": "", "whole": rule("lua", contents=r"\Aone\ntwo\z"),
        "end": rule("python", contents="(?m)^two$"), "start": rule("json", contents="(?m)^two"),
        "first-two": "[filetypes]\nmodelines=2\n", "first-one": "[filetypes]\nmodelines=1\n",
    }, files


def modelines():
    files = {}
    names = ("vim", "Vim", "vi", "ex", "EX", "xvim", "prefixvim", "/vim", " vim", "// vim", " ex")
    versions = (
        "", "<", ">", "=", ">800", ">801", "<802", "<801", "801", "<=802", "=801", "802", "0",
        "9" * 23, "<" + "9" * 25, "00000801", "<4294967295", "<4294967296",
    )
    for i, name in enumerate(names):
        for j, version in enumerate(versions):
            files[f"{i}-{j}.rs"] = f"{name}{version}: set ft=python:"
    tokens = (
        "ft=foo:ft=txt", "ft=python|echo", r"ft=lua\:foo", "ft=py:noml",
        "syntax=lua ft=toml", "ft=toml syntax=lua", "ft=ron", "filetype=./bad",
        "ft=" + "x" * 129, "ft=" + "x" * 128, "ft=Lua:", "set ft=lua", "se syntax=ts:",
        "se syntax=ts", r"set ft=x\:y:", "ft=py\tfiletype=cpp", "ft=lua\vsyntax=toml",
        "ft=lua\fsyntax=toml", "ft=lua\x85syntax=toml", "ft=lua\u2029syntax=toml",
    )
    for i, token in enumerate(tokens):
        files[f"part-{i}.rs"] = f"vim: {token}\n// vim: syn=toml\n"
    return {"default": "", "first-last": "[filetypes]\nmodelines=1\n"}, files


def language(name, **options):
    settings = f"[languages.{name}]\n"
    for field, values in options.items():
        settings += f"{field}={json.dumps(values)}\n"
    return settings


def overrides():
    settings = {
        "none": "",
        "bash": language("bash", extensions=["mysh"]),
        "shell": language("bash", filenames=["MyProfile"], shebangs=["mybash"]),
        "zsh": language("bash", extensions=["mysh"]) + "[languages.zsh.grammar]\nbuiltin='bash'\n",
        "jsx": language("jsx", extensions=["myjsx"]) + language("tsx", extensions=["mytsx"]),
        "ps": language("powershell", extensions=["myps1"]),
        "cs": language("c-sharp", extensions=["mycs"]),
        "py": language("python", shebangs=["pypy"]),
        "python": language("python", extensions=["myp"], filenames=["P-file"], shebangs=["pyx"]),
        "rust": language("rust", extensions=[".OxIdE", "rsx"]),
        "rust-only": language("rust", aliases=["oxide"]),
        "toml": language("toml", extensions=["table"], filenames=["MyTable"]),
        "typescript": language("typescript", extensions=["scripty"]),
        "xml": language("xml", extensions=["xm"]),
        "commit": language("gitcommit", filenames=["MyCommit"]),
        "custom": language("demo", extensions=["demo"], aliases=["note"], shebangs=["demo-run"]),
        "interpreter": language("javascript", shebangs=["jsrun"]),
        "unusual": language("cfg", extensions=["newcfg"], shebangs=["newcfg"]),
        "configured": language("json", extensions=[".config", "TOML"]) + language("lua", extensions=["rs"]),
    }
    files = {f"file.{ext}": "value\n" for ext in (
        "rs", "rsx", "RS", "oxide", "py", "myp", "sh", "zsh", "bash", "mysh", "pyi", "pyw",
        "json", "toml", "table", "TOML", "cfg", "newcfg", "myjsx", "jsx", "tsx", "mytsx",
        "ps1", "myps1", "cs", "mycs", "ts", "scripty", "demo", "js", "config", "xml", "xm",
    )}
    for filename in ("MyProfile", ".zshrc", ".bashrc", "MyCommit", "MERGE_MSG", "SQUASH_MSG",
                     "COMMIT_EDITMSG", "P-file", "MyTable", "Cargo.toml", "pyproject.toml"):
        files[filename] = "value\n"
    for i, interpreter in enumerate(("sh", "bash", "ash", "mybash", "zsh", "python3", "python3.12",
                                     "python", "pypy", "pyx", "pwsh", "nodejs", "node", "jsrun",
                                     "demo-run", "demo-run3.12", "myp", "demo", "rsx", "pascal")):
        files[f"script-{i}"] = f"#!/usr/bin/env {interpreter}\n"
    files.update({
        "xml.ts": '<?xml version="1.0"?>\n',
        "old.rs~": "fn f() {}\n", "twice.py.bak": "value\n",
        "note.jsx": "#!/usr/bin/env pwsh\n", "fallback.sh": "# comment\n",
        "as-rust.demo": "# vim: set ft=rust :\n", "alias.demo": "# vim: set syn=oxide :\n",
    })
    return settings, files



def precedence():
    def shared(name):
        return language(name, extensions=["test"], filenames=["mytask"], shebangs=["runme"])

    settings = {
        "none": "",
        "a-first": shared("a") + shared("b"),
        "a-last": shared("b") + shared("a"),
        "paths": language("demo", filenames=["~/nested/test.py", "nested/my-name", "file.txt", "nested\\test"]),
        "empty": language("bash", filenames=[], extensions=[], shebangs=[]),
        "alias": language("rust", extensions=["rrs"], aliases=["Note", "Ox"]) + language("cfg", aliases=["lnk"]),
        "alias_override": language("json", aliases=["python3", "py", "js", "zsh", "javascriptreact"]),
        "id": language("zsh", extensions=["zzsh"]) + language("sh", filenames=["mytask"]) + language("js", extensions=["jjs"]),
        "fallback": language("bash", extensions=["mysh"], shebangs=["wsh"]) + language("rust", shebangs=["myrust"]),
        "filenames": language("python", filenames=["P-file"]) + language("toml", filenames=["mytask"]) + language("gitcommit", filenames=["NewMsg"]),
        "shell": language("bash", shebangs=["binsh"]) + language("zsh", filenames=["x"]),
        "taken": language("rust", extensions=[".py"], filenames=[".zshrc"], shebangs=["python"]),
        "jsx": language("javascriptreact", extensions=["jsxfoo"]) + language("javascript", extensions=["mine"]),
        "renamed": language("ruby", extensions=["crb"]) + language("c-sharp", extensions=["csnew"], aliases=["cs"]),
    }
    names = (
        "f.py", "f.rS", "f.RS", ".zshrc", ".bashrc", "TAG_EDITMSG", "SQUASH_MSG", "f.zsh",
        "f.sh", "f.bash", "f.jsx", "f.tsx", "f.test", "f.rb", "f.cs", "mytask", "nested/test.py",
        "nested/my-name", "nested/test", "nested/file.txt", "f.jjs", "f.zzsh", "f.jsxfoo", "f.sh~",
    )
    files = {p: "foo\n" for p in names}
    for i, interpreter in enumerate((
        "ash", "dash", "ksh", "runme", "sh", "bash4", "bash-4.3", "zsh", "pwsh", "python3",
        "python3.12", "myrust3.2", "rs", "py", "md", "js", "mysh", "bashbackup", "ps1", "zsh4",
        "crb", "new", "pypy3.1", "txt", "node", "csnew", "rS", "ta~",
    )):
        files[f"script-{i}"] = f"#!/usr/bin/env {interpreter}\n"
    for i, ft in enumerate((
        "note", "ox", "Note", "Ox", "lnk", "js", "py", "shell", "sh", "zsh", "javascriptreact",
        "rs", "c-sharp", "ruby", "cs", "psm1", "patch", "python3", "pyi", "PYTHON", "cfg",
    )):
        files[f"model-{i}"] = f"# vim: set ft={ft} :\n"
    return settings, files


def shell_words():
    settings = {
        "default": "",
        "csh": '[filetypes.preferences]\nfiletype_csh="tcsh"\n',
        "bash": "[filetypes.preferences]\nbash_is_sh=1\n",
        "replaced": language("bash", shebangs=["sh3"]) + language("rust", extensions=["myrs"]),
    }
    files = {}
    programs = (
        "sh", "sh -c", "ash", "dash", "dash0", "bash", "bash2", "bash4", "bash-4.3", "bash2.1",
        "zsh", "zsh5", "ksh", "ksh93", "csh", "tcsh", "env tcsh", "env -u MOD -- bash",
        "env -Ssh", "env -S bash -c", "sh -c bash", "brew/bin/ksh", "fish", "fish3", "pypy3",
        "powershell", "pwsh-preview", "pwsh7", "js", "myrs", "lua", "luajit", "env -- /bin/csh",
        "env -S sh -c tcsh", "env sh3", "env sh3.1", "env -C /sh/bin bash4", "csh2",
        "env bash-csh",
    )
    for n, program in enumerate(programs):
        for i, head in enumerate(("#!", "#!/", "#!/bin/", "#!/usr/bin/env ")):
            for ext in ("", ".sh", ".bash"):
                files[f"run-{i}-{n}{ext}"] = head + program + "\n"
    return settings, files


def rejected_languages():
    # Losing one definition must also drop the extensions it claimed.
    settings = {
        "indent": language("python", extensions=["zpy"], indent_width=0),
        "comment": language("demo", extensions=["rs"], comment="no slot"),
        "empty-command": language("demo", extensions=["rs"]) + '[languages.demo.lsp]\ncommand=""\n',
        "valid-neighbor": language("demo", extensions=["rs"], comment="no slot") + language("lua", extensions=["xyz"]),
        "server": language("demo", extensions=["rs"]) + '[languages.demo.lsp]\nserver="absent"\n',
    }
    for i, name in enumerate(("", "/bin/py", r"a\b", "two words", "a\tb", "ab\u2003cd")):
        settings[f"invalid-{i}"] = language("demo", extensions=["rs"], shebangs=[name])
    return settings, {name: "text\n" for name in ("f.py", "a.zpy", "f.rs", "f.RS", "f.py~", "f.xyz")}


def optional_servers():
    settings = {}
    for name in ("python", "blood"):
        section = f'[languages.{name}.lsp]\ncommand="test-absent-server"\n'
        settings[name] = section
        settings[name + "-ext"] = language(name, extensions=["mysrc"]) + section
        settings[name + "-filename"] = language(name, filenames=["Program"]) + section
    return settings, {name: "plain\n" for name in (
        "f.py", "f.PY", "f.pyi", "f.pyw", "f.blood", "f.BLOOD", "Program", "f.mysrc",
    )}


def long_prefixes():
    files = {}
    for i, prefix in enumerate(("\n" * 2048, "\r" * 4096, "\u2003\r\n" * 48, "\v" * 25, "")):
        for ext, token in (
            ("tf", 'provider "local" {}'), ("pl", ":- module(foo)."), ("sig", "sig text"),
            ("pp", "program a;"), ("lsl", "abc: trait"), ("dat", "defdat alpha"),
            ("src", "def foo()"), ("prg", "module m"), ("ts", "<?xml version='1.0'?>"),
        ):
            files[f"long-{i}.{ext}"] = prefix + token
    files["comments.tf"] = "\u2003;ignored\r\u2003/ also ignored\n"
    return {"default": ""}, files


PACK = """[plugin]
id="association-demo"
name="Sample"
version="0.1.0"
red_api="^0.23.0"

[languages.demo]
aliases=["example"]
extensions=["newtype","ts","rs","mix"]
filenames=["Runfile","Makefile",".zshrc"]
shebangs=["redir","bash"]
comment="; %s"
[languages.demo.grammar]
builtin="toml"

[languages.bash]
extensions=["mysh"]
filenames=["MyProfile"]
shebangs=["customsh"]
"""


def package_defaults():
    settings = {
        "defaults": "",
        "custom": language("demo", extensions=["tweak", "ts"]),
        "comment": language("demo", comment="# %s"),
        "alias": language("demo", aliases=["x"]),
        "bash": language("bash", extensions=["alt"]),
        "empty": language("demo"),
        "priority": language("aa", extensions=["newtype", "ts", "rs"], filenames=["Runfile"],
                             shebangs=["redir"]),
        "conflict": language("other", extensions=["newtype", "mix"], filenames=["Runfile"],
                             shebangs=["redir"]),
    }
    for field in ("extensions", "filenames", "shebangs", "aliases"):
        settings[field] = language("demo", **{field: []})
        settings["indent-" + field] = language("demo", tabstop=4, **{field: []})
    for field, value in (("tabstop", 3), ("indent_width", 2), ("expandtab", True), ("varsofttabstop", [])):
        settings[field] = language("demo", **{field: value})
    files = {name: "value\n" for name in (
        "one.newtype", "two.tweak", "three.mix", "four.rs", "five.sh", "six.mysh", "seven.alt",
        "Runfile", "Makefile", ".zshrc", "MyProfile", "thing.ts", "foo.tsx", "upper.NEWTYPE",
        "one.newtype~",
    )}
    files.update({
        "doc.ts": '<?xml version="1.0"?>\n', "source": "#!/usr/bin/env redir3\n", "cmd": "#!/bin/bash\n",
        "ex": "#! /bin/customsh\n", "match": "# vim:ft=example:\n", "matchnew": "# vim:ft=x:\n",
    })
    return settings, files


def backup_and_markup():
    return {"default": ""}, {
        "app.toml.rpmnew": "", "app.toml.rpmsave": "", "file.rs.rmpnew": "",
        "upper.py.RPMNEW": "", "app.toml.rpmnew.bak": "", "file.py.rpmnew": "#!/bin/bash\n",
        "page": '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN">\n',
        "plain": '<!DOCTYPE html PUBLIC "-//W3C//DTD HTML 4.01//EN">\n',
        "unknown": '<!DOCTYPE x PUBLIC "-//W3C//DTD XHTML 1.0//EN">',
        "demo.html": '<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0//EN">',
        "tabs": "DTD\tXHTML\t1.0", "unnamed-test": r"\<DTD\s\XHTML\s",
    }


def environment(root):
    return dict(HOME=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
                XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"),
                XDG_DATA_HOME=str(root / "data"), RED_PLUGIN_CATALOG_URL="file:///invalid")


def install(exe, root):
    pack = root / "fixture"
    pack.mkdir(exist_ok=True)
    (pack / "red-plugin.toml").write_text(PACK)
    subprocess.run([exe, "plugin", "install", "--path", pack], cwd=root, env=environment(root),
                   input=b"", capture_output=True, check=True, timeout=12)


def detect(exe, root, args, data=b""):
    env = environment(root)
    proc = subprocess.run([exe, "language", "detect", "--json", *args], input=data, env=env,
                          cwd=root, capture_output=True, timeout=15)
    assert proc.returncode == 0 and proc.stderr == b"", (exe, args[:2], proc.returncode, proc.stderr[:500])
    return proc.stdout.splitlines(keepends=True)


def compare(red, generate, *, pack=False):
    cases, files = generate()
    with tempfile.TemporaryDirectory(prefix="rk-filetypes-") as tmp:
        root = Path(tmp).resolve()
        for name, contents in files.items():
            path = root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(contents.encode())
        if pack:
            for exe in (red, BINARY):
                install(exe, root)
        for label, config in cases.items():
            for app in ("red", "red-k1"):
                folder = root / "config" / app
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "config.toml").write_text(config)
            before = detect(red, root, list(files))
            after = detect(BINARY, root, list(files))
            for name, a, b in zip(files, before, after, strict=True):
                assert json.loads(a)["path"] == name and a == b, (label, name, a, b)
        for name, contents in files.items():
            assert (root / name).read_bytes() == contents.encode()
    print(f"{generate.__name__} matched {len(cases)} settings × {len(files)} files.")


def corpus(red, path):
    # A fixture name is a label for stdin, never a file to open.
    def check(item):
        index, row = item
        record = json.loads(row)
        name = record.get("path")
        args = ["-"] if name is None else ["--name=" + name, "-"]
        data = (record.get("text") or "").encode()
        with tempfile.TemporaryDirectory(prefix="rk-detect-") as tmp:
            expected = detect(red, Path(tmp), args, data)
            actual = detect(BINARY, Path(tmp), args, data)
            assert len(expected) == 1 and expected == actual, (path.name, index, args, expected, actual)
        return 1

    with ThreadPoolExecutor(max_workers=2) as workers:
        count = sum(workers.map(check, enumerate(path.read_bytes().splitlines(), 1)))
    print(f"{path.name} matched {count} stdin reports.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--fixtures", action="store_true", help="also run the two complete stdin corpora")
    args = parser.parse_args()
    reference = args.red.resolve()
    for generate in (configured, backup_and_markup, line_boundaries, modelines, long_prefixes, overrides, precedence,
                     shell_words, rejected_languages, optional_servers):
        compare(reference, generate)
    compare(reference, package_defaults, pack=True)
    if args.fixtures:
        for source in ("filetypes.jsonl", "filetype-probes.jsonl"):
            corpus(reference, TESTS / source)
