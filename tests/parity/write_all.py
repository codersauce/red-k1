"""Hold the first of two document replies and check publication and quit order."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import BINARY, Editor, EXTERNAL, ORIGINAL, events, options, settle

CASES = {
    "separate": "w", "all": "wa", "all-alias": "wall", "quit": "wqa", "quit-alias": "wqall",
    "exit": "xa", "exit-alias": "xall", "force": "wa!", "force-alias": "wall!",
    "force-quit": "wqa!", "force-quit-alias": "wqall!", "force-exit": "xa!", "force-exit-alias": "xall!",
    "conflict": "wqa", "conflict-quit": "wqall", "conflict-exit": "xall",
    "overwrite-quit": "wqall!", "overwrite-exit": "xall!",
    "quit-stale": "wqall", "exit-stale": "xall",
    "stale": "wqa", "quit-pending": "qa",
    "mapped": "SaveAll", "mapped-force": "ForceSaveAll", "mapped-stale": "SaveAll",
}


def append(ed, suffix):
    ed.send("A" + suffix, frame=False)
    settle(ed, 0.12)
    ed.send("\x1b", frame=False)
    settle(ed, 0.12)


def run(exe, reference, root, case):
    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    (cfg / "config.toml").touch()
    first, second = root / "a.rs", root / "b.rs"
    for path in (first, second):
        path.write_bytes(ORIGINAL)

    def disk():
        return first.read_bytes(), second.read_bytes()

    def count(method):
        return sum(e[1] == method for e in events(root))

    command = CASES[case]
    # Rust dispatches :wa! as SaveAll, while :wqa! uses ForceSaveAll.
    mapped = case.startswith("mapped")
    stale = case.endswith("stale")
    conflict = case.startswith("conflict")
    overwrite = case.startswith("overwrite-")
    force = command in ("ForceSaveAll", "wqa!", "wqall!", "xa!", "xall!")
    quitting = command.rstrip("!") in ("wqa", "wqall", "xa", "xall", "qa") and not (conflict or stale)
    gate = root / "waiting-rust-format"
    flags = options(root, "hold")
    if mapped:
        flags += ["-c", f"keys.normal.F6={command}"]
    ed = Editor(root, [*flags, first], fresh=True, binary=exe)
    try:
        ed.wait(lambda: count("didOpen") == 1)
        append(ed, "!")
        ed.wait(lambda: count("didChange") == 1)
        if case == "separate":
            ed.send(":w\r", frame=False)
            ed.wait(gate.exists)
        ed.send(":e b.rs\r", frame=False)
        # The single worker can be blocked serving the first file. The
        # editor must still let the user switch to the second one.
        settle(ed, 0.20)
        append(ed, "?")
        if case != "separate":
            ed.wait(lambda: count("didChange") == 2)
        if overwrite:
            first.write_bytes(EXTERNAL)
        if case == "quit-pending":
            ed.send(":wa\r", frame=False)
            ed.wait(lambda: gate.exists() or disk() != (ORIGINAL, ORIGINAL))
        ed.send("\x1b[17~" if mapped else ":" + command + "\r", frame=False)
        ed.wait(lambda: gate.exists() or disk() != (ORIGINAL, ORIGINAL) or ed.proc.poll() is not None)
        # Forced writes have no barrier. An arbitrary intermediate read
        # can catch one of the two writes. Compare their final bytes below.
        early = (gate.exists(), None if force else disk())
        if not force and gate.exists():
            settle(ed, 0.16)
            if conflict:
                first.write_bytes(EXTERNAL)
            elif stale:
                append(ed, "X")
        (root / "release").touch()
        if quitting:
            ed.wait(lambda: ed.proc.poll() is not None)
            assert ed.proc.returncode == 0
        else:
            ed.wait(lambda: count("didSave") >= (1 if stale or conflict else 2))
            settle(ed, 0.12)
            if stale or conflict:
                # A refused quit must leave the newer draft usable. Write
                # that exact buffer to a third path, preserving both originals.
                if conflict:
                    ed.send(":b #\r", frame=False)
                    ed.wait(lambda: "a.rs" in ed.lines.get(ed.rows - 1, ""))
                # The first reply formatted the draft before the disk
                # conflict. The other route rejects a stale format entirely.
                saved = ORIGINAL.replace(b"\r", b"?\r" if stale else b"!\r")
                retained = saved.replace(b"?", b"?X") if stale else saved.replace(b"xyz", b"rust")
                def copy(filename, expected):
                    snapshot = root / filename
                    ed.send(f":w! {filename}\r", frame=False)
                    ed.wait(lambda: snapshot.exists() and snapshot.stat().st_size > 0)
                    assert snapshot.read_bytes() == expected, (case, snapshot.read_bytes(), expected)

                copy("retained.txt", retained)
                # The direct terminal can repaint just the changed columns.
                # Require a complete row after undo, including its filename.
                ed.send("u", frame=False)
                ed.resize(ed.cols + 1, ed.rows + 1)
                ed.wait(lambda: "retained.txt" in ed.lines.get(ed.rows - 1, "")
                        and "[+]" in ed.lines[ed.rows - 1] and ed.lines[1].endswith(saved.decode().strip()))
                copy("undo.txt", saved)
            ed.quit()
        final = disk()
    finally:
        ed.close()
    if force:
        assert early == (False, None)
    else:
        assert early == (True, (ORIGINAL, ORIGINAL)), early
    text = ORIGINAL.replace(b"xyz", b"xyz" if force else b"rust")
    left = EXTERNAL if conflict else text.replace(b"\r", b"!\r")
    right = ORIGINAL if stale else text.replace(b"\r", b"?\r")
    assert final == (left, right), (case, final)
    return early, final, list(events(root))


def compare(red, cases, show):
    failed = count = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-write-all-", dir="/tmp") as folder:
            root = Path(folder).resolve()
            before = run(red, True, root / "rust", case)
            after = run(BINARY, False, root / "port", case)
            if before != after or show:
                print(case, "Rust", before)
                print(case, "K1", after)
            failed += before != after
            count += len(before[-1])
    print(f"{len(cases)-failed}/{len(cases)} two-file saves matched across {count} reference messages.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.show)
