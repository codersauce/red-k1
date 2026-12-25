"""Use a local Agent fixture and an in-memory clipboard. No desktop clipboard access."""

import argparse
from contextlib import contextmanager
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bracket_themes import CASES as THEMES
from panel_clipboard import BINARY, Client, button, owner, panel, wait_text
from vim_agent_keys import DEFAULTS, ENABLED, messages, prepare


@contextmanager
def local_agent(exe, rust, root, auto=None, sync=True, enabled=True, pending=False):
    cfg = root / ("cfg/red" if rust else "cfg/red-k1")
    cfg.mkdir(parents=True)
    state = root / "state"
    env = dict(
        HOME=str(root), XDG_CONFIG_HOME=str(root / "cfg"), XDG_STATE_HOME=str(state), TERM="xterm-256color"
    )
    prepare(root, env)
    if pending:
        (root / "runtime-policy.json").write_text('{"hold_turn_summary":true}')
    (root / "demo.txt").write_text("one\ntwo\n")
    (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"0.17.0"}\n')
    endpoint = cfg / "run" if rust else state / "red-k1/run"
    flags = [f for f in DEFAULTS if not f.startswith("clipboard.")] + [
        *ENABLED,
        "clipboard.backend=osc52",
        "clipboard.enabled=" + str(enabled).lower(),
        "clipboard.sync_on_yank=" + str(sync).lower(),
        "clipboard.sync_on_paste=false",
    ]
    if auto is not None:
        flags.append("clipboard.copy_on_select=" + str(auto).lower())
    with owner(exe, root, env, "clip", endpoint, *[o for f in flags for o in ("-c", f)]):
        client = Client(endpoint)
        try:
            if pending:
                # Leave room for both the activity summary and elapsed
                # timer while the worker is still clearing its busy row.
                client.exchange(dict(type="resize", columns=96, rows=28))
            client.keys(":Agent\r")
            wait_text(client, "Enter send")
            client.keys("test text\r")
            wait_text(client, "Fixture answer 1.")
            if not pending:
                # The answer appears before the turn summary pushes it down.
                wait_text(client, "Changes · 0 files in Red")
            wait_text(client, "Ask a follow-up")
            client.keys("draft")
            wait_text(client, "› draft")
            yield client
            assert (root / "demo.txt").read_text() == "one\ntwo\n"
        finally:
            client.close("stop")
    assert [v["input"][0]["text"] for v in messages(root, "turn/start")] == ["test text"]


CASES = {
    "agent": {},
    "agent-explicit": {"auto": True},
    "agent-off": {"auto": False},
    "agent-local": {"sync": False},
    "agent-disabled": {"enabled": False},
    "panel": {},
    "compose": {"compose": True},
    "reverse": {},
    "duplicate": {},
    "tiny": {"width": 12},
    "narrow": {"width": 18},
    "opt-out": {"auto": False},
    "private": {"sync": False},
    "disabled": {"enabled": False},
    "failure": {},
    "timeout": {},
}


def notice(client, token):
    return [
        (row, piece["text"], piece["style"])
        for row, spans in client.spans.items()
        for piece in spans
        if token in piece["text"]
    ]


def check(exe, rust, root, name, theme=None):
    agent = name.startswith("agent")
    options = CASES[name]
    automatic = options.get("auto", True)
    sync = options.get("sync", True) and options.get("enabled", True)
    session = local_agent if agent else panel
    if theme:
        options = {**options, "theme": theme + ".json"}
    with session(exe, rust, root, **options) as c:
        if agent:
            y, line = next((y, t) for y, t in c.rows.items() if "Fixture answer 1." in t)
            x = line.index("Fixture")
            start, end = (x, y), (x + 6, y)
            text = "Fixture"
            amount = "7 characters"
        else:
            start, end = (1, 2), (7, 3)
            text = "first\nπ and 🌊"
            amount = "2 lines"
        if name == "reverse":
            start, end = end, start
        button(c, "Down", *start)
        assert c.copies == [] and not notice(c, "Copied")
        button(c, "Drag", *end)
        before = c.cursor
        assert c.copies == [] and not notice(c, "Copied")
        button(c, "Up", *end)
        expected = [text] if automatic and sync else []
        assert c.copies == expected and not c.chunks and before == c.cursor, (name, c.copies, before, c.cursor)
        copied = notice(c, "Copied")
        assert bool(copied) == automatic, (name, copied)
        if automatic:
            assert any("Copied " + amount in line for line in c.rows.values())
        if name == "tiny":
            assert "Copied …" in c.rows[1] and c.rows[19].strip() == "Copied 2 lines"
        if name == "duplicate":
            button(c, "Up", *start)
            assert c.copies == expected and c.cursor == before
        result = None
        if name == "failure":
            c.exchange(dict(type="clipboard_result", message="delivery refused"))
            assert not notice(c, "Copied") and before == c.cursor
            result = notice(c, "delivery refused")
            assert result and result[0][0] == copied[0][0]
        elif name == "timeout":
            offered = time.monotonic()
            while notice(c, "Copied") and time.monotonic() - offered < 6:
                time.sleep(0.05)
                c.exchange({"type": "heartbeat"})
            assert time.monotonic() - offered >= 2.7 and not notice(c, "Copied")
        else:
            c.keys("\r" if name == "compose" else "y")
            if sync:
                expected.append(text)
            assert notice(c, "Copied")
        assert c.copies == expected and not c.chunks, (name, c.copies, expected)
        if agent:
            assert any("draft" in line for line in c.rows.values())
        return copied, result, c.copies


def refreshing(exe, rust, root, stage):
    """Finish a turn at one chosen mouse boundary, with no timing guesses."""
    with local_agent(exe, rust, root, pending=stage != "ready") as c:

        def answer():
            return next((y, t.index("Fixture")) for y, t in c.rows.items() if "Fixture answer 1." in t)

        y, x = answer()
        for event, col in (("Down", x), ("Drag", x + 6), ("Up", x + 6)):
            button(c, event, col, y)
            if event != "Up":
                assert not c.copies and not c.chunks
            if event == stage:
                assert not any("Changes · 0 files" in row for row in c.rows.values())
                (root / "release").touch()
                wait_text(c, "Changes · 0 files in Red")
                assert answer()[0] > y and c.rows[y][x : x + 7] == "Changes", c.rows
        assert any("draft" in line for line in c.rows.values())
        assert not c.chunks
        return c.copies


def after_refresh(exe, rust, root, method, key):
    with local_agent(exe, rust, root, pending=True, auto=method == "automatic") as c:
        row, text = next((y, t) for y, t in c.rows.items() if "Fixture answer 1." in t)
        x = text.index("Fixture")
        button(c, "Down", x, row)
        if method == "keyboard":
            button(c, "Up", x, row)
            c.keys("v6l")
        else:
            button(c, "Drag", x + 6, row)
            button(c, "Up", x + 6, row)
        initial = ["Fixture"] if method == "automatic" else []
        assert c.copies == initial
        (root / "release").touch()
        wait_text(c, "Changes · 0 files in Red")
        assert c.rows[row][x : x + 7] == "Changes" and c.copies == initial
        c.keys(key)
        assert any("draft" in line for line in c.rows.values())
        assert c.copies[:-1] == initial and not c.chunks
        return c.copies[-1]


def compare_refresh(red, strict):
    differences = []
    for stage in ("ready", "Down", "Drag", "Up"):
        with tempfile.TemporaryDirectory(prefix="rk-refresh-", dir="/tmp") as tmp:
            root = Path(tmp)
            old = refreshing(red, True, root / "reference", stage)
            new = refreshing(BINARY, False, root / "port", stage)
            if old != new:
                differences.append((stage, old, new))
            if stage in ("Down", "Drag"):
                assert old == ["Changes"] and not new, (stage, old, new)
            else:
                assert old == new == ["Fixture"], (stage, old, new)
    for method in ("automatic", "manual", "keyboard"):
        for key in ("y", "\r"):
            with tempfile.TemporaryDirectory(prefix="rk-late-", dir="/tmp") as tmp:
                root = Path(tmp)
                old = after_refresh(red, True, root / "reference", method, key)
                new = after_refresh(BINARY, False, root / "port", method, key)
                if old != new:
                    differences.append((method, key, old, new))
                assert old == "Changes" and new == "Fixture", (method, key, old, new)
    if strict and differences:
        raise SystemExit(f"{len(differences)} clipboard differences: {differences}")
    print("4 refresh timings, 2 direct copies, 2 cancelled stale drags and 6 corrected explicit copies.")


def compare(red, names, themes):
    runs = writes = 0
    for theme in themes:
        for name in names:
            with tempfile.TemporaryDirectory(prefix="rk-drag-", dir="/tmp") as tmp:
                p = Path(tmp)
                source = check(red, True, p / "reference", name, theme)
                actual = check(BINARY, False, p / "port", name, theme)
                assert source == actual, (theme, name, source, actual)
                writes += len(actual[-1])
                runs += 1
    print(f"{runs} release histories, {writes} in-memory writes per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument(
        "--themes", action="store_true", help="check success and failure colors in every bundled theme"
    )
    parser.add_argument("--refresh", action="store_true", help="finish an Agent turn during a drag")
    parser.add_argument("--strict", action="store_true", help="require identical clipboard writes on refresh")
    args = parser.parse_args()
    if args.refresh:
        compare_refresh(args.red.resolve(), args.strict)
    elif args.themes:
        compare(args.red.resolve(), ["failure"], THEMES)
    else:
        compare(args.red.resolve(), args.cases or CASES, [None])
