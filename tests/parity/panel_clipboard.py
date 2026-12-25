"""Check panel selections, write timing and delivery feedback on an in-memory v5 clipboard."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_transcript import PLUGIN
from rpc_clipboard import Client
from welcome import BINARY, OFFLINE
from wire import owner


def wait_text(client, text):
    deadline = time.monotonic() + 6
    while text not in "\n".join(client.rows.values()):
        client.exchange({"type": "heartbeat"})
        if time.monotonic() >= deadline:
            raise TimeoutError((text, client.rows))
        time.sleep(.01)


@contextmanager
def panel(exe, rust, root, *, enabled=True, sync=True, compose=False, auto=None, width=42, theme=None):
    cfg = root / ("cfg/red" if rust else "cfg/red-k1")
    state = root / "state"
    env = dict(HOME=str(root), XDG_CONFIG_HOME=str(root / "cfg"), XDG_STATE_HOME=str(state),
               PATH="/usr/bin:/bin", TERM="xterm-256color")
    cfg.mkdir(parents=True)
    (root / "demo.txt").write_text("one\ntwo\n")
    (cfg / "observe.lua").write_text(PLUGIN.replace("width=42", f"width={width}"))
    (cfg / "config.toml").write_text("[plugins]\nobserve=" + json.dumps(str(cfg / "observe.lua")))
    (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"0.17.0"}\n')
    endpoint = cfg / "run" if rust else state / "red-k1/run"
    flags = [f for f in OFFLINE if not f.startswith("clipboard.")] + [
        "key_hints.enabled=false", "clipboard.backend=osc52", "clipboard.enabled=" + str(enabled).lower(),
        "clipboard.sync_on_yank=" + str(sync).lower(), "clipboard.sync_on_paste=false",
    ]
    if auto is not None:
        flags.append("clipboard.copy_on_select=" + str(auto).lower())
    if theme:
        flags.append("theme=" + theme)
    args = [v for flag in flags for v in ("-c", flag)]
    with owner(exe, root, env, "clip", endpoint, *args):
        client = Client(endpoint)
        try:
            client.keys(":PanelCompose\r" if compose else ":PanelOpen\r")
            wait_text(client, "Notes")
            client.keys(":PanelText\r")
            wait_text(client, "π and")
            client.keys(":PanelFocus\r")
            time.sleep(.1)
            client.exchange({"type": "heartbeat"})
            yield client
            assert (root / "demo.txt").read_bytes() == b"one\ntwo\n"
        finally:
            client.close("stop")


def button(client, kind, x, y):
    client.sequence += 1
    event = dict(kind={kind: "Left"}, row=y, column=x, modifiers="")
    client.exchange(dict(type="input", sequence=client.sequence, event=dict(kind="mouse", event=event)))


def run(exe, rust, root, mode, *, manual=False):
    enabled = mode != "disabled"
    sync = mode != "private"
    auto = None if (not manual) or rust else False
    with panel(exe, rust, root, enabled=enabled, sync=sync, compose=mode == "composer", auto=auto) as c:
        count = 0

        def expect(*values):
            nonlocal count
            count += 1
            allowed = list(values) if enabled and sync else []
            assert c.copies == allowed and not c.chunks, (mode, count, c.copies, allowed)

        expect()
        c.keys("vll")
        expect()
        c.keys("y")
        expect("fir")
        c.keys("Vj")
        expect("fir")
        if mode == "composer":
            c.keys("\r")
            expect("fir", "first\nπ and 🌊\n")
            return count, c.copies
        c.keys("y")
        lines = "first\nπ and 🌊\n"
        expect("fir", lines)
        button(c, "Down", 1, 2)
        button(c, "Up", 1, 2)
        expect("fir", lines)
        button(c, "Down", 1, 2)
        button(c, "Drag", 5, 2)
        expect("fir", lines)
        automatic = () if manual else ("first",)
        button(c, "Up", 5, 2)
        expect("fir", lines, *automatic)
        button(c, "Up", 5, 2)
        expect("fir", lines, *automatic)
        c.keys("y")
        expect("fir", lines, *automatic, "first")
        return count, c.copies


def compare(red, manual):
    n = writes = 0
    for mode in ("panel", "composer", "disabled", "private"):
        with tempfile.TemporaryDirectory(prefix="rk-panel-clip-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            expected = run(red, True, root / "reference", mode, manual=manual)
            actual = run(BINARY, False, root / "port", mode, manual=manual)
            assert expected == actual
            n += actual[0]
            writes += len(actual[1])
    print(f"{n} clipboard checkpoints and {writes} writes per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--before-copy-on-select", action="store_true", help="disable automatic copies in K1 for older references")
    args = parser.parse_args()
    compare(args.red.resolve(), args.before_copy_on_select)
