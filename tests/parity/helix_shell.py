"""Replay Helix shell prompts and compare what each command actually edited."""

import argparse
import os
from pathlib import Path
import shlex
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

ESC = "\x1b"
TAB, BACK = "\t", ESC + "[Z"
UP, DOWN, BS = ESC + "[A", ESC + "[B", "\x7f"
STOP = "\x03"
TEXT = "foo bar\nfoo baz\n"
OPTIONS = ["editing_model=helix", "key_hints.enabled=false", "formatting.on_save=false"]
WORDS = "%sba.\\b\r"
PREFIX = "printf '<%s>' "
PROMPT = {"pipe": "|", "to": ESC + "|", "insert": "!", "append": ESC + "!", "keep": "$"}


def paste(text):
    return ESC + "[200~" + text + ESC + "[201~"


def setup(root, env):
    # A private PATH fixes ordering, duplicates and non-executable names.
    # The only commands submitted below are builtins and explicit local tools.
    programs = root / "programs"
    other = root / "bin2"
    programs.mkdir()
    other.mkdir()
    for name in ["folder", "folder nested", "sub dir", "literals"]:
        (root / name).mkdir()
    for name in (
        "aaaa", "alpha", "also", "doc.txt", "two words.txt", "test.txt", "two's file.txt",
        "literals/two words'$(false)", "literals/日本語.txt",
        ".hide", "folder/inside.txt", "folder nested/word.txt", "sub dir/file's name.txt",
    ):
        (root / name).write_text("z")
    for name in (
        "alpha", "echo", "echo1", "echo2", "exact", "example", "execute", "ps",
        "printf", "tr", "weird program", *(f"xx{i}" for i in range(12)),
    ):
        (programs / name).touch()
    (other / "echo").touch()
    for app in ("git", "sh", "stty", "uname", "tput"):
        base = "/bin" if app in ("sh", "stty") else "/usr/bin"
        (other / app).symlink_to(Path(base) / app)
    env["PATH"] = os.pathsep.join(map(str, (programs, other)))
    env["SHELL"] = "/bin/sh"


HISTORY = ("|", paste("printf f"), "\r")
SLEEP = ("|", paste("exec /bin/sleep 12"), "\r")
PREVIEWS = {name: (key, "e", "c", TAB, TAB, BACK, ESC) for name, key in PROMPT.items()}
PREVIEWS.update({
    "empty": ("|", TAB, TAB, BACK, ESC),
    "program": ("|", "p", "r", TAB, ESC),
    "cycle": ("|", "e", TAB, TAB, TAB, TAB, BACK, "Z", ESC),
    "many": ("|", "xx", *([TAB] * 13), ESC),
    "files": ("|", "cat ", "tw", TAB, TAB, BACK, ESC),
    "files-edit": ("|", "cat t", "e", TAB, BS, TAB, ESC),
    "quoted": ("|", "cat 'two", TAB, TAB, ESC),
    "folder": ("|", "cat sub", TAB, TAB, BACK, ESC),
    "sub": ("|", "cat folder/", TAB, TAB, BS, ESC),
    "direct": ("|", "./", "al", TAB, TAB, ESC),
    "leading": ("|", "cat .", "h", TAB, ESC),
    "operator": ("|", "cat file | ", "ec", TAB, ESC),
    "no-results": ("|", "zuzz", TAB, "3", BS, ESC),
    "pasted": ("|", paste("cat t"), TAB, TAB, ESC),
    "register": ("y", "|", "\x12", '"', TAB, ESC),
    "edit": ("|", "one two", ESC + "[D", BS, "\x01", ESC + "f", "\x15", ESC),
    "tiny": ((28, 12), "!", "echo", " ", "t", TAB, BACK, ESC),
    "select": ("vll", "|", "abc", ESC),
    "cancel": ("|", "echo", STOP, "l", "h"),
    "history": (*HISTORY, "|", UP, DOWN, UP, ESC),
    "repeat": (*HISTORY, "|", "\r", "!", UP, ESC),
    "history-cycle": (*HISTORY, "|", paste("true; printf f"), "\r", "|", UP, UP, DOWN, ESC),
    "history-key": (*HISTORY, "|", "\x12", "|", ESC),
    "register-escape": ("y", "|", "\x12", ESC),
    "typed": (":pipe printf f\r", "|", UP, ESC),
    "register-in-argument": ("y", "|", "echo ", "\x12", '"', ESC),
    "clear": ("|", "echo tw", TAB, "\x15", TAB, ESC),
    "keep-tab": ("$", TAB, "e", TAB, BS, ESC),
    "and": ("|", "cat foo && ", "ec", TAB, ESC),
    "argument": ("|", "sh ", "ec", TAB, ESC),
    "cancel-job": (*SLEEP, STOP, "l"),
    "cancel-prompt": (*SLEEP, "|", "e", STOP, STOP, "l"),
    "busy": (*SLEEP, "!", "echo", "\r", STOP, "l"),
})
ARGUMENTS = {
    "name": ("tw", TAB, "two words.txt"),
    "apostrophe": ("tw", TAB + TAB, "two's file.txt"),
    "quote": ("'two", TAB, "two words.txt"),
    "double": ('"two', TAB + TAB, "two's file.txt"),
    "directory": ("sub", TAB + TAB, "sub dir/file's name.txt"),
    "folder": ("folder/", TAB, "folder/inside.txt"),
    "relative": ("./al", TAB, "./alpha"),
    "hidden": (".h", TAB, ".hide"),
    "reverse": ("tw", BACK, "two's file.txt"),
    "syntax": ("literals/two\\ w", TAB, "literals/two words'$(false)"),
    "syntax-quote": ("'literals/two w", TAB, "literals/two words'$(false)"),
    "unicode": ("literals/日", TAB, "literals/日本語.txt"),
    "intermediate": ("fo", TAB + "\r" + TAB, "folder nested/word.txt"),
}

# Initial selection, prompt or typed name, command, saved text.
UPPER = "/usr/bin/tr a-z A-Z"
COMMANDS = {
    "pipe": ("", "|", "printf One", "Oneoo bar\nfoo baz\n"),
    "space": ("", "|", "printf 'a b'", "a boo bar\nfoo baz\n"),
    "pipe-to": ("", ESC + "|", "/bin/cat > received", TEXT),
    "insert": ("", "!", "printf Two", "Twofoo bar\nfoo baz\n"),
    "append": ("", ESC + "!", "printf Three", "fThreeoo bar\nfoo baz\n"),
    "keep": ("", "$", "true", TEXT),
    "empty-keep": ("", "$", "false", TEXT),
    "failure": ("", "|", "exit 7", TEXT),
    "empty-result": ("%", "|", "true", ""),
    "uppercase": ("x", "|", UPPER, "FOO BAR\nfoo baz\n"),
    "replace-many": ("%sfoo\r", "|", UPPER, "FOO bar\nFOO baz\n"),
    "insert-many": ("%sfoo\r", "!", "printf 'Ω\\n'", "Ωfoo bar\nΩfoo baz\n"),
    "append-many": ("%sfoo\r", ESC + "!", "printf 'Ω\\n'", "fooΩ bar\nfooΩ baz\n"),
    "one-kept": (WORDS, "$", "/usr/bin/grep -q baz", TEXT),
    "crlf-output": ("G", "|", "printf 'abc\\r\\n'", "abcoo bar\nfoo baz\n"),
    "reverse": ("3lvhh", "|", "printf abc", "fabcbar\nfoo baz\n"),
    "whole": ("%", "|", "printf 'first\\nsecond\\n'", "first\nsecond\n"),
    "selection": ("vl", "!", "printf XXX", "XXXfoo bar\nfoo baz\n"),
    "selection-fail": ("vl", "|", "exit 6", TEXT),
    "mixed": ("%sfoo\r", "|", "printf 'value\\t🌊\\n'", "value\t🌊 bar\nvalue\t🌊 baz\n"),
    "typed-visual": ("vl", ":append-output", "printf OK", "foOKo bar\nfoo baz\n"),
    "typed-empty": ("vl", ":pipe", "true", "o bar\nfoo baz\n"),
}
for alias, body in {
    "pipe": "Typedoo bar\nfoo baz\n",
    "|": "Typedoo bar\nfoo baz\n",
    "insert-output": "Typedfoo bar\nfoo baz\n",
    "append-output": "fTypedoo bar\nfoo baz\n",
    "pipe-to": TEXT,
    "keep-pipe": TEXT,  # Not a typed command.
}.items():
    token = alias.replace("|", "bar")
    COMMANDS["typed-" + token] = ("", ":" + alias, "printf Typed", body)
    COMMANDS["usage-" + token] = ("", ":" + alias, "", TEXT)


def record(ed, frames, key=None):
    if isinstance(key, tuple):
        ed.resize(*key)
    elif key:
        ed.send(key, frame=False)
    settle(ed, 0.14)
    frames.append((*grid(ed), styled_cells(ed)))


def save(ed, frames, path, body):
    ed.send(":w!\r", frame=False)
    ed.wait(lambda: ed.lines.get(ed.rows, "").startswith("✓ ") and path.read_bytes() == body.encode())
    ed.saved(path)
    frames.append(saved_grid(ed, path))


def submit(ed, frames, key, command):
    if key.startswith(":"):
        ed.send(key + (" " + command if command else "") + "\r", frame=False)
    else:
        record(ed, frames, key)
        record(ed, frames, paste(command))
        ed.send("\r", frame=False)


def trial(exe, reference, case):
    group, name = case
    with first_launch(exe, reference, options=OPTIONS, content=TEXT, prepare=setup) as (ed, cfg):
        root = cfg.parents[1]
        path = root / "demo.txt"
        ed.send("q")
        ed.sees("NOR")
        frames = []
        if group == "preview":
            for key in PREVIEWS[name]:
                record(ed, frames, key)
            assert path.read_text() == TEXT
            return frames, 0
        if group == "arg":
            query, keys, expected = ARGUMENTS[name]
            record(ed, frames, "!")
            record(ed, frames, paste(PREFIX + query))
            for key in (list(keys) if "\r" in keys else [keys]):
                record(ed, frames, key)
            # Confirm the entire completed word before allowing execution.
            line = frames[-1][0][-1]
            assert line.startswith("insert-output:" + PREFIX), line
            completed = line[len("insert-output:" + PREFIX):]
            assert shlex.split(completed) == [expected], line
            if "$(false)" in expected:
                assert completed == "'literals/two words'\\''$(false)'", completed
            assert path.read_text() == TEXT
            ed.send("\r", frame=False)
            body = f"<{expected}>" + TEXT
        else:
            before, key, command, body = COMMANDS[name]
            record(ed, frames, before)
            submit(ed, frames, key, command)
            if name == "pipe-to":
                received = root / "received"
                ed.wait(lambda: received.exists() and received.read_bytes() == b"f")
            elif name in ("failure", "selection-fail"):
                ed.sees("Shell command failed: status")
            elif name == "empty-keep":
                ed.sees("No selections remaining")
        if body != TEXT:
            ed.wait(lambda: (ed.lines.get(1, "") == ("  1 " + body.partition("\n")[0]).rstrip())
                    if "\t" not in body else "🌊" in ed.lines.get(1, ""))
        record(ed, frames)
        assert path.read_text() == TEXT
        save(ed, frames, path, body)
        if body == TEXT:
            return frames, 1
        ed.send("u", frame=False)
        ed.wait(lambda: ed.lines.get(1, "") == "  1 foo bar")
        record(ed, frames)
        save(ed, frames, path, TEXT)
        return frames, 2


CASES = {
    f"{group}-{name}": (group, name)
    for group, examples in (("preview", PREVIEWS), ("arg", ARGUMENTS), ("run", COMMANDS))
    for name in examples
}


def compare(red, names):
    total = failed = saves = 0
    for name in names:
        expected, count = trial(red, True, CASES[name])
        actual, again = trial(BINARY, False, CASES[name])
        assert again == count, name
        saves += count
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if a != b:
                failed += 1
                print(name, i, difference(a, b))
    print(f"{total-failed}/{total} styled Helix shell screens, {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
