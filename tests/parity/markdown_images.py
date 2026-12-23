"""Compare visible Markdown images, source reveal, exact file contents and undo."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

ROOT = Path(__file__).resolve().parents[2]
ESC = "\x1b"
SAVE = ":w!\r"
OFF = ("markdown_images=off",)
LABELS = """before
![ok](a.png)
![gone](missing.png)
![bad](bad.png)
![dir](folder)
![spaces](<a%20b.png>)
<img src='a.png' alt='cat &amp; dog'/>
after
"""
TAGS = """Before

<P title=">"><IMG src=a.png alt='dog &amp; cat'></P>
<img width=60 height=100 src='bad.png' alt=hi/>

After
"""
ONE = "before\n![hi](a.png \"title\")\nafter\n"


@dataclass(frozen=True)
class Case:
    text: str
    steps: tuple
    options: tuple = OFF
    writes: tuple = ()


CASES = {
    "files": Case(LABELS, ("", "j", "Vj", ESC, "gg", "/gone\r", "n", (40, 15), (20, 12))),
    "auto": Case(LABELS, ("", "j", "Vj", ESC, "gg", (40, 15), (20, 12)), ()),
    "light": Case(ONE, ("", "j", "V", ESC, "k"), (*OFF, "theme=red-light.json")),
    "tag": Case("before\n<p class='x'><img width=60 height=100 src='bad.png' alt=hi/></p>\nafter\n",
                ("", "j", "j", "k", "Vj", ESC, (37, 14), "gg")),
    "html": Case(TAGS, ("", "2j", "j", "Vj", ESC, "gg", (34, 18), "3j", "4G", "G")),
    "sizes": Case("top\n\n<img src=a.png height=60 width=20>\n\nbottom\n",
                  ("", "2j", "j", "k", (24, 11), "G", "gg"), (*OFF, "markdown_image_max_height=2")),
    "nowrap": Case(ONE, ((20, 10), "j", "$", "0", "k"), (*OFF, "wrap=false")),
    "show-markup": Case(ONE, ("", "j", "k"), (*OFF, "markdown_conceal=false")),
    "source": Case(ONE, ("", "j", "2l", "rZ", SAVE, "k", "u", SAVE, "G"),
                   writes=(ONE.replace("hi", "Zi"), ONE)),
    "target": Case(ONE, ("", "j", "fa", "rZ", SAVE, "k", "u", SAVE, "k"),
                   writes=(ONE.replace("a.png", "Z.png"), ONE)),
    "unicode": Case("上\n![雪🌊](<a%20b.png>)\n下\n", ("", "j", "V", ESC, "k", (17, 12))),
    "relative": Case("top\n![inside](folder/icon.png)\n![linked](link.png)\n![huge](huge.png)\nend\n",
                     ("", "j", "2j", "gg")),
    "wrap-down": Case(TAGS, ((34, 18), *(("j",) * 7), *(("k",) * 7))),
    "wrap-screen": Case(TAGS, ((34, 18), *(("gj",) * 7), *(("gk",) * 7))),
    "wrap-count": Case(TAGS, ((34, 18), "3j", "2k", "3gj", "gj", "2gk", "k")),
    "wrap-goal": Case(TAGS, ((34, 18), "$", "2j", "j", "j", "k", "k")),
    "wrap-select": Case(TAGS, ((34, 18), "j", "ll", "2j", "Vj", "j", "k", ESC)),
    # At 34 columns, 3j reaches the t in alt. Widen after each edit
    # so both clients must display the full path and exact save notice.
    "wrap-write": Case(TAGS, ((34, 18), "3j", "x", (96, 18), SAVE, (34, 18), "u", (96, 18), SAVE, "gg"),
                       writes=(TAGS.replace(" alt=", " al=", 1), TAGS)),
    "boundaries": Case("start\n\n```\n![literal](a.png)\n```\n\n![live](a.png)\n\nend\n",
                       ("", "6j", "2k", "G")),
}


def prepare(root, env):
    data = (ROOT / "packaging/icons/red-k1-16.png").read_bytes()
    (root / "folder").mkdir()
    for filename in ("a.png", "a b.png", "folder/icon.png"):
        (root / filename).write_bytes(data)
    (root / "link.png").symlink_to("a.png")
    (root / "bad.png").write_bytes(b"not an image")
    with (root / "huge.png").open("wb") as handle:
        handle.truncate(8 * 1024 * 1024 + 1)


def run(exe, reference, case):
    frames = []
    options = [*case.options, "formatting.on_save=false", "key_hints.enabled=false"]
    with first_launch(exe, reference, name="example.md", options=options, content=case.text,
                      prepare=prepare) as (ed, config):
        path = config.parents[1] / "example.md"
        ed.send("q")
        ed.sees("NORMAL")
        writes = iter(case.writes)
        for step in case.steps:
            if isinstance(step, tuple):
                ed.resize(*step)
            elif step:
                ed.send(step, frame=False)
            if step == SAVE:
                ed.saved(path)
                assert path.read_bytes() == next(writes).encode(), (path, step)
                frames.append(saved_grid(ed, path))
            else:
                settle(ed, 0.15)
                frames.append((*grid(ed), styled_cells(ed)))
        assert next(writes, None) is None
    return frames


def compare(red, names, themes=False):
    total = failed = saves = 0
    for name in names:
        case = Case(ONE, ("", "j", "V"), (*OFF, f"theme={name}.json")) if themes else CASES[name]
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        saves += len(case.writes)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if diff := difference(a, b):
                print(name, i, repr(case.steps[i]), diff)
                failed += 1
    print(f"{total-failed}/{total} styled image screens and {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--all-themes", action="store_true", help="Check the caption, source and Visual selection")
    args = parser.parse_args()
    if args.all_themes:
        themes = sorted(p.stem for p in (ROOT / "runtime/themes").glob("*.json"))
        compare(args.red.resolve(), args.cases or themes, themes=True)
    else:
        compare(args.red.resolve(), args.cases or CASES)
