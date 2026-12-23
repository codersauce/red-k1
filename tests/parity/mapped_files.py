"""Compare file mappings through both terminal owners, including jump history."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import saved_grid, difference
from welcome import first_launch, BINARY
from vim_block_cells import PLAIN, SELECTED

F6 = "\x1b[17~"
ESC = "\x1b"
ORIGIN = "first buffer\nfrom this word\nlast\n"
TARGET = "target file\nπ🌊é雪word\n  final line\n"
CASES = {}


def add(name, key, *, split=False, target="dest.txt", dirty=False, mode="normal"):
    CASES[name] = (key, split, target, dirty, mode)


add("current", '{OpenFile="dest.txt"}')
add("spaces", '{OpenFile="two words.txt"}', target="two words.txt")
add("vertical", '{SplitVerticalWithFile="dest.txt"}', split=True)
add("horizontal", '{SplitHorizontalWithFile="dest.txt"}', split=True)
for x, y in ((0, 0), (3, 2), (2, 2), (1, 2), (9, 2), (120, 99)):
    add(f"position-{x}-{y}", f'{{MoveToFilePos=["dest.txt",{x},{y}]}}')

for target in ("current", "horizontal", "vertical"):
    for kind, column in (("utf-16", 3), ("utf-16", 5), ("utf8-byte", 6), ("utf8-byte", 9), ("default", 2)):
        units = "" if kind == "default" else f',column_encoding="{kind}"'
        location = f'{{path="dest.txt",line=1,column={column}{units}}}'
        add(f"location-{target}-{kind}-{column}", f'{{OpenLocation=[{location},"{target}"]}}',
            split=target != "current")
        if (kind, column) in (("utf-16", 3), ("utf8-byte", 9)):
            add(f"dirty-{target}-{kind}", f'{{OpenLocation=[{location},"{target}"]}}',
                split=target != "current", dirty=True)


START = {"insert": "j2liX", "visual": "j2lvw", "visual_line": "j2lV", "visual_block": "j2l\x16l"}
for mode in START:
    for name in ("current", "vertical", "horizontal", "position-3-2",
                 "location-current-utf-16-3", "location-vertical-utf8-byte-6"):
        action, split, *_ = CASES[name]
        add(mode + "-" + name, action, split=split, mode=mode)


def run(exe, reference, home, name):
    action, split, target, dirty, mode = CASES[name]
    dest = home / target
    origin = home / "start.txt"
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false",
               f"keys.{mode}.F6={action}"]
    screens = []
    writes = []

    def prepare(root, env):
        dest.write_text(TARGET)

    with first_launch(exe, reference, name=origin.name, home=home, content=ORIGIN,
                      options=options, prepare=prepare) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def step(token):
            ed.send(token, frame=False)
            if token.startswith(":w"):
                ed.saved(dest)
                writes.append(dest.read_bytes())
            settle(ed, 0.14)
            assert origin.read_bytes() == ORIGIN.encode(), name
            screens.append(saved_grid(ed, dest))

        if dirty:
            for token in (":e dest.txt\r", "j0iXX", ESC, ":e start.txt\r"):
                step(token)
            assert dest.read_bytes() == TARGET.encode()
        step(START.get(mode, "j3l"))
        step(F6)
        assert "target file" in ed.screen, (name, ed.screen)
        if mode == "insert":
            for token in ("Y", ESC, "x", ":w!\r", "u", ":w!\r", "u", ":w!\r"):
                step(token)
            assert writes[0] != writes[1] and writes[1].replace(b"Y", b"", 1) == TARGET.encode()
            assert writes[2] == TARGET.encode()
            return screens, writes
        if mode.startswith("visual"):
            for token in ("x", ":w!\r", "u", ":w!\r"):
                step(token)
            assert writes[0] != writes[1] and writes[1] == TARGET.encode()
            return screens, writes
        for token in ("i!", ESC, ":w!\r", "u", ":w!\r"):
            step(token)
        prior = TARGET.replace("π", "XXπ") if dirty else TARGET
        assert writes[0].replace(b"!", b"", 1) == prior.encode() and writes[0].count(b"!") == 1
        assert writes[1] == prior.encode()
        if dirty:
            marker = "🌊" if name.endswith("utf-16") else "雪"
            expected = prior.replace(marker, "!" + marker)
            assert writes[0] == expected.encode(), (name, writes[0])
        for token in (["\x17w", "\x17w"] if split else ["\x0f", "\t"]):
            step(token)
    return screens, writes


# The wave takes two cells. Rust removes the fourth column of the
# rectangle too, although it paints the "g" as ordinary text (#550).
BLOCK_END = {
    "visual_block-current": (1, 7, "g"),
    "visual_block-horizontal": (13, 7, "g"),
    "visual_block-vertical": (1, 55, "g"),
}


def check_highlight(name, old, new, writes):
    assert old[:3] == new[:3]
    expected = BLOCK_END[name]
    changes = [(a, b) for a, b in zip(old[3], new[3], strict=True) if a != b]
    assert changes == [(expected + PLAIN, expected + SELECTED)], (name, changes)
    assert writes == ["et file\n雪word\n  final line\n".encode(), TARGET.encode()]


def compare(red, names, strict):
    checked = corrected = saved = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-file-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            expected, first = run(red, True, home, name)
            home.rename(home.with_name("original"))
            actual, second = run(BINARY, False, home, name)
            if first != second:
                print(name, "saves", first, second)
                failures += 1
            else:
                saved += len(first)
            for i, (original, current) in enumerate(zip(expected, actual, strict=True)):
                if name in BLOCK_END and i == 1 and not strict:
                    check_highlight(name, original, current, second)
                    corrected += 1
                    continue
                checked += 1
                if issue := difference(original, current):
                    failures += 1
                    print(name, i, issue)
    print(f"{len(names)} histories, {checked} styled screens, {corrected} checked #550 highlights, "
          f"{saved} exact saves, {failures} differences.")
    return not failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare Rust's unhighlighted cells literally")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
