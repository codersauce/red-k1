"""Check unbound printable keys and actual Insert mappings through attached clients."""

import argparse
from pathlib import Path
import string
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

ESC = "\x1b"
SAVE = ":w!\r"
SOURCE = "foo foo\nsecond\n"
OPTIONS = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
CASES = {}


def encoded(chars, modifier):
    return "".join(f"{ESC}[{ord(c)};{modifier}u" for c in chars)


def add(name, keys, expected, flags=()):
    for layout in ("one", "two"):
        CASES[f"{layout}-{name}"] = (keys, expected, flags, layout == "two")


for name, value in (
    ("agent-letters", "acmnsw"), ("upper", "AMXYZ"), ("digits", string.digits),
    ("symbols", "!@# -%=<>"), ("unicode", "é字😎"),
):
    add("legacy-" + name, "".join(ESC + ch for ch in value), value)
for name, value in (
    ("lower", string.ascii_lowercase), ("upper", string.ascii_uppercase),
    # Alt-/ opens keyboard help and Alt-\ requests a suggestion.
    ("symbols", string.punctuation.replace("\\", "").replace("/", "")), ("digits", string.digits),
    ("accent", "é"), ("space", " "), ("wide", "é字😎"),
):
    add("alt-" + name, encoded(value, 3), value)
for name, value in (
    # The session client handles Ctrl-4 before forwarding any key.
    ("symbols", "-._@!$%?:,[]<>"), ("digits", string.digits.replace("4", "")), ("unicode", "éβ一"),
    ("letters", "".join(c for c in string.ascii_lowercase if c not in "ekl")), ("bracket", "["),
):
    add("control-" + name, encoded(value, 5), value)
add("control-w", "\x17", "w")
add("control-c", "\x03", "c")
add("combined", encoded("acmnsw#=", 7), "acmnsw#=")
add("alt-shift", encoded("acmnsw", 4), "acmnsw")
add("ctrl-shift", encoded("amw", 6), "amw")
add("shift", encoded("abc", 2), "ABC")
add("accept-without-suggestion", "\x0c", "")
add("back-tab", ESC + "[Z", "")
add("alt-special", ESC + "[13;3u" + ESC + "[127;3u" + ESC + "[1;3D" + ESC + "[3;3~", "")
add("explicit-alt", ESC + "a", "M", ('keys.insert."Alt-a"={InsertCharAtCursorPos="M"}',))
add("explicit-control", encoded("w", 5), "T", ('keys.insert."Ctrl-w"={InsertCharAtCursorPos="T"}',))


for modifier in (3, 4, 5, 6, 7, 8):
    add(f"tab-{modifier}", f"{ESC}[9;{modifier}u", "\t")
CASES["two-alt-accent-combined"] = encoded("é", 3), "é", (), True
add("help", ESC + "/", "")
add("help-encoded", encoded("/", 3), "")
add("disabled-inline", ESC + "\\", "")
add("signature", "\x0b", "")
CASES["one-completion"] = "\x00", "", (), False


def run(exe, reference, name):
    keys, expected, flags, multi = CASES[name]
    with first_launch(exe, reference, content=SOURCE, options=[*OPTIONS, *flags]) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"
        frames = []
        writes = []
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        start = "\x0e\x0e" if multi else ""
        for key in (start + "iZ", keys + "Q", ESC, SAVE, "u", SAVE, "\x12", SAVE, "u", SAVE):
            before = ed.frames
            prior = path.read_bytes()
            if key == keys + "Q" and keys in (ESC + "/", encoded("/", 3), ESC + "\\", "\x00"):
                ed.send(keys, frame=False)
                help_key = keys in (ESC + "/", encoded("/", 3))
                if help_key:
                    ed.sees("Keyboard shortcuts")
                elif keys == "\x00":
                    ed.sees("╭─")
                else:
                    ed.sees("Copilot is disabled by disable_ai = true")
                settle(ed, .12)
                frames.append((*grid(ed), styled_cells(ed)))
                if help_key:
                    ed.send(ESC, frame=False)
                    ed.wait(lambda: "Keyboard shortcuts" not in ed.screen)
                    settle(ed, .1)
                    frames.append((*grid(ed), styled_cells(ed)))
                key = "Q"
            ed.send(key, frame=False)
            if key == SAVE:
                ed.wait_for_write(path, after=before, previous=prior)
                ed.saved(path)
                writes.append(path.read_bytes())
            elif key == ESC:
                ed.wait(lambda: ed.frames > before and "INSERT" not in ed.lines.get(ed.rows - 1, ""))
            else:
                if key == start + "iZ":
                    ed.sees("Zfoo")
                elif key in ("Q", keys + "Q"):
                    ed.sees("Qfoo")
                elif key == "u":
                    ed.wait(lambda: ed.frames > before and "Z" not in ed.lines.get(1, ""))
                else:
                    ed.sees("Qfoo")
            settle(ed, .095)
            frames.append(saved_grid(ed, path) if key == SAVE else (*grid(ed), styled_cells(ed)))
        if expected == "\t":
            # Tab applies the normal indent operation at the primary
            # position. In a multi-insert the secondary carets retire.
            after = b"Zfoo Z  Qfoo\nsecond\n" if multi else b"Z   Qfoo foo\nsecond\n"
        else:
            after = SOURCE.replace("foo", "Z" + expected + "Qfoo", 2 if multi else 1).encode()
        assert writes == [after, SOURCE.encode(), after, SOURCE.encode()], (name, reference, writes, after)
        return frames


def compare(red, names):
    checked = failed = 0
    for name in names:
        left = run(red, True, name)
        right = run(BINARY, False, name)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            if diff := difference(a, b):
                print(name, i, diff)
                failed += 1
            else:
                checked += 1
    print(f"{len(names)} Insert histories, {checked} matching screens, {4 * len(names)} saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
