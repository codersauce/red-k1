"""Check which count reaches the first document edit after leaving NeoTree."""

import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import Mouse, attached, input_event, read, send
from vim_clipboard import BINARY, screen

SOURCE = "0123456789\nghi\nxyz\n4\n5\n6\n7\n"
ESC = "\x1b"
CASES = {
    f"{mode}-{label}": (mode, leave) for mode in ("vim", "helix")
    for label, leave in (("escape", "3" + ESC), ("close", "3q"), ("up", "3k" + ESC),
                         ("down", "3j" + ESC), ("focus", "3\x17l"), ("plain", ESC),
                         ("click", ("3", Mouse("Down", 35, 0), Mouse("Up", 35, 0))))
}


def run(exe, reference, mode, leave):
    flags = [f"editing_model={mode}", "formatting.on_save=false", "clipboard.enabled=false"]
    with attached(exe, reference, SOURCE, flags) as (stream, hello, path):
        rows = {}
        root = str(path.parent)
        screen(rows, hello["render"], root)
        sequence = 0

        def press(key, ready=None):
            nonlocal sequence
            sequence += 1
            if key == "<paste>":
                message = dict(type="input", sequence=sequence, event=dict(kind="paste", text="Q"))
            else:
                message = input_event(key, sequence, "legacy")
                if key == "<C-e>":
                    message["event"] = dict(kind="key", code={"character": "e"}, modifiers=["control"])
            send(stream, message)
            event = read(stream)
            assert event["type"] == "render" and event["sequence"] == sequence, event["type"]
            frame = screen(rows, event["delta"], root)
            # This client does not subscribe to pushed updates. Ask the
            # owner for plugin publications without sending extra keys.
            deadline = time.monotonic() + 5
            while ready is not None and not ready(frame):
                assert time.monotonic() < deadline, (key, frame[1], rows[0][0], rows[17][0])
                time.sleep(.05)
                send(stream, {"type": "heartbeat"})
                event = read(stream)
                assert event["type"] == "render", event["type"]
                frame = screen(rows, event["delta"], root)
            return frame

        def revealed(frame):
            return any(path.name in row[:30] for row, _ in frame[0][:-2])

        def editing(frame):
            if mode == "helix":
                return "NOR 1/1" in frame[0][-2][0]
            # A background pane also reports its cursor coordinates.
            # Wait for the physical cursor or the painted document caret.
            rows, pos, cursor = frame
            if pos not in ([4, 0], [35, 0]):
                return False
            return cursor["position"] == pos or rows[0][1][pos[0]]["bg"] == cursor["color"]

        if mode == "helix":
            press(" ")
        press("e" if mode == "helix" else "<C-e>", revealed)
        for key in leave[:-1]:
            press(key)
        entered = press(leave[-1], editing)
        if mode == "vim" and isinstance(leave[-1], Mouse):
            mode_label = entered[0][-2][0].strip().split()[0]
            assert mode_label in (("NORMAL", "V-LINE") if reference else ("NORMAL",)), mode_label
        assert path.read_bytes() == SOURCE.encode()
        if mode == "vim":
            press("x")
        else:
            press("l")
            press("<paste>")
        saves = []
        for command in (":w\r", "u:w\r"):
            for key in command:
                frame = press(key)
            assert "written" in frame[0][-1][0], frame[0][-1][0]
            saves.append(path.read_bytes())
        assert saves[1] == SOURCE.encode()
        return saves[0]


def compare(red, names, strict):
    changed = 0
    for name in names:
        mode, leave = CASES[name]
        original = run(red, True, mode, leave)
        actual = run(BINARY, False, mode, leave)
        expected = SOURCE[1:] if mode == "vim" else "0Q" + SOURCE[1:]
        assert actual == expected.encode(), (name, actual)
        if original != actual:
            assert mode == "vim", name
            if name == "vim-click":
                assert original == SOURCE.split("\n", 1)[1].encode(), (name, original)
            else:
                assert leave in ("3" + ESC, "3q", "3k" + ESC, "3j" + ESC), name
                assert original == SOURCE[3:].encode(), (name, original)
            changed += 1
    print(f"{len(names)} tree histories, {2 * len(names) - changed} identical saves, "
          f"{changed} separate deletes per editor")
    return int(strict and changed > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
