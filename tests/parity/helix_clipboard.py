"""Compare Helix clipboard actions without using a desktop clipboard."""

import argparse
import base64
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import capture, difference
from welcome import BINARY, first_launch
from clipboard_session import attached, input_event, read, respond as reply, send

TEXT = "a bb ccc\nsecond line\n"
SELECT = ["%", "sa|bb\r"]
ESC = "\x1b"
SPACES = [" y", " Y", " p", " P", " R"]
CASES = {
    "system": [*SELECT, " y", " P", "u", " p", "u", " R", "u", " Y", " R", "u"],
    "external": [*SELECT, " y", "=outside 👋", " p", "u", " Y", "=bar\r\n", " P", "u", "=新", " R", "u"],
    "register": [*SELECT, '"+y', '"+p', "u", '"+P', "u", '"+R', "u", '"+d', "u", '"+c', "M", ESC, "u"],
    "primary": [*SELECT, '"*y', '"*p', "u", '"*P', "u", '"*R', "u", '"*d', "u"],
    "refused": [*SELECT, " y", " p", " P", " R", '"+y', '"+p', '"+d', '"+c', '"*d', "u"],
    "empty": [" p", " P", " R", '"+p', '"*p', '"*d', "u"],
    "unavailable": [*SELECT, '"*y', '"*p', '"*R', '"*c', '"*d', "u"],
    "write-only": [*SELECT, " y", " p", "u", '"+d', "u", '"*y', '"*p', "u"],
    "legacy": [*SELECT, " y", " p", "u", '"+d', "u", '"*y', '"*p', "u"],
    "count": [*SELECT, " y", "2 p", "u", '2"+p', "u", "v", " Y", "v", " y", "v", " p", "u"],
    "disabled": [*SELECT, *SPACES, '"+y', '"+p', '"+R', '"*p', '"+d', "u", ESC],
    "insert": ["i", "\x12", "+", ESC, "u", "i", "\x12", "*", ESC, "u"],
    "select": ['"', "+", "y", '"', "*", "p", "u", "U", "U", ESC, '"', "a", "Y", ESC],
    "empty-text": ["=", " p", " R", "u", '"+p', '"+R', "u", "v", " p", ESC],
    "named": [*SELECT, " y", '"ay', " y", '"ap', "u", '"a p', "u", '"a Y', '"ap', "u"],
    "disabled-insert": ["i", "\x12", "+", ESC, "v", '"+c', ESC],
    "history": ["=", *SELECT, " y", '"+/', "bb", "\r", "n", "N", '"ap', ESC],
    "changed": [" y", '"+/', "bb", "=outside", "\r", "n", ESC],
    "unrelated": ['"+/', "bb", "\r", "n", ESC, '"*/', "a", "\r"],
    "search": ["=", *SELECT, '"+*', "n", "N", ESC],
    "repeat-search": ["=bb", '"+n', "=a", '"+N'],
    "primary-history": ['"*y', '"*/', "b", "\r", "n", "N", '"a*', '"**', "n"],
    "same": [" y", '"+/', "a", "\r", '"+/', "\r", "n", "N", '"++', ESC],
    "star": ['"a*', '"**', "n", "N", ESC],
    "denied-search": ['"+/', ESC, '"+*', "n", '"*/', ESC, '"**'],
    "denied-history": ["=", '"+/', "bb", "\r", "n", "N", '"+*', ESC],
    "selection": [" y", '"+s', "a", "\r", "n", ESC, '"*/', "bb", "\r", "N"],
    "record-macro": ['"+Q', "l", "Q", "h", '"', "+", "q"],
    "refused-macro": ['"+Q', "l", "Q", "h", '"+q', ESC],
    "replay": ["=l", '"+q', '="+p', '"+q', ESC, "=rX<invalid>", '"+q'],
    "resume": ['=l"+pI!<esc>', '"+q', "u", "u"],
    "nested": ["=l", '"aQ', '"+p', "l", "Q", "h", "=bb", '"aq', "u"],
    "invalid-macro": ["=rX<invalid>", '"+q', "u", ESC],
    "self-reference": ['="+q', '"+q', ESC],
    "typing": ["i", "\x12", "+", "z", ESC, "u", "u"],
    "normal-control-r": [" y", "\x12", '"', "+", "p", "u"],
    "function-key": ["<F12>", ESC],
    "visual": [*SELECT, "v", " p", "u", "v", '"+d', "u", "v", '"+c', "X", ESC, "u"],
}


def respond(stream, msg, values, case):
    refused = case in ("refused", "denied-search", "refused-macro") or (
        case == "denied-history" and msg["type"] == "register_write"
    )
    reply(stream, msg, values, refused)


def trial(exe, reference, case, *, no_value=False):
    # A command starting with = simulates a copy in another app.
    initial = None if case == "empty" else "mem"
    values = {"system": initial, "primary": initial}
    trace = []
    enabled = not case.startswith("disabled")
    options = ["editing_model=helix", f"clipboard.enabled={str(enabled).lower()}"]
    with attached(exe, reference, TEXT, options) as (stream, hello, path):
        rows = {row["row"]: row["text"].rstrip() for row in hello["render"]["lines"]}
        assert "NOR 1/1" in rows[17] and "a bb ccc" in rows[0]
        seq = 0
        for command in CASES[case]:
            if command.startswith("="):
                values["system"] = None if no_value else command[1:]
                continue
            effects = []
            for key in ([command] if command == '<F12>' else command):
                seq += 1
                send(stream, input_event(key, seq, case))
                while True:
                    msg = read(stream)
                    if msg["type"] == "render":
                        for row in msg["delta"]["lines"]:
                            rows[row["row"]] = row["text"].rstrip()
                        if msg["sequence"] == seq:
                            break
                    else:
                        effects.append((seq, msg))
                        respond(stream, msg, values, case)
            trace.append((command, effects, [rows[i] for i in range(19)]))
        assert path.read_bytes() == TEXT.encode()
        if case == "changed":
            assert values["system"] == "outside"
        if case == "refused":
            assert "already at oldest change" in rows[18]
            assert values == {"system": initial, "primary": initial}
    return trace


def terminal(exe, reference, client):
    # OSC 52 stays inside the test PTY. No clipboard helper is running.
    options = ["editing_model=helix", "clipboard.enabled=true",
               "clipboard.backend=osc52", "key_hints.enabled=false"]
    with first_launch(exe, reference, options=options, content=TEXT, client=client) as (ed, folder):
        path = folder.parents[1] / "demo.txt"
        versions = []

        def snapshot(ed):
            contents = path.read_bytes()
            if not versions or versions[-1] != contents:
                versions.append(contents)
            return ed.screen.replace(str(path), "<file>").split("\n"), ed.cursor, ed.native_cursor

        keys = ["%sa|bb\r", " y", " p", "u", '"*y', '"*p', "u", '"+cZ', ESC, ":w\r",
                "u", ":w\r", " Y", " R", "u"]
        frames = capture(ed, keys, snapshot)
        writes = re.findall(rb"\x1b]52;([cp]);([a-zA-Z0-9+/=]+)\x07", ed.raw)
        assert ed.raw.count(b"\x1b]52;") == len(writes) == 4
        assert writes == [(kind, base64.b64encode(value)) for kind, value in (
            (b"c", b"a\nbb"), (b"p", b"a\nbb"), (b"c", b"a\nbb"), (b"c", b"a"),
        )]
        assert versions == [TEXT.encode(), b"Z Z ccc\nsecond line\n", TEXT.encode()], versions
        return frames


def compare(red, strict=False):
    total = effects = protected = 0
    for case in CASES:
        expected = trial(red, True, case)
        actual = trial(BINARY, False, case)
        if case == "empty-text" and not strict:
            # With no payload, preserve every target, undo step and mode.
            # Reproduce the raw cursor and text differences independently.
            control = trial(red, True, case, no_value=True)
            assert actual == control, case
            assert expected[1][2][0].endswith("1 abb ccc")
            assert expected[4][2][0].endswith("1 a b ccc")
            assert all(frame[2][0].endswith("1 a bb ccc") for frame in actual)
        for j, (old, new) in enumerate(zip(expected, actual, strict=True)):
            assert old[:2] == new[:2], (case, old[:2], new[:2])
            effects += len(old[1])
            if case == "empty-text" and not strict and old != new:
                assert old[2][17].endswith(" 1:2" if j < 3 else " 1:3")
                assert new[2][17].endswith(" 1:1")
                protected += 1
                continue
            for i, (a, b) in enumerate(zip(old[2], new[2], strict=True)):
                assert a == b, (case, old[0], i, a, b)
            total += 1
    print(f"{total} direct clipboard screens, {protected} no-value controls and "
          f"{effects} ordered effects across {len(CASES)} cases.")
    rust = terminal(red, True, red)
    for owner, reference in ((red, True), (BINARY, False)):
        frames = terminal(owner, reference, BINARY)
        for i, (old, new) in enumerate(zip(rust, frames, strict=True)):
            assert old == new, (owner, i, difference(old, new))
    print(f"{len(rust)} terminal frames, four OSC 52 writes and two saves matched across three client/owner pairs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true", help="Also require raw empty-string matches")
    args = parser.parse_args()
    compare(args.red.resolve(), args.strict)
