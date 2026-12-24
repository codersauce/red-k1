"""Exercise Helix syntax failures without changing a real document or clipboard."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_parents import END, EXPAND, SHRINK, file_options
from terminal_test import BINARY, Editor
from terminal_views import difference
from vim_objects import run
from welcome import OFFLINE


LIMIT = 2 * 1024 * 1024
NOTICE = f"structural navigation is unavailable for documents larger than {LIMIT} bytes"
SOURCE = "(abc)\n" + "// long line\n" * 165000
REFUSED = ("]f", "mdm", "mrm", "mim", "mam", "mm", EXPAND, SHRINK, END)


def normal(exe, rust, root):
    # Clear each notice by returning to the opening delimiter. A pending
    # replacement, changed selection or extra undo entry will affect later keys.
    steps = []
    for key in REFUSED:
        steps.extend(["l", key, "h"])
    steps.extend(["l", "d"])
    options = file_options("rs")
    frames, writes = run(exe, rust, root, "large", (SOURCE, steps), helix=True, **options)
    for index, key in enumerate(REFUSED):
        start, checked, moved = frames[3 * index:3 * index + 3]
        assert checked[0][-1] == NOTICE, (key, checked[0][-1])
        assert checked[0][-2].endswith("1:2") and "[+]" not in checked[0][-2], (key, checked[0][-2])
        assert moved[0][-2].endswith("1:1") and not moved[0][-1], key
        assert start[0][0] == checked[0][0] == moved[0][0]
    assert writes == [SOURCE.replace("(abc)", "(bc)").encode(), SOURCE.encode()]
    return frames


def insert_tab(exe, *, edited, rust=False):
    # A standalone terminal exposes the exit status if a failed syntax
    # lookup escapes the action handler. Keep stderr on the private PTY.
    options = [*OFFLINE, "key_hints.enabled=false", "completion.auto_trigger=false",
               "formatting.on_save=false", "editing_model=helix"]
    flags = [arg for option in options for arg in ("-c", option)]
    with tempfile.TemporaryDirectory(prefix="rk-tab-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        file_options("rs")["prepare"](root, {})
        path = root / "large.rs"
        initial = (SOURCE[:LIMIT - int(edited)] + "\n").encode()
        path.write_bytes(initial)
        env = dict(XDG_DATA_HOME=str(root / "data"), XDG_CACHE_HOME=str(root / "cache"))
        ed = Editor(root, [*flags, path.name], env, fresh=True, binary=exe)
        try:
            ed.wait(lambda: b"large.rs" in ed.raw, timeout=12)
            ed.send("li", frame=False)
            ed.wait(lambda: ed.native_cursor is not None and b"INS" in ed.raw)
            point = ed.native_cursor
            if edited:
                ed.send("Q", frame=False)
                point = (point[0] + 1, point[1])
                ed.wait(lambda: ed.native_cursor == point and b"[+]" in ed.raw and b"Q" in ed.raw)
            ed.send("\t", frame=False)
            ed.wait(lambda: NOTICE.encode() in ed.raw or ed.proc.poll() is not None)
            assert path.read_bytes() == initial
            if ed.proc.poll() is not None or b"\x1b[?1049l" in ed.raw:
                ed.wait(lambda: ed.proc.poll() is not None)
                ed.pump(0)
                assert rust and ed.proc.returncode == 1 and NOTICE.encode() in ed.raw
                return 1
            assert ed.proc.poll() is None and ed.native_cursor == point
            ed.send("R", frame=False)
            ed.wait(lambda: ed.native_cursor == (point[0] + 1, point[1]))
            ed.send("\x1b", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NOR"))
            changed = initial.replace(b"(abc)", b"(QRabc)" if edited else b"(Rabc)")
            for before, after in ((initial, changed), (changed, initial)):
                if before == changed:
                    ed.send("u", frame=False)
                    ed.wait(lambda: "[+]" in ed.screen)
                previous = ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait_for_write(path, after=previous, previous=before)
                ed.saved(path)
                assert path.read_bytes() == after
            ed.quit()
            return 0
        finally:
            ed.close()


def delimiter(exe, rust, root, ext, keys):
    # Explicit delimiters and untyped files remain usable above the syntax limit.
    frames, writes = run(exe, rust, root, keys, (SOURCE, ["l", keys]),
                         helix=True, **file_options(ext))
    assert writes == [SOURCE.replace("(abc)", "abc").encode(), SOURCE.encode()]
    return frames


def compare(red, strict):
    total = 0
    for trial, params in ((normal, ()), (delimiter, ("rs", "md(")), (delimiter, ("txt", "mdm"))):
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-limit-") as tmp:
            root = Path(tmp).resolve() / "work"
            before = trial(red, True, root, *params)
            root.rename(root.with_name("rust"))
            after = trial(BINARY, False, root, *params)
            for index, (old, new) in enumerate(zip(before, after, strict=True)):
                assert not (diff := difference(old, new)), (params, index, diff)
            total += len(before)
    print(f"{total} Helix screens and six saves per editor matched above 2 MiB.")
    different = 0
    for edited in (False, True):
        original = insert_tab(red, edited=edited, rust=True)
        port = insert_tab(BINARY, edited=edited)
        different += original != port
    print(f"{different} Rust exits on Insert Tab, two live K1 warnings and four K1 saves including undo.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.strict)
