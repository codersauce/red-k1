"""Drive a profile with two stdio servers through a disposable editor session."""

import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import time
import unittest


def serve(name):
    def reply(**body):
        payload = json.dumps({"jsonrpc": "2.0", **body}).encode()
        sys.stdout.buffer.write(f"Content-Length: {len(payload)}\r\n\r\n".encode() + payload)
        sys.stdout.buffer.flush()

    pos = {"line": 0, "character": 0}
    span = {"start": pos, "end": {"line": 0, "character": 4}}
    stream = sys.stdin.buffer
    while header := stream.readline():
        size = int(header.split(b":", 1)[1])
        while stream.readline().strip():
            pass
        msg = json.loads(stream.read(size))
        method = msg.get("method")
        with Path(name + ".log").open("a") as log:
            log.write(json.dumps(msg) + "\n")
        if method == "exit":
            return
        doc = msg.get("params", {}).get("textDocument", {}) if msg.get("params") else {}
        if method == "textDocument/didOpen":
            reply(method="textDocument/publishDiagnostics", params={
                "uri": doc["uri"], "version": doc["version"],
                "diagnostics": [{"message": name + " note", "severity": 2, "range": span}],
            })
        if "id" not in msg:
            continue
        result = None
        if method == "initialize":
            result = {"capabilities": {
                "textDocumentSync": 2, "hoverProvider": True, "codeActionProvider": True,
                "definitionProvider": name == "lint",
            }}
        elif method == "textDocument/hover":
            result = {"contents": name + " hover"}
        elif method == "textDocument/definition":
            result = {"uri": doc["uri"], "range": span}
        elif method == "textDocument/codeAction":
            if name == "compiler":
                time.sleep(0.15)  # Deliberately arrive after the linter.
            result = [{"title": name + " fix", "edit": {"changes": {
                doc["uri"]: [{"range": span, "newText": name}]
            }}}]
        reply(id=msg["id"], result=result)


class CompanionServersTest(unittest.TestCase):
    def test_dispatch_and_diagnostics(self):
        from terminal_test import BINARY, Editor

        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        env = dict(HOME=str(root), PATH=f"{root}:/usr/bin:/bin", CI="true")
        for kind in ("CONFIG", "CACHE", "DATA", "STATE"):
            env[f"XDG_{kind}_HOME"] = str(root / kind.lower())
        pack = root / "pack"
        pack.mkdir()
        (pack / "red-plugin.toml").write_text(
            '[plugin]\nid="sample"\nname="Sample"\nversion="1.0.0"\nred_api="^0.12.0"\n'
            '[languages.sample]\nextensions=["sample"]\n'
            '[languages.sample.lsp]\ncommand="compiler"\n'
        )
        (pack / "red-tools.toml").write_text(
            'schema_version=2\n[languages.sample]\ndefault_profile="full"\n'
            '[languages.sample.profiles.full]\nprimary="compiler"\ncompanions=["lint"]\n'
            '[tools.compiler]\ncommand="compiler"\n[tools.lint]\ncommand="lint"\n'
        )
        for name in ("compiler", "lint"):
            command = shlex.join([sys.executable, str(Path(__file__).resolve()), "--serve", name])
            (root / name).write_text("#!/bin/sh\nexec " + command + "\n")
            (root / name).chmod(0o755)
        source = root / "demo.sample"
        source.write_text("text\nmore\n")

        def run(*args):
            result = subprocess.run([BINARY, *args], cwd=root, env=env, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)

        def requests(name, method):
            path = root / (name + ".log")
            messages = [json.loads(row) for row in path.read_text().splitlines()] if path.exists() else []
            return [m for m in messages if m.get("method") == "textDocument/" + method]

        run("plugin", "install", "--path", pack)
        run("language", "tools", "sample", "--profile", "full", "--optional", "lint", "--yes")
        ed = Editor(root, ["-c", "disable_ai=true", "-c", "updates.mode=off", source], env)
        self.addCleanup(ed.close)
        ed.wait(lambda: requests("compiler", "didOpen") and requests("lint", "didOpen"))
        ed.send("K")
        ed.sees("compiler hover")
        self.assertFalse(requests("lint", "hover"))
        ed.send("\x1b")
        ed.send("jgd")
        ed.wait(lambda: requests("lint", "definition") and ed.cursor and "text" in ed.lines[ed.cursor[1]])
        self.assertFalse(requests("compiler", "definition"))

        ed.send(" .")
        ed.sees("compiler fix")
        ed.sees("lint fix")
        for name in ("compiler", "lint"):
            call, = requests(name, "codeAction")
            notes = call["params"]["context"]["diagnostics"]
            self.assertEqual([note["message"] for note in notes], [name + " note"])
        ed.send("lint\r")
        ed.wait(lambda: any("1 lint" in line for line in ed.lines.values()))
        ed.send(":w\r")
        ed.wait(lambda: all(requests(name, "didSave") for name in ("compiler", "lint")))
        self.assertEqual(source.read_bytes(), b"lint\nmore\n")
        ed.send("u")
        ed.wait(lambda: any("1 text" in line for line in ed.lines.values()))
        # The undo frame can precede either server's last didChange. Let both
        # consume the edit and shut down before the temporary log directory goes.
        for name in ("compiler", "lint"):
            ed.wait(lambda: len(requests(name, "didChange")) >= 2)
            changes = requests(name, "didChange")
            self.assertEqual([m["params"]["textDocument"]["version"] for m in changes], [2, 3])
        ed.quit()
        self.assertEqual(source.read_bytes(), b"lint\nmore\n")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--serve":
        serve(sys.argv[2])
    else:
        unittest.main()
