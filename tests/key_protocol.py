#!/usr/bin/env python3
"""Exercise the key diagnostic in a private Unix PTY without starting an editor."""

import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import pty
import select
import subprocess
import tempfile
import termios
import time


ROOT = Path(__file__).resolve().parent.parent


def capture(binary, protocol, chunks, reply=None, chunk_interval=0.01, *,
            term="xterm-256color", count=1, early=False, delay=0):
    """Run a diagnostic with synthetic input, independent of the user's terminal."""
    command = [str(binary), "keys", "--protocol", protocol]
    if count is not None:
        command += ["--count", str(count)]
    with ExitStack() as stack:
        home = stack.enter_context(tempfile.TemporaryDirectory(prefix="rk-key-", dir="/tmp"))
        master, slave = pty.openpty()
        stack.callback(os.close, master)
        stack.callback(os.close, slave)
        before = termios.tcgetattr(slave)
        process = subprocess.Popen(
            command, cwd=home, stdin=slave, stdout=slave, stderr=slave,
            env=dict(HOME=home, XDG_CONFIG_HOME=home + "/config", PATH="/usr/bin:/bin", TERM=term),
            start_new_session=True,
        )
        output = bytearray()
        probe = b"\x1b[?u\x1b[c"
        sent_keys = False
        deadline = time.monotonic() + 8
        try:
            while time.monotonic() < deadline:
                if not sent_keys and (probe if early else b"Text is not recorded.") in output:
                    for index, chunk in enumerate(chunks):
                        if index:
                            time.sleep(chunk_interval)
                        os.write(master, chunk)
                    sent_keys = True
                if reply and probe in output:
                    if delay:
                        time.sleep(delay)
                    os.write(master, reply)
                    reply = None
                # Hold the slave open while reading the final mode reset.
                if select.select([master], [], [], 0.04)[0]:
                    block = os.read(master, 65536)
                    if not block:
                        break
                    output.extend(block)
                elif process.poll() is not None:
                    break
            assert process.wait(timeout=1) == 0, (command, bytes(output))
            select.select([slave], [], [], 0)
            assert termios.tcgetattr(slave) == before, (command, "changed terminal settings")
            return bytes(output)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=3)


def run_case(binary, name, protocol, chunks, expected, reply=None, chunk_interval=0.01):
    output = capture(binary, protocol, chunks, reply, chunk_interval)
    text = output.decode("utf-8")
    assert expected in text, (name, expected, text)
    if protocol == "kitty" or (protocol == "auto" and reply and b"[?1u" in reply):
        assert b"\x1b[>1u" in output and b"\x1b[<1u" in output, (name, text)
    if protocol == "xterm":
        assert b"\x1b[>4;2m" in output and b"\x1b[>4m" in output, (name, text)
    print(f"PASS {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=ROOT / "bin/red-k1")
    args = parser.parse_args()
    binary = args.binary.resolve()
    cases = [
        ("plain Enter", "legacy", [b"\r"], "code=Enter modifiers=KeyModifiers(0x0)", None),
        ("legacy Ctrl+J", "legacy", [b"\n"], "code=Ctrl+J modifiers=KeyModifiers(CONTROL)", None),
        ("legacy Alt+Enter", "legacy", [b"\x1b\r"], "code=Enter modifiers=KeyModifiers(ALT)", None),
        ("legacy Alt+/", "legacy", [b"\x1b/"], "code=other key (hidden) modifiers=KeyModifiers(ALT)", None),
        ("CSI-u Alt+/", "kitty", [b"\x1b[47;3u"], "code=other key (hidden) modifiers=KeyModifiers(ALT)", None),
        ("xterm Alt+/", "xterm", [b"\x1b[27;3;47~"], "code=other key (hidden) modifiers=KeyModifiers(ALT)", None),
        ("CSI-u Shift+Enter", "kitty", [b"\x1b[13;2u"], "code=Enter modifiers=KeyModifiers(SHIFT)", None),
        ("CSI-u Alt+Enter", "kitty", [b"\x1b[13;3u"], "code=Enter modifiers=KeyModifiers(ALT)", None),
        ("CSI-u Ctrl+Enter", "kitty", [b"\x1b[13;5u"], "code=Enter modifiers=KeyModifiers(CONTROL)", None),
        ("CSI-u Ctrl+J", "kitty", [b"\x1b[106;5u"], "code=Ctrl+J modifiers=KeyModifiers(CONTROL)", None),
        ("xterm Shift+Enter", "xterm", [b"\x1b[27;2;13~"], "code=Enter modifiers=KeyModifiers(SHIFT)", None),
        ("xterm Alt+Enter", "xterm", [b"\x1b[27;3;13~"], "code=Enter modifiers=KeyModifiers(ALT)", None),
        ("xterm Ctrl+Enter", "xterm", [b"\x1b[27;5;13~"], "code=Enter modifiers=KeyModifiers(CONTROL)", None),
        ("fragmented CSI-u", "legacy", [b"\x1b[13;", b"3u"], "code=Enter modifiers=KeyModifiers(ALT)", None),
        ("fragmented xterm", "legacy", [b"\x1b[27;", b"2;13~"], "code=Enter modifiers=KeyModifiers(SHIFT)", None),
        # Each gap in the OSC number exceeds the 25 ms standalone key timeout.
        ("split background reply", "legacy", [b"\x1b]1", b"1", b";rgb:1e1e/1e1e/2e2e\x1b\\\r"], "code=Enter", None, 0.05),
        ("standalone Alt+]", "legacy", [b"\x1b]"], "code=other key (hidden) modifiers=KeyModifiers(ALT)", None),
        ("key repeat", "kitty", [b"\x1b[13;1:2u"], "kind=Repeat", None),
        ("key release", "kitty", [b"\x1b[13;1:3u"], "kind=Release", None),
        ("automatic Kitty negotiation", "auto", [b"\r"], "code=Enter", b"\x1b[?1u\x1b[?1;2c"),
        ("Kitty reply without device attributes", "auto", [b"\r"], "code=Enter", b"\x1b[?1u"),
        ("automatic xterm fallback", "auto", [b"\x1b[27;3;13~"], "code=Enter modifiers=KeyModifiers(ALT)", b"\x1b[?1;2c"),
    ]
    for case in cases:
        run_case(binary, *case)
    print(f"{len(cases)} keyboard protocol cases passed")


if __name__ == "__main__":
    main()
