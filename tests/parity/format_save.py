"""Compare Save As destinations, undo, and language-server traffic through real editors."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from welcome import BINARY, Editor, OFFLINE

FIXTURE = Path(__file__).resolve().parents[1] / "lsp_save_fixture.py"
ORIGINAL = "👋xyz\r\n".encode()
TYPED = "👋xyz!\r\n".encode()
EXTERNAL = b"written by another process\n"
CASES = {
    "named": "out.rs", "new-language": "out.py", "same": "source.rs",
    "normal": "", "plain": "out.txt", "first": "out.py", "first-rust": "out.rs",
    "forced": "out.py", "disabled": "out.py", "unsupported": "out.py",
    "write-quit": "out.py", "hold": "out.rs", "initialize": "out.py",
    "stale": "out.py", "cursor": "out.py", "race": "out.py", "repeat": "out.rs",
    "malformed": "out.py", "invalid": "out.py", "overlap": "out.py",
    "error": "out.py", "empty": "out.py", "null": "out.py",
    "saveas": "out.py", "enew": "out.py", "slow-shutdown": "out.py",
    "retry-range": "", "retry-surrogate": "", "retry-reversed": "", "retry-overlap": "",
    "retry-twice": "", "retry-two-overlaps": "", "retry-error": "", "retry-empty": "", "retry-all": "",
    "completion-shape": "out.py", "broken-batch": "out.rs",
    "force-later": "out.py", "switch": "out.py", "settings": "out.py",
}
MAPPINGS = {
    "map-save": ("normal", "Save", ""),
    "map-insert": ("insert", "Save", ""),
    "retry-insert": ("insert", "Save", ""),
    "map-new": ("normal", '{SaveAs="out.py"}', "out.py"),
    "map-new-insert": ("insert", '{SaveAs="out.py"}', "out.py"),
    "map-force": ("insert", "ForceSave", ""),
    "map-force-new": ("insert", '{ForceSaveAs="out.py"}', "out.py"),
}
CASES.update({key: path for key, (_, _, path) in MAPPINGS.items()})
UNFORMATTED = {"forced", "disabled", "unsupported", "plain", "error", "empty", "null",
               "map-force", "map-force-new", "retry-twice", "retry-two-overlaps", "retry-error", "retry-empty"}
BAD_EDITS = "invalid LSP formatting edits: LSP protocol error: "
WARNINGS = {
    "retry-error": "fixture failure",
    "retry-twice": BAD_EDITS + "LSP position 0:9 is outside its line",
    "retry-two-overlaps": BAD_EDITS + "LSP text edits overlap",
}
SERVERS = ("rust", "python")
REJECT = {"malformed", "invalid", "overlap", "stale", "race", "completion-shape", "broken-batch"}
HELD = {"initialize", "hold", "stale", "cursor", "race", "repeat", "switch", "force-later"}


def messages(root, lang):
    path = root / lang
    if not path.exists():
        return []
    lines = path.read_bytes().split(b"\n")[:-1]
    return [json.loads(line) for line in lines]


def events(root, servers=SERVERS):
    for lang in servers:
        for m in messages(root, lang):
            method = m.get("method", "")
            if not method.startswith("textDocument/"):
                continue
            params = m["params"]
            doc = params["textDocument"]
            target = Path(unquote(urlparse(doc["uri"]).path))
            assert target.parent == root, target
            kind = method.split("/")[-1]
            body = None
            if kind == "didOpen":
                body = (doc["languageId"], doc["text"])
            elif kind == "didChange":
                body = params["contentChanges"]
            elif kind == "formatting":
                body = params["options"]
            elif kind == "didSave":
                body = params.get("text")
            yield lang, kind, target.name, doc.get("version"), body


def options(root, case):
    flags = [*OFFLINE, "lsp.enabled=true", "formatting.provider=lsp",
             "formatting.on_save=" + ("false" if case == "disabled" else "true")]
    if case in MAPPINGS:
        mode, binding, _ = MAPPINGS[case]
        flags.append(f"keys.{mode}.F6={binding}")
    if case == "settings":
        flags += ["languages.python.shiftwidth=7", "languages.python.expandtab=false"]
    for lang in SERVERS:
        args = ["-B", str(FIXTURE), str(root), case, lang]
        flags += [f"lsp.servers.{lang}.command={json.dumps(sys.executable)}",
                  f"lsp.servers.{lang}.args={json.dumps(args)}"]
    return [arg for flag in flags for arg in ("-c", flag)]


def read(path):
    return path.read_bytes() if path.exists() else None


def run(exe, reference, root, case):
    root.mkdir()
    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    (cfg / "config.toml").touch()
    first = case.startswith("first") or case == "enew"
    old = root / ("source.txt" if first else "source.rs")
    new = root / CASES[case] if CASES[case] else old
    old.write_bytes(ORIGINAL)
    ed = Editor(root, [*options(root, case), old], fresh=True, binary=exe)

    modes = []

    def mode_after_redraw(mode):
        # The direct terminal can update just the changed columns. A new
        # status row lets this driver compare complete lines in both editors.
        ed.resize(ed.cols + 1, ed.rows + 1)
        ed.wait(lambda: mode in ed.lines.get(ed.rows - 1, ""))
        modes.append((ed.lines[1], ed.lines[ed.rows - 1], ed.cursor))

    def wait_for(method, path, count=1):
        ed.wait(lambda: sum(e[1:3] == (method, path.name) for e in events(root)) >= count)

    try:
        ed.sees("xyz")
        if case in WARNINGS:
            ed.resize(245, 25)
        if not first:
            wait_for("didOpen", old)
        if case == "enew":
            ed.send(":enew\r", frame=False)
            settle(ed, 0.14)
        ed.send("i👋xyz!" if case == "enew" else "A!", frame=False)
        if not first:
            wait_for("didChange", old)
        else:
            settle(ed, 0.12)
        inserting = case in MAPPINGS and MAPPINGS[case][0] == "insert"
        if not inserting:
            ed.send("\x1b", frame=False)
            settle(ed, 0.10)
        if case in MAPPINGS:
            ed.send("\x1b[17~", frame=False)
        else:
            command = {"write-quit": "wq", "forced": "w!", "saveas": "saveas", "retry-all": "wa"}.get(case, "w")
            ed.send(":" + (command + " " + CASES[case]).rstrip() + "\r", frame=False)
        waited = None
        if case in HELD:
            ed.wait(lambda: any(root.glob("waiting-*")) or new.exists())
            waited = not new.exists()
            if waited:
                if case == "race":
                    new.write_bytes(EXTERNAL)
                elif case == "stale":
                    ed.send("0iQ", frame=False)
                    settle(ed, 0.15)
                    ed.send("\x1b", frame=False)
                elif case == "cursor":
                    ed.send("0", frame=False)
                elif case == "switch":
                    (root / "other.txt").write_text("not a target\n")
                    ed.send(":e other.txt\r", frame=False)
                elif case == "force-later":
                    ed.send(":w! different.txt\r", frame=False)
                elif case == "repeat":
                    ed.send(":w out.rs\r", frame=False)
                settle(ed, 0.12)
            (root / "release").touch()
        if case == "write-quit":
            ed.wait(lambda: ed.proc.poll() is not None)
            assert ed.proc.returncode == 0
        elif case in REJECT:
            # A rejected Save As closes its provisional document and
            # restores the source before a second write can target it.
            wait_for("didClose", new)
            wait_for("didOpen", old, 2)
        elif case == "force-later":
            wait_for("didClose", new)
            ed.wait(lambda: (root / "different.txt").exists())
        elif case == "plain":
            wait_for("didClose", old)
            ed.wait(new.exists)
        else:
            # A forced write can finish before the new server starts.
            # Do not undo or quit until it has seen the first save.
            wait_for("didSave", new)
        saved = (read(old), read(new))
        if case in WARNINGS:
            message = "! format-on-save unavailable; saved unformatted: " + WARNINGS[case]
            ed.wait(lambda: ed.lines.get(ed.rows) == message)
        if case.startswith("retry-"):
            calls = [m for m in messages(root, "rust") if m.get("method") == "textDocument/formatting"]
            assert len(calls) == 2 and calls[0]["id"] != calls[1]["id"], (case, calls)
            assert calls[0]["params"] == calls[1]["params"], (case, calls)
            assert sum(e[1] == "didSave" for e in events(root)) == 1
        if inserting:
            mode_after_redraw("INSERT")
            assert ed.native_cursor is not None, (case, ed.screen)
            ed.send("\x1b", frame=False)
            ed.wait(lambda: ed.native_cursor is None)
            mode_after_redraw("NORMAL")
        if case == "switch":
            assert (root / "other.txt").read_text() == "not a target\n"
            ed.send("0i?", frame=False)
            settle(ed, 0.10)
            ed.send("\x1b", frame=False)
            settle(ed, 0.09)
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: (root / "other.txt").read_text() == "?not a target\n")
        elif case == "force-later":
            assert read(root / "different.txt") == TYPED
        elif case in REJECT:
            # Prove which identity survived cancellation without changing
            # any file outside the private workspace.
            ed.send(":w!\r", frame=False)
            wait_for("didSave", old)
        elif case != "write-quit" and (case not in UNFORMATTED or case.startswith("retry-")):
            ed.send("u", frame=False)
            settle(ed, 0.08)
            ed.send(":w!\r", frame=False)
            wait_for("didSave", new, 2)
        final = (read(old), read(new))
        if case != "write-quit":
            ed.quit()
    finally:
        ed.close()
    if case == "slow-shutdown":
        assert all((root / ("replied-" + lang)).exists() for lang in SERVERS), "shutdown timed out"
        assert not (root / "early-exit").exists(), "exit arrived before the shutdown response"
    if case in HELD:
        assert waited, ("destination written before reply", case)
    if old != new:
        assert saved[0] == ORIGINAL, (case, saved)
    if case in REJECT:
        other = EXTERNAL if case == "race" else None
        retained = {"stale": b"Q" + TYPED, "race": TYPED.replace(b"xyz", b"python")}.get(case, TYPED)
        assert saved[1] == other and final == (retained, other), (case, saved, final)
    elif case == "force-later":
        assert saved[1] is None and final == saved
    else:
        draft = TYPED.replace(b"\r\n", b"\n") if case == "enew" else TYPED
        replacement = b"python" if new.suffix == ".py" else b"rust"
        if case in UNFORMATTED:
            replacement = b"xyz"
        assert saved[1] == draft.replace(b"xyz", replacement), (case, saved)
        if case not in ("write-quit", "switch"):
            undone = ORIGINAL if case.startswith("retry-") and case in UNFORMATTED else draft
            assert final[1] == undone, (case, final)
    return waited, saved, final, list(events(root)), modes


def compare(red, cases, show):
    failures = count = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-format-", dir="/tmp") as folder:
            root = Path(folder).resolve()
            before = run(red, True, root / "rust", case)
            after = run(BINARY, False, root / "port", case)
            if show or before != after:
                print(case, "Rust", before)
                print(case, "K1", after)
            failures += before != after
            count += len(before[3])
    print(f"{len(cases)-failures}/{len(cases)} formatting runs matched across {count} reference messages.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.show)
