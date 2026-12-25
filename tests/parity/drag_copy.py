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
def local_agent(exe, rust, root, auto=None, sync=True, enabled=True):
    cfg = root / ("cfg/red" if rust else "cfg/red-k1")
    cfg.mkdir(parents=True)
    state = root / "state"
    env = dict(
        HOME=str(root), XDG_CONFIG_HOME=str(root / "cfg"), XDG_STATE_HOME=str(state), TERM="xterm-256color"
    )
    prepare(root, env)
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
            client.keys(":Agent\r")
            wait_text(client, "Enter send")
            client.keys("test text\r")
            wait_text(client, "Fixture answer 1.")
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
    args = parser.parse_args()
    if args.themes:
        compare(args.red.resolve(), ["failure"], THEMES)
    else:
        compare(args.red.resolve(), args.cases or CASES, [None])
