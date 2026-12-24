"""One local language server with optional import completion and response barriers."""

import json
from pathlib import Path
import sys
import time

from lsp_server import digest, offset


class Server:
    def __init__(self, case, path):
        self.case = case
        self.path = path
        self.text = ""
        self.count = 0
        self.state = dict(requests=[], answered=[], opened=False, version=0)

    def store(self):
        self.state["sha256"] = digest(self.text)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state))
        tmp.replace(self.path)

    def barrier(self, name):
        self.state["waiting"] = name
        self.store()
        until = time.monotonic() + 15
        while not Path("release").is_file():
            if time.monotonic() >= until:
                raise TimeoutError(name)
            time.sleep(.01)
        del self.state["waiting"]

    def offer(self):
        data = dict(id=self.count, context={"name": "β", "length": 7})
        if self.case in ("imports", "recover", "always-empty"):
            data["imports"] = [{"full_import_path": "demo::Widget"}]
        item = dict(label="Widget", detail="widget", kind=6, commitCharacters=[";"])
        if self.case != "no-data":
            item["data"] = data
        if self.case == "direct":
            item["additionalTextEdits"] = self.import_edits()
        if self.case == "decorated":
            item["label"] = "• Widget"
            item["filterText"] = "Widget"
            item["labelDetails"] = {"description": "module"}
            item["insertText"] = "Widget"
        if self.case == "different" and self.count > 1:
            item["detail"] = "other overload"
        return item

    @staticmethod
    def import_edits():
        pos = dict(line=0, character=0)
        return [dict(range=dict(start=pos, end=pos), newText="use demo::Widget;\n")]

    def request(self, method, params):
        if method == "initialize":
            self.state["support"] = (params["capabilities"].get("textDocument", {})
                                     .get("completion", {}).get("completionItem", {}))
            caps = {"textDocumentSync": 2}
            if self.case != "observer":
                caps["completionProvider"] = {"resolveProvider": self.case not in ("off", "imports")}
            return dict(capabilities=caps)
        if method == "textDocument/didOpen":
            self.text = params["textDocument"]["text"]
            self.state.update(opened=True, version=params["textDocument"]["version"])
        elif method == "textDocument/didChange":
            assert params["textDocument"]["version"] > self.state["version"]
            self.state["version"] = params["textDocument"]["version"]
            for edit in params["contentChanges"]:
                if "range" in edit:
                    start = offset(self.text, edit["range"]["start"])
                    end = offset(self.text, edit["range"]["end"])
                    self.text = self.text[:start] + edit["text"] + self.text[end:]
                else:
                    self.text = edit["text"]
        elif method in ("textDocument/completion", "completionItem/resolve"):
            self.state["requests"].append([method, params, self.text])
            if method == "textDocument/completion":
                self.count += 1
                if self.count > 1:
                    if self.case == "hold-refresh":
                        self.barrier("refresh")
                    if self.case == "missing":
                        return []
                    if self.case == "duplicate":
                        return [self.offer(), dict(self.offer(), data={"id": 3})]
                    if self.case in ("exact", "exact-preserved", "exact-no-import"):
                        return {"items": [self.offer(), dict(self.offer(), data=dict(
                            context={"length": 7, "name": "β"}, id=1))], "isIncomplete": False}
                return [self.offer()]
            if self.case.startswith("hold-") and self.case != "hold-refresh":
                self.barrier("resolve")
            if self.case == "bad":
                return None
            if self.case in ("blank", "always-empty") or (self.case == "recover" and self.count == 1):
                return {"label": ""}
            if self.case == "echo":
                return params
            if self.case.startswith("exact"):
                # The original fixture returns the first refreshed candidate
                # (id 2), even though the request chose the second one (id 1).
                chosen = self.offer() if self.case == "exact" else params
                self.state["resolved_data"] = chosen["data"]
                if self.case == "exact-no-import":
                    return chosen
                return dict(chosen, additionalTextEdits=self.import_edits())
            return dict(self.offer(), additionalTextEdits=self.import_edits())
        elif method == "workspace/executeCommand":
            raise AssertionError("unexpected command")

    def run(self):
        while True:
            headers = {}
            while line := sys.stdin.buffer.readline():
                if line in (b"\r\n", b"\n"):
                    break
                key, value = line.decode().split(":", 1)
                headers[key.lower()] = value.strip()
            if not line:
                break
            msg = json.loads(sys.stdin.buffer.read(int(headers["content-length"])))
            method = msg["method"]
            if method == "exit":
                break
            result = self.request(method, msg.get("params", {}))
            if "id" in msg:
                reply = dict(jsonrpc="2.0", id=msg["id"])
                if method == "completionItem/resolve" and self.case == "error":
                    reply["error"] = dict(code=-32001, message="no details available")
                else:
                    reply["result"] = result
                data = json.dumps(reply).encode()
                sys.stdout.buffer.write(f"Content-Length: {len(data)}\r\n\r\n".encode() + data)
                sys.stdout.buffer.flush()
                self.state["answered"].append(method)
            self.store()


if __name__ == "__main__":
    server = Server(sys.argv[1], Path(sys.argv[2]))
    try:
        server.run()
    except Exception as exc:
        server.state["error"] = str(exc)
        server.store()
        raise
