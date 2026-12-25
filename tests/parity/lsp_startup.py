"""Keep a failed server's first document editable and its remedy available."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shlex
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import SERVER, records
from terminal_views import rendered
from welcome import BINARY, Editor, OFFLINE, first_launch

CASES = {prefix + failure: (bool(prefix), failure)
         for prefix in ("", "session-") for failure in ("missing", "denied", "exit", "reject", "repair")}
SOURCE = b"hello\n"
DRAFT = b"hello!\n"


@contextmanager
def launch(exe, reference, root, stub, attached):
    def prepare(home, env):
        directory = home / ("config/red" if reference else "config/red-k1")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "config.toml").touch()

    flags = ["formatting.on_save=false", "completion.auto_trigger=false", "key_hints.enabled=false",
             "lsp.enabled=true", "lsp.servers.rust.args=[]", f"lsp.servers.rust.command={json.dumps(str(stub))}"]
    if attached:
        with first_launch(exe, reference, home=root, name="editor.rs", content=SOURCE.decode(),
                          prepare=prepare, options=flags, expect_welcome=False) as (ed, _):
            yield ed
    else:
        root.mkdir()
        prepare(root, {})
        path = root / "editor.rs"
        path.write_bytes(SOURCE)
        args = [arg for flag in (*OFFLINE, *flags) for arg in ("-c", flag)]
        ed = Editor(root, [*args, path], fresh=True, binary=exe)
        try:
            yield ed
            ed.quit()
        finally:
            ed.close()


def server(stub, mode):
    command = shlex.join([sys.executable, "-B", str(SERVER), mode])
    stub.write_text("#!/bin/sh\nexec " + command + "\n")
    stub.chmod(0o700)


def trial(exe, reference, root, case):
    attached, failure = CASES[case]
    path = root / "editor.rs"
    stub = root.parent / "stub"
    if failure == "denied":
        stub.write_text("inert\n")
    elif failure == "exit":
        stub.write_text("#!/bin/sh\nexit 1\n")
        stub.chmod(0o700)
    elif failure == "reject":
        server(stub, "reject-initialize")
    with launch(exe, reference, root, stub, attached) as ed:
        def ready():
            return ("NORMAL" in ed.screen and ed.lines.get(1, "").strip() == "1 hello"
                    and all(title not in ed.screen for title in ("WELCOME TO RED", "Language tools", "Messages ·")))

        ed.wait(ready)
        issue = "× :LspStatus rust · stub unavailable"
        if failure in ("exit", "reject"):
            issue = f"× Language server rust:{root} stopped:"
        badge = "[1 needs attention · :messages]"
        rendered(ed, lambda: issue in ed.lines[ed.rows] and badge in ed.lines[ed.rows], width=212)
        ed.send(":messages\r", frame=False)
        rendered(ed, lambda: "i language tools" in ed.screen, width=160)
        assert "Red · error · active" in ed.screen and "1 active · 1 retained" in ed.screen, ed.screen
        # Reassemble the wrapped details rather than relying on a fixed
        # width for a temporary directory or a platform-specific errno.
        details = "".join(row.split("│")[-2].strip() for _, row in sorted(ed.lines.items()) if row.count("│") >= 3)
        reasons = {"exit": "exit status: 1", "denied": "Permission denied", "reject": "configuration not ready"}
        why = reasons.get(failure, "No such file or directory")
        if failure != "reject":
            assert str(stub) in details, details
        for text in (str(root), why, ":languages reload"):
            assert text.replace(" ", "") in details.replace(" ", ""), (case, text, details)
        ed.send("i", frame=False)
        rendered(ed, lambda: "Language tools" in ed.screen and "rust · lsp ·" in ed.screen, width=146)
        assert str(stub) in ed.screen, ed.screen
        ed.send("\x1b", frame=False)
        rendered(ed, ready)
        ed.send("A!", frame=False)
        rendered(ed, lambda: "INSERT" in ed.screen and ed.lines.get(1, "").strip() == "1 hello!")
        ed.send("\x1b", frame=False)
        rendered(ed, lambda: "NORMAL" in ed.screen and "hello!" in ed.screen)
        if failure == "repair":
            server(stub, "ready")
            ed.send(":languages reload\r", frame=False)
            ed.wait((root / "opened").exists)
            opened, = [m for m in records(root) if m.get("method") == "textDocument/didOpen"]
            assert opened["params"]["textDocument"]["text"].encode() == DRAFT
            rendered(ed, lambda: "hello!" in ed.screen and "needs attention" not in ed.screen)
        assert path.read_bytes() == SOURCE
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: path.read_bytes() == DRAFT)
        ed.send("u", frame=False)
        rendered(ed, ready)
        assert path.read_bytes() == DRAFT
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: path.read_bytes() == SOURCE)
        settings = root / ("config/red" if reference else "config/red-k1") / "config.toml"
        assert settings.read_bytes() == b""


def compare(red, cases):
    for name in cases:
        for exe, reference in ((red, True), (BINARY, False)):
            with tempfile.TemporaryDirectory(prefix="rk-server-", dir="/tmp") as tmp:
                trial(exe, reference, Path(tmp).resolve() / "project", name)
    print(f"{len(cases)} startup failures, {2 * len(cases)} explicit writes per editor, "
          f"{sum(CASES[n][1] == 'repair' for n in cases)} recovered drafts")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
