"""Compare Linux restore choices in a disposable freedesktop Trash."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, with_plugin

PLUGIN = """
local red = require("red")
red.on("editor:ready", function() red.storage.set("ready", true) end)
red.command {name="RestoreNote", run=function()
    local reply, err = red.workspace.file_operation {kind="undo_trash", paths={"note.txt"}}
    red.storage.set("result", reply or err.result)
    red.ui.message("Restore complete")
end}
"""

HEADER = b"[Trash Info]\n"
OLDER = b"DeletionDate=2001-01-01T01:02:03\n"
DATE = b"DeletionDate=2024-02-29T12:34:56\n"
LATER = b"DeletionDate=2099-12-31T23:59:59\n"
ORIGINAL = b"original\x00bytes"
OTHER = b"another document\n"
CASES = {
    "damaged": b"Path=/somewhere/else\nnonsense\n\n",
    "first-path": b"Path=/different\nPath={path}\n" + LATER,
    "no-path": b"Path=\nPath={path}\n" + LATER,
    "root": b"Path=/\nPath={path}\n" + LATER,
    "nul": b"Path=%00\nPath={path}\n" + LATER,
    "parent": b"Path=..%2Foutside\nPath={path}\n" + LATER,
    "bad-date": b"Path={path}\nDeletionDate=invalid\n" + LATER,
    "invalid-day": b"Path={path}\nDeletionDate=2099-02-29T03:04:05\n",
    "invalid-utf8": b"Path={path}\n" + LATER + b"Extension=\xff\n",
    "first-date": b"Path={path}\n" + OLDER + LATER,
    "extensions": b"Path=/different\n",
    "latest": b"Path={path}\n" + LATER,
}


def seed(home, case):
    trash = home / "data/Trash"
    for directory in (home / "data", trash, trash / "files", trash / "info"):
        directory.mkdir(mode=0o700)
    src = home / "work/note.txt"
    path = bytes(src)
    original = HEADER + b"Path=" + path + b"\n" + DATE
    if case == "extensions":
        original = (b" [Trash Info] \r\n\nX-Example=a=b\n# line\nextension\nPath = \t" + path
                    + b" \t\r\nPath=/other\nDeletionDate = \t2024-02-29T12:34:56 \r\nDeletionDate=bad\n")
    records = {"valid": original, "other": HEADER + CASES[case].replace(b"{path}", path)}
    for key, body in records.items():
        (trash / "info" / (key + ".trashinfo")).write_bytes(body)
        (trash / "files" / key).write_bytes(ORIGINAL if key == "valid" else OTHER)
    return records


def verify(home, case, records, reply):
    assert reply == {"ok": True, "error": None, "restored": ["note.txt"]}, (case, reply)
    chosen = "other" if case == "latest" else "valid"
    untouched = "valid" if chosen == "other" else "other"
    documents = {"valid": ORIGINAL, "other": OTHER}
    actual = (home / "work/note.txt").read_bytes()
    assert actual == documents[chosen], (case, actual, documents[chosen])
    trash = home / "data/Trash"
    for directory, name, data in [
        ("files", untouched, documents[untouched]),
        ("info", untouched + ".trashinfo", records[untouched]),
    ]:
        remaining = {p.name: p.read_bytes() for p in (trash / directory).iterdir()}
        assert remaining == {name: data}, (case, directory, remaining)
    return reply, actual


def run(exe, reference, home, case):
    assert sys.platform.startswith("linux")
    with with_plugin(exe, reference, home, PLUGIN) as (ed, recorded):
        # This comparison concerns receipts and restored bytes. Wait for the
        # configured command before exercising it on a cold guest.
        assert recorded("ready") is True
        records = seed(home, case)
        ed.send(":RestoreNote\r", frame=False)
        ed.sees("Restore complete")
        result = verify(home, case, records, recorded("result"))
    return result


def compare(red, cases):
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-trash-", dir="/tmp") as folder:
            base = Path(folder).resolve()
            expected = run(red, True, base / "rust", case)
            actual = run(BINARY, False, base / "port", case)
            assert actual == expected, case
    print(f"{len(cases)} matched restore replies, files and remaining Trash entries.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
