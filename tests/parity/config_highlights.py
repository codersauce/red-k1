"""Replay bundled configuration styles in each palette, including the fallback lexer."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bracket_themes import CASES
from terminal_views import capture, difference, grid, styled_cells
from welcome import BINARY, first_launch

TEXT = r"""# TODO snow 雪, FIXME and XXX ignored words TODOmore xFIXME TODO_ _XXX
 ; FIXME semicolon comment
[core."two"] # note
  key  = "a \" # kept" ; comment
key-two : 'a \' # quote' # Comment
key: 'unfinished # TODO
[unclosed = "still text"
"literal key" = xyz#not-a-comment
[sec] suffix: 'quoted' ;ok
 ; title: value
: leading
bad " # ok
start=foo. #TODO? TODO𐐀 XXX!
a="old ##" "double" XXX # FIXME
snow = "snow"; tail
"""

KEYS = ["G", ":syntax cfg\r", ":syntax conf\r", ":syntax confini\r", ":syntax gitconfig\r",
        ":syntax off\r", ":syntax auto\r"]


def run(exe, reference, theme):
    with first_launch(exe, reference, name="settings.ini", content=TEXT,
                      options=[f"theme={theme}.json"]) as (editor, _):
        return capture(editor, KEYS, lambda ed: (*grid(ed), styled_cells(ed)))


def compare(red, themes):
    total = mismatches = 0
    for theme in themes:
        assert theme in CASES
        before = run(red, True, theme)
        after = run(BINARY, False, theme)
        for key, old, new in zip(KEYS, before, after, strict=True):
            total += 1
            if diff := difference(old, new):
                print(f"{theme} {key!r} {diff}", flush=True)
                mismatches += 1
    print(f"{total-mismatches}/{total} styled configuration grids matched across {len(themes)} themes.")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("themes", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.themes or CASES)
