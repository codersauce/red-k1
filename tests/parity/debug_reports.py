"""Compare explicit inspection commands through disposable Red owners and logs."""

import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagnostics
from git_dashboard import settle
from lua_host import with_plugin
from terminal_views import difference, saved_grid, send_step
from welcome import BINARY, first_launch

MARKER = b"older entry\n"
INFO = re.compile(r"^\[\d+\] \[INFO\] ", re.MULTILINE)
ESC, F6 = "\x1b", "\x1b[17~"
TEXT = "one 🌊\nline 👋🏻_é雪z\ntwo words\nlast\n"
CASES = {
    "cells": ("db", "DumpBuffer"),
    "jumps": ("dh", "DumpHistory"),
    "diagnostics": ("di", "DumpDiagnostics"),
    "capabilities": ("dc", "DumpCapabilities"),
    "timers": ("dt", "DumpTimers"),
}


def capture(ed, log, cmd, mapped=False):
    begin = log.stat().st_size
    send_step(ed, F6 if mapped else f":{cmd}\r")
    ed.wait(lambda: log.stat().st_size > begin)
    settle(ed, .13)
    assert log.read_bytes().startswith(MARKER)
    text = INFO.sub("", log.read_bytes()[begin:].decode())
    # Rust logs command parsing separately. Only compare the requested body.
    for intro in (f"Handling command: {cmd}\n", f"handle_command called with: {cmd}\n"):
        text = text.removeprefix(intro)
    return text


def trial(exe, rust, root, kind, mapped):
    cmd, action = CASES[kind]
    cfg = root / ("config/red" if rust else "config/red-k1")
    path = root / "demo.txt"
    log = cfg / "manual.log"

    def prepare(home, env):
        cfg.mkdir(parents=True)
        config = 'log_file="manual.log"\n'
        if mapped:
            config += f'[keys.normal]\nF6="{action}"\n'
        (cfg / "config.toml").write_text(config)
        log.write_bytes(MARKER)

    records = []
    with first_launch(exe, rust, content=TEXT, prepare=prepare, expect_welcome=False,
                      options=["key_hints.enabled=false", "completion.auto_trigger=false"], home=root) as (ed, _):
        ed.sees("NORMAL")
        settle(ed, .2)
        for movement in (["G", "gg", "j$", "G", "\x0f"], ["iX", ESC], ["u"]):
            for key in movement:
                send_step(ed, key)
                settle(ed, .11)
            before = saved_grid(ed, path)
            dump = capture(ed, log, cmd, mapped)
            after = saved_grid(ed, path)
            # A mapped action can remove a transient undo notice. It cannot
            # move the cursor, select a different document or alter the text.
            assert before[0][:-1] == after[0][:-1] and before[1:3] == after[1:3]
            assert path.read_bytes() == TEXT.encode()
            if cmd == "db":
                rows = dump.splitlines()
                assert len(rows) == ed.rows + 1 and rows[0] == ""
                assert "one·🌊" in rows[1] and "two·words" in rows[3]
            elif cmd == "dh":
                assert "JUMP LIST" in dump and str(path) in dump
                assert dump.count("  0  0\n") == 1
            elif cmd == "di":
                assert json.loads(dump) == {}
            elif cmd == "dc":
                client, server = capabilities(dump, rust)
                assert server is None
                dump = client["capabilities"]["general"]
                assert dump["positionEncodings"] == ["utf-16"]
            else:
                assert "Total active timers: 0" in dump
            records.append((dump, after))
        assert "[+]" not in ed.screen
        assert not (cfg / "red.log").exists()
    return records


def capabilities(dump, rust):
    client, server = dump.split("\nserver: ")
    params = json.loads(client.removeprefix("client: "))
    name = "red" if rust else "red-k1"
    assert params["clientInfo"]["name"] == name
    assert params["rootUri"] == "workspace-uri" and params["initializationOptions"] is None
    assert params["workspaceFolders"] == [{"name": name, "uri": "workspace-uri"}]
    assert params["processId"] > 0
    # A log must describe its own client. Advertising a feature changes
    # what a server may request, so compare the full object to the wire below.
    advertised = params["capabilities"]
    assert advertised["workspace"]["applyEdit"] is True
    assert advertised["window"]["workDoneProgress"] is True
    assert advertised.get("experimental") == {"hoverActions": True}
    assert advertised["textDocument"]["hover"] == {
        "dynamicRegistration": False, "contentFormat": ["markdown", "plaintext"],
    }
    return params, json.loads(server)


def server(exe, rust, root):
    cfg = root / ("config/red" if rust else "config/red-k1")
    source = root / "source.rs"
    path = cfg / "manual.log"
    trace = root / "events"
    args = ["-B", str(diagnostics.FIXTURE), "events", "notes.json"]
    options = [
        "lsp.enabled=true", "key_hints.enabled=false",
        "lsp.servers.rust.command=" + json.dumps(sys.executable),
        "lsp.servers.rust.args=" + json.dumps(args),
        "lsp.servers.rust.initialization_options.testValue=sampleValue",
    ]

    def setup(home, env):
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text('log_file="manual.log"\n')
        path.write_bytes(MARKER)
        diagnostics.prepare(home, env)

    reports = []
    with first_launch(exe, rust, name=source.name, content=diagnostics.SOURCE, prepare=setup,
                      options=options, home=root, expect_welcome=False) as (ed, _):
        ed.wait(lambda: trace.exists() and "textDocument/didOpen" in trace.read_text())
        ed.sees("missing name")
        initial = next(m["params"] for m in map(json.loads, trace.read_text().splitlines())
                       if m.get("method") == "initialize")
        assert initial["initializationOptions"]["testValue"] == "sampleValue"
        output = capture(ed, path, "dc")
        assert "sampleValue" not in output and str(root) not in output
        client, peer = capabilities(output, rust)
        for key in ("processId", "clientInfo", "capabilities"):
            assert client[key] == initial[key], key
        assert peer["textDocumentSync"] == {"change": 2, "save": {"includeText": True}}
        assert peer["documentFormattingProvider"] and peer["hoverProvider"] and peer["definitionProvider"]
        for steps, shift in (([], 0), (["i", "🍫", ESC], 2), (["u"], None)):
            for key in steps:
                send_step(ed, key)
                settle(ed, .12)
            dump = capture(ed, path, "di")
            if shift is None:
                assert json.loads(dump) == {}
            elif rust:
                assert json.dumps(source.as_uri()) in dump
                assert dump.count("Diagnostic {") == len(diagnostics.MESSAGES)
                for edge, pos in (("start", shift), ("end", shift + 1)):
                    assert re.search(rf"{edge}: Position \{{\s*line: 0,\s*character: {pos},", dump)
                for _, _, text in diagnostics.MESSAGES:
                    assert "message: " + json.dumps(text, ensure_ascii=False) in dump
            else:
                entries = json.loads(dump)
                assert list(entries) == [source.as_uri()]
                for item, (line, severity, text) in zip(entries[source.as_uri()], diagnostics.MESSAGES, strict=True):
                    col = shift if line == 0 else 0
                    assert item == {
                        "range": {"start": {"line": line, "character": col},
                                  "end": {"line": line, "character": col + 1}},
                        "severity": severity, "message": text,
                    }, item
            reports.append(shift)
        assert "[+]" not in ed.screen and source.read_text() == diagnostics.SOURCE
    return peer, reports


TIMER = """
local red = require("red")
local first, last
red.on("timeout:callback", function(ctx, ev)
  if ev.timer_id == first then
    ctx.storage.set("later", "delivered")
    ctx.ui.message("Timer fired")
  end
end)
red.command{name="ArmOnce", run=function(ctx)
  first = ctx.time.set_timeout(1800)
  last = ctx.time.set_timeout(90000)
  ctx.ui.message("Timers armed")
end}
red.command{name="ClearLast", run=function(ctx)
  ctx.time.cancel_timeout(last)
  ctx.time.cancel_timeout(last)
  ctx.ui.message("Timer cleared")
end}
"""


def timers(exe, rust, home):
    path = home / ("config/red" if rust else "config/red-k1") / "manual.log"

    def setup(root, cfg):
        path.write_bytes(MARKER)

    with with_plugin(exe, rust, home, TIMER, settings='log_file="manual.log"', setup=setup) as (ed, storage):
        counts = []

        def snapshot(active, cancelled):
            data = capture(ed, path, "dt")
            assert "=== Timer Usage Statistics ===" in data
            count = int(re.search(r"Total active timers: (\d+)", data)[1])
            if not rust:
                assert count == active
                assert (f"observe: {active} active timeouts, 0 active intervals "
                        f"(total created: 2, cleared: {cancelled})") in data, data
            counts.append(count)

        ed.send(":ArmOnce\r", frame=False)
        ed.sees("Timers armed")
        snapshot(2, 0)
        assert "Timer fired" not in ed.screen
        assert storage("later") == "delivered"
        snapshot(1, 0)
        ed.send(":ClearLast\r", frame=False)
        ed.sees("Timer cleared")
        snapshot(0, 1)
        return counts


def compare(red, names, strict):
    cases = bodies = screens = 0
    for kind in names:
        for mapped in (False, True):
            with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-dumps-") as tmp:
                root = Path(tmp).resolve() / "workspace"
                old = trial(red, True, root, kind, mapped)
                root.rename(root.with_name("reference"))
                new = trial(BINARY, False, root, kind, mapped)
                for i, ((x, frame), (y, actual)) in enumerate(zip(old, new, strict=True)):
                    assert not (diff := difference(frame, actual)), (kind, mapped, i, diff)
                    screens += 1
                    assert x == y, (kind, mapped, i, repr(x)[:184], repr(y)[:184])
                    bodies += 1
                cases += 1
    print(f"{cases} command histories, {screens} screens and {bodies} log checks.")
    if "capabilities" in names:
        with tempfile.TemporaryDirectory(prefix="rk-log-server-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "workspace"
            before = server(red, True, root)
            root.rename(root.with_name("reference"))
            assert before == server(BINARY, False, root)
            print("Both initializations, server replies and three diagnostic snapshots checked per editor.")
    if "timers" in names:
        with tempfile.TemporaryDirectory(prefix="rk-log-timers-", dir="/tmp") as tmp:
            home = Path(tmp).resolve()
            before = timers(red, True, home / "reference")
            after = timers(BINARY, False, home / "port")
            assert before == [0, 0, 0] and after == [2, 1, 0]
            print("Live timer counts at creation, expiry and cancellation", before, after)
            if strict and before != after:
                raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require matching live timer counts.")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
