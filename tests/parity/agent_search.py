"""Search a conversation with an unsent draft and an isolated local provider."""

import argparse
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conversation import BINARY, FIRST, NEXT, messages, setup, terminal, wait
from inline_recovery import visible_cells

DRAFT = "draft untouched"
STEPS = (
    ("g", "Tab edit"), ("/", "0/0"), ("answer", "1/2"), ("Enter", "n/N · 1/2"),
    ("n", "n/N · 2/2"), ("?", "0/0"), ("detail", "1/1"), ("Escape", "n/N · 2/2"),
    ("N", "n/N · 1/2"), ("Escape", "Tab edit"),
    ("/", "0/0"), ("review", "1/1"), ("Tab", "Enter send"), ("Tab", "Tab edit"),
    ("?", "0/0"), ("line", "1/1"), ("C-g", "Tab edit"), ("Tab", "Enter send"),
)


def run(exe, reference):
    snapshots = []
    with terminal(exe, reference, setup=setup(False)) as (root, view, send, tmux):
        send(" A")
        wait(view, "What should the agent do?")
        for index, prompt in enumerate((FIRST, NEXT), 1):
            send(prompt)
            wait(view, prompt)
            send("Enter")
            wait(view, f"Fixture answer {index}.", "Ask a follow-up",
                 absent=("Working…", "Starting agent…", "Thinking…", "Writing…"))
        send(DRAFT)
        wait(view, DRAFT)
        send("Tab")
        wait(view, "Tab edit")
        for key, hint in STEPS:
            if key == "C-g":
                tmux("send-keys", "-t", "prompt:0", "C-g")
            else:
                send(key)
            absent = ("n/N ·", "1/1") if hint == "Tab edit" else ()
            lines, caret = wait(view, hint, DRAFT, absent=absent)
            # Cursor-only motions can leave the labels unchanged.
            if key == "g":
                time.sleep(.12)
                lines, caret = view()
            visible = visible_cells(tmux("capture-pane", "-ep", "-t", "prompt:0"), root)
            snapshots.append((lines, caret, visible))
        assert len(messages(root, "thread/start")) == 1
        calls = messages(root, "turn/start")
        assert [entry["input"][0]["text"] for entry in calls] == [FIRST, NEXT]
        assert "› " + DRAFT in "\n".join(lines)
    return snapshots


def compare(red):
    old = run(red, True)
    new = run(BINARY, False)
    for (key, _), a, b in zip(STEPS, old, new, strict=True):
        assert a == b, (key, a[:2], b[:2])
    print(f"{len(new)} Agent search screens with visible styles and cursor, two local turns per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    compare(parser.parse_args().red.resolve())
