"""Compare argument errors, help and color decisions with isolated user directories."""

import argparse
import json
from pathlib import Path
import shlex
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
from cli_help import TARGET, editor_routes, standalone
from cli_report import capture
from terminal_test import BINARY

KEYS = [
    "", "--count 1", "--count 0", "--count 2147483647", "--count +7", "--count -1", "--count=-1",
    "--count=", "--count 18446744073709551615", "--count 18446744073709551616",
    "--count 2 --count=3", "--count", "--count one", "--protocol", "--protocol auto",
    "--protocol kitty", "--protocol xterm", "--protocol legacy", "--protocol windows", "--protocol=",
    "--protocol kitty --protocol xterm", "--protocol --count 1", "-p auto", "--dummy", "x", "check",
    "--", "-- unknown", "--count 0 value", "--protocol=kit", "--protcol=legacy", "--cout 0",
    "--count=1foo", "--version", "--protocol jam --count", "--count +", "--count --",
    "--protocol --", "--count --protocol legacy", "--protocol -Q", "--count -", "--count 0x10",
    "--count 000000000000000000000000000001", "--protocol DEFAULT", "--count 1 --count",
    "--protocol=kitty --count xyz", "--protocol=kitty --blah=x", "--protocol=kitty --typo", "--co 1",
    "--cont 1", "--help-me", "--protocol kittty", "--protocol kitty --pro", "--count 2 --cout 2",
    "--count -18", "--count --bad", "-cx", "--protocol=kitty bad", "--protocol kitty -x",
    "--protocol kitty --foo", "--count 2 --foo", "--count 2 -V", "--count 2 bogus",
    "--count 2 -- --q", "-- --protocol", "--protocol kitty --count --blah",
    "--count 1 --protocol bad", "--protocol=auto --protocol=kitty",
    "--count 2 --protocol xterm --wrong", "--count 2 --protocol xterm -e", "--helpkeys",
    "--protocol=auto --hel", "--protocol=auto --count 0 --blah", "--count 0 --count -1",
    "--protocol kitty --protocol ", "--protocol --count", "--protocol auto -- --",
    "--count 0 --unknown 2", "--protocol=--blah", "--count -n", "--protocol xterm --protocol=foo",
    "--count 0 --count=foo", "--count 5 --count=", "--protocol auto --protocol=",
    "--count 0 --protocol", "--protocol=bad --help", "--help", "-h", "--protocol=auto --help",
    "--count 0 -h", "--count -h", "--protocol --help", "--protocol=kitty --count --help",
    "--count 0 --count 0 -h", "--count bad --help", "--count= --help", "--zzz --help",
    "--protocol --count --help", "--count --protocol kitty -h", "-- --help", "--help --bad",
]

ENVIRONMENTS = [
    {}, {"TERM": "dumb"}, {"TERM": ""}, {"TERM": "xterm-256color"},
    {"TERM": "xterm", "CLICOLOR": "0"}, {"TERM": "dumb", "CI": "true"},
    {"TERM": "dumb", "CLICOLOR": "1"}, {"TERM": "dumb", "CLICOLOR_FORCE": "1"},
    {"TERM": "xterm", "CLICOLOR": "0", "CLICOLOR_FORCE": "1"},
]


def compare(red, name, args, streams, environment, expected=None):
    with tempfile.TemporaryDirectory(prefix="rk-args-", dir="/tmp") as tmp:
        env = dict(HOME=tmp, XDG_CONFIG_HOME=tmp + "/cfg", XDG_STATE_HOME=tmp + "/state",
                   PATH="/usr/bin:/bin", **environment)
        old = capture([red, *args], tmp, env, streams)
        new = capture([BINARY, *args], tmp, env, streams)
    assert old[0] == new[0], (args, old[0], new[0])
    if expected is not None:
        assert new[0] == expected
    for fd in (1, 2):
        before = standalone(old[fd].decode())
        after = new[fd].decode()
        if before != after:
            index = next((i for i, pair in enumerate(zip(before, after)) if pair[0] != pair[1]),
                         min(len(before), len(after)))
            raise AssertionError((name, args, streams, fd, index, environment,
                                  before[index:index + 128], after[index:index + 128]))


def main(red):
    term = {"TERM": "xterm-256color"}
    pages = list(editor_routes(json.loads(TARGET.read_bytes())))
    for args, status, _ in pages:
        compare(red, "manual", args, (1, 2), term, status)
    print(f"{len(pages)} terminal help routes matched.")
    for item in KEYS:
        args = ["keys", *shlex.split(item)]
        for streams in ((), (1, 2)):
            compare(red, "keys", args, streams, term)
    print(f"{len(KEYS)} argument lists matched in pipes and terminals.")
    cases = [["keys", "--help"], ["keys", "--protocol", "kit"], ["keys", "--count", "1"]]
    for environment in ENVIRONMENTS:
        for args in cases:
            for streams in ((), (1,), (2,), (1, 2)):
                compare(red, "streams", args, streams, environment)
    print(f"{len(ENVIRONMENTS) * len(cases) * 4} separate stream and environment checks matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    main(parser.parse_args().red.resolve())
