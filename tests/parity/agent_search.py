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


RECALL = (
    ("Left", "› " + DRAFT), ("Up", "› " + NEXT), ("Down", "› " + DRAFT),
    ("C-r", "Search prompts:"), ("review", "↳ " + FIRST),
    ("Enter", "› " + FIRST), ("C-z", "› " + DRAFT),
    ("!", "› " + DRAFT[:-1] + "!" + DRAFT[-1]),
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
        assert "› " + DRAFT in "\n".join(lines)
        for key, text in RECALL:
            send(key)
            if key == "Left":
                time.sleep(.12)
            lines, caret = wait(view, text)
            visible = visible_cells(tmux("capture-pane", "-ep", "-t", "prompt:0"), root)
            snapshots.append((lines, caret, visible))
        assert len(messages(root, "thread/start")) == 1
        calls = messages(root, "turn/start")
        assert [entry["input"][0]["text"] for entry in calls] == [FIRST, NEXT]
    return snapshots


DRAFTS = {
    "move": (("/two", "Enter"), "one !two one two"),
    "erase": (("d/two", "Enter"), "!two one two"),
    "cancel": (("?two", "Escape"), "!one two one two"),
    "visual": (("v", "Enter", "Escape"), "!one two one two"),
    "undo": (("d/two", "Enter", "u"), "!one two one two"),
}


def draft(exe, reference, name):
    steps, expected = DRAFTS[name]
    with terminal(exe, reference, setup=setup(False)) as (root, view, send, tmux):
        send(" A")
        wait(view, "What should the agent do?")
        send("one two one two")
        wait(view, "one two one two")
        send("Escape")
        wait(view, "NORMAL ·")
        send("0")
        for key in steps:
            send(key)
            if key == "v":
                wait(view, "VISUAL ·")
            elif key.endswith("two"):
                wait(view, "READ · Enter send" if reference else key + " · Enter find")
        wait(view, "NORMAL ·")
        assert not messages(root, "turn/start")
        # Mark the destination in Insert. Editing and confirming a query
        # must leave this draft available until an explicit submission.
        send("i!")
        lines, caret = wait(view, "INSERT ·", expected)
        visible = visible_cells(tmux("capture-pane", "-ep", "-t", "prompt:0"), root)
        assert not messages(root, "turn/start")
        send("Enter")
        wait(view, "Fixture answer 1.", "Ask a follow-up", absent=("Working…", "Starting agent…"))
        calls = messages(root, "turn/start")
        assert [entry["input"][0]["text"] for entry in calls] == [expected], (name, calls)
        assert len(messages(root, "thread/start")) == 1
        return lines, caret, visible


def compare(red):
    old = run(red, True)
    new = run(BINARY, False)
    for (key, _), a, b in zip(STEPS + RECALL, old, new, strict=True):
        assert a == b, (key, a[:2], b[:2])
    print(f"{len(new)} Agent search screens with visible styles and cursor, two local turns per editor.")
    for name in DRAFTS:
        a = draft(red, True, name)
        b = draft(BINARY, False, name)
        assert a == b, (name, a[:2], b[:2])
    print(f"{len(DRAFTS)} draft screens and exact local requests per editor, none before submission.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    compare(parser.parse_args().red.resolve())
