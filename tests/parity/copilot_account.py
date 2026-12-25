"""Compare device authorization with synthetic codes in private PTYs."""

import argparse
import base64
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot import BINARY, FIXTURE
from terminal_test import Editor
from welcome import OFFLINE

CASES = {"off": 0, "small": 4, "terminal": 65536}
FIRST, NEXT = "FAKE-1234", "NEXT-5678"
SPIN = re.compile("[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏]")


def run(exe, reference, case, *, echo=False):
    limit = CASES[case]
    enabled = limit > 0
    available = limit >= len(FIRST)
    with tempfile.TemporaryDirectory(prefix="rk-login-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        (root / "empty").mkdir()
        source = root / "demo.txt"
        source.write_text("unchanged\n")
        events = root / "events"
        args = ["-B", str(FIXTURE), str(events), "echo" if echo else "retry"]
        flags = [*OFFLINE, "disable_ai=false", "copilot.enabled=true",
                 f"copilot.command={json.dumps(sys.executable)}", f"copilot.args={json.dumps(args)}",
                 f"clipboard.enabled={str(enabled).lower()}", "clipboard.backend=osc52",
                 f"clipboard.max_bytes={limit or 65536}"]
        ed = Editor(root, [*[k for f in flags for k in ("-c", f)], source.name], fresh=True, binary=exe,
                    env={"PATH": str(root / "empty")})
        writes, phases = [], []

        def records():
            if not events.exists():
                return []
            return [json.loads(line) for line in events.read_text().split("\n")[:-1]]

        def view(phase, *, contains=(), absent=(), sent=None):
            # A direct terminal can patch the middle of a row. A full
            # redraw gives us the whole prompt and the active button.
            ed.pump_for(.48)
            count = ed.frames
            ed.resize(96, 27 if ed.rows == 26 else 26)
            ed.wait(lambda: ed.frames > count and " NORMAL " in ed.lines.get(ed.rows - 1, ""))
            ed.pump_for(.09)
            visible = " ".join(ed.screen.replace("│", " ").split())
            for text in contains:
                assert text in visible, (case, phase, text, visible)
            for text in absent:
                assert text not in visible, (case, phase, text, visible)
            data = ed.raw
            ed.raw = b""
            payloads = re.findall(rb"\x1b]52;c;([A-Za-z0-9+/=]*)\x07", data)
            assert data.count(b"\x1b]52;") == len(payloads)
            copies = [base64.b64decode(p, validate=True).decode() for p in payloads]
            assert copies == ([sent] if sent and available else []), (case, phase, copies)
            writes.extend(copies)
            phases.append(phase)
            return visible

        def ready(code):
            fields = code, "Open GitHub", "Dismiss", "Copy code"
            if not available:
                return fields + ("Clipboard copy is unavailable.",)
            if reference:
                return fields
            return fields + ("Clipboard request sent",)

        def gated(label, message):
            ed.wait(lambda: (root / (label + "-pending")).exists(), timeout=10)
            shown = view(label, contains=(message, "Dismiss"))
            first = SPIN.search(shown)
            assert first, (label, shown)
            ed.wait(lambda: any(g != first[0] for g in SPIN.findall(ed.raw.decode(errors="ignore"))), timeout=3)

        try:
            ed.wait(lambda: " NORMAL " in ed.screen and "WELCOME TO RED" not in ed.screen)
            ed.send(":Copilot signin\r", frame=False)
            ed.wait(lambda: any(m.get("method") == "signIn" for m in records()), timeout=10)
            view("code", contains=ready(FIRST), sent=FIRST)
            ed.send("c", frame=False)
            view("copy", contains=ready(FIRST), sent=FIRST)
            assert not any(m.get("method") == "workspace/executeCommand" for m in records())
            ed.send("\r", frame=False)
            gated("expire", "Waiting for GitHub authorization")
            assert FIRST in ed.screen
            ed.send("c", frame=False)
            view("again", contains=(FIRST, "Copy again"), sent=FIRST)
            (root / "expire").touch()
            reason = "Authorization failed" if echo else "Fixture expired"
            view("failed", contains=("Try again", reason), absent=() if reference else (FIRST,))
            if echo:
                ed.send("c", frame=False)
                view("expired", contains=("Try again", reason), absent=(FIRST,))
            ed.send("\r", frame=False)
            gated("next", "Requesting a new device code")
            (root / "next").touch()
            view("fresh", contains=ready(NEXT), absent=(FIRST,), sent=NEXT)
            ed.send("\x1b", frame=False)
            view("dismiss", contains=("NORMAL",), absent=(FIRST, NEXT, "Open GitHub"))
            ed.quit()
            observed = records()
            assert not any(m.get("method", "").startswith("textDocument/") for m in observed)
            actions = [(m["method"], m.get("params")) for m in observed
                       if m.get("method") in ("signIn", "workspace/executeCommand", "signOut")]
            assert [m for m, _ in actions] == ["signIn", "workspace/executeCommand", "signIn"]
            assert actions[1][1] == {"command": "github.copilot.finishDeviceFlow", "arguments": [{"marker": "offline"}]}
            assert source.read_bytes() == b"unchanged\n"
            for path in cfg.rglob("*"):
                if path.is_file():
                    data = path.read_bytes()
                    assert all(code.encode() not in data for code in (FIRST, NEXT))
            return actions, phases, writes
        finally:
            for gate in ("expire", "next"):
                (root / gate).touch()
            ed.close()


def compare(red, cases):
    for case in cases:
        old = run(red, True, case)
        new = run(BINARY, False, case)
        assert old == new, case
        print(case, len(old[1]), "phases,", len(old[0]), "commands,", len(old[2]), "writes per editor")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
