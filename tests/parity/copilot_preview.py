"""Compare styled inline predictions and the actual edit target after Escape."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot import BINARY, FIXTURE, first_launch, snapshot
from copilot_commands import ALT, ESC
from terminal_views import difference, resize_grid

RUST = 'fn main() { let x = "abc"; }\n'
CASES = {
    "plain": ("red", "doc.txt", "text\n", 0, 96),
    "rust": ("red", "main.rs", RUST, 3, 96),
    "light": ("red-light", "main.rs", RUST, 0, 96),
    "custom": ("tokyo-night", "doc.txt", "text\n", 0, 96),
    "custom-light": ("tokyo-night-light", "doc.txt", "text\n", 2, 96),
    "words": ("red", "doc.txt", "word here there verylongword end\ntail\n", 5, 28),
    "wrap": ("red", "doc.txt", "abcdefghijklmnopqrstuvwxyz0123456\ntail\n", 9, 26),
    "prefix": ("red", "doc.txt", "tail\r\nlast\r\n", 0, 60),
    "tab": ("red", "doc.txt", "\t🌿 שלום more 雪\n", 1, 60),
    "spaces": ("red", "doc.txt", "a b c d e f g h i j k l m n\n", 5, 24),
    "python": ("red", "main.py", '    print("hi")\n    x = 123\n', 4, 32),
    "suffix": ("red", "doc.txt", "call()\n", 5, 40),
}


def run(exe, rust, name):
    theme, file, text, point, width = CASES[name]
    mode = name if name in ("prefix", "suffix") else "normal"
    before = text.encode()
    with tempfile.TemporaryDirectory(prefix="rk-preview-") as tmp:
        log = Path(tmp) / "events"
        options = [
            f"theme={theme}.json", "key_hints.enabled=false", "completion.auto_trigger=false",
            "disable_ai=false", "copilot.enabled=true", "copilot.debounce_ms=60000",
            f"copilot.command={json.dumps(sys.executable)}",
            f"copilot.args={json.dumps([str(FIXTURE), str(log), mode])}",
        ]
        with first_launch(exe, rust, name=file, content=text, options=options) as (ed, _):
            path = Path(ed.env["HOME"]) / file
            ed.send("q", frame=False)
            ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
            resize_grid(ed, width, 18)
            keys = (f"{point}l" if point else "") + "i"
            ed.send(keys + ("🌿" if mode == "prefix" else ""), frame=False)
            ed.sees("INSERT")
            if mode == "prefix":
                ed.sees("🌿tail")
            frames = [snapshot(ed)]
            ed.send(ALT, frame=False)
            ed.wait(lambda: log.exists() and '"textDocument/didShowCompletion"' in log.read_text())
            ed.sees({"prefix": "nexttail", "suffix": "call(arg)"}.get(mode, "suggested"))
            frames.append(snapshot(ed))
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
            frames.append(snapshot(ed))
            assert path.read_bytes() == before

            # Compare what x removes as well as the block cursor. A repeated
            # character can hide an off-by-one error in a file-only check.
            saved = []
            expected = [text[:point] + text[point + 1:], text]
            if mode == "prefix":
                expected = [text, "🌿" + text, text]
            for i, contents in enumerate(expected):
                ed.send("x" if i == 0 else "u")
                previous = ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait(lambda: ed.frames > previous and ed.lines.get(ed.rows, "").startswith("✓")
                        and path.read_bytes() == contents.encode())
                saved.append(path.read_bytes())
        calls = [json.loads(row).get("method") for row in log.read_text().splitlines()]
        assert calls.count("textDocument/inlineCompletion") == 1
        assert "workspace/executeCommand" not in calls
        return frames, saved


def compare(red, cases):
    screens = writes = 0
    for case in cases:
        expected, original = run(red, True, case)
        actual, saved = run(BINARY, False, case)
        assert original == saved, case
        writes += len(saved)
        for stage, before, after in zip(("insert", "preview", "escape"), expected, actual, strict=True):
            if issue := difference(before, after):
                raise AssertionError(f"{case} {stage} {issue}")
            screens += 1
    print(f"{len(cases)} inline previews, {screens} styled screens and {writes} saves per editor matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", action="store_true", help="Run the same plain-text case in all bundled themes.")
    args = parser.parse_args()
    if args.themes:
        themes = Path(__file__).resolve().parents[2] / "runtime/themes"
        CASES = {p.name: (p.stem, "doc.txt", "word here\n", 2, 66) for p in sorted(themes.glob("*.json"))}
        assert CASES
    compare(args.red.resolve(), args.cases or CASES)
