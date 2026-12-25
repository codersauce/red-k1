"""Follow a cross-file hover target and edit at the restored jump position."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import BINARY, ESC, SERVER, first_launch, painted, records
from git_dashboard import settle
from terminal_views import difference

SOURCE = "value\n"
DEST = "🌊 Type old\n"
CASES = {
    f"{mode}-{kind}-{state}": (mode, kind, state)
    for mode in ("vim", "helix")
    for kind in ("link", "type")
    for state in ("new", "open", "dirty")
}


def run(exe, rust, root, case):
    mode, kind, state = CASES[case]
    before = "old\n" if state == "dirty" else DEST
    options = [f"editing_model={mode}", "completion.auto_trigger=false", "formatting.on_save=false",
               "lsp.enabled=true", "key_hints.enabled=false", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
               f"lsp.servers.rust.args={json.dumps([str(SERVER), 'hover-' + kind + '-file'])}"]
    source, target = root / "source.rs", root / "target.rs"
    frames = []
    writes = []
    with first_launch(exe, rust, name=source.name, content=SOURCE, home=root, options=options) as (ed, _):
        target.write_bytes(before.encode())
        ed.send("q", frame=False)
        ed.sees("NORMAL" if mode == "vim" else " NOR ")
        ed.wait((root / "opened").exists)

        def at(file, position, row):
            def ready():
                status = ed.lines.get(ed.rows - 1, "")
                return file.name in status and status.endswith(" " + position) and row in ed.lines.get(1, "")

            ed.wait(ready)
            settle(ed, 0.1)
            assert ready(), (case, row, ed.screen)
            frames.append(painted(ed))

        def write(expected):
            last, old = ed.frames, source.read_bytes()
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(source, after=last, previous=old)
            assert source.read_bytes() == expected.encode()
            writes.append(source.read_bytes())

        if state != "new":
            ed.send(":e target.rs\r", frame=False)
            ed.sees("target.rs")
            if state == "dirty":
                ed.send("i🌊 Type ", frame=False)
                ed.sees("🌊 Type old")
                ed.send(ESC, frame=False)
                settle(ed, 0.1)
            ed.send(":bprevious\r", frame=False)
            ed.sees("source.rs")
        ed.send("l", frame=False)
        at(source, "1:2", "value")
        ed.send("K" if mode == "vim" else " k", frame=False)
        ed.sees("Target information")
        frames.append(painted(ed))
        ed.send("K", frame=False)
        ed.sees("Go to ")
        frames.append(painted(ed))
        ed.send("\r", frame=False)
        at(target, "1:3", "🌊 Type old")
        assert target.read_bytes() == before.encode()
        ed.send("rZ", frame=False)
        ed.sees("🌊 Zype old")
        ed.send("u", frame=False)
        at(target, "1:3", "🌊 Type old")
        for key, file, pos, row in (("\x0f", source, "1:2", "value"), ("\t", target, "1:3", "🌊 Type old"),
                                    ("\x0f", source, "1:2", "value")):
            ed.send(key, frame=False)
            at(file, pos, row)
        ed.send("rQ", frame=False)
        ed.sees("vQlue")
        write("vQlue\n")
        ed.send("u", frame=False)
        ed.sees("value")
        write(SOURCE)
        assert target.read_bytes() == before.encode()
        requests = [m for m in records(root) if m.get("method") in
                    ("textDocument/hover", "textDocument/typeDefinition", "workspace/executeCommand")]
        methods = ["textDocument/hover"] + (["textDocument/typeDefinition"] if kind == "type" else [])
        assert [m["method"] for m in requests] == methods
        for m in requests:
            assert m["params"]["textDocument"]["uri"] == source.as_uri()
            assert m["params"]["position"] == dict(line=0, character=1)
    return frames, writes, methods


def check_cursor(case, rust, k1):
    # Red #535 can leave the destination's old Vim caret painted on
    # entry. The status, replacement of T and following undo must agree.
    dirty = case.endswith("-dirty")
    position, column = ((12, 1), 10) if dirty else ((5, 1), 4)
    assert rust[0] == k1[0] and rust[0][-2].endswith(" 1:3")
    assert rust[1:3] == (position, None) and k1[1:3] == ((8, 1), None)
    assert rust[0][0][column] == (" " if dirty else "🌊") and k1[0][0][6] == "T"
    changed = {}
    for (row, col, old), (y, x, new) in zip(rust[3], k1[3], strict=True):
        assert (row, col) == (y, x)
        if old != new:
            changed[row, col] = old, new
    cursor = b"", b"16;16;20", b"229;72;77"
    assert changed == {
        (1, column): (cursor, (b"", b"216;216;222", b"22;22;27")),
        (1, 6): ((b"", b"143;168;200", b"22;22;27"), cursor),
    }, (case, changed)


def compare(red, names, strict):
    count = failed = writes = calls = separate = 0
    for case in names:
        with tempfile.TemporaryDirectory(prefix="rk-hover-target-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "project"
            old, original, requests = run(red, True, root, case)
            root.rename(root.with_name("reference"))
            new, saved, sent = run(BINARY, False, root, case)
        assert original == saved and requests == sent
        calls += len(sent)
        writes += len(saved)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if not strict and i == 3 and case.startswith("vim-"):
                check_cursor(case, a, b)
                separate += 1
                continue
            count += 1
            if issue := difference(a, b):
                print(case, i, issue)
                failed += 1
    print(f"{len(names)} file jumps, {count - failed}/{count} direct screens, {separate} separate cursor checks, "
          f"{calls} requests and {writes} saves per editor")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Also require exact Vim entry cursors")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
