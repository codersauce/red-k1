"""Exercise LSP failure details, retention and dismissal through the terminal."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from definition_history import OPTIONS, TEXT
from helix_language import SERVER, requests, settle
from messages import snapshot
from terminal_views import difference
from welcome import BINARY, first_launch

CASES = {
    "repeat": "reject",
    "again": "reject",
    "tools": "reject",
    "light": "reject-data",
    "details": "reject-data",
    "cargo": "reject-cargo",
    "cancel": "reject-cancel",
    "loading": "reject-loading",
}


def trial(exe, reference, name, root):
    start = datetime.now()
    flags = [*OPTIONS, f"lsp.servers.rust.args={json.dumps([str(SERVER), CASES[name]])}"]
    if name == "light":
        flags.append("theme=red-light.json")
    retained = name not in ("cancel", "loading")
    count = {"repeat": 3, "again": 2}.get(name, 1)
    frames = []
    env = {"RED_PLUGIN_CATALOG_URL": "file:///invalid-catalog"}
    with first_launch(exe, reference, name="trial.rs", options=flags, home=root,
                      content=TEXT, extra_env=env) as (ed, _):
        def settings():
            return {file: file.read_bytes() for file in (root / "config").rglob("*.toml")}

        original = settings()
        def capture():
            settle(ed, .12)
            frames.append(snapshot(ed, start))

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait((root / "opened").exists)
        for i in range(count):
            ed.send("gd", frame=False)
            ed.wait(lambda: len(requests(root)) == i + 1)
            ed.wait((root / "sent").exists)
            if retained:
                unseen = i + 1 if name == "again" else 1
                ed.sees(f"[{unseen} missed · :messages]")
                ed.sees("× rust: Go to definition failed")
            elif name == "loading":
                ed.sees("rust is loading the workspace. Retry shortly.")
            capture()
            if name == "cancel":
                assert not ed.lines.get(ed.rows, "")
            if name == "cargo":
                assert "Check Cargo on the server PATH" in ed.lines[ed.rows]
            if name == "again" and i == 0:
                ed.wait(lambda: ed.lines.get(ed.rows, "").strip() == "[1 missed · :messages]", timeout=9)
                capture()

        ed.send(":messages\r", frame=False)
        size = 2 if name == "again" else int(retained)
        ed.sees(f"Messages · all · {int(retained)} active · {size} retained")
        if retained:
            ed.sees("Request: textDocument/definition")
            ed.sees("Code: -32603")
            ed.sees("trial.rs")
        if name == "repeat":
            ed.sees("3 occurrences")
        if name in ("light", "details"):
            ed.sees('Data: {"cause":"lost"}')
            ed.sees("λ failed")
        capture()
        if name == "tools":
            ed.sees("i language tools")
            ed.send("i", frame=False)
            ed.sees("rust · lsp")
            ed.sees("Enter for versions and actions")
            capture()
        ed.send("\x1b", frame=False)
        ed.sees("NORMAL")
        capture()
        assert settings() == original
        calls = requests(root)
        assert [method for method, _ in calls] == ["textDocument/definition"] * count
        assert (root / "trial.rs").read_text() == TEXT and "[+]" not in ed.screen
        return frames, calls


def compare(red, cases):
    screens = sent = 0
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-m-") as t:
            root = Path(t).resolve() / "h"
            original, first = trial(red, True, name, root)
            root.rename(root.with_name("old"))
            current, second = trial(BINARY, False, name, root)
        assert first == second, (name, first, second)
        sent += len(first)
        for i, (a, b) in enumerate(zip(original, current, strict=True)):
            assert not (diff := difference(a, b)), (name, i, diff)
            screens += 1
    print(f"{len(cases)} definition error histories, {screens} styled screens, {sent} matching requests.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
