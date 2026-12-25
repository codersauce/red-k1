"""Stage an inline discussion in a private Agent composer. Record explicit submissions only."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_prompt import CONFIG
from inline_review import prepare
from terminal_test import BINARY, Editor
from terminal_views import rendered

ESC = "\x1b"
CASES = {f"{state}-{route}": (state, route) for state in ("ready", "applied")
         for route in ("empty", "keep", "escape", "replace", "undo", "redo", "click-load", "click-keep", "burst", "burst-draft")}
CASES["wider-empty"] = ("wider", "empty")
CASES["wider-undo"] = ("wider", "undo")


@contextmanager
def session(exe, reference, root, state):
    root.mkdir()
    source = root / "demo.txt"
    original = b"first\nsecond\nthird\n" if state == "wider" else b"red\nsecond\n"
    source.write_bytes(original)
    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    env = dict(HOME=str(root), SHELL="/bin/sh", XDG_CONFIG_HOME=str(root / "config"),
               XDG_STATE_HOME=str(root / "state"), XDG_DATA_HOME=str(root / "data"),
               XDG_CACHE_HOME=str(root / "cache"))
    prepare(root, env)
    (root / "handoff").touch()
    config = CONFIG.replace('"agent", ', "").replace("disable_ai = true", "disable_ai = false")
    config += f'\n[agent]\ncommand={json.dumps(str(root / "codex"))}\nbackend="codex"\n'
    config += f'native_codex=false\nauto_apply_inline_edits={str(state == "applied").lower()}\n'
    (cfg / "config.toml").write_text(config)
    (cfg / "preferences.json").write_text(json.dumps({
        "welcome_completed": True, "last_seen_version": "99.0.0", "copilot_setup_hint_seen": True,
    }))
    ed = Editor(root, [source.name], env, binary=exe, fresh=True)
    try:
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        yield ed
        assert source.read_bytes() == original
    finally:
        ed.close()


def turns(root):
    log = root / "provider.events"
    if not log.exists():
        return []
    records = (json.loads(line) for line in log.read_bytes().split(b"\n")[:-1])
    return [m["params"] for m in records if m.get("method") == "turn/start"]


def run(binary, reference, root, state, route):
    with session(binary, reference, root, state) as ed:
        def send(key, label):
            ed.send(key, frame=False)
            rendered(ed, lambda: label in ed.screen, width=116)

        if route not in ("empty", "burst"):
            send(":AgentOpen\r", "Enter send")
            send("unsent draft", "unsent draft")
            send(ESC, "NORMAL · Enter send")
            send("\x17", "Ctrl-w")
            send("l", "NAV")
        send(" i", "Inline assist")
        instruction = "wider" if state == "wider" else "replace the color line"
        send(instruction + "\r", {"ready": "Result ready", "wider": "Review required",
                                  "applied": "Applied to buffer"}[state])
        assert len(turns(root)) == 1
        # The last line stays in view even when the diff is taller than the pane.
        staged = "> Outcome: applied" if state == "applied" else "> Outcome: ready"
        if route in ("empty", "burst"):
            send("Axyz\r" if route == "burst" else "A", staged)
        else:
            send("Ay\r" if route == "burst-draft" else "A", "Replace unsent Agent draft?")
            assert "Load discussion" in ed.screen and "Keep draft" in ed.screen
            assert "unsent draft" in ed.screen and len(turns(root)) == 1
            if route.startswith("click-"):
                label = "Load discussion" if route == "click-load" else "Keep draft"
                y, x = next((row, text.index(label) + 2) for row, text in ed.lines.items() if label in text)
                ed.send(f"\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m", frame=False)
                rendered(ed, lambda: "Replace unsent" not in ed.screen and
                         (staged if route == "click-load" else "unsent draft") in ed.screen, width=116)
            elif route in ("keep", "escape", "burst-draft"):
                ed.send("\r" if route == "keep" else ESC, frame=False)
                rendered(ed, lambda: "Replace unsent" not in ed.screen and "unsent draft" in ed.screen, width=116)
            else:
                send("y", staged)
                if route in ("undo", "redo"):
                    send("\x1a", "unsent draft")
                    if route == "redo":
                        # Ctrl-R in Insert searches previous prompts.
                        send(ESC, "NORMAL · Enter send")
                        send("\x12", staged)
                        send("i", "INSERT · Enter send")
        keep = route in ("keep", "escape", "undo", "click-keep", "burst-draft")
        assert (staged in ed.screen) != keep, ed.screen
        ed.pump_for(.15)
        assert len(turns(root)) == 1, "opening the composer sent a turn"
        ed.send("\r", frame=False)
        ed.wait(lambda: len(turns(root)) >= 2, timeout=8)
        ed.pump_for(.15)
        inline, conversation = turns(root)
        assert inline["threadId"] == "test" and conversation["threadId"] == "conversation"
        text = conversation["input"][0]["text"]
        if keep:
            assert text == "unsent draft", text
            return text
        assert f"Latest user request:\n{instruction}" in text
        assert f"Location: {root}/demo.txt:1–1" in text
        assert "xyz" not in text
        assert ("> Outcome: applied" if state == "applied" else "> Outcome: ready") in text
        if state == "wider":
            assert "Wider edit proposed" in text and "> -first\n> -second\n> +red\n> +blue" in text
            assert f"> {root}/demo.txt:1–2" in text and "> Reason: Keep both lines together" in text
        assert "unsent draft" not in text
        if state == "ready":
            assert "> -red\n> +Edited" in text
        normalized, n = re.subn(r"(?m)^Red inline history reference: [0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$",
                                "Red inline history reference: <request>", text)
        assert n == 1, text
        return normalized


def confirm(red, size):
    from agent_native import dialog_styles, terminal, wait
    import shutil
    import time

    def setup(root, helper, cfg):
        (root / "handoff").touch()
        shutil.copyfile(Path(__file__).resolve().parents[1] / "agent_fixture.py", helper)
        helper.chmod(0o700)
        with (cfg / "config.toml").open("a") as out:
            out.write("native_codex=false\nauto_apply_inline_edits=false\n")

    def frames(exe, reference):
        with terminal(exe, reference, setup=setup) as (root, view, send, tmux):
            for key, label in [
                (":AgentOpen", ":AgentOpen"), ("Enter", "Enter send"), ("unsent draft", "unsent draft"),
                ("Escape", "NORMAL · Enter send"), ("C-w", "Ctrl-w"), ("l", "NAV"),
                (" i", "Inline assist"), ("replace the color line", "replace the color line"),
                ("Enter", "Result ready"), ("A", "Replace unsent"),
            ]:
                send(key)
                wait(view, label)
            if size != (96, 26):
                send(size)
            result = []
            for key in (None, "Tab", "Left", "Right", "Escape"):
                if key:
                    send(key)
                time.sleep(.18)
                if key == "Escape":
                    wait(view, "unsent draft", absent=("Replace unsent",))
                result.append((*view(), dialog_styles(tmux, "Replace unsent") if key != "Escape" else []))
                assert len(turns(root)) == 1
            return result

    old = frames(red, True)
    new = frames(BINARY, False)
    for index, (a, b) in enumerate(zip(old, new, strict=True)):
        assert a == b, (size, index, a[:2], b[:2])
    print(f"{size} five handoff screens and cursors, four styled dialogs, no conversation turn.")


def compare(red, cases):
    for name in cases:
        with tempfile.TemporaryDirectory(prefix="rktransfer", suffix="xx", dir="/tmp") as folder:
            root = Path(folder).resolve() / "work"
            old = run(red, True, root, *CASES[name])
            root.rename(root.with_name("reference"))
            new = run(BINARY, False, root, *CASES[name])
            assert old == new, (name, old, new)
    print(f"{len(cases)} matched composer submissions, no early turns and unchanged source files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--dialogs", action="store_true")
    args = parser.parse_args()
    if args.dialogs:
        for size in ((96, 26), (55, 18)):
            confirm(args.red.resolve(), size)
    else:
        compare(args.red.resolve(), args.cases or CASES)
