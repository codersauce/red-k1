"""Compare plugin management arguments in isolated homes, without a live catalog."""

import argparse
from pathlib import Path
import shlex
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from cli_help import standalone
from cli_report import capture
from terminal_test import BINARY


OPERATIONS = {
    "list": (),
    "catalog": ("catalog-url",),
    "install": ("path", "catalog", "catalog-url", "trust-native-grammars", "no-trust-native-grammars"),
    "update": ("all", "trust-native-grammars", "no-trust-native-grammars"),
    "enable": (),
    "disable": (),
    "remove": ("purge",),
}
VALUES = {"path": "fixture", "catalog": "demo", "catalog-url": "file:offline"}
APPROVE = "--trust-native-grammars"
SKIP = "--no-trust-native-grammars"


def variants(command):
    # No repository names or usable URLs. Both editors reject the supplied
    # non-HTTPS catalog before attempting a transfer.
    for raw in ("", "--", "-x", "--unknown", "--bad --help", "--help --bad", "--hel", "-V",
                "--help=yes", "-hmore", "demo", "demo other", "demo --bad", "-- demo", "-- --bad"):
        yield shlex.split(raw)
    yield ["--bad=1"]
    yield ["--help=1"]
    yield ["--", "demo", "--help"]
    yield ["--", "-"]
    yield ["--", "demo", "other"]
    if command in ("remove", "enable", "disable", "update"):
        for identifier in ("", "Bad", "a.b", "γ", "x" * 64, "x" * 65):
            yield [identifier]
    for flag in OPERATIONS[command]:
        key = "--" + flag
        args = [key, VALUES[flag]] if flag in VALUES else [key]
        yield [key]
        yield [key + "=" + VALUES.get(flag, "yes")]
        yield args
        yield args * 2
        yield [key, "--help"]
        yield [*args, "--bad"]
        yield [*args, "-h"]
        yield [*args, "--help"]
        yield [*args, "--hel"]
        yield [*args, "--"]
        yield [*args, "--", "--bad"]
        yield [*args, "demo"]
        yield ["demo", *args]
        if flag in VALUES:
            yield [key + "="]
            yield [key, ""]
            yield [key, "--"]
            yield [key, "--other"]
            yield [key, "-h"]
            yield [key, key]
            yield [key, key + "=test"]
            yield [key + "=" + VALUES[flag], key]
        else:
            yield [key + "=false"]
    if command in ("install", "update"):
        yield [APPROVE, SKIP]
        yield [SKIP, APPROVE]
        yield ["demo", APPROVE, SKIP]
        yield [APPROVE, SKIP, "--help"]
        yield [APPROVE, APPROVE, "demo"]
        yield ["demo", SKIP, SKIP]
        yield ["--trust-native-grammar"]
        yield ["--no-trust-native-grammar"]
    if command == "install":
        for raw in ("--path fixture --catalog demo", "--catalog demo --path fixture",
                    "--catalog demo --catalog-url file:local", "--catalog-url=file:local --catalog=demo",
                    "--catalog-url file:local --path fixture", "--path fixture --catalog-url file:local",
                    "--pah fixture", "--catalg demo", "--catalog-ur file:local", "--path unknown",
                    "--path --unknown", "--path=fixture --", "-- --path"):
            yield shlex.split(raw)
        for mode in (APPROVE, SKIP):
            yield [mode, "--path", "fixture"]
            yield ["--path=fixture", mode]
            yield ["--path", mode]
            yield ["--path", "fixture", mode, mode]
            yield [mode, "--catalog-url=file:local"]
            yield ["--catalog", "Bad", mode]
            yield ["--path=fixture", mode, "--catalog=demo"]
        yield ["--path", "fixture", APPROVE, SKIP]
        yield ["--catalog=demo", APPROVE, SKIP]
        yield ["--catalog=demo", "--path", "fixture", "--catalog-url=file:local"]
    if command == "remove":
        yield ["--purg", "demo"]
        yield ["demo", "--purge", "--purge"]
        yield ["--purge", "demo", "--purge"]
        yield ["--", "--purge"]
    if command == "update":
        yield ["--al"]
        yield ["--", "--all"]
        yield ["--all", SKIP]
        yield ["--all", APPROVE, SKIP]


def run(exe, root, args, terminals):
    root.mkdir()
    pack = root / "fixture"
    pack.mkdir()
    path = pack / "red-plugin.toml"
    source = b'[plugin]\nid="demo"\nname="Sample"\nversion="1.0.0"\nred_api="^0.12.0"\n[languages.demo]\nextensions=["demo"]\n'
    path.write_bytes(source)
    env = {
        "HOME": str(root), "PATH": str(root / "empty-path"), "TERM": "xterm-256color",
        "RED_PLUGIN_CATALOG_URL": "file:offline",
        **{f"XDG_{key}_HOME": str(root / key.lower()) for key in ("CONFIG", "STATE", "CACHE", "DATA")},
    }
    status, out, err = capture([exe, "plugin", *args], root, env, terminals)
    assert path.read_bytes() == source
    assert not list(root.rglob("trusted-grammars.json"))
    config = root / "config" / ("red-k1" if exe == BINARY else "red")
    return status, standalone(out.decode()), standalone(err.decode()).replace(str(config), "<config>")


def compare(red, commands, streams):
    count = failed = 0
    for command in commands:
        for args in dict.fromkeys(tuple(row) for row in variants(command)):
            for terminals in streams:
                with tempfile.TemporaryDirectory(prefix="rk-package-args-", dir="/tmp") as temp:
                    home = Path(temp).resolve() / "here"
                    argv = (command, *args)
                    left = run(red, home, argv, terminals)
                    home.rename(home.with_name("reference"))
                    right = run(BINARY, home, argv, terminals)
                if left != right:
                    failed += 1
                    print("Different", terminals, argv, repr(left), repr(right))
                count += 1
    print(f"{count - failed}/{count} plugin management reports matched, including statuses and both streams.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("commands", nargs="*")
    parser.add_argument("--pipes", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.commands or OPERATIONS, ((),) if args.pipes else ((), (1, 2)))
