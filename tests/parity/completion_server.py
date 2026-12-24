"""Drive buffer and language-server completion through the same isolated fixture."""

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, menu_grid
from welcome import BINARY, first_launch

SERVER = Path(__file__).resolve().parents[1] / "lsp_server.py"
CASES = [
    ("merge", "FelixBase\n", ["o", "F", "reply", "\x1b[B", "\t", "\x1b", "save", "u", "save"]),
    ("rebase", "Glass Glasses\n👋  tail\n", ["jlaG", "l", "reply", "\x1b[B", "\x1b[A", "\t", "\x1b", "save", "u", "save"]),
    ("manual", "Fellow Ferry\n", ["oF", "\x1b[B", "reply", "\t", "\x1b", "save"]),
    ("dismiss", "Fellow\n", ["oF", "\x05", "reply", "!", "\x1b", "save"]),
    ("commit", "obj", ["A.", "reply", "\x05", "Z", "reply", ";", "\x1b", "save", "u", "save"]),
    ("multi-late", "foo foo\nFellow\n",
     ["\x0e\x0eiF", "\x00", "e", "reply", "\t", "!", "\x1b", "save", "u", "save"]),
    ("multi-backspace", "foo foo\nFellow\n",
     ["\x0e\x0eiF", "\x00", "\x7f", "reply", "\t", "!", "\x1b", "save", "u", "save"]),
    ("multi-commit", "foo foo\nZesty\n",
     ["\x0e\x0eiZ", "\x00", "reply", "e", ";", "!", "\x1b", "save", "u", "save"]),
    ("multi-accept", "foo foo\nZesty\n",
     ["\x0e\x0eiZ", "\x00", "reply", "\t", "\x1b", "save", "u", "save", "u", "save"]),
    ("multi-cancel", "foo foo\nFellow\n",
     ["\x0e\x0eiF", "\x00", "\x05", "reply", "!", "\x1b", "save", "u", "save"]),
]
MULTI_WRITES = {
    "multi-late": [b"Fe!foo Fe!foo\nFellow\n"],
    "multi-backspace": [b"!foo !foo\nFellow\n"],
    "multi-commit": [b"Ze!foo Ze!foo\nZesty\n"],
    "multi-accept": [b"Zfoo Zebrafoo\nZesty\n", b"Zfoo Zfoo\nZesty\n"],
    "multi-cancel": [b"F!foo F!foo\nFellow\n"],
}


def run(exe, reference, case):
    name, content, steps = case
    args = [str(SERVER), "--mode", "incremental", "--state", "server.json",
            "--completion", "--release", "go"]
    opts = [
        "lsp.enabled=true",
        f"lsp.servers.rust.command={json.dumps(sys.executable)}",
        f"lsp.servers.rust.args={json.dumps(args)}",
    ]
    if name in MULTI_WRITES:
        opts.extend(["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"])
    with first_launch(exe, reference, name=name + ".rs", content=content, options=opts) as (ed, _):
        root = Path(ed.env["HOME"])
        state = root / "server.json"
        release = root / "go"

        def status():
            return json.loads(state.read_text()) if state.exists() else {}

        ed.send("q")
        ed.wait(lambda: "Take the guided tour" not in ed.screen)
        ed.wait(lambda: status().get("opened"))
        frames, files, requests = [], [], []
        for step in steps:
            if step == "reply":
                target = len(requests) + 1
                ed.wait(lambda: status().get("completion_requests", 0) >= target)
                info = status()
                requests.append((info["position"], info["context"]))
                release.touch()
                ed.wait(lambda: status().get("answered", 0) >= target)
                release.unlink()
                # The server writing to a pipe and the user seeing a selectable
                # item are separate events. Compare both sides of the update.
                if name in ("multi-late", "multi-backspace"):
                    cause = ("cursor moved before the request position" if name == "multi-backspace"
                             else "active buffer changed")
                    ed.sees("completion response is stale; " + cause)
                    assert "FelixCandidate" not in ed.screen
                elif name in ("dismiss", "multi-cancel"):
                    deadline = time.monotonic() + 0.4
                    while time.monotonic() < deadline:
                        ed.pump()
                    assert "FelixCandidate" not in ed.screen
                else:
                    marker = "Globe()" if name == "rebase" else "FelixCandidate"
                    if (name == "commit" and target == 2) or name in ("multi-commit", "multi-accept"):
                        marker = "Zebra"
                    ed.wait(lambda: marker in ed.screen, timeout=1.5)
                frames.append((step, menu_grid(ed)))
                continue
            if step == "save":
                dest = root / f"written-{len(files)}.txt"
                ed.send(f":w! {dest.name}\r", frame=False)
                ed.wait(lambda: dest.exists() and dest.stat().st_size)
                files.append(dest.read_bytes())
                continue
            ed.send(step, frame=False)
            if step == "!":
                # The completion reply may have repainted the old line.
                # Check both insertions in the multi-cursor cases.
                row = 1 if name in MULTI_WRITES else 2
                hits = 2 if name in MULTI_WRITES else 1
                ed.wait(lambda: ed.lines.get(row, "").count("!") == hits)
            stop = time.monotonic() + 0.2
            while time.monotonic() < stop:
                ed.pump()
            frames.append((step, menu_grid(ed)))
        if name in MULTI_WRITES:
            assert files == [*MULTI_WRITES[name], content.encode()], (name, files)
            assert len(requests) == 1 and requests[0][0] == {"line": 0, "character": 6}, requests
        return frames, files, requests


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    passed = total = writes = count = 0
    for case in CASES:
        red, saved, requests = run(args.red.resolve(), True, case)
        k1, actual, sent = run(BINARY, False, case)
        assert saved == actual, (case[0], saved, actual)
        assert requests == sent, (case[0], requests, sent)
        writes += len(saved)
        count += len(requests)
        for (step, old), (_, new) in zip(red, k1, strict=True):
            total += 1
            diff = difference(old, new)
            if diff:
                print(f"{case[0]} {step!r} {diff}")
            else:
                passed += 1
    print(f"{passed}/{total} server completion screens matched. "
          f"Matched {writes} saved files and {count} requests.")
    if total != passed:
        raise SystemExit(1)
