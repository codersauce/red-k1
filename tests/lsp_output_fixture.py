"""Verify the contents of every update and save seen by a local language server."""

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

EXTRA = "More"
INCREMENTAL = {"delta", "halt"}
BARRIER = {"barrier", "large", "request"}
WAIT = {"stall", "halt", *BARRIER}


def sample(mode):
    # The large example pressures the byte limit before the message limit.
    if mode == "large":
        return "abc" * 10, "let x = 1;\n" * 285975
    return "abc" * 500, "let x = 1;\n" * 389


def expected(mode, version, keys, original):
    n = version - len(keys) - 1
    if n <= 0:
        return keys[:version - 1] + original
    if mode in BARRIER:
        if n <= len(EXTRA):
            return EXTRA[:n] + keys + original
        if n == len(EXTRA) + 1:
            return keys + original
        assert n == len(EXTRA) + 2
    else:
        assert n == 1
    return original


def apply_delta(previous, changes):
    # All edits in this fixture are ASCII on line zero. Undo can also
    # replace the document through the empty line after the final LF.
    def position(at):
        if at["line"] == 0:
            assert 0 <= at["character"] <= previous.index("\n")
            return at["character"]
        assert at == {"line": previous.count("\n"), "character": 0}
        return len(previous)

    for change in changes:
        span = change["range"]
        first = position(span["start"])
        last = position(span["end"])
        assert first <= last
        previous = previous[:first] + change["text"] + previous[last:]
    return previous


def serve(mode, name):
    keys, original = sample(mode)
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
                sync = {"change": 2 if mode in INCREMENTAL else 1, "save": {"includeText": True}}
                result = {"capabilities": {"textDocumentSync": sync}}
            elif method == "textDocument/didOpen":
                current = doc["text"]
                version = doc["version"]
                assert current == original and version == 1
                record("opened")
                if mode in WAIT:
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
                new = doc["version"]
                assert new > version, (new, version)
                if mode in INCREMENTAL:
                    assert new == version + 1, (new, version)
                    current = apply_delta(current, params["contentChanges"])
                else:
                    change, = params["contentChanges"]
                    assert "range" not in change
                    current = change["text"]
                assert current == expected(mode, new, keys, original), new
                if new > version + 1:
                    record("gap", version, new)
                version = new
                if version == 2 or version % 100 == 0:
                    record("change", version)
            elif method == "workspace/symbol":
                assert mode == "request" and params == {"query": ""}
                assert version == len(keys) + 1 and current == keys + original
                record("asked", version)
                result = []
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
