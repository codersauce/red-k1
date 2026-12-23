"""Compare terminal plugin operations and explicit consent using only local fixtures."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import pty
import select
import subprocess
import sys
import tempfile
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from language_tool_fixture import demo_pack
from terminal_test import BINARY


def terminal(root, exe, args, answer=None):
    env = dict(
        HOME=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
        XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"),
        XDG_CACHE_HOME=str(root / "cache"), XDG_DATA_HOME=str(root / "data"),
    )
    master, slave = pty.openpty()
    data = bytearray()
    replied = False
    try:
        with subprocess.Popen([exe, *args], cwd=root, env=env, stdin=slave, stdout=slave, stderr=slave) as proc:
            stop = time.monotonic() + 12
            try:
                while proc.poll() is None or select.select([master], [], [], 0)[0]:
                    if time.monotonic() >= stop:
                        raise AssertionError((args, data[-300:]))
                    if not select.select([master], [], [], 0.04)[0]:
                        continue
                    data.extend(os.read(master, 65536))
                    if not replied and b"[y/N]" in data:
                        assert answer is not None, (args, data[-300:])
                        os.write(master, answer)
                        replied = True
                return proc.returncode, bytes(data), replied
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=4)
    finally:
        os.close(slave)
        os.close(master)


def lifecycle(root, exe):
    root.mkdir()
    pack = root / "sample"
    pack.mkdir()
    (pack / "red-plugin.toml").write_text(
        '[plugin]\nid="demo"\nname="Sample"\nversion="1.2.3"\nred_api="^0.12.0"\n'
        '[languages.demo]\nextensions=["demo"]\ncomment="// %s"\n'
    )
    results = {}
    for args in (
        "list", "install --path sample", "list", "disable demo", "list",
        "enable demo", "update demo", "update --all", "remove demo", "list",
    ):
        result = terminal(root, exe, ["plugin", *args.split()])
        assert result[0] == 0, (args, result)
        results[len(results), args] = result
    return results


def tool(root, exe, answer):
    root.mkdir()
    pack, binary = demo_pack(root)
    installed = terminal(root, exe, ["plugin", "install", "--path", pack])
    assert installed[0] == 0, installed
    result = terminal(root, exe, ["language", "tools", "demo", "--locate", binary, "--json"], answer)
    assert result[2] and not (root / "ran").exists(), result
    return result


def grammars(root, exe, reference):
    root.mkdir()
    pack = root / "local"
    pack.mkdir()
    (pack / "red-plugin.toml").write_text(
        '[plugin]\nid="demo"\nname="Sample"\nversion="1.2.3"\nred_api="^0.12.0"\n'
        '[languages.demo]\nextensions=["demo"]\n[languages.demo.grammar]\npath="grammar.bin"\n'
    )
    # Compare approval records only. These fixtures contain no loadable code.
    native = pack / "grammar.bin"
    native.write_bytes(b"first")
    trust = root / "config" / ("red" if reference else "red-k1") / "trusted-grammars.json"
    records = []

    def check(args, expected=None, *, prompt=False):
        status, output, asked = terminal(root, exe, ["plugin", *args.split()], b"\r" if reference and prompt else None)
        assert status == 0 and asked == (reference and prompt), (args, status, output)
        if not reference and prompt:
            assert b"Native code left inactive." in output and b"red-k1 language trust demo" in output, output
        if expected is None:
            assert not trust.exists()
            records.append(None)
        else:
            data = json.loads(trust.read_bytes())
            assert data["grammars"] == {str(native): hashlib.sha256(expected).hexdigest()}, data
            records.append(data["grammars"])

    check("install --path local", prompt=True)
    check("update demo")
    check("update demo --trust-native-grammars", b"first")
    check("update demo", b"first")
    native.write_bytes(b"second")
    check("update demo", b"first", prompt=True)
    check("update --all", b"first")
    check("update demo --no-trust-native-grammars", b"first")
    check("update demo --trust-native-grammars", b"second")
    return records


def compare(red):
    with tempfile.TemporaryDirectory(prefix="rk-grants-", dir="/tmp") as tmp:
        root = Path(tmp).resolve() / "work"

        def both(tag, run):
            # Reuse identical paths so status text, JSON and hashes need no rewriting.
            left = run(root, red)
            root.rename(root.with_name("red-" + tag))
            right = run(root, BINARY)
            root.rename(root.with_name("k1-" + tag))
            assert left == right, (tag, left, right)
            return left

        actions = both("commands", lifecycle)
        print(f"{len(actions)} plugin command results matched, including raw terminal colors.")
        replies = [b"y\r", b"Y\r", b" yes \r", b"yEs\r", b"n\r", b"yep\r", b"sure\r", b"\r", b"\x04"]
        for i, reply in enumerate(replies):
            status, output, _ = both(f"answer-{i}", lambda folder, exe: tool(folder, exe, reply))
            if i < 4:
                assert status == 0 and json.loads(output.splitlines()[-1])[0]["can_forget"]
            else:
                assert status == 1 and b"Cancelled" in output
        print(f"{len(replies)} tool approval transcripts and exit codes matched.")
        records = both("native", lambda folder, exe: grammars(folder, exe, exe == red))
        print(f"{len(records)} native approval records matched. Two Rust prompts were declined. K1 required explicit trust.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    compare(parser.parse_args().red.resolve())
