"""Act as a protocol v5 clipboard client without accessing the system clipboard."""

import base64
from contextlib import contextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import socket
import tempfile

from welcome import OFFLINE
from wire import owner


def send(stream, msg):
    stream.write(json.dumps(msg, ensure_ascii=False).encode() + b"\n")
    stream.flush()


def read(stream):
    msg = json.loads(stream.readline())
    assert msg["type"] != "error", msg
    return msg


@contextmanager
def attached(exe, reference, text, options, *, filename="demo.txt", size=(96, 19)):
    with tempfile.TemporaryDirectory(prefix="cb-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        env = dict(HOME=str(root), XDG_CONFIG_HOME=str(root / "cfg"),
                   XDG_STATE_HOME=str(root / "state"), PATH="/usr/bin:/bin", TERM="xterm-256color")
        directory = root / ("cfg/red" if reference else "cfg/red-k1")
        endpoint = directory / "run" if reference else root / "state/red-k1/run"
        directory.mkdir(parents=True)
        (directory / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"0.17.0"}\n')
        assert filename == Path(filename).name and filename not in ("", ".", "..")
        path = root / filename
        path.write_bytes(text.encode())
        flags = [*OFFLINE, "key_hints.enabled=false", *options]
        options = [argument for flag in flags for argument in ("-c", flag)]
        with owner(exe, root, env, "test", endpoint, *options, filename=filename):
            with socket.socket(socket.AF_UNIX) as sock:
                sock.settimeout(5)
                sock.connect(str(endpoint / "test.sock"))
                with sock.makefile("rwb") as stream:
                    send(stream, dict(type="connect", columns=size[0], rows=size[1], protocol_version=5,
                                      reconnect_token=(endpoint / "test.token").read_text(),
                                      last_revision=None, focused=True))
                    answer = read(stream)
                    assert answer["type"] == "connected"
                    yield stream, answer, path
                    send(stream, {"type": "stop"})
                    assert read(stream)["type"] == "stopped"


@dataclass(frozen=True)
class Mouse:
    kind: str
    column: int
    row: int
    modifiers: str = ""


NAMED_KEYS = {"<C-[>": {"character": "["}, "<F12>": {"function": 12}, "<Up>": "up", "<Down>": "down", "<BS>": "backspace",
              "<C-Up>": "up", "<C-Down>": "down", "<Left>": "left", "<Right>": "right",
              "<Home>": "home", "<End>": "end", "<Delete>": "delete", "<Tab>": "tab"}


def input_event(key, sequence, case):
    ctrl = {"\x03": "c", "\x07": "g", "\x0e": "n", "\x0f": "o", "\x10": "p", "\x12": "r",
            "\x14": "t", "\x15": "u", "\x16": "v", "\x17": "w"}
    codes = {"\r": "enter", "\x1b": "escape", **NAMED_KEYS}
    if isinstance(key, Mouse):
        report = dict(kind={key.kind: "Left"}, column=key.column, row=key.row, modifiers=key.modifiers)
        event = dict(kind="mouse", event=report)
    else:
        code = codes.get(key, {"character": ctrl.get(key, key)})
        control = key in ctrl or key in ("<C-[>", "<C-Up>", "<C-Down>")
        event = dict(kind="key", code=code, modifiers=["control"] if control else [])
    msg = dict(type="input", sequence=sequence, event=event)
    if case != "legacy":
        primary = {"write-only": "write_only", "unavailable": "unavailable"}.get(case, "read_write")
        msg["clipboard"] = dict(primary=primary, system_write_only=case == "write-only")
    return msg


def respond(stream, msg, values, refused):
    kind = msg["type"]
    if kind == "clipboard_write":
        assert msg["final_chunk"]
        values["system"] = msg["text"]
        return
    if kind == "register_write":
        text = base64.b64decode(msg["base64"], validate=True).decode()
        if not refused:
            values[msg["target"]] = text
        answer = None
    else:
        assert kind in ("clipboard_read", "primary_read")
        answer = values["system" if kind == "clipboard_read" else "primary"]
    result = {"Err": "fixture refused"} if refused else {"Ok": answer}
    send(stream, dict(type="clipboard_read_result", result=result))
