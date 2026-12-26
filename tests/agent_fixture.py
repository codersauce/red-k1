#!/usr/bin/env python3
"""Local structured-output fixtures. No network or model calls."""

import json
import os
import sys
import time
from pathlib import Path

LOG = Path("provider.events")


def send(method=None, params=None, id_=None, result=None):
    if method:
        print(json.dumps({"method": method, "params": params}), flush=True)
    else:
        print(json.dumps({"id": id_, "result": result}), flush=True)


def signal_provider(name):
    marker = Path("provider.tmp")
    marker.write_text(str(os.getpid()))
    marker.rename(name)


def main():
    if "--output-format" in sys.argv:
        assert "--tools" in sys.argv and sys.argv[sys.argv.index("--tools") + 1] == ""
        assert "--strict-mcp-config" in sys.argv and "--restricted" in sys.argv
        assert "--no-session-persistence" in sys.argv
        msg = json.loads(sys.stdin.read().splitlines()[-1])
        LOG.write_text(json.dumps(msg))
        print(
            json.dumps(
                {
                    "structured_output": {
                        "message": "Claude fixture",
                        "replacement": "Edited",
                    }
                }
            )
        )
        return
    assert "app-server" in sys.argv
    for line in sys.stdin:
        req = json.loads(line)
        with LOG.open("a") as f:
            f.write(line)
        name = req["method"]
        p = req.get("params", {})
        if "id" not in req:
            continue
        result = {}
        if name == "account/read":
            result = {"account": {"type": "chatgpt"}, "requiresOpenaiAuth": True}
        elif name == "config/read":
            result = {"config": {"mcp_servers": {"must_be_disabled": {}}}}
        elif name == "configRequirements/read":
            result = {
                "requirements": {
                    "featureRequirements": {"hooks": Path("hooks").exists()}
                }
            }
        # A single process can answer both the ephemeral edit and the
        # conversation. Only the handoff fixture permits a second thread.
        elif name == "thread/start" and not p.get("ephemeral") and Path("handoff").exists():
            assert p["approvalPolicy"] == "never" and p["sandbox"] == "read-only"
            assert p["environments"] == []
            result = {"thread": {"id": "conversation"}}
        elif name == "turn/start" and p.get("threadId") == "conversation":
            assert Path("handoff").exists()
            assert p["environments"] == [] and p["sandboxPolicy"]["type"] == "readOnly"
            send(id_=req["id"], result={"turn": {"id": "explicit"}})
            send("item/agentMessage/delta", {"threadId": "conversation", "turnId": "explicit",
                                             "delta": "Discussion received."})
            send("turn/completed", {"threadId": "conversation",
                                    "turn": {"id": "explicit", "status": "completed", "items": []}})
            continue
        elif name == "thread/start":
            assert p["ephemeral"] and p["environments"] == []
            assert p["approvalPolicy"] == "never" and p["sandbox"] == "read-only"
            assert p["config"]["mcp_servers"]["must_be_disabled"]["enabled"] is False
            result = {"thread": {"id": "test"}}
        elif name == "turn/start":
            assert p["environments"] == [] and p["sandboxPolicy"]["type"] == "readOnly"
            prompt = p["input"][0]["text"]
            if Path("hold-inline").exists():
                signal_provider("provider.pending")
                deadline = time.monotonic() + 20
                while not Path("release").exists():
                    if time.monotonic() >= deadline:
                        raise TimeoutError("test did not release the inline response")
                    time.sleep(.015)
            if prompt.startswith("Instruction:\n"):
                # The interactive Codex backend submits the proposal as a
                # tool call. Keep this separate from the JSON-only adapter.
                instruction, separator, _ = prompt.partition("\n\nEditor-owned target and context:")
                assert separator
                if instruction == "Instruction:\nwider":
                    tool = "propose_expanded_replacement"
                    arguments = dict(start_line=1, end_line=2, expected_revision=0,
                                     before="first\nsecond\n", replacement="red\nblue\n",
                                     reason="Keep both lines together")
                else:
                    assert instruction == "Instruction:\nreplace the color line"
                    tool = "submit_replacement"
                    arguments = {"replacement": "Edited\n"}
                send(id_=req["id"], result={"turn": {"id": "turn"}})
                print(json.dumps({
                    "method": "item/tool/call", "id": "replace",
                    "params": {"threadId": "test", "turnId": "turn", "callId": "proposal",
                               "tool": tool, "arguments": arguments},
                }), flush=True)
                acknowledgement = json.loads(sys.stdin.readline())
                assert acknowledgement["id"] == "replace" and acknowledgement["result"]["success"]
                send("turn/completed", {"threadId": "test", "turn": {"id": "turn", "status": "completed"}})
                continue
            info = json.loads(prompt)
            if info["instruction"] == "missing turn":
                send(id_=req["id"], result={"turn": {}})
                continue
            if info["instruction"] == "reordered":
                send("turn/completed", {"threadId": "test", "turn": {"id": "old", "status": "failed"}})
            send(id_=req["id"], result={"turn": {"id": "turn"}})
            if info["instruction"] == "slow":
                time.sleep(0.5)
            if info["instruction"] == "wait for reconnect":
                signal_provider("provider.pid")
                deadline = time.monotonic() + 45
                while not Path("release").exists():
                    if time.monotonic() >= deadline:
                        raise TimeoutError("disconnected session did not release the proposal")
                    time.sleep(0.05)
            reply = {"message": "Test proposal", "replacement": "Edited"}
            command = info["instruction"]
            if command in ("replace the color line", "wider"):
                # The interactive fixture submits just the edit, with no prose.
                reply["message"] = ""
            if command == "automatic":
                reply["replacement"] = "Edited\n"
            if command == "same text":
                reply["replacement"] = info["source"]
            if command == "wrong destination":
                reply["file"] = "other.txt"
            if command.startswith("wider"):
                revision = info.get("target", {}).get("revision", 0)
                scope = dict(start_line=1, end_line=2, expected_revision=revision,
                             before="first\nsecond\n", reason="Keep both lines together")
                if command == "wider mismatch":
                    scope["before"] = "first\nother\n"
                elif command == "wider stale":
                    scope["expected_revision"] += 1
                elif command == "wider disjoint":
                    scope.update(start_line=2, before="second\n")
                elif command == "wider same":
                    scope.update(end_line=1, before="first\n")
                elif command == "wider other":
                    scope["file"] = "other.txt"
                elif command == "wider outside":
                    scope["end_line"] = 99
                reply.update(expanded_scope=scope, replacement="red\nblue\n")
            if command == "replace the color line":
                reply["replacement"] = "Edited\n"
            if info["instruction"] == "change two lines":
                reply["replacement"] = "Blue\nλ\ngreen\n"
            send(
                "item/completed",
                {
                    "threadId": "test",
                    "turnId": "turn",
                    "item": {"type": "agentMessage", "text": json.dumps(reply)},
                },
            )
            if info["instruction"] in ("late", "reordered"):
                wrong = json.dumps({"message": "Stale reply", "replacement": "Wrong"})
                for params in [
                    {"threadId": "test", "turnId": "old"},
                    {"threadId": "another", "turnId": "turn"},
                    {"threadId": "test"},
                ]:
                    send("item/completed", {
                        **params, "item": {"type": "agentMessage", "text": wrong},
                    })
                send("turn/completed", {"threadId": "test", "turn": {"id": "old", "status": "failed"}})
            # The owner can stop this process as soon as it reads the
            # final turn. Signal only after the proposal has been flushed.
            if info["instruction"] == "wait for reconnect":
                signal_provider("provider.sent")
            send(
                "turn/completed",
                {"threadId": "test", "turn": {"id": "turn", "status": "completed"}},
            )
            continue
        send(id_=req["id"], result=result)


if __name__ == "__main__":
    main()
