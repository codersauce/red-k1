"""Compare isolated completion consent, transmitted text and acceptance over v5."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

FIXTURE = Path(__file__).resolve().parents[1] / "copilot_fixture.py"


def snapshot(ed):
    return (*grid(ed), styled_cells(ed))


def compare_screens(expected, actual):
    for i, (left, right) in enumerate(zip(expected, actual, strict=True)):
        if issue := difference(left, right):
            raise AssertionError(f"Copilot frame {i}: {issue}")


def run(exe, reference, tmp):
    log = tmp / ("reference" if reference else "port")

    def calls(method):
        if not log.exists():
            return []
        return [
            message["params"] for line in log.read_text().split("\n")[:-1]
            if (message := json.loads(line)).get("method") == method
        ]

    # The executable is always a local test process, even on a machine with a
    # real provider installed. The workspace contains only the fixture note.
    flags = [
        "disable_ai=false", "copilot.debounce_ms=50",
        f"copilot.command={json.dumps(sys.executable)}",
        f"copilot.args={json.dumps([str(FIXTURE), str(log)])}",
    ]
    with first_launch(exe, reference, options=flags) as (ed, cfg):
        ed.send("q")
        ed.send(":Copilot status\r")
        ed.sees("Copilot: Disabled")
        frames = [snapshot(ed)]
        ed.send(":Copilot invalid\r")
        ed.sees("Usage: Copilot")
        frames.append(snapshot(ed))
        assert not log.exists()
        ed.send(":Copilot enable\r")
        ed.sees("Copilot enabled")
        frames.append(snapshot(ed))
        ed.wait(lambda: bool(calls("initialized")))
        assert not calls("textDocument/didOpen")
        config = cfg / "config.toml"
        enabled = config.read_bytes()
        ed.send("i🌿abc")
        ed.wait(lambda: bool(calls("textDocument/didShowCompletion")))
        ed.send("\x0c")
        ed.wait(lambda: bool(calls("workspace/executeCommand")))
        ed.sees("🌿abcsuggesteduntouched")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send(":Copilot disable\r")
        ed.sees("Copilot disabled")
        frames.append(snapshot(ed))
        disabled = config.read_bytes()
        opened = calls("textDocument/didOpen")[0]["textDocument"]
        query = calls("textDocument/inlineCompletion")[0]
        prefs = json.loads((cfg / "preferences.json").read_text())
        return frames, {
            "enabled": enabled, "disabled": disabled,
            "seen": prefs["copilot_setup_hint_seen"],
            "typed": opened["text"],
            "position": query["position"],
            "context": query["context"],
            "formatting": query["formattingOptions"],
            "settings": calls("workspace/didChangeConfiguration")[0],
            "shown": calls("textDocument/didShowCompletion")[0],
            "accepted": calls("workspace/executeCommand")[0],
        }


def signin(exe, reference, tmp, size):
    log = tmp / (("auth-reference" if reference else "auth-port") + str(size[0]))
    flags = [
        "disable_ai=false", f"copilot.command={json.dumps(sys.executable)}",
        f"copilot.args={json.dumps([str(FIXTURE), str(log)])}",
    ]
    with first_launch(exe, reference, options=flags) as (ed, cfg):
        ed.send("q")
        ed.sees("NORMAL")
        resize_grid(ed, *size)
        ed.send(":Copilot signin\r")
        ed.sees("Enable GitHub Copilot?")
        ed.send("\x1b")
        ed.wait(lambda: "Enable GitHub Copilot?" not in ed.screen)
        config = cfg / "config.toml"
        assert not log.exists() and not config.exists()
        ed.send(":Copilot signin\r")
        ed.sees("Enable GitHub Copilot?")
        ed.pump_for(0.48)
        frames = [snapshot(ed)]
        ed.send("\x1b[D")
        ed.pump_for(0.1)
        frames.append(snapshot(ed))
        ed.send("\r")
        ed.sees("FAKE-1234")
        ed.sees("Open GitHub")
        assert "workspace/executeCommand" not in log.read_text()
        ed.pump_for(0.48)
        frames.append(snapshot(ed))
        ed.send("\r")
        ed.sees("Copilot signed in")
        frames.append(snapshot(ed))
        ed.send(":Copilot signout\r")
        ed.wait(lambda: '"signOut"' in log.read_text())
        messages = [json.loads(line) for line in log.read_text().split("\n")[:-1]]
        assert not any(m.get("method") == "textDocument/didOpen" for m in messages)
        controls = [(m["method"], m.get("params")) for m in messages
                    if m.get("method") in ("signIn", "signOut", "workspace/executeCommand")]
        assert len(controls) == 3
        return frames, (controls, config.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-copilot-") as work:
        count = 0
        for size in ((96, 26), (48, 20)):
            expected, auth = signin(args.red.resolve(), True, Path(work), size)
            actual, local = signin(BINARY, False, Path(work), size)
            assert auth == local
            compare_screens(expected, actual)
            count += len(expected)
        print("Offline device flow, cancelled opt-in, explicit confirmation and sign-out matched.")
        expected, old = run(args.red.resolve(), True, Path(work))
        actual, new = run(BINARY, False, Path(work))
        compare_screens(expected, actual)
        print(f"{count + len(expected)} styled sign-in and status screens matched.")
    differences = {key: (old[key], new[key]) for key in old if old[key] != new[key]}
    assert not differences, differences
    print("Both v5 sessions matched on consent changes, telemetry, UTF-16 position, shown item and explicit acceptance.")
