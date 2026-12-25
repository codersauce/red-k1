"""Keep Copilot requests inside focused Insert sessions with explicit provider consent."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot import BINARY, FIXTURE, first_launch, snapshot
from terminal_views import difference, send_step

SOURCE = "sample text\n"
ESC = "\x1b"
ALT = ESC + "\\"
F6, F7, F8, F9 = (ESC + f"[{i}~" for i in range(17, 21))
COMPLETE = ":Copilot complete\r"
INVALID = [":Copilot request\r", ":Copilot enable other\r", ":Copilot invalid\r", F7]
INACTIVE = [":Copilot restart\r", ":Copilot signout\r", COMPLETE, ESC, "i", ALT, ESC]
CASES = {
    "normal": [*INVALID, F6, ALT, F8, F9],
    "disabled": [*INVALID, F6, ALT, *INACTIVE],
    "off": [*INVALID, ":Copilot enable\r", ":Copilot signin\r", *INACTIVE],
    "command": [COMPLETE, ESC],
    "insert": ["i", ALT, ESC],
    "mapped": ["i", F6, ESC],
}


def run(binary, rust, case):
    frames = []
    expected = case in ("command", "insert", "mapped")
    enabled = "false" if case == "disabled" else "true"
    disabled = "true" if case == "off" else "false"
    with tempfile.TemporaryDirectory(prefix="rk-inline-") as work:
        log = Path(work) / "messages"
        options = [
            f"disable_ai={disabled}", f"copilot.enabled={enabled}", "copilot.debounce_ms=60000",
            f"copilot.command={json.dumps(sys.executable)}",
            f"copilot.args={json.dumps([str(FIXTURE), str(log)])}",
            'keys.normal.F6="RequestInlineCompletion"', 'keys.normal.F7={Copilot="complete"}',
            'keys.normal.F8="DismissInlineCompletion"', 'keys.normal.F9="CopilotDismissSignIn"',
            'keys.insert.F6="RequestInlineCompletion"', "key_hints.enabled=false",
        ]
        with first_launch(binary, rust, content=SOURCE, options=options) as (ed, cfg):
            ed.send("q", frame=False)
            ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
            for key in CASES[case]:
                send_step(ed, key)
                if expected and key in (COMPLETE, ALT, F6):
                    ed.sees("suggestedsample text")
                    ed.wait(lambda: log.exists() and '"textDocument/didShowCompletion"' in log.read_text())
                elif key in INVALID:
                    ed.sees("Usage: Copilot")
                elif key == ESC:
                    ed.sees("NORMAL")
                elif key == "i":
                    ed.sees("INSERT")
                ed.pump_for(0.08)
                frames.append(snapshot(ed))
                assert not (cfg / "config.toml").exists()
            assert "NORMAL" in ed.screen
        if not expected:
            assert not log.exists(), case
            return frames
        events = [json.loads(line) for line in log.read_text().splitlines()]

        def calls(name):
            return [m["params"] for m in events if m.get("method") == name]

        opened, = calls("textDocument/didOpen")
        query, = calls("textDocument/inlineCompletion")
        assert opened["textDocument"]["text"] == SOURCE
        assert query["context"] == {"triggerKind": 1}
        assert query["position"] == {"line": 0, "character": 0}
        assert len(calls("textDocument/didShowCompletion")) == 1
        assert not calls("workspace/executeCommand")
        return frames


def compare(reference, cases):
    count = failed = 0
    for case in cases:
        old = run(reference, True, case)
        new = run(BINARY, False, case)
        for key, before, after in zip(CASES[case], old, new, strict=True):
            if diff := difference(before, after):
                print(case, repr(key), diff)
                failed += 1
            count += 1
    print(f"{len(cases)} histories, {count-failed}/{count} styled frames matched.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
