"""Compare version 5 frame revisions, paste boundaries and clipboard chunks in memory."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import attached, input_event, read, send
from vim_clipboard import BINARY, screen

LIMIT = 1024 * 1024
CHUNK = 128 * 1024
SAVE = ":w\r"
ESC = "\x1b"
DARK = {"kind": "terminal_appearance", "appearance": "Dark"}
QUIET = ["completion.auto_trigger=false", "formatting.on_paste=false", "formatting.on_save=false"]
FALLBACK = "; text kept in Red's register"
NOTICE = "clipboard: clipboard payload exceeds the 1 MiB safety limit" + FALLBACK


def chunk(text, final=False):
    return {"kind": "paste_chunk", "text": text, "final_chunk": final}


# Each row describes input before saving, then undo and save again.
CASES = {
    "partial": (["i", chunk("first "), chunk("second ", True), ESC], "first second end\n"),
    "appearance": (["i", chunk("🌊"), DARK, chunk("é ", True), ESC], "🌊é end\n"),
    "empty": (["i", chunk(""), chunk("👋"), chunk("", True), ESC], "👋end\n"),
    "interrupted": (["i", chunk("discard"), "X", chunk("keep", True), ESC], "Xkeepend\n"),
    "other-paste": (["i", chunk("discard"), {"kind": "paste", "text": "X"}, ESC], "Xend\n"),
    "line-breaks": (["i", chunk("abc\r"), chunk("\n雪\n", True), ESC], "abc\n雪\nend\n"),
    "heartbeat": (["h", "0", "i", chunk("new "), None, chunk("text ", True), ESC, "0", "0"], "new text end\n"),
    "repeat": (["i", {"kind": "key", "code": {"character": "Z"}, "modifiers": [], "key_kind": "repeat"}, ESC], "Zend\n"),
    "copy-small": 6,
    "copy-boundary": CHUNK + 4,
    "copy-three": 2 * CHUNK + 4,
    "copy-limit": LIMIT,
    "copy-refused": LIMIT + 1,
}


def run(exe, rust, case):
    spec = CASES[case]
    options = list(QUIET)
    copying = isinstance(spec, int)
    if copying:
        # A character crosses the 128 KiB boundary for the multi-packet cases.
        prefix = min(spec - 5, CHUNK - 1)
        original = "a" * prefix + "👋" + "b" * (spec - prefix - 5) + "\n"
        steps, edited = ["y", "y", "p"], original * 2
        options += ["clipboard.enabled=true", "clipboard.sync_on_paste=false", "clipboard.sync_on_yank=true"]
    else:
        original = "end\n"
        steps, edited = spec

    frames, packets, saved = [], [], []
    with attached(exe, rust, original, options) as (stream, hello, path):
        rows = {}
        home = str(path.parent)

        def record(delta):
            visible = screen(rows, delta, home)
            changed = [line["row"] for line in delta["lines"]]
            frames.append((delta["revision"], changed, *visible))

        record(hello["render"])
        if copying:
            send(stream, dict(type="resize", columns=168, rows=19))
            record(read(stream)["delta"])
        for seq, key in enumerate([None, *steps, *SAVE, "u", *SAVE, None], 1):
            if key is None:
                msg = {"type": "heartbeat"}
            elif isinstance(key, dict):
                msg = {"type": "input", "sequence": seq, "event": key}
            else:
                msg = input_event(key, seq, "legacy")
            send(stream, msg)
            response = read(stream)
            while response["type"] == "clipboard_write":
                payload = response["text"].encode()
                assert copying and len(payload) <= CHUNK
                packets.append((seq, payload, response["final_chunk"]))
                response = read(stream)
            assert response["type"] == "render" and response["sequence"] == (0 if key is None else seq)
            record(response["delta"])
            if key is None or (isinstance(key, dict) and key.get("final_chunk") is False):
                assert frames[-1][1] == [] and frames[-1][0] == frames[-2][0]
                assert frames[-1][2:] == frames[-2][2:]
            if key == "\r":
                expected = original if saved else edited
                contents = path.read_bytes()
                assert contents == expected.encode(), (exe, case, len(contents), len(expected.encode()))
                saved.append(contents)
            elif not saved:
                assert path.read_bytes() == original.encode()
        if copying and spec <= LIMIT:
            assert b"".join(data for _, data, _ in packets) == original.encode()
            assert all(seq == 3 and last == (i == len(packets) - 1) for i, (seq, _, last) in enumerate(packets))
        else:
            assert not packets
    return frames, packets, saved


def compare(red, names, strict):
    direct = controls = chunks = saves = 0
    for name in names:
        expected, packets, before = run(red, True, name)
        actual, sent, after = run(BINARY, False, name)
        assert packets == sent and before == after, name
        chunks += len(sent)
        saves += len(after)
        for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
            if left == right:
                direct += 1
                continue
            if name == "copy-refused" and not strict and i == 4:
                # Compare all but the repeated suffix of the status message.
                assert left[:2] == right[:2] and left[3:] == right[3:]
                assert left[2][:-1] == right[2][:-1]
                old, new = left[2][-1], right[2][-1]
                assert old[0].rstrip() == NOTICE + FALLBACK and new[0].rstrip() == NOTICE
                assert old[1][:len(NOTICE)] == new[1][:len(NOTICE)]
                assert old[1][len(NOTICE + FALLBACK):] == new[1][len(NOTICE + FALLBACK):]
                controls += 1
                continue
            rows = [y for y, (a, b) in enumerate(zip(left[2], right[2], strict=True)) if a != b]
            raise AssertionError((name, i, left[:2], right[:2], rows, left[3:], right[3:]))
    print(f"{direct} matching updates, {controls} separate notices, {chunks} clipboard chunks and {saves} exact saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
