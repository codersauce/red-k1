"""Compare disabled inline prompts, saved files and isolated session history."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from inline_prompt import prepare
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

ESC = "\x1b"
TEXT = "untouched\nsecond\nthird\n"
REASON = "agent support is disabled by `disable_ai = true`"
STEPS = {
    "direct": (" i", "dd", "\r", ESC, "j", "k"),
    "burst": (" idd\r", "x", "q"),
    "delete-draft": (" idd", ESC, "d"),
    "saved-draft": (" irewrite", ESC, "s"),
    "detail": (" idd\r", "v", ESC, "A", ESC),
    "retry": (" idd\r", "r", "try again", "\r", ESC),
    "cancel-retry": (" idd\r", "\r", ESC),
    "small": ((38, 15), " idd\r", ESC),
    "long": (" i" + ("猫abc " * 19).rstrip(), "\r", "q"),
    "multiple": (" idd\r", ESC, "j", " iy\r", ESC),
    "help": (" idd\r", ESC + "OP", ESC, "q"),
    "private": (" idd\r", ESC),
}
CASES = {
    f"{mode}-{case}": (mode, case, steps)
    for mode in ("vim", "helix") for case, steps in STEPS.items()
}


def wrapped_prompt(ed):
    # This fixture wraps inside a word. Only the padding at the right
    # edge of each dialog row is absent from the actual draft.
    rows = (line.lstrip() for line in ed.screen.splitlines())
    return "".join(row[3:-1].rstrip() for row in rows if row.startswith(("│> ", "││ ")))


def trial(exe, reference, root, mode, case, steps):
    opts = [f"editing_model={mode}", "agent.backend=codex", 'agent.command="codex"',
            "formatting.on_save=false", "disable_ai=true"]
    if case == "private":
        opts.append("persist_inline_history=false")
    source = root / "demo.txt"
    frames = []
    with first_launch(exe, reference, options=opts, prepare=prepare, content=TEXT, home=root) as (ed, cfg):
        ed.send("q", frame=False)
        ed.sees("NOR")
        # A real edit before the prompt verifies that even a failed
        # submission leaves the previous undo entry intact.
        ed.send("iZ" + ESC, frame=False)
        ed.wait(lambda: "Zuntouched" in ed.screen and " NOR" in ed.lines.get(ed.rows - 1, ""))
        for step in steps:
            if isinstance(step, tuple):
                resize_grid(ed, *step)
            else:
                ed.send(step, frame=False)
                if step.endswith("\r") and not (case == "cancel-retry" and step == "\r"):
                    ed.sees("Inline assist failed")
            settle(ed, 0.14)
            if case == "long" and step == steps[0]:
                # A single terminal write can still generate many frames.
                ed.wait(lambda: wrapped_prompt(ed) == step.removeprefix(" i"))
            frames.append((*grid(ed), styled_cells(ed)))
            assert source.read_bytes() == TEXT.encode()
            assert not (root / "unexpected").exists()
        assert "Inline assist failed" not in ed.screen
        if ed.cols != 96:
            resize_grid(ed, 96, 26)
        for cmd, expected in ((":w!\r", "Z" + TEXT), ("u:w!\r", TEXT)):
            previous = source.read_bytes()
            before = ed.frames
            ed.send(cmd, frame=False)
            ed.wait_for_write(source, after=before, previous=previous)
            ed.saved(source)
            assert source.read_bytes() == expected.encode(), (mode, case, source.read_bytes())

    assert not (root / "unexpected").exists()
    state = cfg if reference else root / "state/red-k1"
    latest, = (state / "sessions").glob("detached-*/latest.json")
    history = json.loads(latest.read_bytes()).get("inline_history") or {}
    groups = history.get("conversations", [])
    results = []
    for group in groups:
        assert group["file"] == str(source)
        turns = []
        for item in group["turns"]:
            assert item["state"] == "failed" and item["error"] == REASON
            assert not item.get("session_id") and not item.get("transaction_id") and not item.get("result")
            turns.append((item["prompt"], item["before"], item["original_range"]))
        results.append(turns)
    count = 0 if case in ("private", "delete-draft", "saved-draft") else 2 if case in ("retry", "multiple") else 1
    assert sum(map(len, results)) == count, (mode, case, results)
    return frames, results


def compare(red, names):
    total = failed = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-local-") as temp:
            root = Path(temp).resolve() / "trial"
            old, saved = trial(red, True, root, *CASES[name])
            root.rename(root.with_name("reference"))
            new, actual = trial(BINARY, False, root, *CASES[name])
            assert saved == actual, (name, saved, actual)
            for step, (a, b) in enumerate(zip(old, new, strict=True)):
                total += 1
                if a != b:
                    failed += 1
                    print(name, step, difference(a, b))
    print(f"{total-failed}/{total} disabled inline screens, {len(names)} histories, "
          f"{len(names)*2} exact saves and no provider starts.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
