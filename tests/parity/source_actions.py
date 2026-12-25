"""Replay the portable inputs and assertions from Rust's editing and movement tests."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import check_visual_end, compare_cases


INPUTS = Path(__file__).with_suffix(".json")


def cases():
    for source, examples in json.loads(INPUTS.read_bytes()).items():
        path, function = source.split(":")
        prefix = Path(path).stem + "-" + function.replace("_", "-")
        for number, case in enumerate(examples, 1):
            name = prefix if len(examples) == 1 else f"{prefix}-{number}"
            if not case["checks"]:
                raise ValueError(f"No source assertions in {name}")
            yield dict(id=name, **case)


def visible_target(name, step, key, gaps):
    visual = "editing-visual-multiline-and-block-replace-and-case-changes-preserve-line-breaks"
    if (name, step, key) == (visual + "-2", 4, "X") or (name, step, key) == (visual + "-3", 3, "U"):
        return check_visual_end(gaps, "alpha\nbeta\n")

    # The Insert command acts before the final character. Both examples
    # then move right once and split at the end of the Python line.
    column = {
        "editing-python-ignores-colons-in-comments-and-strings-1": 21,
        "editing-python-ignores-colons-in-comments-and-strings-2": 18,
    }.get(name)
    if column is not None and step == 2:
        assert key == {"action": "MoveToLineEnd"}
        assert gaps == [{"path": ("caret", 0), "red": column + 1, "k1": column}], (name, gaps)
        return True

    # After deleting "beta", the reference records a cursor over the
    # invisible CR. Check all three positions and the Vim undo endpoint.
    typed = name == "editing-delete-word-at-line-end-preserves-the-line-break-5"
    bound = name == "editing-delete-word-action-preserves-line-breaks-and-deletes-through-eof-3"
    if (typed and step == 3) or (bound and step == 2):
        assert key == ("w" if typed else {"action": "DeleteWord"})
        paths = {("state", "x"), ("session", "buffers", 0, "cursor_x"),
                 ("session", "window_layout", "root", "cx")}
        if typed:
            paths.add(("session", "buffers", 0, "undo_history", "nodes", 0,
                       "transaction", "after_cursor", "x"))
        assert {p["path"]: (p["red"], p["k1"]) for p in gaps} == {
            path: (6, 5) for path in paths
        }, (name, gaps)
        return True
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="Compare original cursor positions and Visual marks too.")
    args = parser.parse_args()
    compare_cases(args.oracle.resolve(), args.report, list(cases()),
                  correction=None if args.strict else visible_target)
