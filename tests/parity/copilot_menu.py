"""Keep ordinary completions and inline suggestions separate under popup_first."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot import BINARY, FIXTURE, first_launch, snapshot
from copilot_commands import ALT, ESC
from terminal_views import difference, send_step

OPEN, CLOSE, ACCEPT, DOWN = "\x00", "\x05", "\x0c", "\x0e"
SOURCE = "v\nvalue variable vector\n"
# The last field is the expected number of didShowCompletion notices.
# A pending request need not have reached the provider until its popup closes.
MENU = ("Aa", "menu", 0)
SHOW = ("Aa", "inline", 1)
LATER = (OPEN, "menu", 1)
CASES = {
    "dismiss": [MENU, (CLOSE, "inline", 1)],
    "escape": [MENU, (ESC, "normal", 0)],
    "tab": [MENU, ("\t", "inline", 1)],
    "return": [MENU, ("\r", "inline", 1)],
    "choose": [MENU, (DOWN, "menu", 0), ("\t", "inline", 1)],
    "explicit": [MENU, (ALT, "inline", 1)],
    "hidden-accept": [MENU, (ACCEPT, "menu", 0), (CLOSE, "inline", 1)],
    "filter": [MENU, ("x", "inline", 1), ("\x7f", "menu", 1), (CLOSE, "inline", 2)],
    "reopen": [SHOW, LATER, (CLOSE, "inline", 1)],
    "move": [SHOW, LATER, (DOWN, "menu", 1), (CLOSE, "inline", 1)],
    "reopen-accept": [SHOW, LATER, (ACCEPT, "menu", 1), (CLOSE, "inline", 1)],
    "replace": [SHOW, LATER, ("\r", "inline", 2)],
    "refresh": [SHOW, LATER, (ALT, "inline", 2)],
    "empty": [("Ax", "inline", 1), (OPEN, "inline", 1), ("\t", "inline", 2)],
    "held": [("Aa", "pending", 0), (OPEN, "menu", 0), (CLOSE, "inline", 1)],
    "disabled": [SHOW, (OPEN, "inline", 1), ("\t", "inline", 2)],
}


def run(exe, rust, name):
    frames = []
    steps = CASES[name]
    mode = "held" if name == "held" else "normal"
    with tempfile.TemporaryDirectory(prefix="rk-inline-menu-") as tmp:
        log = Path(tmp) / "requests"

        def events():
            if not log.is_file():
                return []
            return [json.loads(row) for row in log.read_bytes().split(b"\n")[:-1]]

        def calls(method):
            return [m["params"] for m in events() if m.get("method") == method]

        opts = [
            "disable_ai=false", "copilot.enabled=true", "copilot.debounce_ms=160",
            f"copilot.command={json.dumps(sys.executable)}",
            f"copilot.args={json.dumps([str(FIXTURE), str(log), mode])}",
            "key_hints.enabled=false", "completion.inline_mode=popup_first",
            "completion.auto_trigger=" + str(steps[0] == MENU).lower(),
            "completion.enabled=" + str(name != "disabled").lower(),
        ]
        with first_launch(exe, rust, options=opts, content=SOURCE) as (ed, _):
            ed.send("q", frame=False)
            ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
            for key, state, count in steps:
                send_step(ed, key)
                if state == "pending":
                    ed.wait(lambda: calls("textDocument/inlineCompletion"))
                elif state == "menu":
                    ed.sees("buffer│")
                    if mode == "held":
                        log.with_suffix(".release").touch()
                        ed.wait(lambda: any(m.get("id") == "barrier" for m in events()))
                    # A premature request must have time to reach the recorder.
                    ed.pump_for(.28)
                elif state == "inline":
                    ed.wait(lambda: len(calls("textDocument/didShowCompletion")) >= count)
                    ed.sees("suggested")
                else:
                    ed.sees("NORMAL")
                ed.pump_for(.08)
                assert ("buffer│" in ed.screen) == (state == "menu"), ed.screen
                assert ("suggested" in ed.screen) == (state == "inline"), ed.screen
                assert len(calls("textDocument/didShowCompletion")) == count, (name, key)
                requests = calls("textDocument/inlineCompletion")
                wanted = max(count, 1) if mode == "held" else count
                assert len(requests) == wanted, (name, key, requests)
                assert all(q["context"] == {"triggerKind": 1 if key == ALT and i == wanted - 1 else 2}
                           for i, q in enumerate(requests)), requests
                frames.append(snapshot(ed))
            if steps[-1][1] != "normal":
                ed.send(ESC, frame=False)
                ed.sees("NORMAL")
            frames.append(snapshot(ed))
            assert len(calls("workspace/executeCommand")) == int(name in ("empty", "disabled"))
            if name == "escape":
                assert not log.exists()
    return frames


def compare(red, cases):
    total = 0
    for name in cases:
        left = run(red, True, name)
        right = run(BINARY, False, name)
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            if issue := difference(a, b):
                raise AssertionError(f"{name} {i} {issue}")
            total += 1
    print(f"{len(cases)} menu histories, {total} styled screens and per-step provider counts matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
