"""Compare Helix jump history by deleting, saving and undoing the restored ranges."""

import argparse
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from helix_parents import EXPAND, file_options
from terminal_views import difference, saved_grid, send_step
from welcome import BINARY, first_launch


BACK, FORWARD, ESC = "\x0f", "\t", "\x1b"
SWITCH = "\x17w"
WALK = [BACK, FORWARD, BACK]
PALETTE = ":command-palette\r"
SPLIT = [PALETTE, "Open link in split", "\r"]
LINK = [PALETTE, "Follow link", "\r"]
ALT = [PALETTE, "Alternate buffer", "\r"]
SAME = "[first](#first)\n[second](#second)\n\n\n\n## first\n\n\n\n\n## second\n"
CROSS = "[alpha](right.txt:2)\n[beta](right.txt:3)\n[here](#heading)\n[bad](none.md)\n\n# Heading\n"
RIGHT = "right\nside\nlast\n"
PLAIN = "one abc\ntwo def\nthree ghi\nfour jkl\nfive mno\nsix pqr\nseven stu\neight vwx\nnine yz\nten one\neleven two\ntwelve three\n"
RUST = "fn one() {}\nfn two() {}\nfn three() {}\n"


class Case(NamedTuple):
    text: str
    steps: list
    position: str
    erased: str
    target: bool = False
    focus: str = "source"


CASES = {
    "link": Case(SAME, LINK + WALK, "1:1", SAME[1:]),
    "reverse": Case(SAME, ["2l", "v", "2h", ESC] + LINK + WALK, "1:1", SAME[3:]),
    "multi": Case(SAME, ["C"] + LINK + WALK, "2:1", SAME.replace("[", "")),
    "new": Case(SAME, SPLIT + [SWITCH, "j", BACK], "7:1 [2/2]", SAME.replace("first\n\n", "first\n", 1)),
    "reuse": Case(SAME, SPLIT + ["j"] + LINK + [SWITCH] + WALK, "6:1 [2/2]", SAME.replace("## first", "# first")),
    "reorder": Case(SAME, SPLIT + ["j"] + LINK + [SWITCH, "\x17H"] + WALK,
                    "6:1 [1/2]", SAME.replace("## first", "# first")),
    "source": Case(SAME, SPLIT + ["j"] + LINK + ["j", BACK, FORWARD], "3:1 [1/2]",
                   SAME.replace("\n\n\n", "\n\n", 1)),
    "target-focus": Case(SAME, SPLIT + [SWITCH, "j"] + LINK + WALK,
                         "6:1 [2/2]", SAME.replace("## first", "# first"), focus="target"),
    "other": Case(CROSS, LINK + WALK, "1:1", CROSS[1:]),
    "new-file": Case(CROSS, SPLIT + [SWITCH, "j", BACK, FORWARD], "3:1 [2/2]", "right\nside\nast\n", True),
    "new-source": Case(CROSS, ["j"] + SPLIT + [SWITCH, BACK, "k", BACK],
                       "2:1 [2/2]", "right\nide\nlast\n", True),
    "reuse-file": Case(CROSS, SPLIT + ["j"] + LINK + [SWITCH] + WALK,
                       "2:1 [2/2]", "right\nide\nlast\n", True),
    "mixed": Case(CROSS, SPLIT + ["2j"] + LINK + [SWITCH] + WALK,
                  "2:1 [2/2]", "right\nide\nlast\n", True),
    "refused": Case(CROSS, ["3j"] + LINK + ["k", BACK], "3:1", CROSS.replace("[here]", "here]")),
    "unmoved": Case("[again](#)\nline two\n", LINK + ["j", BACK], "2:1", "[again](#)\nine two\n"),
    "column": Case(PLAIN, ["2j", "4g|"] + WALK, "3:1", PLAIN.replace("three", "hree", 1)),
    "numeric": Case(PLAIN, ["3j", ":10\r"] + WALK, "4:1", PLAIN.replace("four", "our")),
    "goto": Case(PLAIN, ["3j", ":goto 12\r"] + WALK, "4:1", PLAIN.replace("four", "our")),
    "missing": Case(PLAIN, ["5j", "g.", "]d", "3j"] + WALK, "9:1", PLAIN.replace("nine", "ine")),
    "alternate": Case(PLAIN, ["4j", ":edit right.txt\r", "j"] + ALT + WALK, "2:1", "right\nide\nlast\n", True),
    "functions": Case(RUST, ["]f", "]f", "l"] + WALK, "2:11", RUST.replace("fn two() {}", "")),
    "two-back": Case(RUST, ["]f", "]f", "l", BACK, BACK], "1:1", RUST[1:]),
    "count": Case(RUST, ["2]f"] + WALK, "1:1", RUST[1:]),
    "repeat": Case(RUST, ["]f", ESC + "[46;3u"] + WALK, "2:11", RUST.replace("fn two() {}", "")),
    "multi-motion": Case(RUST, ["C", "]f"] + WALK, "2:1", RUST.replace("fn ", "n ", 2)),
    "reverse-motion": Case(RUST, ["4l", "v", "2h", ESC, "]f"] + WALK, "1:3", RUST.replace(" on", "", 1)),
    "no-tree": Case(PLAIN, ["j", "]f", "j", BACK], "3:1", PLAIN.replace("three", "hree", 1)),
    "tree-edge": Case(RUST, ["2j", "]f", "k", BACK], "3:1", RUST.replace("fn three", "n three")),
    "expand": Case(RUST, ["4l", EXPAND, BACK], "1:6", RUST.replace("one", "")),
}
for command in ("bn", "bp"):
    CASES[command] = Case(PLAIN, [":e right.txt\r", ":bn\r", "4j", f":{command}\r"] + WALK,
                          "5:1", PLAIN.replace("five", "ive"))


def run(exe, rust, home, name):
    case = CASES[name]
    ext = "rs" if case.text == RUST else "md" if case.text.startswith("[") else "txt"
    source = home / ("doc." + ext)
    other = home / "right.txt"
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false",
               "editing_model=helix", "markdown_conceal=false", "markdown_link_split_focus=" + case.focus]
    frames = []
    with first_launch(exe, rust, name=source.name, content=case.text, options=options,
                      prepare=file_options(ext)["prepare"], home=home, expect_welcome=False) as (ed, _):
        other.write_text(RIGHT)
        ed.sees("NOR")
        path = other if case.target else source
        original = RIGHT if case.target else case.text
        for step in case.steps:
            send_step(ed, step)
            if step == PALETTE:
                ed.wait(lambda: ed.native_cursor is not None)
            elif step in (ESC, "\r") or step.startswith(":"):
                ed.wait(lambda: ed.native_cursor is None and "NOR" in ed.lines[ed.rows - 1])
            settle(ed, .12)
            frames.append(saved_grid(ed, path))
        status = frames[-1][0][-2]
        assert path.name in status and status.endswith(" " + case.position), (name, status, case.position)
        for key, text in (("d", case.erased), ("u", original)):
            ed.send(key, frame=False)
            ed.wait(lambda: "[+]" in ed.lines[ed.rows - 1])
            frames.append(saved_grid(ed, path))
            before, old = ed.frames, path.read_bytes()
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=old)
            ed.saved(path)
            assert path.read_bytes() == text.encode(), (name, path.read_bytes(), text)
            frames.append(saved_grid(ed, path))
        assert source.read_bytes() == case.text.encode() and other.read_bytes() == RIGHT.encode()
        assert not (home / "none.md").exists()
    return frames


def compare(red, names):
    count = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-jump-") as tmp:
            root = Path(tmp).resolve() / "work"
            old = run(red, True, root, name)
            root.rename(root.with_name("first"))
            new = run(BINARY, False, root, name)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                assert not (diff := difference(a, b)), (name, i, diff)
                count += 1
    print(f"{len(names)} Helix jump histories, {count} matching grids and {2 * len(names)} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES)
