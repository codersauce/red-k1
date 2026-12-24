"""Run local Agent tools with two independently instrumented language servers."""

import argparse
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_language import enter_source, normalize, rename_events
from agent_tools import BINARY, prepare, replies, request, terminal, wait
import agent_language_test as api


CASES = {
    "secondary": "hover-only",
    "split": "rename-only",
    "both": "pull",
    "failed": "stop",
    "unavailable": "hover-only",
    "distinct": "distinct",
}


def wait_for_reports(root, case, version, files):
    # Both files changed during the rename. Wait for the actual background
    # pulls instead of racing the server's idle timer with the next key.
    names = ["language-log"]
    if case in ("both", "distinct"):
        names.append("first-log")
    until = time.monotonic() + 8
    for name in names:
        while True:
            changed, pulled = set(), set()
            for method, params in rename_events(root, name):
                doc = params["textDocument"]
                path = doc["uri"].rsplit("/", 1)[-1]
                if method == "textDocument/didChange" and doc["version"] == version:
                    changed.add(path)
                if method == "textDocument/diagnostic" and path in changed:
                    pulled.add(path)
            if pulled >= files:
                break
            if time.monotonic() >= until:
                raise AssertionError((case, name, version, changed, pulled, files))
            time.sleep(0.01)


def run(exe, reference, case):
    unsupported = case == "unavailable"

    def setup(root, helper, cfg):
        prepare(root, helper, cfg)
        api.setup_server(root, cfg, "hover-only" if unsupported else "mixed")
        args = ["-B", str(api.FIXTURE), str(root / "first-log"), CASES[case]]
        with (cfg / "config.toml").open("a") as file:
            file.write(f"""
[lsp.servers.alfa]
language_id = "first"
file_extensions = ["rs"]
command = {json.dumps(sys.executable)}
args = {json.dumps(args)}
""")

    started = time.time_ns() // 1_000_000
    with terminal(exe, reference, setup=setup) as (root, view, send, _):
        enter_source(root, "pull" if unsupported else "mixed", view, send)
        until = time.monotonic() + 8
        first = root / "first-log"
        expected = '"initialize"' if case == "failed" else '"textDocument/didOpen"'
        while not first.is_file() or expected not in first.read_text():
            if time.monotonic() > until:
                raise AssertionError((case, view()))
            time.sleep(0.02)

        calls = [
            api.status("main.rs"), api.file(refresh=True, wait_ms=0 if unsupported else 1000),
            api.prepare(4), api.preview("other"), api.apply(3),
            request("read_file", path="main.rs"), request("read_file", path="extra.rs"),
            request("get_editor_state"),
        ]
        if unsupported:
            calls = calls[:4]
        (root / "tool-calls.json").write_text(json.dumps(calls))
        send(" A")
        wait(view, "Agent prompt")
        send("local tools")
        send("Enter")
        wait(view, "Worked for", "Fixture answer 1.", "Ask a follow-up",
             absent=("agent working", "Thinking…", "Writing…", "Working…"))
        data = normalize(replies(root), root, started)
        rows = [r["result"]["contentItems"][0]["text"] for r in data]
        assert len(rows) == len(calls), (case, rows)
        assert rows[0]["status"] == "ready" and rows[0]["server"] == "alfa", rows[0]
        if unsupported:
            assert rows[1]["refresh_status"] == "push_only" and not rows[1]["items"]
            assert all(not row["ok"] and row["status"] == "ready" for row in rows[2:])
            traces = [rename_events(root, f) for f in ("first-log", "language-log")]
            assert all([m for m, _ in trace] == ["textDocument/didOpen"] for trace in traces)
            return data, traces
        assert rows[1]["refresh_status"] == "received", rows[1]
        assert len(rows[1]["documents"]) == 1 and len(rows[1]["items"]) == 3, rows[1]
        if case == "distinct":
            assert [item["message"] for item in rows[1]["items"]] == ["primary result", "first note", "second note"]
        assert rows[2]["can_rename"] and rows[2]["placeholder"] == "demo", rows[2]
        assert rows[4]["applied"] and not rows[4]["saved"], rows[4]
        assert rows[5]["content"] == api.SOURCE.replace("demo", "other")
        assert rows[6]["content"] == "other();\n" and rows[7]["file"] == "main.rs"

        wait_for_reports(root, case, 2, {"main.rs", "extra.rs"})
        send("Tab")
        send("q")
        wait(view, "fn other", absent=("Agent ·",))
        send("u")
        wait(view, "fn demo")
        wait_for_reports(root, case, 3, {"main.rs"})
        send(":buffer extra.rs")
        send("Enter")
        wait(view, "other();")
        send("u")
        wait(view, "demo();")
        wait_for_reports(root, case, 3, {"extra.rs"})
        assert (root / "main.rs").read_bytes() == api.SOURCE.encode()
        assert (root / "extra.rs").read_bytes() == api.EXTRA.encode()
        logs = []
        for name in ("first-log", "language-log"):
            wire = rename_events(root, name)
            methods = [method.split("/")[-1] for method, _ in wire]
            if case == "failed" and name == "first-log":
                assert not methods, methods
            else:
                expected = "first" if name == "first-log" else "rust"
                assert [p["textDocument"]["languageId"] for m, p in wire if m.endswith("/didOpen")] == [expected] * 2
            logs.append(wire)
        return data, logs


def simultaneous_pulls(left, right):
    # Rust stores due pulls in a HashMap. Only the two adjacent requests
    # following the initial two-file edit may exchange places.
    if len(left) != len(right):
        return False
    changed = [i for i, pair in enumerate(zip(left, right)) if pair[0] != pair[1]]
    if len(changed) != 2 or changed[1] != changed[0] + 1 or changed[0] < 2:
        return False
    i = changed[0]
    batch = left[i:i + 2]
    if batch != right[i:i + 2][::-1] or any(m != "textDocument/diagnostic" for m, _ in batch):
        return False
    edits = left[i - 2:i]
    if any(m != "textDocument/didChange" or p["textDocument"]["version"] != 2 for m, p in edits):
        return False
    return {p["textDocument"]["uri"] for _, p in edits} == {p["textDocument"]["uri"] for _, p in batch}


def compare(red, cases, strict):
    trials = replies_checked = undos = messages = reordered = 0
    for case in cases:
        left = run(red, True, case)
        right = run(BINARY, False, case)
        for i, (group, other) in enumerate(zip(left, right, strict=True)):
            for j, (expected, actual) in enumerate(zip(group, other, strict=True)):
                if expected == actual:
                    continue
                assert i == 1 and simultaneous_pulls(expected, actual), (case, i, j, expected, actual)
                reordered += 1
                if strict:
                    print(case, j, expected, actual)
        trials += 1
        replies_checked += len(left[0])
        undos += 0 if case == "unavailable" else 2
        messages += sum(map(len, left[1]))
    print(f"{trials} Agent histories, {replies_checked} replies, {messages} document messages "
          f"and {undos} undo checks per editor, {reordered} reordered pairs of simultaneous pulls.")
    if strict and reordered:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Also require raw order for simultaneous pulls")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
