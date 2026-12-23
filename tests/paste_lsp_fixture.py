"""Local stdio formatter. Record exactly what was available at request time."""

import json
from pathlib import Path
import sys
import time

from agent_language_fixture import incoming
from service_fixture import send


def offset(text, at):
    rows = text.split("\n")
    number = at["line"]
    if number < 0 or number >= len(rows):
        return None
    line = rows[number].removesuffix("\r")
    count = at["character"] * 2
    if not 0 <= count <= len(line.encode("utf-16-le")):
        return None
    try:
        prefix = line.encode("utf-16-le")[:count].decode("utf-16-le")
    except UnicodeDecodeError:
        # A request that precedes didChange may split an old surrogate pair.
        return None
    return sum(len(s) + 1 for s in rows[:number]) + len(prefix)


def span(text, area):
    return offset(text, area["start"]), offset(text, area["end"])


def serve(behavior):
    docs = {}
    serial = 0
    for msg in incoming():
        method = msg.get("method")
        params = msg.get("params") or {}
        doc = params.get("textDocument", {})
        uri = doc.get("uri")
        if method == "exit":
            return
        if method == "textDocument/didOpen":
            docs[uri] = doc["text"]
        if method == "textDocument/didChange":
            for edit in params["contentChanges"]:
                if "range" in edit:
                    start, end = span(docs[uri], edit["range"])
                    assert start is not None and end is not None
                    docs[uri] = docs[uri][:start] + edit["text"] + docs[uri][end:]
                else:
                    docs[uri] = edit["text"]
        if method and method.startswith("textDocument/"):
            event = dict(method=method.split("/", 1)[1], uri=uri, text=docs.get(uri), params=params)
            with Path("events.jsonl").open("a") as stream:
                print(json.dumps(event), file=stream)
        if method == "textDocument/didOpen":
            Path("opened").touch()
        if "id" not in msg or not method:
            continue
        reply = dict(id=msg["id"], result=None)
        if method == "initialize":
            if behavior == "slow":
                Path("started").touch()
                deadline = time.monotonic() + 8
                while not Path("initialize").exists():
                    if time.monotonic() >= deadline:
                        return
                    time.sleep(0.01)
            caps = {"textDocumentSync": {"change": 1 if behavior == "full" else 2, "save": True}}
            if behavior != "unsupported":
                caps["documentRangeFormattingProvider"] = True
            if behavior == "diagnostics":
                caps["diagnosticProvider"] = {"interFileDependencies": False, "workspaceDiagnostics": False}
            reply["result"] = {"capabilities": caps}
        if method == "textDocument/rangeFormatting":
            serial += 1
            area = params["range"]
            source = docs[uri]
            start, end = span(source, area)
            Path(f"requested-{serial}").touch()
            if behavior.startswith("hold"):
                deadline = time.monotonic() + 12
                while not Path(f"release-{serial}").exists():
                    if time.monotonic() > deadline:
                        return
                    time.sleep(0.005)
            if behavior in ("upper", "full"):
                if start is not None and end is not None:
                    reply["result"] = [dict(range=area, newText=source[start:end].upper())]
            elif behavior == "empty":
                reply["result"] = []
            elif behavior == "reject":
                reply = dict(id=msg["id"], error={"code": -32603, "message": "fixture rejected request"})
            elif behavior == "overlap":
                reply["result"] = [dict(range=area, newText="FOO"), dict(range=area, newText="BAR")]
            elif behavior != "null":
                value = {"hold-short": "Z", "hold-long": "REPLACED", "hold-lines": "X\nX",
                         "literal": "XYZ"}.get(behavior, "FOO")
                reply["result"] = [dict(range=area, newText=value)]
        send(reply)
        if method == "textDocument/rangeFormatting":
            Path(f"sent-{serial}").touch()


if __name__ == "__main__":
    serve(sys.argv[1])
