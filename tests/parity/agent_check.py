"""Compare provider discovery with local --version fixtures and closed stdin."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli_report import capture
from terminal_test import BINARY

CODEX = b"codex-cli 0.175.0\n"
CLAUDE = b"2.1.322 (Claude Code)\n"
SELECT = "-cagent.backend=claude"
DISABLE = "-cdisable_ai=true"
PROBE = """#!/bin/sh
printf '%s\\t%s\\n' "$0" "$*" >> "$HOME/called"
[ "$#" = 1 ] && [ "$1" = --version ] || exit 44
/bin/cat "$0.txt"
exit "$STATUS"
"""


@dataclass(frozen=True)
class Case:
    ready: bool
    probes: tuple = ()
    args: tuple = ()
    selected: str = ""
    status: int = 0
    invalid: bool = False
    skip_runtime: bool = False


CASES = {
    "absent": Case(False),
    "disabled": Case(False, (("codex", CODEX),), (DISABLE,)),
    "failed": Case(False, (("codex", CODEX),), selected="codex", status=42),
    "working": Case(True, (("codex", CODEX),), selected="codex"),
    "no-runtime": Case(True, (("codex", CODEX),), selected="codex", skip_runtime=True),
    "directory": Case(False, args=("-c", 'agent.command="./bin"')),
    "directory-link": Case(False, args=("-c", 'agent.command="./folder"')),
    "empty": Case(False, args=("-c", 'agent.command=""')),
    "claude-absent": Case(False, args=(SELECT,)),
    "claude-disabled": Case(False, (("claude", CLAUDE),), (SELECT, DISABLE)),
    "claude": Case(True, (("claude", CLAUDE),), (SELECT,), "claude"),
    "claude-both": Case(True, (("codex", CODEX), ("claude", CLAUDE)), (SELECT,), "claude"),
    "claude-old": Case(False, (("claude", b"2.1.321\n"),), (SELECT,), "claude"),
    "claude-other": Case(True, (("provider", CLAUDE),), (SELECT, "-cagent.claude_command=provider"), "provider"),
    "relative": Case(True, (("provider", CODEX),), ("--config-override", 'agent.command="./bin/provider"'), "provider"),
    "spaces": Case(True, (("my tool", CODEX),), ("--config", 'agent.command="my tool"'), "my tool"),
    "overrides": Case(True, (("bad", b"0.0.1"), ("ok", CODEX)),
                      ("--config", "agent.command=bad", "--config-override=agent.command=ok"), "ok"),
    "multi-line": Case(True, (("demo", CODEX),), ("--config-override", '[agent]\ncommand = "demo"\nargs = ["ignored"]'), "demo"),
    "explicit-host": Case(True, (("codex", CODEX),), ('-cagent.args=["--code-mode-host","unused"]',), "codex"),
    "switch": Case(True, (("claude", CLAUDE), ("codex", CODEX)), (SELECT, "--config-override", "agent.backend=codex"), "codex"),
    "root": Case(True, (("codex", CODEX),), ("-r", "work"), "codex"),
    "missing-root": Case(True, (("codex", CODEX),), ("--root", "does-not-exist"), "codex"),
    "relative-root": Case(True, (("demo", CODEX),), ("--root=work", "-cagent.command=./bin/demo"), "demo"),
    "invalid": Case(False, (("codex", CODEX),), ("-cagent.backend=wrong",), invalid=True),
    "bad-field": Case(False, (("codex", CODEX),), ("--config-override", "no.such.field=xxx"), invalid=True),
    "malformed": Case(False, args=("--config", "[agent\nfoo=8"), invalid=True),
}
TERMINALS = set(CASES)
for token, ready in (
    ("0.144.0", False), ("0.144.1", True), ("0.144.1-alpha.1", False),
    ("0.145.0-alpha.1", True), ("0.145.0+build", True), ("01.150.0", False),
    ("0.144.1+", False), ("0.145.0-a..b", False), ("0.145.0-01", False),
    ("1.0.0-rc1", True), ("1.0.0+build.*", False), ("0.145.0+e.0", True),
    ("18446744073709551615.0.0", True), ("18446744073709551616.0.0", False),
    ("1000000000.5.2", True), ("0.175.0-rc.1", True), ("0.174.9", True),
    ("0.175.0", True), ("0.180.0", True), ("0.175.0foo", False),
    ("v0.175.0", False), ("0.300.1", True), ("0.144.1+012", True),
    ("0.144.1+one-two.00", True), ("0.145.0-", False), ("0.146.0-x!", False),
    ("0.146.0+dev+extra", False), ("0.146", False), ("1.0.0-ä", False),
):
    CASES["codex-" + token] = Case(ready, (("codex", f"codex-cli {token}\n".encode()),), selected="codex")

for token, ready in (
    ("2.1.321", False), ("2.1.322", True), ("2.1.322-a", False), ("2.1.322+valid", True),
    ("2.1.323-rc.1", True), ("2.1.323+", False), ("02.1.323", False), ("3.0.0-a..b", False),
    ("2.1.342\u00a0", True), ("2.1.323-01", False),
):
    response = (token + " (Claude Code)\n").encode()
    CASES["claude-" + token] = Case(ready, (("claude", response),), (SELECT,), "claude")

for name, output, ready in (
    ("nbsp", "codex-cli\u00a00.144.1\u3000".encode(), True), ("invalid-bytes", b"codex \x80 0.145.1\n", True),
    ("incomplete-prefix", b" \xe2\x82 version 0.179.3", True), ("empty-output", b"", False),
    ("lines", b"Codex\nrelease\n0.175.7\n", True), ("trailing", b"Codex 0.145.1\n(extra)\n", False),
    ("padded", b"   codex 0.177.7 \n", True), ("tab", b"prefix\t\t0.181.0\n", True),
    ("invalid-tail", b"codex-cli 0.145.0\xe2\x82", False), ("blank", b"\n  \t ", False),
):
    CASES[name] = Case(ready, (("codex", output),), selected="codex")


def run(exe, home, case, strict, terminals):
    tools = home / "bin"
    tools.mkdir(parents=True)
    (home / "work").mkdir()
    (home / "folder").symlink_to(tools, target_is_directory=True)
    for name, text in case.probes:
        program = tools / name
        program.write_text(PROBE)
        program.chmod(0o700)
        (tools / (name + ".txt")).write_bytes(text)
    env = {
        "PATH": str(tools), "HOME": str(home), "STATUS": str(case.status), "TERM": "xterm-256color",
        **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("DATA", "STATE", "CONFIG", "CACHE")},
    }
    if case.skip_runtime:
        config = home / "config" / ("red-k1" if exe == BINARY else "red")
        config.mkdir(parents=True)
        (config / "config.toml").write_text(
            f'log_file = "{home}/missing/editor.log"\ntheme = "missing-agent-check-theme.json"\n'
        )
        before = set(home.rglob("*"))
    args = [exe, "--agent-check", *(["--strict"] if strict else []), *case.args]
    status, out, err = capture(args, home, env, terminals)
    assert status == int(case.invalid or (strict and not case.ready)), (args, status, out, err)
    log = home / "called"
    if case.skip_runtime:
        assert set(home.rglob("*")) == before | {log}
    calls = log.read_text().splitlines() if log.exists() else []
    assert len(calls) == int(bool(case.selected)), (args, calls)
    if case.selected:
        command, arg = calls[0].split("\t")
        assert Path(command).name == case.selected and arg == "--version", calls
    assert bool(out) != case.invalid and bool(err) == bool(status)
    for fd, text in enumerate((out, err), 1):
        assert (b"\x1b[" in text) == (bool(text) and fd in terminals), (args, fd, text)
    return status, out, err, calls


def compare(red, names):
    trials = 0
    for name in names:
        modes = ((), (1,), (2,), (1, 2)) if name in TERMINALS else ((),)
        for strict in (False, True):
            for streams in modes:
                with tempfile.TemporaryDirectory(prefix="rk-agent-check-", dir="/tmp") as tmp:
                    home = Path(tmp).resolve() / "work"
                    reference = run(red, home, CASES[name], strict, streams)
                    home.rename(home.with_name("reference"))
                    port = run(BINARY, home, CASES[name], strict, streams)
                assert reference == port, (name, strict, streams, reference, port)
                trials += 1
    print(f"{trials} readiness reports, exits and probe arguments matched across {len(names)} fixtures.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
