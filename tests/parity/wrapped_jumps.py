"""Verify wrapped jump placement, visible edit targets and undo over protocol v5."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from clipboard_session import attached, input_event, read, send
from vim_clipboard import BINARY, screen

CASES = {
    f"{width}x{height}-{segments}-{margin}": (width, height, segments, margin, "3l", 3)
    for width, height in ((38, 12), (96, 24), (27, 7), (46, 14))
    for segments in (1, 2, 3, 4, 5, 6, 7, 11, 15, 23)
    for margin in range(4)
}
CASES["last"] = 38, 12, 3, 0, "$", 97
CASES["middle"] = 38, 12, 3, 0, "55l", 55


def edit_target(exe, reference, name, text, target, steps, options, width, height):
    frames, files = [], []
    with attached(exe, reference, text, options) as (stream, hello, path):
        root = str(path.parent)
        grid = {}
        screen(grid, hello["render"], root)
        send(stream, dict(type="resize", columns=width, rows=height))
        reply = read(stream)
        assert reply["type"] == "render" and reply["sequence"] == 0
        screen(grid, reply["delta"], root, height)
        seq = 0
        for step in (*steps, "x", ":w\r", "u", ":w\r"):
            for key in ([step] if step == "<F12>" else step):
                seq += 1
                send(stream, input_event(key, seq, "legacy"))
                while True:
                    reply = read(stream)
                    assert reply["type"] == "render", (name, reply["type"])
                    current = screen(grid, reply["delta"], root, height)
                    if reply["sequence"] == seq:
                        break
            if step == ":w\r":
                files.append(path.read_bytes())
            elif step != "<F12>":
                frames.append(current)
    assert files == [(text[:target] + text[target + 1:]).encode(), text.encode()], (name, exe)
    return frames


def run(exe, reference, name, *, reveal=False):
    width, height, segments, margin, motion, offset = CASES[name]
    # 80 lines leave five columns for numbers. Leave a spare cell on
    # the last segment so no final newline forces an extra continuation.
    size = (width - 5) * segments - 1
    rows = [f"row{n:03}|" + ("0123456789" * (size // 10 + 1))[:size - 7] for n in range(1, 81)]
    text = "\n".join(rows) + "\n"
    target = text.index("row040|") + offset
    steps = ["40G", motion]
    options = ["wrap=true", f"scrolloff={margin}", "formatting.on_save=false"]
    if motion == "3l":
        steps.append("zz")
    elif reveal:
        steps.insert(1, "<F12>")
        options.append(f"keys.normal.F12={{ScrollLineDown={offset // (width - 5)}}}")
    frames = edit_target(exe, reference, name, text, target, steps, options, width, height + 2)
    lines, (x, y), _ = frames[1]
    assert lines[-2][0].split()[-1] == f"40:{offset + 1}"
    if not reference or reveal or motion == "3l":
        assert lines[y][0][x] == text[target], (name, x, y, lines[y][0])
    return frames


def compare(red, names, strict):
    direct = controls = failed = 0
    for name in names:
        reference = run(red, True, name)
        actual = run(BINARY, False, name)
        if name in ("last", "middle") and not strict and reference[1] != actual[1]:
            # The original cursor is on 5 at the right edge even though
            # x removes 0 or 8 on the next continuation. Reveal it first.
            rows, cursor, _ = reference[1]
            assert cursor == [37, 11] and rows[11][0][37] == "5"
            visible = run(red, True, name, reveal=True)
            assert visible[1] == actual[1], name
            controls += 1
            reference.pop(1)
            actual.pop(1)
        for i, (left, right) in enumerate(zip(reference, actual, strict=True)):
            if left != right:
                failed += 1
                changed = [j for j, (a, b) in enumerate(zip(left[0], right[0], strict=True)) if a != b]
                print(name, i, "rows", changed, "cursor", left[1], right[1])
            else:
                direct += 1
    print(f"{len(names)} histories, {direct} direct frames, {controls} revealed targets, "
          f"{len(names) * 2} writes per editor, {controls * 2} extra writes, {failed} differences.")
    return failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(bool(compare(args.red.resolve(), args.cases or CASES, args.strict)))
