"""An offline server and its helper, both owned by one disposable test directory."""

import fcntl
from pathlib import Path
import os
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_language_fixture import incoming
from service_fixture import send


def idle(helper):
    stop = Path("stop")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not stop.exists():
        if helper and Path("ping").exists() and not Path("pong").exists():
            Path("pong").touch()
        time.sleep(.01)


def serve(mode):
    helper = mode == "helper"
    # The kernel releases the lock on exit, even if a guest's init
    # process has yet to reap the child. Never signal a recycled PID.
    with Path("helper" if helper else "server").open("x") as record:
        fcntl.flock(record, fcntl.LOCK_EX)
        print(os.getpid(), os.getpgrp(), os.getsid(0), file=record, flush=True)
        if helper:
            Path("online").touch()
            idle(True)
            return
        proc = subprocess.Popen([sys.executable, "-B", __file__, "helper"],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.monotonic() + 10
        while not Path("online").exists():
            assert proc.poll() is None and time.monotonic() < deadline
            time.sleep(.01)
        if mode == "initializing":
            Path("ready").touch()
            idle(False)
            return
        for msg in incoming():
            result = None
            method = msg.get("method")
            if method == "initialize":
                result = {"capabilities": {"textDocumentSync": 1}}
            elif method == "textDocument/didOpen":
                assert msg["params"]["textDocument"]["text"] == "one\ntwo\n"
                Path("ready").touch()
                if mode == "blocked":
                    idle(False)
                    return
            elif method == "shutdown":
                Path("shutdown").touch()
            elif method == "exit":
                Path("exit").touch()
                return
            if "id" in msg:
                send({"id": msg["id"], "result": result})


if __name__ == "__main__":
    serve(sys.argv[1])
