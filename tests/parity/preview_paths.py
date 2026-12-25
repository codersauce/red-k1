"""Compare implicit paths without touching a network share or launching an opener."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, difference, frame, settle, with_plugin
from lua_picker import DOWN, ESC, OPEN, UP, PLUGIN
from markdown_images import BLOCKS, ROOT, first_launch
from terminal_views import resize_grid

TEXT = "fixture preview from a local file"
CASES = {
    "markdown": "![double](/{path})",
    "uri": "![double](file:///{path})",
    "backslash": r"![double](\{path})",
    "escaped": "![double](</%5C{tail}>)",
    "html": '<img alt="double" src="/{path}">',
    "paragraph": '<p><img src="/{path}" alt="double"></p>',
    "adjacent": '<img alt="double" src="/{path}">\n<img alt="local" src="p.png">',
    "picker": "",
    "picker-no-line": "",
    "picker-light": "",
    "explicit": "",
}


def picture(exe, reference, home, name):
    def setup(root, _):
        (root / "p.png").write_bytes((ROOT / "packaging/icons/red-k1-16.png").read_bytes())

    target = home / "p.png"
    line = CASES[name].format(path=target, tail=str(target).lstrip("/"))
    body = line if name == "adjacent" else f"{line}\n\n![local]({target})"
    source = f"begin\n\n{body}\n\nafter\n"
    with first_launch(exe, reference, name="sample.md", home=home, prepare=setup,
                      content=source, options=BLOCKS) as (ed, _):
        ed.send("q", frame=False)
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        frames = []
        for width, height in ((110, 25), (75, 28)):
            resize_grid(ed, width, height)
            ed.wait(lambda: "after" in ed.screen and "▀" in ed.screen)
            settle(ed, .15)
            assert "▀" not in ed.lines[3] and "▄" not in ed.lines[3], name
            assert "[image:" not in ed.screen
            frames.append(frame(ed))
        assert (home / "sample.md").read_text() == source
        return frames


def explicit(exe, reference, home):
    path = home / "other.txt"

    def setup(root, _):
        (root / path.name).write_text(TEXT + "\n")

    with first_launch(exe, reference, name="initial.txt", content="unaltered\n", home=home, prepare=setup) as (ed, _):
        ed.send("q", frame=False)
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        ed.send(f":e /{path}\r", frame=False)
        ed.wait(lambda: TEXT in ed.screen and "other.txt" in ed.screen)
        settle(ed, .12)
        first = frame(ed)
        ed.send(":bprev\r", frame=False)
        ed.wait(lambda: "unaltered" in ed.screen and "initial.txt" in ed.screen)
        settle(ed, .12)
        assert path.read_text() == TEXT + "\n"
        return first, frame(ed)


def picker(exe, reference, home, name):
    # The text exists under both spellings on Unix. Selecting a row
    # should neither open the file nor invoke the selection callback.
    def setup(work, _):
        (work / "test.txt").write_text(TEXT + "\n")

    path = home / "work/test.txt"
    plugin = PLUGIN.replace("CASE_NAME", '"preview-file"')
    line = "" if name == "picker-no-line" else ",line=0,column=0"
    plugin = plugin.replace('path="sample.txt",line=0,column=0', 'path=' + json.dumps("/" + str(path)) + line)
    plugin = plugin.replace('path="sample.txt"', 'path=' + json.dumps(str(path)))
    options = ("theme=red-light.json",) if name == "picker-light" else ()
    with with_plugin(exe, reference, home, plugin, setup=setup, options=options) as (ed, recorded):
        resize_grid(ed, 192, 30)
        frames = []
        for key, message in ((OPEN, "Unable to preview"), (DOWN, TEXT), (UP, "Unable to preview"), (DOWN, TEXT)):
            ed.send(key, frame=False)
            ed.sees(message)
            settle(ed, .15)
            assert (TEXT in ed.screen) == (key == DOWN)
            assert ("Unable to preview" in ed.screen) == (key != DOWN)
            frames.append(frame(ed))
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Choose" not in ed.screen)
        ed.wait(lambda: recorded("calls"))
        assert not any(e["kind"] == "selected" for e in recorded("calls"))
        assert path.read_text() == TEXT + "\n"
        return frames


def compare(red, names):
    if sys.platform == "win32":
        raise SystemExit("These Unix temporary path aliases cannot be used on a Windows host")
    count = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rp-", dir="/tmp") as folder:
            home = Path(folder).resolve() / "run"

            def play(exe, reference):
                if name == "explicit":
                    return explicit(exe, reference, home)
                if name.startswith("picker"):
                    return picker(exe, reference, home, name)
                return picture(exe, reference, home, name)

            expected = play(red, True)
            home.rename(home.with_name("first"))
            actual = play(BINARY, False)
            for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
                assert not (why := difference(a, b)), (name, i, why)
                count += 1
    print(f"{len(names)} local path histories, {count} styled screens matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
