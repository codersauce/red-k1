#!/usr/bin/env python3
"""Local inline provider. Each scripted turn waits for its own release file."""

import json
import os
from pathlib import Path
import select
import sys
import time

ROOT = Path(__file__).resolve().parent
pending = {}
answers = {}
threads = set()


def send(**message):
    print(json.dumps(message), flush=True)


def complete(thread, turn, status="completed"):
    send(method="turn/completed", params={"threadId": thread, "turn": {"id": turn, "status": status}})


def deliver(name, thread, turn, interactive):
    change = {"replacement": f"edited {name}\n"}
    if interactive:
        answers[name] = thread, turn
        send(id=name, method="item/tool/call", params={
            "threadId": thread, "turnId": turn, "callId": f"edit-{name}",
            "tool": "submit_replacement", "arguments": change,
        })
    else:
        body = json.dumps(dict(change, message=""))
        send(method="item/completed", params={
            "threadId": thread, "turnId": turn, "item": {"type": "agentMessage", "text": body},
        })
        complete(thread, turn)


def receive(msg):
    if "id" not in msg:
        return
    ident = msg["id"]
    if ident in answers:
        thread, turn = answers.pop(ident)
        assert msg["result"]["success"], msg
        complete(thread, turn)
        return
    method = msg["method"]
    params = msg.get("params", {})
    result = {}
    if method == "account/read":
        result = {"account": {"type": "chatgpt"}, "requiresOpenaiAuth": True}
    elif method == "config/read":
        result = {"config": {"mcp_servers": {}}}
    elif method == "configRequirements/read":
        result = {"requirements": {"featureRequirements": {"hooks": False}}}
    elif method == "thread/start":
        assert params["ephemeral"] and params["approvalPolicy"] == "never"
        assert params["sandbox"] == "read-only" and params["environments"] == []
        thread = f"thread-{os.getpid()}-{len(threads)}"
        threads.add(thread)
        result = {"thread": {"id": thread}}
    elif method == "turn/start":
        thread = params["threadId"]
        assert thread in threads
        assert params["environments"] == [] and params["sandboxPolicy"]["type"] == "readOnly"
        text = params["input"][0]["text"]
        interactive = text.startswith("Instruction:\n")
        name = text.splitlines()[1] if interactive else json.loads(text)["instruction"]
        assert name in ("one", "two", "three")
        turn = f"turn-{name}"
        pending[name] = thread, turn, interactive
        result = {"turn": {"id": turn}}
        with (ROOT / f"{name}.request").open("x") as file:
            json.dump(params, file)
    elif method == "turn/interrupt":
        for key, (thread, turn, _) in list(pending.items()):
            if thread == params["threadId"] and turn == params["turnId"]:
                pending.pop(key)
                complete(thread, turn, "interrupted")
    send(id=ident, result=result)


def main():
    assert "app-server" in sys.argv
    data = b""
    limit = time.monotonic() + 45
    while time.monotonic() < limit:
        if select.select([0], [], [], .015)[0]:
            block = os.read(0, 65536)
            if not block:
                return
            data += block
            while b"\n" in data:
                line, data = data.split(b"\n", 1)
                receive(json.loads(line))
        for name in list(pending):
            if (ROOT / f"{name}.release").exists():
                deliver(name, *pending.pop(name))
    raise TimeoutError("inline provider did not receive EOF")


if __name__ == "__main__":
    main()
