"""Exercise plain and compound language-server suggestions with a local inline provider."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot_menu import BINARY, FIXTURE, first_launch, snapshot, difference, ESC, ACCEPT, OPEN
from helix_language import SERVER, records

CASES = {"label": "value", "edit": "value", "insert": "valuable", "commit": "value",
         "command": None, "snippet": None, "additional": None, "case": None, "resolve": None}
SOURCE = "🌿va\nnext\n"


def trial(exe, reference, root, name):
    log = root / "provider"
    args = ["-B", str(SERVER), "selection-" + name]
    flags = [
        "key_hints.enabled=false", "formatting.on_save=false", "completion.inline_mode=coordinated",
        "disable_ai=false", "copilot.enabled=true", "copilot.debounce_ms=160",
        f"copilot.command={json.dumps(sys.executable)}", "completion.auto_trigger=false",
        f"copilot.args={json.dumps(['-B', str(FIXTURE), str(log), 'selected'])}",
        "lsp.enabled=true", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
        f"lsp.servers.rust.args={json.dumps(args)}",
    ]

    def calls(method):
        data = log.read_bytes().split(b"\n")[:-1] if log.exists() else []
        return [r["params"] for r in map(json.loads, data) if r.get("method") == method]

    word = "value" if reference and name == "resolve" else CASES[name]
    source = root / "file.rs"
    frames, writes = [], []
    with first_launch(exe, reference, options=flags, content=SOURCE, name=source.name, home=root) as (ed, _):
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait((root / "opened").exists)
        ed.send("A" + OPEN, frame=False)
        ed.sees("│   value")
        if word:
            ed.sees("🌿" + word + "_tail")
            ed.wait(lambda: calls("textDocument/didShowCompletion"))
        ed.pump_for(.42)
        sent = calls("textDocument/inlineCompletion")
        assert len(sent) == len(calls("textDocument/didShowCompletion")) == int(bool(word)), (name, sent)
        if word:
            assert sent[0]["context"] == {"triggerKind": 2, "selectedCompletionInfo": {
                "range": {"start": {"line": 0, "character": 2}, "end": {"line": 0, "character": 4}},
                "text": word,
            }}, sent
            assert "local detail" not in log.read_text()
        else:
            assert "🌿va" in ed.lines[1] and "_tail" not in ed.screen
        frames.append(snapshot(ed))
        assert source.read_bytes() == SOURCE.encode()
        if CASES[name]:
            commit = name == "commit"
            ed.send(";" if commit else ACCEPT, frame=False)
            text = "🌿" + word + (";" if commit else "_tail")
            ed.sees(text + "_plain")
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
            ed.pump_for(.1)
            assert len(calls("workspace/executeCommand")) == (0 if commit else 1)
            for i, target in enumerate((text + "\nnext\n", SOURCE)):
                if i:
                    ed.send("u", frame=False)
                    ed.wait(lambda: text not in ed.lines[1])
                previous = source.read_bytes()
                before = ed.frames
                ed.send(":w\r", frame=False)
                ed.wait_for_write(source, after=before, previous=previous)
                ed.saved(source)
                assert source.read_bytes() == target.encode(), (name, source.read_bytes())
                writes.append(source.read_bytes())
                frames.append(snapshot(ed))
        messages = records(root)
        reads = [m["params"] for m in messages if m.get("method") == "textDocument/completion"]
        assert len(reads) == 1 and reads[0]["position"] == dict(line=0, character=4), reads
        assert not any(m.get("method") in ("workspace/executeCommand", "completionItem/resolve") for m in messages)
        return frames, reads, writes


def compare(red, cases, strict):
    screens = separate = writes = 0
    for name in cases:
        with tempfile.TemporaryDirectory(prefix="rkshare", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "home"
            old = trial(red, True, root, name)
            root.rename(root.with_name("reference"))
            new = trial(BINARY, False, root, name)
            assert old[1:] == new[1:], (name, old[1:], new[1:])
            writes += len(new[2])
            for a, b in zip(old[0], new[0], strict=True):
                if name == "resolve" and not strict:
                    assert a[1:3] == b[1:3] and a[0][1:] == b[0][1:]
                    assert a[0][0].endswith("🌿value_tail") and b[0][0].endswith("🌿va")
                    separate += 1
                else:
                    assert a == b, (name, difference(a, b))
                    screens += 1
    print(f"{len(cases)} suggestions, {screens} direct screens, {separate} unresolved item checks, "
          f"{writes} writes per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
