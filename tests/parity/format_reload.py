"""Exercise language reload while a real format-on-save request is outstanding."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import BINARY, Editor, EXTERNAL, FIXTURE, OFFLINE, ORIGINAL, TYPED, events, messages, read
from git_dashboard import settle

CASES = {label + action: (bool(label), action)
         for label in ("", "as-")
         for action in ("replace", "unmatch", "disable", "edit", "race", "unchanged", "invalid", "add", "remove")}


def run(exe, reference, root, case):
    rename, action = CASES[case]
    keep = action in ("unchanged", "invalid", "add", "remove")
    refuse = action in ("race", "edit")
    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    config = cfg / "config.toml"
    source = root / "original.rs"
    source.write_bytes(ORIGINAL)
    target = root / "out.rs" if rename else source

    def configure(server, mode, *, peer=False, enabled=True, extension="rs"):
        args = ["-B", str(FIXTURE), str(root), mode, server]
        config.write_text(f"""[lsp]
enabled={str(enabled).lower()}
[lsp.servers.rust]
language_id="rust"
file_extensions=["{extension}"]
command={json.dumps(sys.executable)}
args={json.dumps(args)}
""")
        if peer:
            args = ["-B", str(FIXTURE), str(root), "unsupported", "peer"]
            with config.open("a") as stream:
                stream.write(f"""
[lsp.servers.alfa]
language_id="check"
file_extensions=["rs"]
command={json.dumps(sys.executable)}
args={json.dumps(args)}
""")

    def saw(server, method, count=1):
        return sum(m.get("method") == method for m in messages(root, server)) >= count

    configure("before", "hold" if keep else "retire", peer=action == "remove")
    flags = [f for f in OFFLINE if not f.startswith("lsp.enabled=")]
    flags.extend(["formatting.provider=lsp", "formatting.on_save=true"])
    opts = [arg for item in flags for arg in ("-c", item)]
    ed = Editor(root, [*opts, source], fresh=True, binary=exe)

    def escape():
        ed.send("\x1b", frame=False)
        settle(ed, 0.12)
        ed.resize(ed.cols + 1, ed.rows + 1)
        ed.wait(lambda: " NORMAL " in ed.lines.get(ed.rows - 1, ""))

    try:
        ed.wait(lambda: saw("before", "textDocument/didOpen"), timeout=8)
        if action == "remove":
            ed.wait(lambda: saw("peer", "textDocument/didOpen"), timeout=8)
        ed.send("A!", frame=False)
        ed.wait(lambda: saw("before", "textDocument/didChange"))
        escape()
        ed.send(":w out.rs\r" if rename else ":w\r", frame=False)
        ed.wait(lambda: saw("before", "textDocument/formatting"), timeout=8)
        assert read(target) == (None if rename else ORIGINAL)
        if action == "edit":
            ed.send("iQ", frame=False)
            ed.wait(lambda: saw("before", "textDocument/didChange", 2))
            escape()
        if action == "race":
            target.write_bytes(EXTERNAL)
        if action == "invalid":
            config.write_text("[languages.rust]\nshiftwidth='oops'\n")
        elif action in ("add", "remove"):
            configure("before", "hold", peer=action == "add")
        elif not keep:
            configure("after", "empty", enabled=action != "disable", extension="other" if action == "unmatch" else "rs")

        ed.send(":languages reload\r", frame=False)
        if keep:
            result = b"Language reload failed" if action == "invalid" else b"reloaded"
            ed.wait(lambda: result in ed.raw, timeout=8)
            assert read(target) == (None if rename else ORIGINAL)
            assert not saw("before", "shutdown")
            (root / "release").touch()
        else:
            ed.wait(lambda: saw("before", "exit"), timeout=8)
        if refuse:
            ed.wait(lambda: saw("after", "textDocument/didOpen"), timeout=8)
            assert read(target) == (EXTERNAL if action == "race" else None if rename else ORIGINAL)
            assert read(source) == (EXTERNAL if action == "race" and not rename else ORIGINAL)
            draft = "👋xyzQ!\r\n" if action == "edit" else TYPED.decode()
            opened, = [m for m in messages(root, "after") if m.get("method") == "textDocument/didOpen"]
            assert opened["params"]["textDocument"]["text"] == draft
            assert not saw("after", "textDocument/didSave")
            ed.quit(":q!\r")
        else:
            expected = "👋before!\r\n".encode() if keep else TYPED
            ed.wait(lambda: read(target) == expected, timeout=8)
            if rename:
                assert read(source) == ORIGINAL
            if action not in ("disable", "unmatch"):
                owner = "before" if keep else "after"
                ed.wait(lambda: saw(owner, "textDocument/didSave"))
            # A fallback has only the original edit to undo. If the same
            # formatter answered, the first undo removes its edit instead.
            ed.send("u:w!\r", frame=False)
            ed.wait(lambda: read(target) == (TYPED if keep else ORIGINAL))
            ed.quit(":q\r")
        trace = list(events(root, ("before", "after", "peer")))
        assert sum(event[1] == "formatting" for event in trace) == 1
        return trace, read(source), read(target)
    finally:
        (root / "release").touch()
        ed.close()


def compare(red, names):
    total = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-reload-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            expected = run(red, True, root / "red", name)
            actual = run(BINARY, False, root / "port", name)
            assert actual == expected, (name, expected, actual)
            total += len(expected[0])
    print(f"{len(names)} reloads during save and {total} document messages matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
