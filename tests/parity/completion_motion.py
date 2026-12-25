"""Keep the visible Vim word menu separate from the range it can replace."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, grid, send_step, styled_cells
from welcome import BINARY, first_launch

ESC, TAB, ENTER, DISMISS = "\x1b", "\t", "\r", "\x05"
LEFT, RIGHT, HOME, END = (ESC + "[" + key for key in "DCHF")
STALE = "completion item is stale; buffer changed"
KEYS = {
    "left": [LEFT, TAB], "right": [RIGHT, TAB], "end": [END, ENTER], "home": [HOME, ENTER],
    "back": [LEFT, RIGHT, TAB], "filter": [LEFT, "l", TAB], "backspace": [LEFT, "\x7f", TAB],
    "accept-key": ["\x0c", TAB], "signature": ["\x0b", TAB], "close": [LEFT, DISMISS],
    "escape": [LEFT, ESC], "select": [LEFT, "\x0e", TAB], "refresh": [LEFT, "\x00", TAB],
    "change-prefix": [HOME, "b", TAB], "extend": [RIGHT, "b", ENTER],
}
CASES = {f"{label}-{name}": (tail, "\n", keys, False)
         for label, tail in (("edge", ""), ("middle", "tail")) for name, keys in KEYS.items()
         if not tail or name != "extend"}
for label, tail, eol in (("ascii", "KEEP", "\n"), ("wide", "雪NEXT", "\r\n")):
    for motion, step in (("one", RIGHT), ("end", END)):
        for accept, key in (("tab", TAB), ("enter", ENTER)):
            CASES[f"{label}-{motion}-{accept}"] = (tail, eol, [step, "b", key], True)


def run(exe, rust, name, *, cancel=False, omit_blocked=False):
    tail, eol, keys, protect = CASES[name]
    if omit_blocked:
        assert name == "edge-extend" and keys[0] == RIGHT
        keys = keys[1:]
    source = f"hello {tail}{eol}value variable vector valve{eol}"
    frames, files = [], []
    options = ["key_hints.enabled=false", "completion.auto_trigger=true", "completion.debounce_ms=0"]
    with first_launch(exe, rust, name="words.txt", content=source, options=options) as (ed, _):
        path = Path(ed.env["HOME"]) / "words.txt"
        ed.send("q", frame=False)
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        send_step(ed, "6liva" if tail else "Ava")
        ed.sees("buffer│")
        for step in ([*keys[:-1], DISMISS] if cancel else keys):
            send_step(ed, step)
            ed.pump_for(.08)
            frames.append((*grid(ed), styled_cells(ed)))
        if protect and not rust:
            assert ed.lines.get(ed.rows) == STALE, ed.screen
        if keys[-1] != ESC:
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
        assert path.read_bytes() == source.encode()
        for i in range(5):
            if i:
                send_step(ed, "u")
            previous = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.frames > previous and ed.lines.get(ed.rows, "").startswith("✓ "))
            files.append(path.read_bytes())
            if files[-1] == source.encode():
                break
        assert files[-1] == source.encode(), (name, files)
    return frames, files


def body(frame):
    rows, cursor, native, cells = frame
    return rows[:-1], cursor, native, [c for c in cells if c[0] != len(rows)]


def compare(red, cases, strict):
    direct = controls = writes = raw = repeated = failed = 0
    for name in cases:
        expected, initial = run(red, True, name)
        raw += len(initial)
        actual, saved = run(BINARY, False, name)
        tail, eol, keys, protect = CASES[name]
        if protect and initial != saved and not strict:
            # Only this exact overreach can use the cancellation control.
            cut = len(tail) if keys[0] == END else 1
            remainder = f"{eol}value variable vector valve{eol}"
            assert initial[0] == f"hello variable{tail[cut:]}{remainder}".encode(), initial
            assert initial[1:] == saved
            assert saved[0] == f"hello va{tail[:cut]}b{tail[cut:]}{remainder}".encode()
            cancelled, original = run(red, True, name, cancel=True)
            repeated += len(original)
            assert saved == original
            assert body(actual[-1]) == body(cancelled[-1])
            assert expected[:-1] == cancelled[:-1]
            controls += 1
            expected = expected[:-1]
            actual = actual[:-1]
        elif name == "edge-extend" and initial != saved and not strict:
            # Older Rust splits undo even when Right cannot move. Compare
            # with omitting it and still check every original screen.
            body_text = b"\nvalue variable vector valve\n"
            assert saved == [b"hello " + word + body_text for word in (b"variable", b"vab", b"")]
            assert initial == [*saved[:2], b"hello va" + body_text, saved[2]]
            prior, original = run(red, True, name, omit_blocked=True)
            assert original == saved and prior == actual[1:]
            repeated += len(original)
        elif initial != saved:
            print(name, "different saves", initial, saved)
            failed += 1
        writes += len(saved)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            if issue := difference(a, b):
                print(name, i, issue)
                failed += 1
            else:
                direct += 1
    print(f"{len(cases)} motion histories, {direct} direct screens, {controls} cancellation controls, "
          f"{writes} K1 writes, {raw} raw reference writes, {repeated} control writes, "
          f"{failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
