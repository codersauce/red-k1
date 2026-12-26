"""Answer a document read after one or more ContentModified replies."""

from collections import Counter
import json
from pathlib import Path
import sys
import time

from helix_lsp_fixture import capabilities, incoming, reply, send, span


def serve(target, count, code, reason):
    attempts = Counter()
    for msg in incoming():
        method = msg.get("method", "")
        with Path("server.log").open("a") as log:
            print(json.dumps([time.monotonic(), msg]), file=log)
        if method == "exit":
            return
        if method == "textDocument/didOpen":
            Path("opened").touch()
        if not method or "id" not in msg:
            continue
        request = {"id": msg["id"]}
        action = method.removeprefix("textDocument/")
        if method == "initialize":
            result = capabilities("combined")
            result["capabilities"]["documentSymbolProvider"] = True
        elif action == "hover" and target == "typeDefinition":
            result = reply(action, msg["params"], "ready")
        elif action in target.split(","):
            if Path("hold").exists():
                Path("arrived").touch()
                deadline = time.monotonic() + 8
                while Path("hold").exists() and time.monotonic() < deadline:
                    time.sleep(.01)
            attempts[msg["id"]] += 1
            if attempts[msg["id"]] <= count:
                send({**request, "error": {"code": code, "message": reason}})
                Path("interrupted").touch()
                continue
            params = msg["params"]
            if action == "documentSymbol":
                result = [dict(name="Resolved", kind=12, range=span(0, 5, 8), selectionRange=span(0, 5, 8))]
            else:
                result = reply(action, params, "ready")
        else:
            result = None
        send({**request, "result": result})


if __name__ == "__main__":
    serve(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
