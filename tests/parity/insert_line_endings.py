"""Compare Insert pastes against a Rust build containing the line-ending changes."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from insert_registers import ESC, FLAGS, READ
from vim_clipboard import BINARY, SAVE, Case, Paste, trial

CASES = {}
PAIR = "\x0e\x0e"
PASTE = "p1\n  p2\np3"
MIXED = "π\r\n  β\r💡\n"
OPTIONS = (*FLAGS, "clipboard.sync_on_yank=false", "formatting.on_paste=false")


def add(name, source, *steps, expected=None, clipboard=None, flags=()):
    options = (*OPTIONS, *flags)
    if clipboard is None:
        options += ("clipboard.enabled=false",)
    CASES[name] = Case(steps, expected, source, clipboard=clipboard,
                       reads=int(clipboard is not None), flags=options)


for layout, first, second in (
    ("lf", "\n", "\n"), ("crlf", "\r\n", "\r\n"),
    ("lf-crlf", "\n", "\r\n"), ("crlf-lf", "\r\n", "\n"),
):
    source = f"one x{first}one y{second}last"
    for row, prefix in (("first", ""), ("second", "j"), ("last", "G")):
        for start, key in (("insert", "i"), ("append", "a"), ("count", "3i")):
            for data, value in (("plain", PASTE), ("mixed", MIXED)):
                add(f"{layout}-{row}-{start}-{data}", source, prefix + key, Paste(value), "!" + ESC)
        add(f"{layout}-{row}-from-register", source, prefix + "i", READ + "+!" + ESC, clipboard=PASTE)
        add(f"{layout}-{row}-from-key", source, prefix + "i", "<F12>", "!" + ESC,
            flags=('keys.insert.F12={InsertPastedText="p1\\n  p2\\np3"}',))
        for name, shift in (("right", "<Right>"), ("left", "<Left>")):
            add(f"{layout}-{row}-{name}", source, prefix + "li", shift, Paste(PASTE), ESC)

    for cmd in ("i", "a", "c"):
        prefix = PAIR + cmd
        for kind, steps, value in (
            ("paste", (Paste(PASTE),), None),
            ("mixed", (Paste(MIXED),), None),
            ("register", (READ + "+",), PASTE),
            ("erase", (Paste(PASTE), "\x17Z"), None),
            ("undo", (READ + "+\x17Z", ESC, "u"), PASTE),
        ):
            expected = None
            if cmd == "a" and kind in ("paste", "register", "undo"):
                expected = "one" + PASTE.replace("\n", first) + " x" + first
                expected += "one" + PASTE.replace("\n", second) + " y" + second + "last"
            finish = () if kind == "undo" else (ESC,)
            add(f"{layout}-multi-{cmd}-{kind}", source, prefix, *steps, *finish,
                expected=expected, clipboard=value)

    for start in ("i", "a", "2i", "2a"):
        add(f"{layout}-dot-{start}", source, start, Paste(PASTE), "X" + ESC, "j0.")

for ending, name in (("\n", "lf"), ("\r\n", "crlf")):
    initial = "start\r\nend" + ending
    add(f"literal-{name}", initial, "ji", Paste("π\r\nα\r💡\n"), "X" + ESC,
        expected="start\r\n" + ending.join(("π", "α", "💡", "Xend", "")))


def suggestions():
    for ending, layout in (("\n", "lf"), ("\r\n", "crlf")):
        source = ending.join(("albaz word", "", "last", ""))
        for label, keys in (
            ("paste", (Paste(PASTE),)), ("more", ("x", Paste(PASTE))),
            ("left", ("x", "<Left>", Paste(PASTE))), ("register", (READ + "+",)),
            ("extra", ("x" + READ + "+",)), ("before", ("x", "<Left>", READ + "+")),
            ("unicode", (Paste("β\r\n雪\nA"),)), ("right", ("x", "<Right>", Paste(PASTE))),
        ):
            flags = ('keys.insert.F12="RequestCompletion"', 'keys.insert."Ctrl-r"="InsertRegister"',
                     "clipboard.sync_on_yank=false", "completion.auto_trigger=false", "formatting.on_paste=false")
            count = int(label in ("register", "extra", "before"))
            CASES[f"suggestion-{layout}-{label}"] = Case(
                ("jial", "<F12>", "<Tab>", *keys, ESC), "", source, flags=flags, clipboard=PASTE, reads=count
            )


suggestions()


def visible_undo(red, case, original, candidate, sent, saved):
    # The comparison build can leave its status column on the CR.
    # Move back to the visible z explicitly, then issue the same save.
    for left, right in zip(original[-4:], candidate[-4:], strict=True):
        assert left[1:] == right[1:]
        assert left[0][-2][0].rstrip().endswith("2:6") and right[0][-2][0].rstrip().endswith("2:5")
        assert left[0][1][0].rstrip().endswith("albaz")
    other = replace(case, steps=(*case.steps, SAVE, "u", "04l"))
    frames, events, files = trial(red, True, "column", other)
    assert events == sent and files == [*saved, b"albaz word\r\nal\r\nlast\r\n"]
    assert frames[-8:-4] == candidate[-4:]
    return len(files)


def compare(red, names, strict):
    screens = saves = requests = failures = controls = extra = 0
    for name in names:
        case = CASES[name]
        original, seen, old = trial(red, True, name, case)
        candidate, sent, new = trial(BINARY, False, name, case)
        assert len(old) == len(new) == 2
        assert seen == sent and len(sent) == case.reads, (name, seen, sent)
        assert all(e == {"type": "clipboard_read"} for _, e in sent)
        if name.startswith("suggestion-"):
            for frames in (original, candidate):
                assert frames[5][0][1][0].strip() == "2 al"
                assert frames[6][0][1][0].strip() == "2 albaz"
        if case.saved:
            assert old[0] == new[0] == case.saved.encode(), (name, old[0], new[0])
        diffs = [index for index, (a, b) in enumerate(zip(original, candidate, strict=True)) if a != b]
        screens += len(original) - len(diffs)
        if diffs and not strict and name.startswith("suggestion-crlf-"):
            assert diffs == list(range(len(original) - 4, len(original)))
            extra += visible_undo(red, case, original, candidate, sent, new)
            controls += len(diffs)
            diffs = []
        if diffs or old != new:
            print(name, "frames", diffs[:8], "files", (old, new) if old != new else "matched")
            failures += 1
        saves += sum(a == b for a, b in zip(old, new))
        requests += len(sent)
    print(f"{len(names)} histories, {screens} direct screens, {controls} independent screens, "
          f"{saves} exact saves per editor, {extra} extra writes, "
          f"{requests} clipboard reads, {failures} differences")
    return int(failures != 0)


def terminal_pastes(red):
    # Send complete bracketed paste packets to the standalone editor.
    # The Rust terminal can redraw just the suffix of MULTI-I. The
    # bar cursor marks entry to Insert in both terminals.
    from tempfile import TemporaryDirectory
    from replay import CONFIG
    from terminal_test import Editor

    for source, keys, expected in (
        (b"alpha\r\nbeta\r\n", "i", b"AB\r\nCat\r\nDalpha\r\nbeta\r\n"),
        (b"a\r\nb\nlast", "ji", b"a\r\nAB\nCat\nDb\nlast"),
        (b"one x\none y\r\n", PAIR + "a", b"oneAB\nCat\nD x\noneAB\r\nCat\r\nD y\r\n"),
    ):
        for binary, directory in ((red, "red"), (BINARY, "red-k1")):
            with TemporaryDirectory(prefix="red-eol-", dir="/tmp") as tmp:
                home = Path(tmp).resolve()
                profile = home / "config" / directory
                profile.mkdir(parents=True)
                (profile / "config.toml").write_text("key_hints.enabled=false\n" + CONFIG)
                (profile / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
                path = home / "sample.txt"
                path.write_bytes(source)
                ed = Editor(home, [path.name], binary=binary, fresh=True)
                try:
                    ed.sees("NORMAL")
                    ed.pump_for(.3)
                    start = len(ed.raw)
                    for key in keys:
                        ed.send(key)
                    ed.wait(lambda: b"\x1b[6 q" in ed.raw[start:])
                    start = len(ed.raw)
                    ed.send(b"\x1b[200~AB\nCat\nD\x1b[201~", frame=False)
                    ed.wait(lambda: b"[+]" in ed.raw[start:])
                    start = len(ed.raw)
                    ed.send(ESC)
                    if PAIR in keys:
                        ed.send(ESC)
                    ed.wait(lambda: b"NORMAL" in ed.raw[start:])
                    ed.send(":w!\r", frame=False)
                    ed.wait(lambda: path.read_bytes() != source and b"written" in ed.raw[start:])
                    assert path.read_bytes() == expected, (keys, path.read_bytes())
                    ed.send("u:w!\r", frame=False)
                    ed.wait(lambda: path.read_bytes() == source)
                    ed.quit()
                finally:
                    ed.close()
    print("Three bracketed pastes and three exact undos in each standalone terminal.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="include the CRLF status difference after undo")
    parser.add_argument("--terminal", action="store_true", help="run the standalone bracketed-paste checks")
    args = parser.parse_args()
    if args.terminal:
        terminal_pastes(args.red.resolve())
    else:
        raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
