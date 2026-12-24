"""Compare automatic recovery retention inside disposable editor homes."""

import argparse
from contextlib import closing
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from uuid import UUID

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parent))
from parity.ownership import checkpoint, configure
from terminal_test import BINARY, Editor


DAY = 24 * 60 * 60


def retention(root, exe, rust):
    base = configure(root, rust)
    directory = base / "sessions"
    claim = "editor.lock" if rust else "owner.lock"
    now = int(time.time())
    paths = {}

    def store(label, age, *, claimed=True):
        key = str(UUID(int=len(paths) + 1, version=4))
        # Deliberately reverse the ordering of saved_at and filesystem mtime.
        file = checkpoint(root, base, key, age * 1000, dirty=False)
        if claimed:
            (file.parent / claim).touch(mode=0o600)
        os.utime(file, (now - age, now - age))
        paths[label] = file
        return file

    for i in range(20):
        store(f"recent-{i}", i + 1)
    store("old", 21)
    store("unclaimed-week", 7 * DAY, claimed=False)
    store("unclaimed-29", 30 * DAY - 3600, claimed=False)
    store("unclaimed-30", 30 * DAY + 1, claimed=False)
    dirty = store("dirty", 32 * DAY)
    snapshot = json.loads(dirty.read_bytes())
    snapshot["buffers"][0]["dirty"] = True
    dirty.write_text(json.dumps(snapshot))
    os.utime(dirty, (now - 32 * DAY,) * 2)
    active = store("locked", 33 * DAY)
    unknown = store("unfinished", 34 * DAY)
    unfinished = unknown.with_name("latest.json.pending")
    unfinished.write_bytes(b"unfinished")
    broken = store("damaged", 35 * DAY)
    previous = broken.with_name("previous.json")
    previous.write_bytes(broken.read_bytes())
    previous.chmod(0o600)
    broken.write_bytes(b"{")
    os.utime(broken, (now - 35 * DAY,) * 2)
    for label, new in (("detached", "detached-session"), ("unfamiliar", "editor-manual")):
        file = store(label, 36 * DAY)
        paths[label] = file.parent.rename(directory / new) / "latest.json"
    external = store("external", 37 * DAY)
    elsewhere = external.parent.rename(root / "elsewhere")
    external.parent.symlink_to(elsewhere, target_is_directory=True)
    store("oldest", 90 * DAY)

    # A known clean last candidate signals completion of the background sweep.
    expected = {"old", "unclaimed-30", "oldest"}
    original = {label: file.read_bytes() for label, file in paths.items()}
    with active.with_name(claim).open("rb") as held:
        fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(Editor(root, ["untouched.txt"], fresh=True, binary=exe)) as ed:
            ed.sees("NORMAL")
            ed.wait(lambda: not paths["oldest"].parent.exists())
            removed = {label for label, file in paths.items() if not file.parent.exists()}
            assert removed == expected, (exe, removed)
            for label in original.keys() - removed:
                assert paths[label].read_bytes() == original[label], label
            assert external.parent.is_symlink() and previous.is_file()
            assert unfinished.read_bytes() == b"unfinished"
            for label in ("unclaimed-week", "unclaimed-29"):
                assert not paths[label].with_name(claim).exists()
            ed.quit(":q!\r")

    # A released lock is eligible at the next launch. The fresh editor may
    # have written its own snapshot, so don't assume the old cutoff is fixed.
    with closing(Editor(root, ["untouched.txt"], fresh=True, binary=exe)) as ed:
        ed.sees("NORMAL")
        ed.wait(lambda: not active.parent.exists())
        assert dirty.read_bytes() == original["dirty"]
        ed.quit(":q!\r")
    assert all(path.read_bytes() == b"red\n" for path in root.glob("*.txt"))
    return len(paths), sorted(removed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    for exe, reference in ((args.red.resolve(), True), (BINARY, False)):
        with tempfile.TemporaryDirectory(prefix="rk-retention-", dir="/tmp") as home:
            total, removed = retention(Path(home).resolve(), exe, reference)
            print(exe.name, total, "folders,", removed, "removed, released owner removed on restart.")
