"""Compare the lifetime of a language request interrupted by a project reload."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import BINARY, SOURCE, ESC, first_launch, painted, settle
from lua_host import with_plugin
from terminal_views import difference

SERVER = Path(__file__).resolve().parents[1] / "lsp_retry_fixture.py"
KEYS = {
    "definition": "gd", "declaration": "gD", "implementation": "gi", "typeDefinition": "gy",
    "references": "gr", "completion": "i\x00", "signatureHelp": "i\x0b", "hover": "K",
}
HELIX = {"declaration", "implementation", "typeDefinition", "references"}
CASES = {method: method for method in KEYS}
CASES.update({name: "hover" for name in ("pause", "move", "wrong-code", "wrong-message")})
CASES.update({"edit": "definition", "dismiss": "completion", "simultaneous": "documentSymbol",
              "hover-type": "typeDefinition", "type-error": "typeDefinition", "hover-error": "hover"})


def options(method, count, code=-32801, reason="Content modified"):
    args = ["-B", str(SERVER), method, str(count), str(code), reason]
    return ["lsp.enabled=true", "completion.auto_trigger=false", "formatting.on_save=false",
            "key_hints.enabled=false", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
            f"lsp.servers.rust.args={json.dumps(args)}"]


def logged(root, method):
    log = root / "server.log"
    data = log.read_bytes().split(b"\n")[:-1] if log.exists() else []
    return [(stamp, req) for stamp, req in map(json.loads, data) if req.get("method") == "textDocument/" + method]


def check_attempts(root, method, count):
    calls = logged(root, method)
    assert len(calls) == count, (method, count, calls)
    first = calls[0][1]
    for index in range(1, count):
        stamp, msg = calls[index]
        assert msg == first, (method, first, msg)
        # Allow clock skew here. The unit test checks the exact backoff.
        delay = min(.1 * 2 ** (index - 1), 1)
        assert stamp - calls[index - 1][0] >= .95 * delay, (method, calls)
    return first["params"]


def editor_trial(exe, reference, root, case):
    method = CASES[case]
    count = {"pause": 5, "dismiss": 2}.get(case, 1)
    code = -32800 if case == "wrong-code" else -32801
    reason = "still being resolved" if case == "wrong-message" else "cOntent MODIFIED"
    if case in ("type-error", "hover-error"):
        reason = "different error"
    flags = options(method, count, code, reason)
    focus = case in ("hover-type", "type-error")
    helix = method in HELIX and not focus
    if helix:
        flags.append("editing_model=helix")
    frames = []
    with first_launch(exe, reference, name="sample.rs", content=SOURCE, options=flags, home=root) as (ed, _):
        ed.send("q", frame=False)
        ed.sees(" NOR " if helix else "NORMAL")
        ed.wait((root / "opened").exists)
        # Escape can move the Vim cursor. At column one, both editors
        # retain the same document, position and revision after dismissal.
        if case == "dismiss":
            (root / "hold").touch()
        else:
            ed.send("4l", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(" 1:5"))
        settle(ed, .1)
        frames.append(painted(ed))
        if focus:
            ed.send("K", frame=False)
            ed.sees("foo is a value")
        ed.send("K" if focus else KEYS[method], frame=False)
        if case == "dismiss":
            ed.wait((root / "arrived").exists)
            ed.sees("INSERT")
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
            (root / "hold").unlink()
        ed.wait((root / "interrupted").exists)
        cancel = {"move": "l", "edit": "iX"}
        if case in cancel:
            ed.send(cancel[case], frame=False)
        if case in cancel or case == "dismiss" or case.startswith("wrong-") or case.endswith("-error"):
            settle(ed, .45)
            attempts = 3 if case == "dismiss" and reference else 1
            assert "firstArg" not in ed.screen
            if case == "type-error":
                ed.sees("Type lookup failed: different error")
            else:
                assert "is a value" not in ed.screen, ed.screen
            if case == "hover-error":
                ed.sees("Hover failed: different error")
            if case == "wrong-message":
                ed.sees("is loading the workspace")
            if case == "dismiss":
                assert ed.lines[ed.rows - 1].endswith(" 1:1")
            if case == "edit":
                assert "Xfoo" in ed.screen, ed.screen
                ed.send(ESC, frame=False)
                ed.sees("NORMAL")
                ed.send("u", frame=False)
                ed.sees("ab foo")
                settle(ed, .12)
        else:
            attempts = count + 1
            ed.wait(lambda: len(logged(root, method)) >= attempts, timeout=8)
            if focus:
                ed.sees("sample.rs:2:3")
            elif method == "hover":
                ed.sees("foo is a value")
            elif method == "completion":
                ed.sees("firstArg")
            elif method == "signatureHelp":
                ed.sees("bar(value: i32)")
            else:
                ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(" 2:3"))
            settle(ed, .15)
        frames.append(painted(ed))
        params = check_attempts(root, method, attempts)
        assert params["position"] == dict(line=0, character=0 if case == "dismiss" else 5), params
        assert (root / "sample.rs").read_bytes() == SOURCE.encode()
    return frames, [params], [], attempts


PLUGIN = r'''
local red = require("red")
red.command{name="ProbeReads", run=function(ctx)
    local waiting = {}
    local function callback(name)
        return function(result, id)
            assert(waiting[name] and waiting[name] == id)
            waiting[name] = nil
            ctx.storage.set(name, {id=id, result=result})
            if next(waiting) == nil then ctx.ui.message("Both answers received") end
        end
    end
    waiting.symbols = ctx.lsp.document_symbols(callback("symbols"))
    waiting.references = ctx.lsp.references(false, callback("references"))
    ctx.storage.set("sent", waiting)
end}
'''


def plugin_trial(exe, reference, root):
    flags = options("documentSymbol,references", 2)
    work = root / "work"
    with with_plugin(exe, reference, root, PLUGIN, name="sample.rs", content=SOURCE, options=flags) as (ed, stored):
        ed.wait((work / "opened").exists)
        ed.send(":ProbeReads\r", frame=False)
        ed.sees("Both answers received")
        settle(ed, .16)
        sent = stored("sent")
        assert sent["symbols"] != sent["references"]
        results = []
        for key in ("symbols", "references"):
            item = stored(key)
            assert item["id"] == sent[key] and item["result"]["ok"] and item["result"]["total"] == 1, item
            results.append(item)
        assert results[0]["result"]["symbols"][0]["name"] == "Resolved"
        assert results[1]["result"]["references"][0]["range"]["start"] == dict(line=1, character=2)
        params = [check_attempts(work, method, 3) for method in ("documentSymbol", "references")]
        return [painted(ed)], params, results, 6


def compare(red, cases, strict):
    screens = requests = callbacks = extra = 0
    for case in cases:
        def run(binary, reference):
            if case == "simultaneous":
                return plugin_trial(binary, reference, work)
            return editor_trial(binary, reference, work, case)

        with tempfile.TemporaryDirectory(prefix="rkread", dir="/tmp") as directory:
            work = Path(directory).resolve() / "run"
            old = run(red, True)
            work.rename(work.with_name("reference"))
            new = run(BINARY, False)
            assert old[1:3] == new[1:3], (case, old[1:3], new[1:3])
            if case == "dismiss":
                assert (old[3], new[3]) == (3, 1)
                extra += old[3] - new[3]
            else:
                assert old[3] == new[3]
            for i, (a, b) in enumerate(zip(old[0], new[0], strict=True)):
                assert a == b, (case, i, difference(a, b))
                screens += 1
            callbacks += len(new[2])
            requests += new[3]
    print(f"{len(cases)} histories, {screens} styled screens, {requests} paired requests, "
          f"{callbacks} callbacks per editor, {extra} extra requests after dismissal in Rust.")
    if strict and extra:
        raise SystemExit("The dismissed completion retried in Rust")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path, help="isolated Rust comparison with the #623 changes")
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
