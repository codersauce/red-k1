"""Compare visible Markdown images, source reveal, exact file contents and undo."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, resize_grid, saved_grid, send_step, styled_cells, visible_first_row
from welcome import BINARY, first_launch

ROOT = Path(__file__).resolve().parents[2]
ESC = "\x1b"
SAVE = ":w!\r"
OFF = ("markdown_images=off",)
BLOCKS = ("markdown_images=halfblocks",)
WALK = ("", "j", "j", "k", "Vj", ESC, "gg", (24, 14), "j", "k", "G")
REPLACE, BREAK = "replace-image", "invalid-image"
MANY = "above\n\n" + "".join(f"<img src=photo-{i}.png width=64 height=20>\n" for i in range(42)) + "\nafter\n"
TALL = "".join(f"row {i}\n" if i not in (3, 9, 25, 26) else "![demo](b.png)\n" for i in range(1, 42))
SEARCH = "intro\n\n![two](b.png)\nend\n" + "normal\n" * 35
SHORT = "top\n![photo](b.png)\nafter\nnext\nlast\n"
DOWN, UP = ESC + "[<65;13;4M", ESC + "[<64;13;4M"
NARROW = ((48, 13), "")
PAGES = NARROW + ("\x06", "\x06", "\x02", "\x02", "\x06", "G", "\x02", "gg")
WRAPPED = TALL.replace("row 14\n", "row 14 " + "abcdef " * 27 + "\n")
PHOTO = "before\n![large](b.png)\nafter\n"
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
    env: tuple = ()
    hints: bool = False


CASES = {
    "search-cancel": Case(SEARCH, ((60, 18), "/", "o", "r", "d", ESC, "j", "j"), BLOCKS),
    "search-forward": Case(SEARCH, ((60, 18), "/", "or", "\r", "n", "n", "N", "N", "gg"), BLOCKS),
    "search-backward": Case(SEARCH, ((60, 18), "10G", "?", "e", "n", "\r", "N", "n", "gg"), BLOCKS),
    "search-accept": Case(SEARCH, ((60, 18), "/or\r", "x", (96, 18), SAVE, "u", SAVE, "gg"),
                          BLOCKS, (SEARCH.replace("normal", "nrmal", 1), SEARCH)),
    "search-target": Case(SEARCH, ((60, 18), "/", "t", "w", "o", "\r", "n", "N", "gg"), BLOCKS),
    "search-tall": Case(TALL, NARROW + ("/row 4\r", "n", "N", "gg", "G", "?row 4\r", "gg"), BLOCKS),
    "search-plain": Case(SEARCH, ((60, 18), "/or", "\r", "n", "N", "gg"), OFF),
    "undo-target": Case(SEARCH, ((60, 18), "4G", "x", "u", "x", SAVE, "u", SAVE, "gg"),
                        BLOCKS, (SEARCH.replace("end\n", "nd\n"), SEARCH)),
    "undo-move": Case(SEARCH, ((60, 18), "/or\r", "x", "u", "k", "x", SAVE, "u", SAVE, "gg"),
                      BLOCKS, (SEARCH.replace("end\n", "ed\n"), SEARCH)),
    "undo-insert": Case(SEARCH, ((60, 18), "/or\r", "i", "Z", ESC, "u", "l", "j", "k", "gg"), BLOCKS),
    "undo-numbered": Case(SEARCH, ((60, 18), "5G", "x", "u", "j", "k", "gg", "5G", "l", "x", "u"), BLOCKS),
    "undo-redo": Case(SEARCH, ((60, 18), "/or\r", "x", "x", "u", "u", "\x12", "\x12", "0", "gg"), BLOCKS),
    "search-word": Case(SEARCH, ((60, 18), "/or\r", "l", "0", "w", "h", "x", "u", "j", "k"), BLOCKS),
    "tall-walk": Case(TALL, NARROW + ("j",) * 9 + ("k",) * 10, BLOCKS),
    "tall-jump": Case(TALL, NARROW + ("3G", "4G", "8G", "9G", "10G", "gg", "G", "25G", "26G", "27G", "gg"), BLOCKS),
    "tall-half": Case(TALL, NARROW + ("\x04",) * 4 + ("\x15",) * 4 + ("gg",), BLOCKS),
    "tall-wheel": Case(TALL, NARROW + (DOWN,) * 7 + (UP,) * 7, BLOCKS),
    "tall-screen": Case(TALL, NARROW + ("H", "M", "L", "gj", "gj", "gk", "gk", "gk", "gk"), BLOCKS),
    "tall-short": Case(SHORT, NARROW + ("j", "j", "k", "gg", "G", "gg", "\x04", "\x15",
                                        ESC + "[<65;15;7M", ESC + "[<64;15;7M"), BLOCKS),
    "tall-edit": Case(TALL, NARROW + (DOWN, "x", (95, 16), SAVE, "u", SAVE, "gg"),
                      BLOCKS, (TALL.replace("row 4\n", "ow 4\n"), TALL)),
    "tall-ctrl": Case(TALL, NARROW + ("\x18",) * 9 + ("\x19",) * 8,
                      (*BLOCKS, 'keys.normal."Ctrl-x"={ ScrollLineDown=1 }',
                       'keys.normal."Ctrl-y"={ ScrollLineUp=1 }')),
    "tall-page": Case(TALL, PAGES, BLOCKS),
    "page-one": Case(TALL, PAGES, (*BLOCKS, "scrolloff=1")),
    "page-zero": Case(TALL, PAGES, (*BLOCKS, "scrolloff=0")),
    "page-clipped": Case(TALL, PAGES, (*BLOCKS, "wrap=false")),
    "page-labels": Case(TALL, PAGES, OFF),
    "page-capped": Case(TALL, PAGES, (*BLOCKS, "markdown_image_max_height=4")),
    "page-down-edit": Case(WRAPPED, NARROW + ("\x06", "\x06", "H", "x", (96, 18), SAVE, "u", SAVE),
                           BLOCKS, (WRAPPED.replace("row 16\n", "ow 16\n"), WRAPPED)),
    "page-up-edit": Case(TALL, ((48, 19), "G", "\x02", "H", "x", (96, 18), SAVE, "u", SAVE),
                         BLOCKS, (TALL.replace("row 11\n", "ow 11\n"), TALL)),
    "tall-mapped": Case(TALL, NARROW + ("4j", "3k", "4gj", "3gk", "H", "3L", "2H", "M", "zz", "zt", "zb"), BLOCKS),
    "tall-motion": Case(TALL, NARROW + ("20j", "4j", "j", "j", "k", "k", "2k", "gg", "G"), BLOCKS),
    "tall-selected": Case(TALL, NARROW + ("j", "V", "j", "j", "2j", "3k", ESC, "gg"), BLOCKS),
    "tall-resize": Case(TALL, NARROW + ("3j", (68, 21), (30, 9), (40, 15), "k", (96, 25), "j", "j"), BLOCKS),
    "tall-nowrapping": Case(TALL, NARROW + ("j", "j", "j", "k", DOWN, DOWN, UP, "3G", "4G", "gg"),
                           (*BLOCKS, "wrap=false")),
    "cache-pressure": Case(MANY, ((80, 54), "20G", "gg", "G"), BLOCKS),
    "picture": Case(ONE, WALK, BLOCKS),
    "picture-hints": Case('<img src=b.png width=700 height=340>\nnotes\n',
                          ((54, 18), "j", "g", ESC),
                          (*BLOCKS, "scrolloff=0", "markdown_image_max_height=14"), hints=True),
    "two": Case("a\n![a](a.png)\n![b](a.png)\nb\n", WALK, BLOCKS),
    "errors": Case(LABELS, WALK, BLOCKS),
    "tag-pixels": Case(TAGS, WALK, BLOCKS),
    "wide": Case("雪\n![🐦](a.png)\n🌊\n", WALK, BLOCKS),
    "light-pixels": Case(ONE, WALK, (*BLOCKS, "theme=red-light.json")),
    "shrink": Case(PHOTO, WALK, BLOCKS),
    "short": Case(PHOTO, WALK, (*BLOCKS, "markdown_image_max_height=4")),
    "default-size": Case(PHOTO, ("", "j", "k"), (*BLOCKS, "markdown_image_max_height=0")),
    "percent": Case("top\n\n<img src=b.png width=28%>\n\nnext\n",
                    ("", "2j", "2k", (55, 17), "j", (35, 15), "gg"), BLOCKS),
    "pixel-box": Case("top\n\n<img src=a.png width=200 height=160>\n\nnext\n",
                      ("", "2j", "j", "k", (34, 12), "gg"), BLOCKS),
    "click": Case(ONE, ("", ESC + "[<0;8;5M", ESC + "[<0;8;5m", "j", "k", "gg"), BLOCKS),
    "pane": Case(ONE, ("", ":vsplit\r", "j", "\x17l", "G", "\x17h", "gg"), BLOCKS),
    "refresh": Case(ONE, ("", REPLACE, "j", "k", BREAK, "j", "k"), BLOCKS),
    "edit-live": Case(ONE, ("", "j", "fa", "rZ", SAVE, "k", "u", SAVE, "k"),
                      BLOCKS, (ONE.replace("a.png", "Z.png"), ONE)),
    "auto-rgb": Case(ONE, ("", "j", "k"), (), env=(("COLORTERM", "truecolor"),)),
    "off-rgb": Case(ONE, ("", "j", "k"), OFF, env=(("COLORTERM", "truecolor"),)),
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
    (root / "b.png").write_bytes((ROOT / "packaging/icons/red-k1-128.png").read_bytes())
    for filename in ("a.png", "a b.png", "folder/icon.png"):
        (root / filename).write_bytes(data)
    (root / "link.png").symlink_to("a.png")
    if (root / "example.md").read_bytes() == MANY.encode():
        for i in range(42):
            (root / f"photo-{i}.png").write_bytes(data)
    (root / "bad.png").write_bytes(b"not an image")
    with (root / "huge.png").open("wb") as handle:
        handle.truncate(8 * 1024 * 1024 + 1)


def run(exe, reference, case, *, wait_for=None):
    frames = []
    options = [*case.options, "formatting.on_save=false", f"key_hints.enabled={str(case.hints).lower()}"]
    with first_launch(exe, reference, name="example.md", options=options, content=case.text,
                      prepare=prepare, extra_env=dict(case.env)) as (ed, config):
        path = config.parents[1] / "example.md"
        ed.send("q")
        mode = "NOR" if "editing_model=helix" in options else "NORMAL"
        # The status line can already be present behind Welcome.
        ed.wait(lambda: mode in ed.screen and "WELCOME TO RED" not in ed.screen)
        writes = iter(case.writes)
        for step in case.steps:
            if step in (REPLACE, BREAK):
                data = (path.parent / "b.png").read_bytes() if step == REPLACE else b"invalid"
                (path.parent / "a.png").write_bytes(data)
                send_step(ed, "0")
            elif isinstance(step, tuple):
                resize_grid(ed, *step)
            elif step:
                send_step(ed, step)
            if case.hints and step == "g":
                ed.sees("g · keymaps")
            if wait_for is not None:
                wait_for(ed, case, step)
            if step == SAVE:
                ed.saved(path)
                assert path.read_bytes() == next(writes).encode(), (path, step)
                frames.append(saved_grid(ed, path))
            else:
                settle(ed, 0.15)
                frames.append((*grid(ed), styled_cells(ed)))
        assert next(writes, None) is None
    if case.hints:
        # The popup must actually cover some pixels and Escape must
        # restore their colors, the cursor and every other cell.
        before, popup, after = frames[-3:]
        assert before == after
        assert any(a[2] in "▄▀█" and a[2] != b[2] for a, b in zip(before[3], popup[3], strict=True))
    return frames


# After undo, the top row is a normal source line. It must never inherit
# the scroll offset from the picture above it. Check every other cell too.
TOP_AFTER_UNDO = {
    "undo-target": {3: (6, 1), 6: (6, 1), 7: (6, 1)},
    "undo-move": {3: (7, 2)},
    "undo-insert": {5: (7, 2), 6: (8, 2)},
    "undo-numbered": {3: (6, 2), 10: (7, 2)},
    "undo-redo": {5: (7, 2)},
    "search-accept": {5: (7, 2), 6: (7, 2)},
}


def compare(red, names, themes=False, strict=False):
    total = failed = saves = corrected = 0
    for name in names:
        case = Case(ONE, ("", "j", "V"), (*OFF, f"theme={name}.json")) if themes else CASES[name]
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        saves += len(case.writes)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            total += 1
            if diff := difference(a, b):
                if not strict and name == "tall-motion" and case.steps[i] == "20j":
                    assert a[0][1] == "  15 row 15" and a[0][-2].endswith("21:1")
                    visible_first_row(a, b, "  14 row 14", (6, 8))
                    corrected += 1
                    continue
                if not strict and name == "page-down-edit" and i == 3:
                    visible_first_row(a, b, "  16 row 16", (6, 8))
                    corrected += 1
                    continue
                if not strict and name == "page-up-edit" and i == 2:
                    visible_first_row(a, b, "  11 row 11", (6, 14))
                    corrected += 1
                    continue
                if not strict and i in TOP_AFTER_UNDO.get(name, {}):
                    assert a[0][1] == "   5 normal"
                    visible_first_row(a, b, "   4 end", TOP_AFTER_UNDO[name][i])
                    corrected += 1
                    continue
                print(name, i, repr(case.steps[i]), diff)
                failed += 1
    print(f"{total-failed-corrected}/{total} styled image screens, {corrected} checked top rows, {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--all-themes", action="store_true", help="Check the caption, source and Visual selection")
    parser.add_argument("--strict", action="store_true", help="Include hidden source text after scrolling and undo")
    args = parser.parse_args()
    if args.all_themes:
        themes = sorted(p.stem for p in (ROOT / "runtime/themes").glob("*.json"))
        compare(args.red.resolve(), args.cases or themes, themes=True)
    else:
        compare(args.red.resolve(), args.cases or CASES, strict=args.strict)
