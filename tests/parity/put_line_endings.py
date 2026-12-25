"""Compare Vim puts against a Rust terminal with the changes from #609."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, PAIR, trial

ESC = "\x1b"
BLOCK = "\x16"
FLAGS = ("clipboard.sync_on_yank=false", "completion.auto_trigger=false", "formatting.on_paste=false")
CASES = {}


def add(layout, source, keys, incoming=None):
    name = keys.replace(BLOCK, "block-").replace(PAIR, "multi-").replace(ESC, "esc-")
    label = f"{layout}-{name}"
    assert label not in CASES
    CASES[label] = Case((keys, ESC), "", source, clipboard=incoming, flags=FLAGS)


for layout, ending, incoming in (("lf", "\n", "\r\n"), ("crlf", "\r\n", "\n")):
    body = ending.join(("one two", "one two", "last"))
    clipboard = incoming.join(("c1", "  c2", "c3"))
    for label, source in ((layout, body + ending), (layout + "-eof", body)):
        for key in ("p", "P", "3p", "Vp"):
            add(label, source, ("ll" if label == layout else "G0l") + key, clipboard)
        for key in ("yyGp", "yyG2p", "yyGP", "yyGVP", "yyGvp", BLOCK + "jyGp", BLOCK + "jyGVP",
                    BLOCK + "jyvP", "ddGp", "GyyggP", "Gyyp", "GyyggVp", "yyp", "ddp",
                    "yjP", "dGp", "vjyGp", "yy" + PAIR + "p"):
            add(label, source, key)
    for key in ("2Pj.", "p.", "vp", "v3p", "vjP", "vpj.", "VjP", "V2p", BLOCK + "jp",
                BLOCK + "jP", PAIR + "p", PAIR + "P", PAIR + ESC + "p"):
        add(layout, body + ending, "ll" + key, clipboard)
    mixed = f"a{ending}b{incoming}c{incoming}"
    for key in ("ddp", "ddGp", "jyyP", "jyyggP", "yyGp", "jddp", "yy" + PAIR + "p"):
        add(layout + "-mixed", mixed, key)
    add(layout, body + ending, "lp", "a\rb" + incoming + "c")
    add(layout + "-empty", "", "p", "x" + ending + "y")
    add(layout + "-plain", "one", "p", "x" + ending + "y" + incoming + "z")


def selected_rows(before, after):
    # Each caret selected 'one'. Keep highlighting all three inserted
    # rows at each site, including the spaces before c2.
    rows, cursor, state = after
    assert cursor == [5, 5] and state["color"]["Rgb"] == {"r": 229, "g": 72, "b": 77}
    updated = list(rows)
    for row, width in ((1, 4), (2, 2), (4, 4), (5, 2)):
        text, styles = rows[row]
        active = row == 5
        assert text[4:].rstrip() == ("  c2" if width == 4 else "c3 two")
        assert styles[4]["bg"] == styles[10]["bg"]
        if active:
            assert styles[5]["bg"] == state["color"]
        selected = before[0][int(active)][1][4:7]
        fill = selected[-2:] if active else (selected[0],) * width
        updated[row] = text, (*styles[:4], *fill, *styles[4 + width:])
    return tuple(updated), cursor, before[2]


def alternative(name, case, frames, files, actual):
    keys = case.steps[0]
    if keys == "lp":
        # A lone carriage return remains literal. The editor displays
        # its edit target as a single cell instead of hiding the byte.
        nl = "\r\n" if name.startswith("crlf") else "\n"
        assert actual == [("ona\rb" + nl + "c" + case.original[2:]).encode(), case.original.encode()]
        for index in range(2, 7):
            rows, cursor, state = frames[index]
            text, styles = rows[0]
            assert text.rstrip() == "  1 onab"
            visible = text[:7] + "·b" + text[9:]
            marker = dict(styles[7], fg={"Rgb": {"r": 142, "g": 142, "b": 157}})
            frames[index] = ((visible, (*styles[:7], marker, *styles[7:-1])), *rows[1:]), cursor, state
        return
    if keys in ("ll" + PAIR + "p", "ll" + PAIR + "P"):
        frames[5] = selected_rows(frames[4], frames[5])
        return
    # The older Vimlet removes only LF from the final CRLF. Check the
    # exact stray byte as well as the corrected byte count in the notice.
    if name.startswith("crlf-eof-") and keys in ("yyGp", "yyG2p", "yyGVP", "ddGp"):
        line = "one two"
        prior = case.original if keys != "ddGp" else "one two\r\nlast"
        base = prior.removesuffix("last") if keys == "yyGVP" else prior + "\r\n"
        expected = (base + "\r\n".join([line] * (2 if keys == "yyG2p" else 1))).encode()
        assert files == [expected + b"\r", prior.encode()]
        assert actual == [expected, prior.encode()]
    elif keys == "llvpj.":
        # Dot repeats the whole Visual replacement with the newly
        # removed 'e'. Deleting the next 'c' alone loses the payload.
        nl = "\r\n" if name.startswith("crlf") else "\n"
        changed = nl.join(("onc1", "  c2", "c3 two", "one two", "last", "")).encode()
        assert files == [changed.replace(b"  c2", b"  2"), changed]
        assert actual == [changed.replace(b"  c2", b"  e2"), changed]
        for index in range(6, 11):
            rows, cursor, state = frames[index]
            text, styles = rows[1]
            assert text.rstrip() == "  2   2"
            replacement = text[:6] + "e2" + text[8:]
            frames[index] = (rows[0], (replacement, styles), *rows[2:]), cursor, state
    else:
        return
    at = len(frames) - 5
    rows, cursor, state = frames[at]
    text, styles = rows[18]
    assert f"{len(files[0])}B" in text
    notice = text.replace(f"{len(files[0])}B", f"{len(actual[0])}B")
    frames[at] = (*rows[:18], (notice, styles), *rows[19:]), cursor, state
    files[0] = actual[0]


def compare(red, names, strict):
    direct = controls = matched = independent = reads = failures = 0
    for name in names:
        case = CASES[name]
        left, requests, written = trial(red, True, name, case)
        right, events, saved = trial(BINARY, False, name, case)
        assert events == requests and len(requests) == case.reads, name
        assert requests[0][1] == {"type": "clipboard_read"}, name
        reads += len(events)
        different = sum(a != b for a, b in zip(left, right, strict=True))
        edits = sum(a != b for a, b in zip(written, saved, strict=True))
        if not strict and (different or edits):
            alternative(name, case, left, written, saved)
        if left != right or written != saved:
            print(name, "differing screens", different, "writes", edits)
            failures += 1
            continue
        direct += len(left) - different
        controls += different
        matched += len(saved) - edits
        independent += edits
    print(f"{len(names)} histories, {direct} direct screens and {controls} controls, "
          f"{matched} direct saves and {independent} independent saves per editor, {reads} reads, "
          f"{failures} failed")
    return int(failures > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
