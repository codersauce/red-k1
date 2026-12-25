"""A local server sends workspace/applyEdit without a client edit command."""

import json
from pathlib import Path
import sys

from agent_language_fixture import incoming
from service_fixture import send


def run(directory):
    config = json.loads((directory / "requests.json").read_bytes())
    requests = iter(config["requests"])
    active = None
    versions = {}

    def request():
        nonlocal active
        current = next(requests, None)
        if current is None:
            active = None
            return
        active = current["id"]
        params = current["params"]
        for item in params.get("edit", {}).get("documentChanges", []):
            doc = item.get("textDocument", {})
            if doc.get("version") in ("live", "stale"):
                doc["version"] = versions[doc["uri"]] - (doc["version"] == "stale")
        send(dict(id=active, method="workspace/applyEdit", params=params))

    with (directory / "observed.jsonl").open("a", encoding="utf-8") as output:
        for message in incoming():
            method = message.get("method")
            params = message.get("params") or {}
            record = message
            if method == "initialize":
                record = dict(
                    method=method, root=params.get("rootUri"), workspace=params["capabilities"].get("workspace")
                )
            print(json.dumps(record), file=output, flush=True)
            if method == "initialize":
                sync = dict(openClose=True, change=config.get("sync", 1), save=dict(includeText=True))
                send(dict(id=message["id"], result={"capabilities": {"textDocumentSync": sync}}))
            elif method == "shutdown":
                send(dict(id=message["id"], result=None))
            elif method == "exit":
                break
            elif method in ("textDocument/didOpen", "textDocument/didChange"):
                doc = params["textDocument"]
                versions[doc["uri"]] = doc["version"]
                if method == config.get("on", "textDocument/didOpen") and active is None:
                    request()
            elif method is None and active is not None and message.get("id") == active:
                request()
            elif "id" in message:
                send(dict(id=message["id"], result=None))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
