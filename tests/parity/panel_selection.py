"""Select rendered transcript text, paste the register and verify both saves."""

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

ESC, OUT = "\x1b", "\x17l"
ORIGINAL = "one\ntwo\n"
BASIC = "first\nπ and 🌊\nthird"
WIDE = "🚀e\u0301t 👩‍💻\n日本語"
WORDS = "twenty words would fill the width of this panel and leave room for more text"
TOKEN = "a" * 52
MARKDOWN = "## Header\n\n- one **two** three\n- four"
CODE = "okay\n\tfoo(42);\nlast"
EMPTY = "first\n\n\nthird"


class Case(NamedTuple):
    text: str
    steps: tuple
    expected: str
    lines: bool = False
    style: str = ""
    composer: bool = False
    load: str = "Seed"
    kind: str = "text"
    width: int = 42


def drag(x, y, to_x, to_y):
    return pointer(x, y), pointer(to_x, to_y, 32), pointer(to_x, to_y, release=True)


CASES = {
    "one": Case(BASIC, ("v", "y"), "f"),
    "part": Case(BASIC, ("v", "ll", "y"), "fir"),
    "reverse": Case(BASIC, ("G", "v", "0", "y"), "third"),
    "two": Case(BASIC, ("v", "j", "y"), "first\nπ"),
    "end": Case(BASIC, ("v", "j", "$", "y"), "first\nπ and 🌊"),
    "line": Case(BASIC, ("2l", "V", "y"), "first", True),
    "both": Case(BASIC, ("V", "j", "y"), "first\nπ and 🌊", True),
    "back": Case(BASIC, ("j", "V", "k", "y"), "first\nπ and 🌊", True),
    "switch": Case(BASIC, ("v", "j", "V", "y"), "π and 🌊", True),
    "restart": Case(BASIC, ("V", "j", "v", "l", "y"), "π "),
    "enter": Case(BASIC, ("v", "j", "j", "2l", "\r"), "first\nπ and 🌊\nthi"),
    "enter-line": Case(BASIC, ("V", "j", "\r"), "first\nπ and 🌊", True),
    "blur": Case(BASIC, ("v", "ll", OUT, "\x17h", "y"), "one"),
    "retab": Case(BASIC, ("v", "ll", "\t", "\t", "y"), "one"),
    "tab-composer": Case(BASIC, ("v", "ll", "\t", "\t", "y"), "one", composer=True),
    "compose-insert": Case(BASIC, ("v", "ll", "i", ESC, "\t", "y"), "one", composer=True),
    "action": Case(BASIC, ("v", "ll", "a", ESC, "\x17h", "y"), "one"),
    "cancel": Case(BASIC, ("v", "j", ESC), "one"),
    "toggle": Case(BASIC, ("v", "2l", "v", "y"), "one"),
    "toggle-line": Case(BASIC, ("V", "j", "V", "y"), "one"),
    "yank-all": Case(BASIC, ("v", "2l", "Y"), BASIC),
    "compose": Case(BASIC, ("v", "ll", "y"), "fir", composer=True),
    "compose-enter": Case(BASIC, ("v", "ll", "\r"), "fir", composer=True),
    "compose-line": Case(BASIC, ("V", "j", "y"), "first\nπ and 🌊", True, composer=True),
    "compose-line-enter": Case(BASIC, ("V", "j", "\r"), "first\nπ and 🌊", True, composer=True),
    "compose-restart": Case(BASIC, ("v", "ll", "i", ESC, "\t", "V", "j", "y"), "first\nπ and 🌊", True, composer=True),
    "compose-click": Case(BASIC, ("v", "ll", pointer(4, 22), pointer(4, 22, release=True), "\t", "y"), "one", composer=True),
    "help-line": Case(BASIC, ("V", "\x1bOP", "\x1bOP", "j", "y"), "first\nπ and 🌊", True, composer=True),
    "help": Case(BASIC, ("v", "\x1bOP", "\x1bOP", "j", "y"), "first\nπ", composer=True),
    "help-plain": Case(BASIC, ("V", "\x1bOP", "\x1bOP", "j", "y"), "first\nπ and 🌊", True),
    "footer": Case(BASIC, (":PanelReplace\r", "v", "ll", "y"), "fir"),
    "wrap": Case(WORDS + "\nnext", ("V", "y"), WORDS, True),
    "wrap-back": Case(WORDS + "\nnext", ("j", "V", "y"), WORDS, True),
    "wrap-end": Case(WORDS + "\nnext", ("v", "j", "$", "y"), WORDS),
    "token": Case(TOKEN + "\nnext", ("V", "y"), TOKEN, True),
    "token-end": Case(TOKEN + "\nnext", ("v", "j", "$", "y"), TOKEN),
    "markdown": Case(MARKDOWN, ("v", "G", "y"), "Header\n\n• one two three\n• four", style="markdown"),
    "heading": Case(MARKDOWN, ("V", "y"), "Header", True, "markdown"),
    "bullet": Case(MARKDOWN, ("j", "V", "y"), "• one two three", True, "markdown"),
    "body": Case(MARKDOWN, ("j", "v", "$", "y"), "one two three", style="markdown"),
    "code": Case(CODE, ("V", "j", "y"), "okay\n    foo(42);", True, "code"),
    "code-all": Case(CODE, ("v", "G", "y"), "okay\n    foo(42);\nlast", style="code"),
    "combined": Case(WIDE, ("v", "2l", "y"), "🚀ét"),
    "emoji": Case(WIDE, ("v", "4l", "y"), "🚀ét 👩‍💻"),
    "unicode": Case(WIDE, ("v", "j", "l", "y"), "🚀ét 👩‍💻\n日本"),
    "blank": Case(EMPTY, ("v", "j", "y"), "first\n\n\nt"),
    "blank-lines": Case(EMPTY, ("V", "G", "y"), EMPTY, True),
    "click-title": Case(BASIC, ("v", "ll", pointer(6, 1), pointer(6, 1, release=True), "y"), "one"),
    "click-back": Case(BASIC, ("v", "ll", OUT, pointer(3, 3), pointer(3, 3, release=True), "y"), "one"),
    "select-after-all": Case(BASIC, ("v", "ll", "Y", "y"), "fir"),
    "drag": Case(BASIC, (*drag(2, 3, 5, 3), "y"), "firs"),
    "drag-back": Case(BASIC, (*drag(5, 3, 2, 3), "y"), "firs"),
    "drag-more": Case(BASIC, (*drag(3, 3, 9, 4), "y"), "irst\nπ and 🌊"),
    "drag-adjust": Case(BASIC, (*drag(2, 3, 5, 3), "l", "y"), "first"),
    "drag-enter": Case(BASIC, (*drag(2, 3, 5, 3), "\r"), "firs", composer=True),
    # Release already copied this selection. Escape only clears the highlight.
    "drag-cancel": Case(BASIC, (*drag(2, 3, 5, 3), ESC), "firs"),
    "press": Case(BASIC, (pointer(3, 3), pointer(3, 3, release=True), "y"), "one"),
    "beyond": Case(BASIC, (*drag(5, 5, 2, 1), "y"), "first\nπ and 🌊\nthir"),
    "retrace": Case(BASIC, (pointer(3, 3), pointer(6, 4, 32), pointer(3, 3, 32),
                            pointer(3, 3, release=True), "y"), "i"),
    "separator": Case(WORDS, ("v", "39l", "y"), WORDS[:40]),
    "space-back": Case(WORDS, ("j", "v", "h", "y"), " t"),
    "continue": Case(WORDS, ("v", "35l", "w", "y"), WORDS[:38]),
    "reflow": Case(WORDS + "\nnext", ("l", "v", "j", "ll", (80, 22), "j", "y"), WORDS[1:74], composer=True),
    "compact": Case(WORDS + "\nnext", ("l", "v", "j", "ll", (32, 22), "j", "y", (132, 25)),
                    WORDS[1:71], composer=True),
    "compact-step": Case(WORDS + "\nnext", ("l", "v", "j", "ll", (36, 22), "l", "y", (132, 25)),
                         WORDS[1:42], composer=True),
    "compact-stay": Case(WORDS + "\nnext", ("l", "v", "j", "ll", (36, 22), "y", (132, 25)),
                         WORDS[1:41], composer=True),
    "stream": Case(BASIC, ("G", "v", "0", ":PanelTail\r", "y"), "third", load="Text"),
    "prompt": Case("", ("V", "y"), "Question one", True, load="Turns"),
    "prompt-answer": Case("", ("V", "j", "y"), "Question one\n\none 👋", True, load="Turns"),
    "messages": Case("", ("v", "G", "y"), "Question one\n\none 👋\n\nchecked\n\ncontinuation\n\nQuestion two\n\ntwo", load="Turns"),
    "rules": Case("", ("v", "G", "y"), "A question\n\nthing\n\n\n• hello\n• second\n\n3. three\n4. four\n\nEnd", load="Quote"),
    "many-rows": Case("", ("v", "G", "y"), "\n".join(f"Line {i}" for i in range(25, 46)), load="Rows"),
    "double-up": Case(BASIC, (*drag(3, 3, 5, 3), pointer(6, 3, release=True), "y"), "irs"),
}


def trial(exe, rust, root, case, theme=None):
    style = f',format="{case.style}"' if case.style else ""
    content = json.dumps(case.text, ensure_ascii=False)
    extra = ('\ncommand("Seed",function() red.ui.update_text_panel(id,{{id="x",kind='
             + json.dumps(case.kind) + ',text=' + content + style + '}}) end)\n')
    extra += '\ncommand("Tail",function() red.ui.append_text_panel(id,"body"," this is new") end)\n'
    options = [f"theme={theme}.json"] if theme else []
    frames = []
    path = root / "work/sample.txt"
    plugin = PLUGIN.replace("width=42", f"width={case.width}")
    with with_plugin(exe, rust, root, plugin + extra, content=ORIGINAL, options=options) as (ed, _):
        resize_grid(ed, 132, 25)
        # Keyboard cancellation keeps this seed. A completed drag replaces it.
        for step in ("yw", ":PanelCompose\r" if case.composer else ":PanelOpen\r", f":Panel{case.load}\r", ":PanelFocus\r"):
            send_step(ed, step)
            settle(ed, .12)
        for step in (*case.steps, OUT, "p"):
            if isinstance(step, tuple):
                resize_grid(ed, *step)
            else:
                send_step(ed, step)
            settle(ed, .13)
            frames.append(saved_grid(ed, path))
        assert path.read_bytes() == ORIGINAL.encode()
        pasted = ("one\n" + case.expected + "\ntwo\n" if case.lines
                  else "o" + case.expected + "ne\ntwo\n")
        for expected in (pasted, ORIGINAL):
            if expected == ORIGINAL:
                ed.send("u", frame=False)
                ed.wait(lambda: "[+]" in ed.screen)
                frames.append(saved_grid(ed, path))
            previous, number = path.read_bytes(), ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(path, after=number, previous=previous)
            ed.saved(path)
            assert path.read_bytes() == expected.encode(), (path.read_bytes(), expected)
            frames.append(saved_grid(ed, path))
    return frames


def compare(red, names, themes, cases=CASES):
    count = runs = 0
    for theme in themes:
        for name in names:
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-panel-") as tmp:
                root = Path(tmp).resolve() / "home"
                old = trial(red, True, root, cases[name], theme)
                root.rename(root.with_name("reference"))
                new = trial(BINARY, False, root, cases[name], theme)
                for index, (a, b) in enumerate(zip(old, new, strict=True)):
                    assert not (diff := difference(a, b)), (theme, name, index, diff)
                    count += 1
                runs += 1
    print(f"{runs} panel selections, {count} matching styled screens, {2*runs} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", nargs="*")
    args = parser.parse_args()
    themes = args.themes
    if themes is not None:
        available = {p.stem for p in (Path(__file__).resolve().parents[2] / "runtime/themes").glob("*.json")}
        themes = themes or sorted(available)
        assert themes and set(themes) <= available, sorted(set(themes) - available)
    compare(args.red.resolve(), args.cases or CASES, themes or [None])
