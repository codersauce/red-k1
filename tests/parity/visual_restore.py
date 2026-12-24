"""Check which Visual range gv restores, then inspect the file and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare, ESC
from vim_block_cells import check_cells

CASES = {}
for ext, source in (("rs", "alpha\n  beta\ngamma\nlast words"),
                    ("py", "# alpha\n#   beta\n# 猫🌊abc\nlast words")):
    for name, keys in (
        ("one", "lvl"), ("down", "lvj"), ("reverse", "j3lvhk"),
        ("wide", "j2lvjl"), ("line", "jVk"), ("block", "\x162jl"),
    ):
        for seed in ("empty", "previous"):
            before = [("G0vl", "VISUAL"), (ESC, "NORMAL"), "gg0"] if seed == "previous" else []
            mode = {"line": "V-LINE", "block": "V-BLOCK"}.get(name, "VISUAL")
            for op in ("gc", "gJ", "J"):
                single = op == "J" and name == "one"
                prefix = [*before, (keys, mode), (op, mode if single else "NORMAL")]
                if single:
                    # A single selected row has nothing to join. The x
                    # must still operate on the original selection.
                    prefix.append(("x", "NORMAL"))
                CASES[f"{ext}-{name}-{op}-{seed}"] = (source, [*prefix, "gv", (ESC, "NORMAL")])


# After the comment prefix comes off, the endpoint now lies on a wide
# character. Verify the delete and both undo steps against independent bytes.
for seed in ("empty", "previous"):
    text, steps = CASES[f"py-block-gc-{seed}"]
    for edit in ("x", "d"):
        CASES[f"py-block-gc-{seed}-{edit}"] = (
            text, [*steps[:-1], edit, ":w!\r", "u"],
            ("a\nta\nabc\nlast words", "alpha\n  beta\n猫🌊abc\nlast words", text),
        )


def visible_block(name, index, old, new):
    if not name.startswith("py-block-gc-") or CASES[name][1][index:index + 1] != ["gv"]:
        return False
    assert check_cells(old, new, (1, 3, 0, 4))
    assert [a[:3] for a, b in zip(old[3], new[3], strict=True) if a != b] == [
        (1, 6, "p"), (1, 7, "h"), (2, 6, "b"), (2, 7, "e")
    ]
    return True


def launch(name):
    return dict(filename="file." + name.split("-", 1)[0], wait_for_edit=True, status_changes=("gg0",))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare the original short highlights too.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, cases=CASES, launch=launch,
            correction=None if args.strict else visible_block, correction_label="wide restored blocks (#550)")
