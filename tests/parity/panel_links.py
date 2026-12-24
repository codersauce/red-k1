"""Follow local panel links and compare selection, exact edits and undo.

The external URLs in the navigation cases only exercise highlighting.
"""

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_views import pointer
from lua_host import BINARY, settle, with_plugin
from lua_transcript import PLUGIN
from terminal_views import difference, resize_grid, saved_grid, send_step

SAMPLE = "one\ntwo\n"
BODY = "intro\nA雪BCD\nlasZ\n"
FILE = "src/other.txt"
READ = "[read](src/other.txt:2:5)"
MULTI = "check [docs](https://example.invalid) and src/main.rs"
WRAP = "open [this long button label continues on the next line](https://example.invalid) or [one](sample.txt)"
MOVE = ("g", "]", "l", "]l", "[l", "h", "G", "2]l")
ESC = "\x1b"


def click(x, y=3, code=0):
    return pointer(x, y, code) + pointer(x, y, code, release=True)


class Case(NamedTuple):
    body: str
    steps: tuple = MOVE
    format: str = "markdown"
    file: str = ""
    remove: str = ""
    error: str = ""


CASES = {
    "web": Case(MULTI),
    "plain": Case("notes.md and src/main.rs:12:3 then .gitignore", MOVE, "plain"),
    "relative": Case("at [read](note.txt:2:3) and ./next.txt"),
    "wrap": Case(WRAP),
    "inside": Case(WRAP, ("g", "j", "l", "]l", "[l", "l", "[l")),
    "separate": Case("[one](sample.txt) and [two](sample.txt) then [three](sample.txt)"),
    "numbers": Case("a [first](./a) [second](./b) [third](./c)", ("2", "]", "l", "5[l", "10]l", "G", "2[l")),
    "wide": Case("雪 [🌊 doc](src/main.rs) [écho](./one)"),
    "list": Case("- alpha [first](src/f.rs:2)\n- see docs/help.md:20"),
    "quoted": Case("> see src/help.txt:3 and [docs](other.txt)"),
    "heading": Case("## check [here](src/main.rs)"),
    "references": Case("a src/file.rs:3, b readme.md#L14C2 and (src/module.rs:9-11)."),
    "format": Case("check `src/main.rs:4` or `README.md`"),
    "literal": Case("see `[startup](app_server_session.rs:1661-1697)`"),
    "plain-url": Case("https://example.invalid/a for user", MOVE, "plain"),
    "not-files": Case("yes/no he/she and/or true/false read/write input/output", MOVE, "plain"),
    "skip": Case("See https://example.invalid/a or README.md and #123"),
    "code": Case("see src/file.rs:45 https://example.invalid", MOVE, "code"),
    "scheme": Case("[not a path](file:///unavailable)", ("]l", "[l", "\r")),
    "anchor": Case("[note](#local) and [label](sample.txt)", ("g", "]l", "[l", "l")),
    "invalid-id": Case("[item](red://annotation/not-an-id)", ("]l", "[l", "\r")),
    "missing-id": Case("[item](red://annotation/12345678-1234-5678-9abc-1234567890ab)", ("\r",)),
    "status": Case("Look at " + READ, ("]l", "v", "l", ESC, "h", "l", "]l")),
    "resize": Case(WRAP, ("]l", (90, 24), (132, 25), "]l", "[l")),
    "direct": Case(READ, ("\r",), file=FILE, remove="B"),
    "after-jump": Case("test src/other.txt:2:5 end", ("]l", "\r"), file=FILE, remove="B"),
    "plain-open": Case("test src/other.txt end", ("]l", "\r"), "plain", FILE, "i"),
    "markdown-open": Case("test " + READ, ("6l", "\r"), file=FILE, remove="B"),
    "file-line": Case("[jump](src/other.txt:2)", ("\r",), file=FILE, remove="A"),
    "line-last": Case("[jump](src/other.txt:99:15)", ("\r",), file=FILE, remove="Z"),
    "range": Case("[link](src/other.txt#L2C5-L3)", ("\r",), file=FILE, remove="B"),
    "range-dash": Case("from src/other.txt:2:6–3:1", ("]l", "\r"), file=FILE, remove="C"),
    "range-emoji": Case("[🌊](src/other.txt:2:2)", ("\r",), file=FILE, remove="雪"),
    "numbered": Case("3. Go to src/other.txt:2:7", ("]l", "\r"), file=FILE, remove="D"),
    "other": Case("test [name](next.txt) or [two](src/apple.txt)", ("G", "[l", "\r"),
                  file="next.txt", remove="i"),
    "other-next": Case("test [name](next.txt) or [two](src/apple.txt)", ("2]l", "\r"),
                       file="src/apple.txt", remove="i"),
    "control": Case("see src/other.txt:2:5", (click(8, code=16),), file=FILE, remove="B"),
    "double": Case("see src/other.txt:2:5", (click(8) + click(9),), file=FILE, remove="B"),
    "single": Case("see src/other.txt:2:5", (click(8), "l", "\r"), file=FILE, remove="B"),
    "two-labels": Case("[one](next.txt) [two](next.txt)", (click(2) + click(7),)),
    "wrapped-control": Case(WRAP.replace("https://example.invalid", "src/other.txt:2:5"),
                            (click(6, 4, 16),), file=FILE, remove="B"),
    "missing": Case("see src/missing.txt:2:1", ("]l", "\r"), error="Unable to open link:"),
    "directory": Case("[folder](src)", ("\r",), error="Unable to open link: Link target is not a file: src"),
}


def prepare(work, _):
    (work / "src").mkdir()
    for name in (FILE, "src/apple.txt", "next.txt"):
        (work / name).write_text(BODY)


def plugin(case):
    return (PLUGIN + '\ncommand("Links",function() red.ui.update_text_panel(id,'
            + '{{id="body",kind="text",text=' + json.dumps(case.body, ensure_ascii=False)
            + ',format="' + case.format + '"}}) end)\n')


def trial(exe, rust, home, case, theme=None):
    options = [f"theme={theme}.json"] if theme else []
    work = home / "work"
    target = work / (case.file or "sample.txt")
    shots = []
    with with_plugin(exe, rust, home, plugin(case), options=options, content=SAMPLE, setup=prepare) as (ed, _):
        resize_grid(ed, 132, 25)
        for step in (":PanelOpen\r", ":PanelLinks\r", ":PanelFocus\r"):
            send_step(ed, step)
            settle(ed, .16)
        ed.sees("Notes")
        shots.append(saved_grid(ed, target))
        for step in case.steps:
            if isinstance(step, tuple):
                resize_grid(ed, *step)
            else:
                send_step(ed, step)
            settle(ed, .15)
            shots.append(saved_grid(ed, target))
        if case.file:
            ed.sees(case.file)
            assert target.read_text() == BODY
            assert BODY.count(case.remove) == 1
            for command, expected in (("x", BODY.replace(case.remove, "", 1)), ("u", BODY)):
                ed.send(command, frame=False)
                ed.wait(lambda: "[+]" in ed.screen)
                shots.append(saved_grid(ed, target))
                previous, before = target.read_bytes(), ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait_for_write(target, after=before, previous=previous)
                ed.saved(target)
                assert target.read_bytes() == expected.encode(), (case.file, command, target.read_bytes(), expected)
                shots.append(saved_grid(ed, target))
        assert (work / "sample.txt").read_bytes() == SAMPLE.encode()
        assert not (work / "src/missing.txt").exists()
        assert (work / "src").is_dir()
        for name in (FILE, "src/apple.txt", "next.txt"):
            assert (work / name).read_bytes() == BODY.encode()
    return shots


def compare(red, names, themes, strict):
    count = screens = notices = saves = 0
    for theme in themes:
        for name in names:
            case = CASES[name]
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-link-") as tmp:
                home = Path(tmp).resolve() / "profile"
                before = trial(red, True, home, case, theme)
                home.rename(home.with_name("reference"))
                after = trial(BINARY, False, home, case, theme)
                for i, (a, b) in enumerate(zip(before, after, strict=True)):
                    if case.error and i == len(case.steps):
                        assert a[0][-1] == "" and b[0][-1].startswith(case.error), (name, a[0][-1], b[0][-1])
                        assert a[0][:-1] == b[0][:-1] and a[1:3] == b[1:3], name
                        assert [c for c in a[3] if c[0] != 25] == [c for c in b[3] if c[0] != 25], name
                        notices += 1
                        if not strict:
                            continue
                    assert not (diff := difference(a, b)), (theme, name, i, diff[:430])
                    screens += 1
                count += 1
                saves += 2 if case.file else 0
    print(f"{count} link histories, {screens} matching styled grids, {notices} explicit warnings, {saves} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require matching warnings for missing targets")
    parser.add_argument("--themes", nargs="*")
    args = parser.parse_args()
    themes = args.themes
    if themes is not None:
        available = {p.stem for p in (Path(__file__).resolve().parents[2] / "runtime/themes").glob("*.json")}
        themes = themes or sorted(available)
        assert themes and set(themes) <= available
    compare(args.red.resolve(), args.cases or CASES, themes or [None], args.strict)
