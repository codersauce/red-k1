"""Confirm where the next source edit goes after a background note disappears."""

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_tools import BINARY, prepare, replies, request, terminal, wait
from agent_tools_test import annotate, annotation, dismiss

ORIGINAL = b"first\nsecond\nthird\n"
CASES = {
    "above": (0, 0, False),
    "below": (2, 2, False),
    "same-row": (1, 3, False),
    "overlap": (2, 2, True),
    "overlap-above": (0, 0, True),
    "unchanged": (1, 0, False),
}


def edit_at(point):
    line, column = point
    start = sum(map(len, ORIGINAL.splitlines(keepends=True)[:line])) + column
    return ORIGINAL[:start] + ORIGINAL[start + 1:]


def run(exe, rust, line, column, overlap):
    records = [annotation(1, "First")]
    if overlap:
        records.append(annotation(1, "Overlap", 2))
    calls = [
        annotate(*records),
        request("open_file", path="demo.txt", line=line, character=column),
        request("get_editor_state"),
        dismiss((0, 0)),
        request("get_editor_state"),
    ]
    with terminal(exe, rust, setup=prepare) as (root, view, send, _):
        path = root / "demo.txt"
        (root / "tool-calls.json").write_text(json.dumps(calls))
        send(" A")
        wait(view, "Agent prompt")
        send("editor tools")
        send("Enter")
        wait(view, "Fixture answer 1.", "Worked for", "Ask a follow-up")
        results = [r["result"]["contentItems"][0]["text"] for r in replies(root)]
        assert len(results) == len(calls)
        assert results[3]["dismissed"] == [results[0]["annotations"][0]["id"]]
        target = (1, 0) if rust else (line, column)
        for state, pos, count in ((results[2], (line, column), len(records)), (results[4], target, int(overlap))):
            assert state["cursor"] == {"line": pos[0], "character": pos[1]}, state
            assert state["annotations"]["visible_count"] == count
            assert state["file"] == "demo.txt" and not state["dirty"]
        assert path.read_bytes() == ORIGINAL
        send("Tab")
        send("q")
        wait(view, f"{target[0] + 1}:{target[1] + 1}", absent=("Ask a follow-up",))
        saved = []
        for key, expected in (("x", edit_at(target)), ("u", ORIGINAL)):
            send(key)
            wait(view, "[+]")
            send(":w")
            send("Enter")
            deadline = time.monotonic() + 6
            while path.read_bytes() != expected:
                if time.monotonic() > deadline:
                    raise AssertionError((key, expected, path.read_bytes()))
                time.sleep(.02)
            saved.append(path.read_bytes())
        return target, saved


def compare(red, names, strict):
    changed = 0
    for name in names:
        a = run(red, True, *CASES[name])
        b = run(BINARY, False, *CASES[name])
        if a != b:
            changed += 1
            print(name, "reference", a[0], a[1][0], "K1", b[0], b[1][0])
    print(f"{len(names)} dismissals, {2 * len(names)} saves per editor, {changed} distinct edit targets.")
    if strict and changed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require the same cursor and saved edit after dismissal.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
