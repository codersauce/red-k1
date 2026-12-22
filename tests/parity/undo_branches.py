"""Compare undo branch selection, traversal, the history picker and saved bytes."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import compare_cases
from vim_objects import ESC, compare

REDO = "\x12"
TREE = ":undotree\r"
BODY = "abc\ndef\n"
FIRST = ["x", "u"]
TWO = [*FIRST, "rZ", "u"]
THREE = [*TWO, "i雪", ESC, "u"]
CASES = {
    "empty": (BODY, ["g-", "g+", "x"], "bc\ndef\n"),
    "leaf": (BODY, ["x", "g-", "g+"], "bc\ndef\n"),
    "one": (BODY, [*FIRST, "g-", "g+", REDO], "bc\ndef\n"),
    "first": (BODY, [*TWO, "g-", REDO], "bc\ndef\n"),
    "last": (BODY, [*TWO, "g-", "g+", REDO], "Zbc\ndef\n"),
    "edge": (BODY, [*TWO, "g-", "g-", REDO, "u", "g+", "g+", REDO], "Zbc\ndef\n"),
    "middle": (BODY, [*THREE, "g-", REDO], "Zbc\ndef\n"),
    "unicode": (BODY, [*THREE, "g-", "g+", REDO], "雪abc\ndef\n"),
    "count": (BODY, [*THREE, "2g-", REDO]),
    "count-next": (BODY, [*THREE, "3g-", "2g+", REDO]),
    "uppercase": (BODY, [*TWO, "g-", "U"], "bc\ndef\n"),
    "after-redo": (BODY, [*TWO, "g-", REDO, "u", "g+", REDO], "Zbc\ndef\n"),
    "tree-empty": (BODY, [TREE, ESC, "x"]),
    "tree-leaf": (BODY, ["x", TREE, ESC]),
    "tree-branch": (BODY, [*THREE, TREE, ESC, "g-", REDO]),
    "tree-fork": (BODY, ["x", "rZ", "u", "rY", "u", TREE, ESC, "u", REDO]),
    "tree-enter": (BODY, [*TWO, TREE, "\r", REDO]),
    "tree-query": (BODY, [*TWO, TREE, "vim", ESC, REDO]),
    "tree-no-match": (BODY, [*TWO, TREE, "zzz", ESC, REDO]),
    "mapped": (BODY, [*TWO, "\x1b[17~", REDO, "u", "\x1b[18~", REDO]),
}
for cmd in ("u", "undo", "redo", "undoprev", "undonext"):
    CASES["colon-" + cmd] = (BODY, ["x", ":" + cmd + "\r"], "bc\ndef\n")


def prepare(root, env):
    for name in ("red", "red-k1"):
        folder = root / "config" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "config.toml").write_text("""[keys.normal]
F6 = "SelectPreviousUndoBranch"
F7 = "SelectNextUndoBranch"
""")


def launch(name):
    return dict(prepare=prepare, welcome=False) if name == "mapped" else {}


def histories(names):
    rows = []
    for name in names:
        if name.startswith(("tree-", "colon-")) or name == "mapped":
            continue
        text, steps, *_ = CASES[name]
        events = {"\x1b": "<Esc>", REDO: "<C-r>"}
        keys = [events.get(c, c) for c in "".join(steps)]
        rows.append(dict(id="branch-" + name, initial=text, keys=keys + ["u", "<C-r>"]))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--oracle", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    names = args.names or CASES
    if args.oracle:
        compare_cases(args.red.resolve(), args.report, histories(names))
    else:
        compare(args.red.resolve(), names, CASES, launch=launch)
