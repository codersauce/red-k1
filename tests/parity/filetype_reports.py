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


def detect(exe, root, args, data=b""):
    env = dict(HOME=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
               XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"))
    proc = subprocess.run([exe, "language", "detect", "--json", *args], input=data, env=env,
                          cwd=root, capture_output=True, timeout=15)
    assert proc.returncode == 0 and proc.stderr == b"", (exe, args[:2], proc.returncode, proc.stderr[:500])
    return proc.stdout.splitlines(keepends=True)


def compare(red, generate):
    cases, files = generate()
    with tempfile.TemporaryDirectory(prefix="rk-filetypes-") as tmp:
        root = Path(tmp)
        for name, contents in files.items():
            path = root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(contents.encode())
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
    for generate in (configured, line_boundaries, modelines, long_prefixes):
        compare(reference, generate)
    if args.fixtures:
        for source in ("filetypes.jsonl", "filetype-probes.jsonl"):
            corpus(reference, TESTS / source)
