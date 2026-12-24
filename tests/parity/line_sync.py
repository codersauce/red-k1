"""Replay actual LSP changes against the saved file and again after undo."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from line_endings import BREAKS
from welcome import BINARY, first_launch

SERVER = Path(__file__).resolve().parents[1] / "service_fixture.py"
CASES = {f"{label}-{op}": (sep, op) for label, sep in BREAKS.items() for op in ("A", "GA")}


def offset(text, point):
    # LSP 3.17 Text Documents and Position. Do not use str.splitlines,
    # which accepts more separators, or the editor's LF-only row count.
    starts = [0]
    limits = []
    for ending in re.finditer(r"\r\n|\n|\r", text):
        limits.append(ending.start())
        starts.append(ending.end())
    limits.append(len(text))
    line = point["line"]
    row = text[starts[line]:limits[line]]
    prefix = row.encode("utf-16-le")[:2 * point["character"]]
    return starts[line] + len(prefix.decode("utf-16-le"))


def replay(text, changes):
    for change in changes:
        if "range" not in change:
            text = change["text"]
            continue
        start = offset(text, change["range"]["start"])
        stop = offset(text, change["range"]["end"])
        assert start <= stop
        text = text[:start] + change["text"] + text[stop:]
    return text


@contextmanager
def session(exe, reference, home, original, *, definition=None):
    log = home / "messages"
    args = ["-B", str(SERVER), str(log)]
    if definition is not None:
        args.extend(["--definition", json.dumps(definition)])
    options = [
        "key_hints.enabled=false", "lsp.enabled=true", "completion.auto_trigger=false",
        "formatting.on_save=false", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
        f"lsp.servers.rust.args={json.dumps(args)}",
    ]

    def packets():
        try:
            return [json.loads(line) for line in log.read_text().splitlines()]
        except (FileNotFoundError, json.JSONDecodeError):
            return []

    with first_launch(exe, reference, name="source.rs", home=home, content=original, options=options) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def received(method, count=1):
            def messages():
                return [m["params"] for m in packets() if m.get("method") == "textDocument/" + method]

            ed.wait(lambda: len(messages()) >= count, timeout=10)
            return messages()[count - 1]

        opened = received("didOpen")["textDocument"]
        assert opened["text"] == original
        yield ed, opened, received
        events = [m["method"][13:] for m in packets() if m.get("method", "").startswith("textDocument/did")]
        assert events == ["didOpen", "didChange", "didSave", "didChange", "didSave"], events


def run(exe, reference, home, name):
    sep, command = CASES[name]
    original = f"one💡{sep}tail\nthird🌊\n"
    word = "third🌊" if command == "GA" else ("one💡" if sep.endswith("\n") else "tail")
    saved = original.replace(word, word + "!")
    with session(exe, reference, home, original) as (ed, opened, received):
        version = opened["version"]
        server_text = original
        updates = []
        replayed = []
        for index, (keys, expected) in enumerate(((command + "!", saved), ("u", original)), 1):
            ed.send(keys, frame=False)
            change = received("didChange", index)
            doc = change["textDocument"]
            assert doc["uri"] == opened["uri"] and doc["version"] > version
            version = doc["version"]
            updates.append(change["contentChanges"])
            server_text = replay(server_text, updates[-1])
            replayed.append(server_text)
            if index == 1:
                ed.sees("INSERT")
                ed.send("\x1b", frame=False)
                ed.wait(lambda: " NORMAL " in ed.lines.get(ed.rows - 1, ""))
            ed.send(":w!\r", frame=False)
            event = received("didSave", index)
            assert event["textDocument"]["uri"] == opened["uri"] and event["text"] == expected
            assert (home / "source.rs").read_bytes() == expected.encode()

        assert all(len(items) == 1 and "range" in items[0] for items in updates)
        if reference and sep == "\r":
            misplaced = original.replace("tail", "tail!") if command == "GA" else original.replace("one💡", "one💡!")
            assert replayed == [misplaced, misplaced], (name, replayed)
        else:
            assert replayed == [saved, original], (name, replayed)
    return updates


def compare(red, names, strict):
    same = corrected = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-lsp-") as directory:
            home = Path(directory) / "editor"
            left = run(red, True, home, name)
            home.rename(home.with_name("rust"))
            right = run(BINARY, False, home, name)
            if CASES[name][0] == "\r":
                assert left != right
                corrected += 1
                if strict:
                    print(name, left, right)
            else:
                assert left == right, (name, left, right)
                same += 1
    print(f"{same} same and {corrected} corrected LSP histories, {2 * len(names)} changes and saves per editor.")
    if corrected and strict:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Show each changed notification and fail on any difference")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
