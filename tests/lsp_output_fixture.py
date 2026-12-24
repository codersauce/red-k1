"""A local full-sync server that can pause reading after didOpen."""

from array import array
import fcntl
import os
from pathlib import Path
import sys
import termios
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_language_fixture import incoming
from service_fixture import send

ORIGINAL = "let x = 1;\n" * 389
KEYS = "abc" * 500


def serve(mode, name):
    with Path(name).open("a") as log:
        def record(*values):
            print(*values, file=log, flush=True)

        version = 0
        current = ""
        record("started", os.getpid())
        for message in incoming():
            method = message.get("method")
            params = message.get("params") or {}
            doc = params.get("textDocument", {})
            result = None
            if method == "initialize":
                sync = {"change": 1, "save": {"includeText": True}}
                result = {"capabilities": {"textDocumentSync": sync}}
            elif method == "textDocument/didOpen":
                current = doc["text"]
                version = doc["version"]
                assert current == ORIGINAL and version == 1
                record("opened")
                if mode == "stall":
                    deadline = time.monotonic() + 45
                    while not Path("release").exists():
                        if time.monotonic() >= deadline or os.getppid() == 1:
                            return
                        time.sleep(0.01)
                    size = array("i", [0])
                    fcntl.ioctl(sys.stdin.fileno(), termios.FIONREAD, size, True)
                    record("released", size[0])
                elif mode == "burst":
                    time.sleep(0.18)
            elif method == "textDocument/didChange":
                assert doc["version"] == version + 1, (doc, version)
                version = doc["version"]
                change, = params["contentChanges"]
                current = change["text"]
                if version <= len(KEYS) + 1:
                    assert current == KEYS[:version - 1] + ORIGINAL, version
                else:
                    assert current == ORIGINAL and version == len(KEYS) + 2, version
                if version == 2 or version % 100 == 0:
                    record("change", version)
            elif method == "textDocument/didSave":
                assert params["text"] == current
                record("saved", version)
            elif method == "shutdown":
                record("shutdown")
            elif method == "exit":
                record("exit")
                return
            if "id" in message:
                send({"id": message["id"], "result": result})
        record("eof", version)


if __name__ == "__main__":
    serve(*sys.argv[1:])
