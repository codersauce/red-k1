"""Check the Vim Agent shortcuts from a file, including input sent before the UI appears."""

import argparse
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conversation import messages
from git_dashboard import settle
from helix_routes import check_guard
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, OFFLINE, first_launch

ESC = "\x1b"
OPEN = "\x17a"
CLOSE = ESC + "w"
TEXT = "first\nsecond\nthird\n"
FIXTURE = Path(__file__).resolve().parents[1] / "conversation_fixture.py"
OPTIONS = ["key_hints.enabled=false", "formatting.on_save=false", "completion.auto_trigger=false"]
# A repeated disable_ai override can leave the worker inactive.
DEFAULTS = [setting for setting in OFFLINE if not setting.startswith("disable_ai=")]
ENABLED = [*OPTIONS, "disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "agent.native_codex=false"]
TARGETS = {
    "toggle": ("a", "AgentToggle"),
    "new": ("n", "AgentNew"),
    "model": ("m", "AgentModel"),
    "sessions": ("s", "AgentSessions"),
}
CASES = {"open": (OPEN, "open", False), "submit": (ESC + "a", "submit", False)}
for kind, (letter, _) in TARGETS.items():
    for protocol, key in (("esc", ESC + letter), ("csi", f"{ESC}[{ord(letter)};3u")):
        CASES[f"{protocol}-{kind}"] = key, kind, False
        CASES[f"disabled-{protocol}-{kind}"] = key, kind, True
for letter in "acmnsw":
    CASES[f"mapped-{letter}"] = ESC + letter, "mapped", False


def prepare(root, env):
    helper = root / "codex"
    shutil.copyfile(FIXTURE, helper)
    helper.chmod(0o700)
    env["PATH"] = f"{root}:/usr/bin:/bin"
    env["RED_PLUGIN_CATALOG_URL"] = "file:///invalid-catalog"


def run(exe, ref, home, case):
    key, kind, disabled = CASES[case]
    options = [*OPTIONS, "disable_ai=true", "agent.backend=codex", 'agent.command="codex"'] if disabled else ENABLED
    if kind == "mapped":
        options = [*options, f'keys.normal."Alt-{key[-1]}"="MoveRight"']
    with first_launch(exe, ref, name="demo.txt", content=TEXT, home=home, defaults=DEFAULTS,
                      options=options, prepare=prepare) as (ed, _):
        path = home / "demo.txt"
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        frames = []

        def record(*labels, absent=()):
            ed.wait(lambda: all(s in ed.screen for s in labels) and not any(s in ed.screen for s in absent),
                    timeout=8)
            settle(ed, .12)
            assert "1 first" in ed.screen and "[+]" not in ed.screen, (case, ed.screen)
            assert path.read_bytes() == TEXT.encode()
            frames.append((*grid(ed), styled_cells(ed)))

        def editor():
            record("NORMAL", absent=("Agent ·", "Agent model", "Previous sessions"))
            assert ed.cursor == (5, 1)

        editor()
        if kind == "mapped":
            ed.send(key, frame=False)
            record("1:2")
            assert ed.cursor == (6, 1)
            ed.send("h", frame=False)
            ed.wait(lambda: ed.cursor == (5, 1))
            editor()
            assert not (home / "conversation.events").exists()
        elif disabled:
            ed.send(key, frame=False)
            record(TARGETS[kind][1] if ref else "Agent unavailable")
            if not ref:
                ed.send("dd", frame=False)
                settle(ed, .14)
                assert (*grid(ed), styled_cells(ed)) == frames[-1]
            ed.send(ESC, frame=False)
            editor()
            assert not (home / "conversation.events").exists()
        else:
            ed.send(key + "dd", frame=False)
            if kind == "model":
                record("Agent model", "/ dd", "No matches", absent=("Loading models",))
                assert messages(home, "model/list")
                ed.send(ESC, frame=False)
            elif kind == "sessions":
                record("Previous sessions", "⌕ dd", "No matching sessions")
                assert messages(home, "thread/search")[-1]["searchTerm"] == "dd"
                ed.send(ESC, frame=False)
                record("NAV · a edit", absent=("Previous sessions",))
                ed.send("dd", frame=False)
                record("NAV · a edit", absent=("Previous sessions",))
                ed.send(CLOSE, frame=False)
            else:
                record("› dd", "Enter send", absent=("Starting agent",))
                # The UI can accept a draft before the worker is initialized.
                ed.wait(lambda: bool(messages(home, "initialize")), timeout=8)
                if kind == "open":
                    ed.send("\x17l", frame=False)
                    record("NAV · a edit", "dd")
                    ed.send(ESC + "a", frame=False)
                    editor()
                    ed.send(ESC + "a", frame=False)
                    record("› dd", "Enter send")
                if kind == "submit":
                    assert not messages(home, "turn/start")
                    ed.send("\r", frame=False)
                    record("Fixture answer 1.", "Ask a follow-up", "Worked for",
                           absent=("agent working", "Writing…", "Thinking…"))
                    ed.send("draft 雪", frame=False)
                    record("› draft 雪")
                    ed.send("\x17l", frame=False)
                    record("NAV · a edit", "draft 雪")
                    ed.send(ESC + "c", frame=False)
                    record("Conversation view cle", "draft 雪", absent=("Fixture answer",))
                    ed.send(CLOSE, frame=False)
                    editor()
                    ed.send(OPEN, frame=False)
                    record("› draft 雪", absent=("Fixture answer",))
                ed.send(CLOSE, frame=False)
            editor()
            turns = [event["input"][0]["text"] for event in messages(home, "turn/start")]
            assert turns == (["dd"] if kind == "submit" else []), (case, turns)
            assert len(messages(home, "initialize")) == 1
            assert not messages(home, "thread/settings/update")

        # The first real file command after closing the prompt edits the
        # displayed character. Undo must not uncover a hidden deletion.
        for edit, body in (("x", TEXT[1:]), ("u", TEXT)):
            before = ed.frames
            old = path.read_bytes()
            ed.send(edit + ":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=old)
            ed.saved(path)
            settle(ed, .12)
            assert path.read_bytes() == body.encode(), (case, path.read_bytes())
            frames.append(saved_grid(ed, path))
        return frames


def compare(red, names, strict):
    shared = guarded = failed = 0
    for case in names:
        with tempfile.TemporaryDirectory(prefix="rk-agent-key-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "project"
            old = run(red, True, home, case)
            home.rename(home.with_name("previous"))
            new = run(BINARY, False, home, case)
        _, kind, disabled = CASES[case]
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if disabled and i in (1, 2) and not strict:
                if i == 1:
                    check_guard(TARGETS[kind][1], a, b)
                else:
                    assert a == old[1] and b == new[0]
                guarded += 1
            elif a == b:
                shared += 1
            else:
                print(case, i, difference(a, b))
                failed += 1
    print(f"{len(names)} Agent keyboard histories, {shared} direct grids, {guarded} separate warnings, "
          f"{2 * len(names)} saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
