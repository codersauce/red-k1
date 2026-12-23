"""Compare real --resume and --import-red inline histories in isolated tmux sessions."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

TESTS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(TESTS / "parity"), str(TESTS)]
from replay import CONFIG
from terminal_test import BINARY, Editor, existing_user
from terminal_views import tmux_rows

EXPORT = [":InlineHistoryExport log.json", "Enter"]
CASES = {
    "answers": [
        " H", "l", "j", "j", "v", "v", "v", "v", "v", "k", "d", "D", "n",
        "w", "/color", "Escape", "q",
    ],
    "edit": [" H", "v", "v", "v", "v", "q", "u", " H", "q"],
    "pin": [" H", "p", " H", "d", "p", " H", "q", "u", " H", "s", " H", "q"],
    "comment": [" H", "q", " x", " H", "p", " v", "Escape", " H", "d", "q", " H", "s"],
}
# Navigation, approval and dismissal go through the actual terminal. A
# newer user transaction must make undo unavailable inside the review.
CASES.update({
    "card": [" v", "Escape", " x", " H", "p", " v", "u", "Escape", " H", "q"],
    "enter": [" H", "Enter", "H", "Enter", "Escape", "u", " H", "Enter", "Escape"],
    "newer": ["A!", "Escape", " H", "Enter", "u", "Escape", "u", " H", "Enter", "Escape", "u", " H", "q"],
    "clear": [" X", " H", "q", " H", "p", "u", " H", "s"],
    "literal": [":w", "Enter", " v", "u", "Escape", ":w", "Enter"],
    "latest": [" v", "u", "Escape", "l", " H", "q", " N", "Escape", "j"],
    "pointer": [
        " v", "\x1b[<0;34;9M\x1b[<0;34;9m", "Escape", " v", "u", "Escape",
        "\x1b[<0;27;26M\x1b[<0;27;26m", "Escape",
    ],
    "shortcuts": [" v", "\x1bOP", "j", "Enter", "Escape", "u"],
    "locations": ["gg", " v", "]", "[", "]", "]", "u", "Escape", " N", "Escape"],
})
DIALOGS = {
    "answers": 16, "edit": 6, "pin": 6, "comment": 5, "card": 2, "enter": 2, "newer": 3,
    "clear": 3, "literal": 0, "latest": 1, "pointer": 0, "shortcuts": 1, "locations": 0,
}
MULTILINE = "red\nλ\nyellow\n"


def snapshot(root):
    # An old result with a replacement and no transaction is not an applied edit.
    path = root / "sample.txt"
    path.write_text("red\n")
    area = dict(start=dict(line=0, character=0), end=dict(line=0, character=3))
    place = dict(file=str(path), range=area, start_char=0, end_char=3)

    def turn(n, prompt, answer, before="red", replacement=None):
        return dict(
            request_id=f"id-{n}", created_at_ms=1760000000000 + n,
            prompt=prompt, answer=answer, before=before,
            original_range=area, location=place, state="completed",
            result=dict(replacement=replacement, comments=[]),
        )

    def conversation(name, turns):
        return dict(id=name, cwd=str(root), file=str(path), turns=turns)

    data = json.loads((TESTS / "schema2.json").read_text())
    data["cwd"] = str(root)
    data["saved_at_ms"] = int(time.time() * 1000)
    data["buffers"][0]["path"] = str(path)
    data["window_layout"]["root"] = data["window_layout"]["root"]["left"]
    data["inline_history"] = {
        "conversations": [
            conversation("archived", [turn(0, "Review the name", "A saved reply", "old", "red")]),
            conversation("answers", [
                turn(1, "Explain this name", "It is a color. Use **red**, *green* or `blue`."),
                turn(2, "Give an example", "### Notes\n\n- A *red* coat.\n\n```rust\nfn main() {}\n```"),
            ]),
        ],
        "sources": {},
    }
    return data


def with_comment(root):
    data = snapshot(root)
    history = data["inline_history"]
    turn = history["conversations"][1]["turns"][1]
    key = hashlib.sha256(b"red").hexdigest()
    history["sources"][key] = "red"
    turn["comment_source_ids"] = [key]
    turn["comment_locations"] = [turn["location"]]
    turn["result"]["comments"] = [dict(start_line=1, end_line=1, message="Consider blue instead")]
    return data


def recorded(root, multiple=False, filename="sample.txt"):
    """Keep the real K1 transaction ID and dirty buffer for Red to undo."""
    provider = root / "fixture"
    shutil.copyfile(TESTS / "agent_fixture.py", provider)
    provider.chmod(0o755)
    (root / filename).write_text(MULTILINE if multiple else "red\n")
    editor = Editor(root, [
        "-c", "disable_ai=false", "-c", "agent.backend=codex", "-c", "inline_context_preview=true",
        "-c", "agent.auto_apply_inline_edits=false",
        "-c", "clipboard.enabled=false", "-c", "lsp.enabled=false",
        "-c", f"agent.command={json.dumps(str(provider))}", filename,
    ])
    try:
        editor.sees("NORMAL")
        editor.send("V2j ichange two lines\x13" if multiple else " ireword this\x13")
        editor.sees("PROPOSED")
        editor.send("a")
        editor.sees("Applied without saving")
        editor.send(":SessionSave inline\r")
        editor.sees("Saved workspace")
        editor.quit()
    finally:
        editor.close()
    snapshot = (root / "state/red-k1/workspace-inline.json").read_text()
    data = json.loads(snapshot)
    turn = data["inline_history"]["conversations"][0]["turns"][0]
    transaction = data["buffers"][0]["undo_history"]["nodes"][0]["transaction"]
    assert turn["transaction_id"] == transaction["id"]
    assert transaction["label"] == "inline assist"
    assert transaction["origin"] == {
        "kind": "agent", "session_id": turn["session_id"], "turn_id": turn["request_id"],
    }
    return data


def visible_cells(raw, root):
    """Keep styles up to the last visible character, including card padding."""
    rows = []
    for text, styles in tmux_rows(raw):
        # Keep display columns intact. The fixture does not use wide glyphs.
        text = text.rstrip().replace(str(root), "#" * len(str(root)))
        assert len(styles) >= len(text)
        cells = []
        for ch, style in zip(text, styles):
            # tmux may reset only the foreground on an unmarked space.
            # Its background and any emphasis are still visible.
            if ch == " " and 4 not in dict(style):
                style = tuple(part for part in style if part[0] != 38)
            cells.append(style)
        if text.startswith("╭ Inline history"):
            assert text.endswith("╮") and all(48 in dict(cell) for cell in cells)
        rows.append((text, cells))
    return rows


def run(exe, reference, name, *, directory="_src_"):
    live = name not in ("answers", "comment")
    multiple = name == "locations"
    # Keep random underscores inside words. Use an explicit pair of real
    # directories below to test a filename that Markdown would shorten.
    with tempfile.TemporaryDirectory(prefix="rkih", suffix="xx", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        filename = "sample.txt"
        if name == "literal":
            filename = f"{directory}/sample.txt"
            (root / directory).mkdir()
            (root / "src").mkdir()
            decoy = root / "src/sample.txt"
            decoy.write_bytes(b"untouched\n")
        env = dict(
            HOME=str(root), XDG_CONFIG_HOME=str(root / "config"),
            XDG_STATE_HOME=str(root / "state"), XDG_DATA_HOME=str(root / "data"),
            XDG_CACHE_HOME=str(root / "cache"), PATH="/usr/bin:/bin", TERM="xterm-256color",
            COLORTERM="truecolor", LC_ALL="en_US.UTF-8", SHELL="/bin/sh",
        )
        config = root / ("config/red" if reference else "config/red-k1")
        folder = config / "sessions/detached-history"
        folder.mkdir(parents=True)
        config.chmod(0o700)
        folder.chmod(0o700)
        (config / "config.toml").write_text(CONFIG)
        existing_user(root)
        (config / "preferences.json").write_text(
            '{"welcome_completed":true,"last_seen_version":"99.0.0"}\n'
        )
        source = folder / "latest.json"
        if live:
            original = recorded(root, multiple, filename)
        else:
            original = with_comment(root) if name == "comment" else snapshot(root)
        source.write_text(json.dumps(original))
        events = (root / "provider.events").read_bytes() if live else None
        source.chmod(0o600)
        command = [exe, "--resume"] if reference else [exe, "--import-red", source]

        def tmux(*args, check=True):
            return subprocess.run(
                [shutil.which("tmux"), "-S", root / "socket", "-f", "/dev/null", *args],
                env=env, cwd=root, capture_output=True, text=True, check=check, timeout=10,
            ).stdout

        def pane():
            return tmux("capture-pane", "-t", "history:0", "-p").replace(str(root), "$PROJECT")

        screens, captures = [], []
        try:
            tmux("new-session", "-d", "-x", "96", "-y", "26", "-s", "history", *command)
            until = time.monotonic() + 10
            while "NORMAL" not in pane():
                if time.monotonic() >= until:
                    raise AssertionError(pane())
                time.sleep(0.05)
            for key in [*CASES[name], *EXPORT]:
                flags = [] if key in ("Escape", "Enter") else ["-l", "--"]
                tmux("send-keys", "-t", "history:0", *flags, key)
                time.sleep(0.15)
                capture = ("capture-pane", "-t", "history:0", "-p", "-e")
                raw = tmux(*capture)
                if name == "answers" and key == "/color":
                    # The filter may have painted only a prefix of the query.
                    until = time.monotonic() + 4
                    while "It is a color." not in raw:
                        if time.monotonic() >= until:
                            raise AssertionError(pane())
                        time.sleep(0.02)
                        raw = tmux(*capture)
                captured = visible_cells(raw, root)
                captures.append(captured)
                screens.append("\n".join(row for row, _ in captured))
                if name == "literal":
                    assert decoy.read_bytes() == b"untouched\n"
                    if len(screens) in (2, 7):
                        expected = b"Edited\n" if len(screens) == 2 else b"red\n"
                        assert (root / filename).read_bytes() == expected, screens[-1]
            report = json.loads((root / "log.json").read_text())
            groups = report["conversations"]
            if live:
                assert any("Applied" in screen for screen in screens)
                assert any("✓ Undone" in screen for screen in screens)
                if name == "pin":
                    assert "[resolved]" in screens[3] and "change summary restored" in screens[4]
                    assert groups[0]["resolved"] is False
                    assert groups[0]["visible_request"] == groups[0]["turns"][0]["request_id"]
                    assert groups[0]["turns"][0]["change_summary"]["hidden"] is False
                target = groups[0]["turns"][0]
                applied = original["inline_history"]["conversations"][0]["turns"][0]
                for key in ("transaction_id", "request_id", "session_id"):
                    assert target[key] == applied[key], key
                assert target["disposition"] == "undone"
                if multiple:
                    assert target["before"] == MULTILINE and target["result"]["replacement"] == "Blue\nλ\ngreen\n"
                    assert [h["start_char"] for h in target["change_summary"]["hunks"]] == [0, 7]
                    assert "Change 2 of 2" in screens[2] and "sample.txt:3" in screens[2]
                    assert "Change 1 of 2" in screens[5] and "sample.txt:1" in screens[5]
                else:
                    assert target["before"] == "red" and target["result"]["replacement"] == "Edited"
                if name == "newer":
                    assert "undo edit" not in screens[3] and screens[3] == screens[4]
                    assert "Edited!" in screens[5] and "undo edit" in screens[8]
                if name in ("latest", "pointer"):
                    assert "Inline changes" in screens[6] and "Undone" in screens[6]
                if name == "shortcuts":
                    assert "Keyboard shortcuts" in screens[1] and "Inline history" in screens[3]
                assert (root / "provider.events").read_bytes() == events
            elif name == "comment":
                assert "Consider blue instead" in screens[1] and "Consider blue instead" not in screens[2]
                assert "showing 1/1 retained annotation(s)" in screens[4]
                assert "You: Give an example" in screens[5]
                assert "Consider blue instead" not in screens[9]
                assert groups[1]["resolved"] is False and groups[1]["visible_request"] == "id-2"
                assert not groups[1]["turns"][1].get("hidden_comments")
            else:
                assert len(groups) == 2 and groups[1]["resolved"] is True
                assert [entry["request_id"] for entry in groups[1]["turns"]] == ["id-1", "id-2"]
                assert "It is a color." in screens[14]
            assert (root / filename).read_bytes() == (MULTILINE.encode() if multiple else b"red\n")
            tmux("send-keys", "-t", "history:0", ":qa!", "Enter")
            time.sleep(0.15)
        finally:
            tmux("kill-session", "-t", "history", check=False)
        assert sum("╭ Inline history" in screen for screen in screens) == DIALOGS[name]
        return captures


def compare(exe, name, strict=False):
    red = run(exe, True, name)
    k1 = run(BINARY, False, name)
    if name == "literal" and not strict:
        # Rust parses the path as emphasis. Check its faulty title and
        # compare with a literal, equal-width name for the corrected view.
        control = run(exe, True, name, directory="xsrcx")
        for step in (2, 3):
            assert any("/src/sample.txt:1" in line for line, _ in red[step])
            assert any("/_src_/sample.txt:1" in line for line, _ in k1[step])
            red[step] = [
                (text.replace("xsrcx/sample.txt", "_src_/sample.txt"), styles)
                for text, styles in control[step]
            ]
        print("Verified two literal path screens and both files before and after undo.")
    for step, (old, new) in enumerate(zip(red, k1, strict=True)):
        for row, ((text, left), (other, right)) in enumerate(zip(old, new, strict=True)):
            assert text == other, (name, step, row, text, other)
            for col, (a, b) in enumerate(zip(left, right, strict=True)):
                assert a == b, (name, step, row, col, text, a, b)
    print(f"{name}: {len(red)} restored screens matched with {DIALOGS[name]} styled history dialogs.")
    return len(red)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Compare the reference's shortened path literally")
    args = parser.parse_args()
    if not shutil.which("tmux"):
        parser.error("Install tmux to compare the two terminal renderers")
    total = sum(compare(args.red.resolve(), name, args.strict) for name in args.cases or CASES)
    print(f"{total} restored inline history screens and conversation exports checked.")
