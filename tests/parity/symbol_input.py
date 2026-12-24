"""Reproduce codersauce/red#546 and verify the K1 input and cancellation rules."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from symbols import DOCUMENT, ESC, SOURCE, records, server_options, settle
from welcome import BINARY, first_launch
from terminal_views import difference, grid, styled_cells

COMMAND = ":LspDocumentSymbols\r"
CASES = {
    "control": DOCUMENT,
    "command": COMMAND,
    "escape": DOCUMENT,
    "ctrl-c": COMMAND,
    "before-load": COMMAND,
    "reopen": DOCUMENT,
    "fail": COMMAND,
    "empty": DOCUMENT,
    "paste": DOCUMENT,
    "backspace": COMMAND,
    "undo": DOCUMENT,
    "helix": " s",
}


def prepare(root, env):
    for name in ("red", "red-k1"):
        folder = root / "config" / name
        folder.mkdir(parents=True)
        (folder / "config.toml").touch()


def calls(root, method):
    return [item for item in records(root) if item.get("method") == method]


def save(ed, path, expected):
    ed.send(":w\r", frame=False)
    ed.saved(path)
    assert path.read_bytes() == expected, (expected, path.read_bytes())


def run(exe, reference, case, *, plugin=None, frames=None):
    legacy = reference and plugin is None

    def setup(root, env):
        prepare(root, env)
        if reference and plugin is not None:
            folder = root / "config/red/plugins"
            folder.mkdir()
            (folder / "lsp_symbols.lua").write_bytes(plugin)

    options = server_options("input-" + case)
    if case == "helix":
        options.append("editing_model=helix")
    with first_launch(exe, reference, options=options, name="sample.rs", content=SOURCE,
                      prepare=setup, expect_welcome=False) as (ed, cfg):
        root = cfg.parents[1]
        path = root / "sample.rs"
        ed.wait((root / "opened").exists)
        ed.sees("mod measure")
        ed.send("j", frame=False)
        settle(ed)
        expected = SOURCE.encode()
        if case == "undo":
            ed.send("A!", frame=False)
            ed.send(ESC, frame=False)
            ed.sees("outer() {!")
            settle(ed)
            expected = SOURCE.replace("outer() {", "outer() {!").encode()
        prior = len(calls(root, "textDocument/didChange"))
        trigger = CASES[case]
        if case == "before-load":
            ed.send(trigger + "dd" + ESC, frame=False)
            # A trailing Esc may wait for the terminal's Alt-key timeout.
            # Prove it released the input queue, then use the save below
            # as an ordering barrier for any request sent in the meantime.
            settle(ed)
            ed.send("l", frame=False)
            ed.sees("2:2")
            assert "Document Symbols" not in ed.screen
        else:
            burst = case in ("control", "command", "helix")
            ed.send(trigger + ("dd" if burst else ""), frame=False)
            ed.wait((root / "blocked").exists)
            request = calls(root, "textDocument/documentSymbol")[-1]
            entry = {"paste": ESC + "[200~outer" + ESC + "[201~", "backspace": "outx\x7fer"}
            if not burst:
                ed.send(entry.get(case, "dd"), frame=False)
            settle(ed, 0.13)
            if legacy:
                # Check the observed Rust discrepancy in a private file.
                assert "[+]" in ed.screen and "fn outer() {" not in ed.screen, ed.screen
            else:
                query = "outer" if case in ("paste", "backspace") else "dd"
                ed.wait(lambda: "Document Symbols" in ed.screen and "Loading document symbols" in ed.screen
                        and "/ " + query in ed.screen)
                if frames is not None:
                    # Compare the same animation phase in both processes.
                    # Keep the glyph and every styled cell in the capture.
                    ed.sees("⠹ Loading document symbols")
                    frames.append((*grid(ed), styled_cells(ed)))
                assert not (root / "replied").exists()
                assert "fn outer() {" in ed.screen and ("[+]" in ed.screen) == (case == "undo"), ed.screen
                assert len(calls(root, "textDocument/didChange")) == prior
            cancelled = case in ("escape", "ctrl-c", "reopen")
            if cancelled:
                ed.send("\x03" if case == "ctrl-c" else ESC, frame=False)
                ed.wait(lambda: any(call["params"]["id"] == request["id"]
                                    for call in calls(root, "$/cancelRequest")))
                if case == "reopen":
                    ed.send(COMMAND + "outer", frame=False)
                    ed.sees("/ outer")
                else:
                    ed.send("l", frame=False)
                    settle(ed, 0.1)
                    before = ed.cursor
            (root / "release").touch()
            ed.wait((root / "replied").exists)
            if legacy:
                settle(ed)
                ed.send(ESC, frame=False)
                settle(ed)
                changed = SOURCE.replace("    fn outer() {\n", "", 1).encode()
                save(ed, path, changed)
                ed.send("u", frame=False)
                ed.sees("fn outer() {")
                save(ed, path, SOURCE.encode())
                return 2
            if case == "fail":
                ed.sees("fixture failure")
            elif case == "empty":
                ed.sees("No document symbols found")
            elif cancelled and case != "reopen":
                settle(ed, 0.3)
                assert ed.cursor == before and "Document Symbols" not in ed.screen, ed.screen
                assert len(calls(root, "$/cancelRequest")) == 1
            else:
                # No input or resize may be needed for this redraw.
                filter_text = "outer" if case in ("paste", "backspace", "reopen") else "dd"
                ed.sees("/ " + filter_text)
                settle(ed)
                assert "Document Symbols" in ed.screen and "/ " + filter_text in ed.screen, ed.screen
                if frames is not None:
                    frames.append((*grid(ed), styled_cells(ed)))
                ed.send(ESC, frame=False)
                ed.wait(lambda: "Document Symbols" not in ed.screen)
            settle(ed)
            assert "Document Symbols" not in ed.screen
        assert len(calls(root, "textDocument/didChange")) == prior
        save(ed, path, expected)
        if case == "before-load":
            ed.wait(lambda: calls(root, "textDocument/didSave"))
            requests = calls(root, "textDocument/documentSymbol")
            cancelled_ids = [event["params"]["id"] for event in calls(root, "$/cancelRequest")]
            assert len(requests) <= 1 and [req["id"] for req in requests] == cancelled_ids
            if requests:
                (root / "release").touch()
                ed.wait((root / "replied").exists)
                settle(ed)
            assert "Document Symbols" not in ed.screen and "2:2" in ed.screen
            assert len(calls(root, "textDocument/didChange")) == prior
        if case == "undo":
            ed.send("u", frame=False)
            ed.wait(lambda: "outer() {!" not in ed.screen)
            save(ed, path, SOURCE.encode())
            return 2
        return 1


def compare(red, cases):
    checks = writes = upstream = 0
    for case in cases:
        if case in ("control", "command"):
            upstream += run(red, True, case)
        writes += run(BINARY, False, case)
        checks += 1
    print(f"{checks} protected input workflows, {writes} K1 saves, {upstream} Rust deletion and undo saves.")


def updated_filter(red, repo):
    from runtime_source import RUNTIME_REVISION, source_files

    plugin = dict(source_files(repo, RUNTIME_REVISION))["plugins/lsp_symbols.lua"]
    total = 0
    for case in ("control", "command", "helix", "backspace", "paste"):
        before, after = [], []
        run(red, True, case, plugin=plugin, frames=before)
        run(BINARY, False, case, frames=after)
        assert len(before) == len(after) == 2
        for old, new in zip(before, after, strict=True):
            error = difference(old, new)
            assert not error, (case, error)
            total += 1
    print(f"{total} pending and completed screens matched using the {RUNTIME_REVISION[:8]} Symbols plugin.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--runtime-repo", type=Path, help="Also compare the current Symbols plugin on both hosts")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
    if args.runtime_repo:
        updated_filter(args.red.resolve(), args.runtime_repo.resolve())
