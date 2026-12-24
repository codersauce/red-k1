"""Delay a real definition reply while a Vim macro or a mapped action sequence is running."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import SERVER, requests, settle
from lua_host import frame
from terminal_views import difference
from welcome import BINARY, first_launch

TEXT = "zero\n  bar();\nlast\n"
SOURCE_REMOVED = TEXT.removeprefix("zero\n")
TARGET_REMOVED = TEXT.replace("  bar();\n", "")
CASES = {
    "binding": ("Q", "hold"),
    "macro": ("@a", "hold"),
    "nested": ("@b", "hold"),
    "empty-binding": ("Q", "empty"),
    "empty-macro": ("@a", "empty"),
    "null-result": ("Q", "missing-result"),
    "rejected": ("@a", "reject"),
    "moved": ("gd", "hold"),
    "round-trip": ("gd", "hold"),
    "unavailable-forward": ("gd", "hold"),
    "back-empty": ("gd", "hold-empty"),
    "back-error": ("gd", "hold-error"),
    "back-interrupted": ("gd", "hold"),
}
HISTORY = {
    "round-trip": "\x1b[20~",  # F9, back and forward
    "unavailable-forward": "\x1b[19~",  # F8, forward only
    "back-empty": "\x1b[18~",  # F7, back only
    "back-error": "\x1b[18~",
    "back-interrupted": "\x1b[18~",
}
GUARDS = ("line-end", "other-file", "deleted-file", "invalid-file-position", "invalid-line",
          "cancel", "moved-back", "changed", "linked")


def trial(exe, reference, name, root):
    key, behavior = CASES.get(name, ("Q", "hold" if name in ("cancel", "moved-back", "changed") else name))
    flags = ["key_hints.enabled=false", "lsp.enabled=true", "formatting.on_save=false",
             "completion.auto_trigger=false", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
             f"lsp.servers.rust.args={json.dumps([str(SERVER), behavior])}",
             'keys.normal.Q=["GoToDefinition","DeleteCurrentLine"]',
             'keys.normal.F7=["JumpBack","DeleteCurrentLine"]',
             'keys.normal.F8=["JumpForward","DeleteCurrentLine"]',
             'keys.normal.F9=["JumpBack","JumpForward","DeleteCurrentLine"]']
    original = root / "trial.rs"
    other = root / "other.rs"
    with first_launch(exe, reference, name=original.name, home=root, content=TEXT, options=flags) as (ed, _):
        other.write_text("👋second\n")
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait((root / "opened").exists)
        if key.startswith("@"):
            ed.send(":register a gddd\r", frame=False)
            ed.sees("NORMAL")
            settle(ed, .12)
        if key == "@b":
            ed.send(":register b @a\r", frame=False)
            settle(ed, .12)
        settle(ed)
        start = frame(ed)

        ed.send(key, frame=False)
        ed.wait(lambda: bool(requests(root)))
        if behavior in ("hold", "hold-empty", "hold-error"):
            ed.wait((root / "blocked").exists)
            # The definition was requested directly. Only the later jumps
            # and delete are mapped, and they must wait for the new list.
            if name in HISTORY:
                ed.send(HISTORY[name], frame=False)
                settle(ed, .12)
            if reference and (key != "gd" or name in HISTORY):
                ed.wait(lambda: "zero" not in ed.lines[1])
            else:
                assert "zero" in ed.lines[1] and "[+]" not in ed.screen, name
            assert original.read_bytes() == TEXT.encode()
            if name in ("moved", "moved-back"):
                ed.send("l", frame=False)
                ed.sees("1:2")
                if name == "moved-back":
                    ed.send("h", frame=False)
                    ed.sees("1:1")
            elif name in ("cancel", "back-interrupted"):
                ed.send("\x1b", frame=False)
                settle(ed, .16)
            elif name == "changed":
                ed.send("iX\x1b", frame=False)
                ed.wait(lambda: "Xzero" in ed.lines[1] and "NORMAL" in ed.screen)
            (root / "release").touch()
        ed.wait((root / "sent").exists)
        expected = TEXT
        if name == "moved":
            ed.sees("2:3" if reference else "Ignored stale language server reply")
            ed.send("x", frame=False)
            expected = TEXT.replace("bar", "ar") if reference else TEXT.replace("zero", "zro")
        elif reference:
            expected = SOURCE_REMOVED
        elif name == "changed":
            expected = "X" + TEXT
        elif name in ("binding", "macro", "nested", "linked", "round-trip"):
            expected = TARGET_REMOVED
        elif name == "unavailable-forward":
            ed.sees("at end of jump list")
        elif name in ("other-file", "line-end"):
            ed.sees("Playback stopped")
        elif name in ("invalid-file-position", "invalid-line"):
            ed.sees("Invalid definition position")
        elif name in ("empty-binding", "empty-macro", "null-result", "back-empty"):
            ed.sees("No definition found")
        elif name in ("rejected", "back-error"):
            ed.sees("fixture rejected request")
        if expected != TEXT:
            ed.wait(lambda: "[+]" in ed.screen and all(
                ed.lines.get(i, "").endswith(f"{i} {line}") for i, line in enumerate(expected.splitlines(), 1)
            ))
        settle(ed, .25)
        ready = frame(ed)
        assert original.read_bytes() == TEXT.encode() and other.read_text() == "👋second\n", name
        assert not (root / "missing.rs").exists()
        assert [m for m, _ in requests(root)] == ["textDocument/definition"]
        assert requests(root)[0][1]["position"] == {"line": 0, "character": 0}
        if name in ("cancel", "moved-back", "changed", "deleted-file", "invalid-file-position", "invalid-line") or (
            name == "back-interrupted" and not reference
        ):
            assert ed.cursor == (5, 1) and "trial.rs" in ed.screen, (name, ed.cursor, ed.screen)
        if name == "other-file":
            assert "other.rs" in ed.screen and "second" in ed.screen and "[+]" not in ed.screen
            ed.send("\x0f", frame=False)
            ed.sees("trial.rs")
        if expected == TEXT:
            assert "[+]" not in ed.screen and "zero" in ed.lines[1], name

        def save(body):
            before = ed.frames
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.frames > before and ed.lines.get(ed.rows, "").startswith("✓ "))
            badge = "[1 missed · :messages]" if name in ("rejected", "back-error") else ""
            ed.saved(original, badge=badge)
            assert original.read_bytes() == body.encode(), (name, original.read_bytes(), body)

        save(expected)
        if expected != TEXT:
            ed.send("u", frame=False)
            ed.wait(lambda: all(ed.lines.get(i, "").endswith(f"{i} {line}")
                                for i, line in enumerate(TEXT.splitlines(), 1)))
            save(TEXT)
        assert other.read_text() == "👋second\n"
        return start, ready, expected, 1 + int(expected != TEXT)


def compare(red, cases, strict):
    old_writes = new_writes = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-gd-", dir="/tmp") as folder:
            root = Path(folder).resolve() / "home"
            before, old, saved, count = trial(red, True, case, root)
            old_writes += count
            root.rename(root.with_name("previous"))
            current, new, written, count = trial(BINARY, False, case, root)
            new_writes += count
            assert not (diff := difference(before, current)), (case, diff)
            assert written != saved, case
            if strict:
                assert old == new and saved == written, (case, saved, written)
    print(f"{len(cases)} matching starts and independently checked definition targets, "
          f"{old_writes} reference saves, {new_writes} K1 saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
