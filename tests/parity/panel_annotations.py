"""Follow a real editor-issued annotation URL inside a local fixture reply."""

import argparse
import json
from pathlib import Path
import sys
import time
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_tools import BINARY, prepare, replies, request, terminal, wait
from agent_tools_test import annotate, annotation, dismiss

CASES = {
    "here": ("demo.txt", False),
    "elsewhere": ("dir/notes.txt", False),
    "expired": ("demo.txt", True),
    "expired-other": ("dir/notes.txt", True),
}


def trial(exe, rust, path, expired, *, return_after=False):
    calls = [
        annotate(annotation(1, "Panel note"), path=path),
        request("open_file", path=path, line=1, character=0),
        request("get_editor_state"),
        request("open_file", path="demo.txt", line=0, character=0),
    ]
    if expired:
        # On the independent reference run, move to the first line
        # after dismissal instead of letting dismissal move it back.
        calls.insert(3 if return_after else 4, dismiss((0, 0)))
        calls.append(request("get_editor_state"))
    with terminal(exe, rust, setup=prepare) as (root, view, send, _):
        target = root / path
        original = target.read_bytes()
        (root / "tool-calls.json").write_text(json.dumps(calls))
        send(" A")
        wait(view, "Agent prompt")
        send("link annotation")
        send("Enter")
        wait(view, "Open note", "Worked for", "Ask a follow-up")
        results = [r["result"]["contentItems"][0]["text"] for r in replies(root)]
        assert len(results) == len(calls)
        item = results[0]["annotations"][0]
        current = results[2]["annotations"]["current"]
        assert UUID(item["id"]).version == 4 and item["href"] == "red://annotation/" + item["id"]
        assert current["id"] == item["id"] and current["message"] == "Panel note"
        turn = current["turn_id"]
        assert UUID(turn).version == 4 and item["id"] != turn
        if expired:
            assert results[3 if return_after else 4]["dismissed"] == [item["id"]]
            cursor = results[-1]["cursor"]
            expected = int(rust and path == "demo.txt" and not return_after)
            assert cursor == {"line": expected, "character": 0}, (path, cursor)
        frames = []
        for step in ("Tab", "G", "[l", "Enter", (126, 30), (96, 26), "Escape"):
            send(step)
            time.sleep(.18)
            lines, caret = view()
            if step == "Enter" and expired:
                assert "Annotation is no longer available" in "\n".join(lines)
                assert "demo.txt" in lines[-2]
            if not expired and (step == "Enter" or isinstance(step, tuple)):
                text = "\n".join(lines)
                assert "Inline comment" in text and "Panel note" in text and turn in text
                assert Path(path).name in lines[-2] and caret == "hidden"
                border = next(line.index("│") for line in lines if "Open note" in line)
                assert next(line.index("╭ Inline comment") for line in lines if "╭ Inline comment" in line) > border
            frames.append(([row.replace(turn, "$TURN") for row in lines], caret))
        assert target.read_bytes() == original
        return frames


def compare(red, names, strict):
    count = controls = different = 0
    for name in names:
        expected = trial(red, True, *CASES[name])
        actual = trial(BINARY, False, *CASES[name])
        baseline = expected
        if name == "expired":
            baseline = trial(red, True, *CASES[name], return_after=True)
            controls += len(baseline)
            different += sum(a != b for a, b in zip(expected, actual, strict=True))
        for i, (a, b) in enumerate(zip(baseline, actual, strict=True)):
            if a != b:
                mismatches = [(y, left, right) for y, (left, right) in enumerate(zip(a[0], b[0])) if left != right]
                raise AssertionError((name, i, a[1], b[1], mismatches[:2]))
            count += 1
    print(f"{len(names)} annotation links, {count - controls} direct and {controls} control views and cursors, "
          f"{different} raw differences.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require raw dismissed-note positions too.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
