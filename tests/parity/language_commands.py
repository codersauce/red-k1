"""Compare language command parsing, both terminal streams and grammar consent."""

import argparse
import hashlib
from itertools import permutations
import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TESTS), str(TESTS.parent / "tools")]
from cli_help import standalone
from cli_report import capture
from terminal_test import BINARY

SPECIAL = ["it's.py", 'A "B".py', "two\nrows.py", "first\titem.rs", r"back\slash.py", "🌊.lua"]
INERT = b"inert grammar fixture\n"


def detect_arguments():
    for line in (
        "detect", "detect a.py", "detect --json a.py", "detect --json a.py --name piped.rs - b.rs",
        "detect --name --json", "detect --name hi a.py", "detect --name=", "detect --name= -",
        "detect --json --name= -", "detect --name=-option -", "detect --name= a.py",
        "detect --json --name demo", "detect --name demo --json", "detect --name --what",
        "detect --name", "detect --name --", "detect --json --json", "detect --name=hi --name x -",
        "detect --json a.py --json", "detect --json=true a.py", "detect --json= a.py",
        "detect --json --jsn a.py", "detect --json --name --help=yes", "detect --json --json=true",
        "detect --json --help=x", "detect --name=hi --json=a", "detect --name hi --json=a",
        "detect --name --help", "detect --name --json=x", "detect --name --name -",
        "detect --name -h", "detect --name -V", "detect --name -x", "detect --json --json --help",
        "detect --hello", "detect -a", "detect -- -", "detect --", "detect -- --lang.py",
        "detect --lang.py", "detect -- -hello", "detect ''", "detect a.py ''", "detect -- - -",
        "detect - -", "detect --json -", "detect bad-data", "detect .", "detect a.py missing.rs",
        "detect --bogus", "detect --nam", "detect a.py --bad", "detect --name bob --bad",
        "detect --json --wrong", "detect --helpme", "detect -- --help", "detect --name -- -",
        "check-indent", "check-indent -", "check-indent --x", "check-indent .", "check-indent missing",
        "check-indent -- --lang.py", "check-indent ''", "check-indent a b", "check-indent --helpme",
        "check-indent good.json", "check-indent broken.json", "check-indent bad-data",
        "trust fixture.bin", "trust ./fixture.bin", "untrust fixture.bin", "trust sample", "untrust sample",
        "trust ~/fixture.bin", "trust -- --lang.py", "trust ''", "untrust ''", "trust -", "untrust -- .",
        "who", "decet", "tru", "check-inde", "--", "-- bad", "-- detect a.py", "-- --help", "-",
        "--help=bad", "help who", "help --help", "help detect", "help help", "--hel", "--json",
    ):
        yield shlex.split(line)
    for action in ("detect", "trust", "untrust", "check-indent"):
        for suffix in ("-hmore", "--help=x", "-V", "--help", "--bad --help", "--bad", "-z"):
            yield [action, *suffix.split()]
    for action in ("trust", "untrust"):
        for suffix in ("", "--yes", "absent", ".", "x y", "-- x y", "x y --help", "--", "-- --name"):
            yield [action, *suffix.split()]
    yield ["detect", *SPECIAL]
    yield ["detect", "--json", *SPECIAL, "e\u0301.txt"]


def tool_arguments():
    fields = {"file": "a.py", "role": "lsp", "locate": "fixture.bin", "profile": "base", "optional": "helper"}
    changes = ("profile", "optional", "no-optional", "check-updates", "install", "update",
               "latest-compatible", "locate", "forget", "rollback")

    def flag(name):
        return ["--" + name, fields[name]] if name in fields else ["--" + name]

    # Use an uninstalled id for every supplier check. No request should
    # reach the network, and none of these cases authorize an installation.
    for a, b in permutations(changes, 2):
        yield ["tools", "unlisted", *flag(a), *flag(b)]
    for name in ("file", "role", "json", *changes, "yes"):
        value = flag(name)
        if name != "check-updates":
            yield ["tools", "--" + name]
            yield ["tools", *value]
        for args in (["--" + name], value, ["--" + name + "=" + fields.get(name, "yes")],
                     value * 2, ["--" + name, "--help"]):
            yield ["tools", "unlisted", *args]
    for line in (
        "", "--json", "-", "''", "-hmore", "--", "-- --flag", "--help=1", "--bad --help",
        "unlisted two", "unlisted -- word", "unlisted --file --role bad", "--role=",
        "--role no", "--role ls", "--role formatte", "--role x --help", "--file ''",
        "--role=formatter --profile mode unlisted", "--role lsp --json unlisted",
        "--optional=x --optional y --no-optional unlisted", "--optional a --optional b --profile=base unlisted",
        "--optional one --yes", "--yes --json", "--no-optional --yes", "--latest-compatible --yes",
        "--latest-compatible --profile base unlisted", "unlisted --check-updates --yes",
        "unlisted --role=lsp --profile=x --optional=x --optional=y", "--json -- --help",
        "unlisted --file nope --locate nope", "unlisted --file nope --file nope", "--prof", "--hel",
        "unlisted --hel", "unlisted --roles", "unlisted --upda", "unlisted --latest", "unlisted --jsn",
        "unlisted --foe", "unlisted --role -x", "unlisted --foo bar", "--bad", "-x",
    ):
        yield ["tools", *shlex.split(line)]


def environment(home):
    return dict(HOME=str(home), PATH="/usr/bin:/bin", TERM="xterm-256color",
                RED_PLUGIN_CATALOG_URL="file:///invalid",
                **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("CONFIG", "STATE", "CACHE", "DATA")})


def run(exe, reference, root, args, tty, config, data):
    directory = root / "config" / ("red" if reference else "red-k1")
    directory.mkdir(parents=True)
    if config:
        (directory / "config.toml").write_text(config)
    for file in [*SPECIAL, "a.py", "b.rs", "--lang.py", "e\u0301.txt", "fixture.bin", "build.settings", "file.h"]:
        (root / file).write_bytes(INERT)
    (root / "bad-data").write_bytes(b"\xff")
    (root / "good.json").write_bytes((TESTS / "indent.json").read_bytes())
    (root / "broken.json").write_bytes(b"[oops")
    (directory / "example.bin").write_bytes(INERT)
    store = directory / "trusted-grammars.json"
    argv = [exe, "language", *args]
    env = environment(root)
    if data is None:
        code, out, err = capture(argv, root, env, (1, 2) if tty else ())
    else:
        result = subprocess.run(argv, cwd=root, env=env, input=data, capture_output=True, timeout=12)
        code, out, err = result.returncode, result.stdout, result.stderr
    saved = store.read_text() if store.exists() else ""
    if args[0] in ("trust", "untrust") and code == 0 and b"Usage:" not in out:
        digests = list(json.loads(saved)["grammars"].values())
        assert digests == ([hashlib.sha256(INERT).hexdigest()] if args[0] == "trust" else [])
    else:
        assert not saved, args
    assert (root / "fixture.bin").read_bytes() == (directory / "example.bin").read_bytes() == INERT
    return code, out.decode(), err.decode(), saved


def normalize(value, home):
    # Keep every byte except the standalone program and its config directory.
    return standalone(value).replace(str(home / "config/red") + "/", str(home / "config/red-k1") + "/")


def compare(red, args, *, config="", data=None):
    if args[-1:] == ["sample"]:
        config = '[languages.sample.grammar]\npath="example.bin"\nsymbol="fixture"\n'
    if args[0] == "detect" and "-" in args and data is None:
        data = b"#!/bin/sh\n"
    for tty in ((False, True) if data is None else (False,)):
        with tempfile.TemporaryDirectory(prefix="rk-lang-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "home"
            expected = run(red, True, root, args, tty, config, data)
            root.rename(root.with_name("reference"))
            actual = run(BINARY, False, root, args, tty, config, data)
            for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
                if i:
                    left = normalize(left, root)
                assert left == right, (args, tty, i, repr(left)[:500], repr(right)[:500])
    return 2 if data is None else 1


def settings():
    yield "[filetypes]\nmodelines=101"
    yield "[filetypes]\nmodelines=-2"
    yield "[filetypes]\nmodelines='many'"
    yield "[filetypes]\nbogus=3"
    yield "[filetypes.preferences]\nc_syntax_for_h=true"
    yield "[filetypes.preferences]\nunknown=123"
    yield "[filetypes.preferences]\nunknown=[]"
    yield "[filetypes.preferences]\nft_ignore_pat='['"
    yield "[[filetypes.rules]]"
    yield "[[filetypes.rules]]\nfiletype='test'"
    yield "[[filetypes.rules]]\npattern='.*'"
    for override in (dict(filetype=""), dict(filetype="bad name"), dict(extra=True), dict(priority=2**31),
                     dict(priority=-(2**31)), dict(filetype=False), dict(fallback_only="false"), dict(callback=True),
                     dict(contents="["), dict(contents="{}")):
        values = dict(filetype="rust", pattern="(.+)[.]settings") | override
        yield "[[filetypes.rules]]\n" + "\n".join(f"{k}={json.dumps(v)}" for k, v in values.items())
    for pattern in ("[", "(", "*", "foo[", "foo)", "(?=foo)", r"(.*)\1", "[z-a]+"):
        yield '[[filetypes.rules]]\nfiletype="toml"\npattern=' + json.dumps(pattern)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    opts = parser.parse_args()
    red = opts.red.resolve()
    for generate in (detect_arguments, tool_arguments):
        cases = dict.fromkeys(map(tuple, generate()))
        streams = sum(compare(red, list(args)) for args in cases)
        print(f"{generate.__name__} matched {len(cases)} argument lists and {streams} reports.", flush=True)
    count = sum(compare(red, ["detect", "build.settings", "file.h"], config=s) for s in settings())
    count += compare(red, ["detect", "--json", "-"], data=b"\xff")
    print(f"{count} filetype configuration and invalid stdin reports matched.")
