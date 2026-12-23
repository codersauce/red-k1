"""Inspect Vim pattern diagnostics and the actual edit target after a wrapped search."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch


PATTERNS = (
    "[", "[abc", "x[", "λ[", "[z-a]", "*", "+", "?", "(", "a(b", "a)", "(a(bc",
    "(?=X)", "(?!Y)", "(?<=Q)", "(?<!B)", "(?", "(?q)", r"\q", "\\", r"(a)\1", "a{",
    "a{z}", "a{4,2}", "a{2", "(?i)Ab", r"\n", "^", "$", "abc$", r"\xZZ", r"\K", r"\C",
    "a|b", "(?s)1.*2", "[a-z&&[^b]]", r"ab\b", "E.+Z", "(?<!f)", "(?s:.*)", "[[:word:]]",
    "[-]", r"\p{Greek}", r"\d+", "(?<foo>abc)", "(?P<word>abc)",
)
TEXT = "abcEND defEND xEND zz"
FLAGS = ["formatting.on_save=false", "key_hints.enabled=false"]


def expressions(exe, reference):
    frames = []
    with first_launch(exe, reference, options=FLAGS, content="abc x y z abc\n123 a Z\nX𐀍 1π\n") as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        ed.resize(175, 18)
        for term in PATTERNS:
            ed.send("gg0/" + term + "\r", frame=False)
            settle(ed, 0.15)
            frames.append((*grid(ed), styled_cells(ed)))
    return frames


def indent(exe, reference, home, op, direction):
    expected = ["   " + TEXT, "    " + TEXT, TEXT] if op == ">" else [TEXT[1:], TEXT]
    path = home / "work.txt"
    frames = []
    with first_launch(exe, reference, home=home, name="sentinel", startup_args=[path.name], options=FLAGS,
                      prepare=lambda *_: path.write_text(TEXT)) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        ed.send("$" + op + direction + "END\r", frame=False)
        settle(ed, 0.2)
        assert ed.lines[ed.rows - 1].endswith("1:1")
        assert ed.lines[1][4:] == ("    " if op == ">" else "") + TEXT
        assert ed.cursor == ((25, 1) if reference else (5, 1)), ed.cursor
        before = (*grid(ed), styled_cells(ed))
        for i, value in enumerate(expected):
            ed.send("x" if i == 0 else "u", frame=False)
            settle(ed, 0.16)
            ed.send(":w!\r")
            ed.saved(path)
            assert path.read_bytes() == value.encode(), path.read_bytes()
            frames.append(saved_grid(ed, path))
    return before, frames


def compare(red, strict):
    failed = saves = corrections = 0
    for term, a, b in zip(PATTERNS, expressions(red, True), expressions(BINARY, False), strict=True):
        if diff := difference(a, b):
            print(repr(term), diff)
            failed += 1
    for op in "<>":
        for direction in "/?":
            with tempfile.TemporaryDirectory(prefix="rk-indent-", dir="/tmp") as tmp:
                root = Path(tmp).resolve()
                old, left = indent(red, True, root / "rust", op, direction)
                new, right = indent(BINARY, False, root / "port", op, direction)
                if strict:
                    if diff := difference(old, new):
                        print(op, direction, diff)
                        failed += 1
                else:
                    assert old[0] == new[0] and old[2] == new[2]
                    # The only repainted cells are the old cursor and the
                    # first editable column. Restore the match under the N.
                    swap = [(a, b) for a, b in zip(old[3], new[3], strict=True) if a != b]
                    normal = (b"", b"216;216;222", b"22;22;27")
                    match = (b"", b"216;216;222", b"51;38;42")
                    caret = (b"", b"16;16;20", b"229;72;77")
                    start, old_target = (" ", "N") if op == ">" else ("a", "z")
                    background = match if op == ">" else normal
                    assert swap == [
                        ((1, 4, start, *normal), (1, 4, start, *caret)),
                        ((1, 24, old_target, *caret), (1, 24, old_target, *background)),
                    ], swap
                    corrections += 1
                for i, (a, b) in enumerate(zip(left, right, strict=True)):
                    if diff := difference(a, b):
                        print(op, direction, i, diff)
                        failed += 1
                    saves += 1
    assert saves == 10
    print(f"{len(PATTERNS)} expressions, {corrections} separately checked carets, {saves} saves, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true", help="Include the old terminal cursor positions.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.strict)
