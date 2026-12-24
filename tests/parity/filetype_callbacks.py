"""Trusted filetype callbacks in isolated settings, CLI input and real buffers."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from filetype_reports import detect, environment, rule
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

FILE = "build.settings"
PATTERN = "(build)[.]settings(extra)?"
PREFIX = "local t = contents:match('^kind=(%w+)')\nreturn t or false"
RESTRICTED = """
assert(type(path) == 'string' and type(contents) == 'string')
assert(type(captures) == 'table' and type(_VERSION) == 'string')
assert(not io and not os and not debug and not package and not require)
assert(not load and not loadfile and not dofile and not collectgarbage)
assert(not red and not print and not coroutine and not pcall and not xpcall)
assert(not _G and not getmetatable and not setmetatable)
assert(not rawset and not warn)
return math.floor(2.5)==2 and utf8.len('💡')==1 and table.concat(captures)=='build'
"""


def callback(code, **options):
    return rule("conf", PATTERN, callback=code, **options)


def scenarios():
    yes = "return true"
    for message, program, expected in [
        ("true", yes, "conf"), ("false", "return false", None),
        ("nil", "return nil", None), ("number", "return 99", None),
        ("empty", "return ''", None), ("invalid", "return 'a/b'", None),
        ("long", "return ('a'):rep(129)", None), ("max", "return ('a'):rep(128)", "a" * 128),
        ("type", "return 'toml'", "toml"), ("table", "return {}", None),
        ("first", "return 'json', 'lua'", "json"), ("runtime", "error('stop')", None),
        ("binding", RESTRICTED, "conf"),
        ("path", "return path:sub(-15)=='/build.settings' and path:sub(1,1)=='/'", "conf"),
        ("captures", "return #captures==2 and captures[1]=='build' and captures[2]==''", "conf"),
        ("loop", "local n=0; for i=1,500000 do n=n+i end; return true", None),
        ("limit", "local t=string.rep('x',2*1024*1024); return #t>0", None),
        ("code", yes + " " * (16384 - len(yes)), "conf"),
    ]:
        yield message, callback(program), FILE, "body\n", expected
    for message, text, program in [
        ("nul", "a\0b", "return #contents==3 and contents:byte(2)==0"),
        ("crlf", "a\r\nb\r\n", r"return contents=='a\nb'"),
        ("prefix", "a" * 16382 + "🌊more", "return #contents==16382"),
        ("exact", "x" * 16384 + "no", "return #contents==16384"),
        ("lines", "x\n" * 101, "return #contents==199"),
    ]:
        yield message, callback(program), FILE, text, "conf"
    yield "contents", callback(PREFIX), FILE, "kind=lua\n", "lua"
    yield "miss", callback(yes, contents="no"), FILE, "yes", None
    yield "capture-limit", rule("toml", "(a)" * 18, callback="return #captures==16"), "a"*18, "", "toml"
    yield "relative", rule("toml", "src/(build)[.]settings", callback="return captures[1]=='build'"), "src/"+FILE, "", "toml"
    yield "absolute", rule("toml", "/.*/src/(build)[.]settings", callback="return captures[1]=='build'"), "src/"+FILE, "", "toml"
    yield "fallback", callback(yes, fallback_only=True), FILE, "", "conf"
    yield "early", rule("conf", "sample[.]rs", callback="return 'lua'"), "sample.rs", "x", "lua"
    yield "late", rule("conf", "sample[.]rs", callback=yes, priority=-1), "sample.rs", "x", "rust"
    yield "decline", callback("return false") + rule("toml", PATTERN), FILE, "", "toml"
    yield "priority", callback(yes) + callback("return 'lua'", priority=7), FILE, "", "lua"
    yield "equal", callback(yes) + rule("toml", PATTERN), FILE, "", "conf"
    yield "stable", callback("return 'toml'") + callback(yes)*39, FILE, "", "toml"
    yield "states", (callback("cache=1; string.remember=1; return false") +
                     callback("return not cache and not string.remember")), FILE, "", "conf"
    yield "next", callback("error('skip')") + callback("return 'json'"), FILE, "", "json"


def config(root, rust, settings):
    folder = root / "config" / ("red" if rust else "red-k1")
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / "config.toml"
    path.write_text(settings)
    return path


def reports(red):
    count = 0
    with tempfile.TemporaryDirectory(prefix="rk-callbacks-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        for label, settings, name, contents, expected in scenarios():
            path = root / name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(contents.encode())
            for rust in (True, False):
                config(root, rust, settings)
            for args, payload in (([name], b""), (["--name", name, "-"], contents.encode())):
                left = detect(red, root, args, payload)
                right = detect(BINARY, root, args, payload)
                assert left == right and len(left) == 1, (label, args, left, right)
                assert json.loads(left[0])["filetype"] == expected, (label, left)
                count += 1
        print(count, "matching local and stdin reports")
        for bad in ("if then", "return 'incomplete", "return true\nif x then", "x" * 16385):
            for option in (["--check-config"], ["language", "detect", "--json", FILE]):
                errors = []
                for exe, rust in ((red, True), (BINARY, False)):
                    path = config(root, rust, callback(bad))
                    result = subprocess.run([exe, *option], input=b"", env=environment(root), cwd=root,
                                            capture_output=True, timeout=10)
                    assert result.returncode == 1, (exe, result)
                    errors.append(tuple(stream.replace(bytes(path), b"settings")
                                        for stream in (result.stdout, result.stderr)))
                assert errors[0] == errors[1] and b"CFG401" in b"".join(errors[0]), errors
        print("8 matching validation failures")


ESC = "\x1b"
SAVE = ":w!\r"
PICK = ":ft\r"
INITIAL = "kind=toml\n"
CONFIG = callback(PREFIX)
EDIT = "cckind=lua" + ESC
CASES = {
    "edit": [PICK, ESC, EDIT, PICK, ESC, SAVE, "u", SAVE, PICK, ESC],
    "manual": [":syntax rust\r", PICK, ESC, EDIT, PICK, ESC, ":syntax auto\r", SAVE, "u", SAVE],
    "off": [":syntax off\r", PICK, ESC, ":syntax auto\r", EDIT, SAVE, "u", SAVE],
    "batch": [EDIT, "u", "\x12", SAVE, "u", SAVE],
    "replace": [":syntax python\r", ":syntax auto\r", EDIT, SAVE, "u", SAVE],
}


def trial(exe, rust, home, name):
    frames, files = [], []
    path = home / FILE
    language, manual = "toml", None
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    with first_launch(exe, rust, home=home, name=FILE, content=INITIAL, options=options,
                      prepare=lambda root, _: config(root, rust, CONFIG), expect_welcome=False) as (ed, _):
        ed.sees("kind=toml")
        for step in ["", *CASES[name]]:
            before = ed.frames
            if step:
                ed.send(step, frame=False)
            if step == PICK:
                ed.sees("╭ Syntax ")
            elif step == ESC:
                ed.wait(lambda: "╭ Syntax " not in ed.screen)
            elif step.startswith(":syntax "):
                selection = step.split()[1]
                manual = None if selection == "auto" else selection
                ed.sees(f"syntax: {selection}")
            elif step == SAVE:
                previous = files[-1] if files else INITIAL.encode()
                ed.wait_for_write(path, after=before, previous=previous)
                ed.saved(path)
                files.append(path.read_bytes())
            elif step:
                language = "toml" if step == "u" else "lua"
                ed.sees("kind=" + language)
            if manual != "off":
                ed.wait(lambda: " " + (manual or language) + " " in ed.lines.get(ed.rows - 1, ""))
            settle(ed, 0.14)
            frames.append(saved_grid(ed, path))
    assert files == [b"kind=lua\n", INITIAL.encode()], (name, files)
    return frames


def live(red, names):
    grids = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-rule-editor-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            left = trial(red, True, home, name)
            home.rename(home.with_name("rust"))
            right = trial(BINARY, False, home, name)
            for index, (a, b) in enumerate(zip(left, right, strict=True)):
                assert a == b, (name, index, difference(a, b))
                grids += 1
    print(grids, "matching styled screens and", 2 * len(names), "verified saves including undo")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    if not args.cases:
        reports(args.red.resolve())
    live(args.red.resolve(), args.cases or CASES)
