"""Test the second formatting response while an ordinary save is suspended."""

import argparse
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import rendered
from format_save import BINARY, Editor, EXTERNAL, ORIGINAL, TYPED, events, messages, options, settle

FORMATTED = TYPED.replace(b"xyz", b"rust")
# Expected bytes on disk and in the live buffer. The latter are read
# through an explicit forced save to a separate file after the reply.
CASES = {
    "change": (ORIGINAL, b"Q" + TYPED),
    "file": (EXTERNAL, FORMATTED),
    "late": (FORMATTED, FORMATTED),
    "malformed": (ORIGINAL, TYPED),
    "focus": (FORMATTED, FORMATTED),
    "repeat": (FORMATTED, FORMATTED),
    "force": (TYPED, TYPED),
    "quit": (FORMATTED, None),
    "quit-change": (ORIGINAL, b"Q" + TYPED),
    "quit-file": (EXTERNAL, FORMATTED),
}


def run(exe, reference, root, action):
    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    (cfg / "config.toml").touch()
    source = root / "source.rs"
    source.write_bytes(ORIGINAL)
    other = root / "other.txt"
    copy = root / "check.bin"
    release = root / "release"
    ed = Editor(root, [*options(root, "retry-" + action), source], fresh=True, binary=exe)

    def calls(method):
        return [m for m in messages(root, "rust") if m.get("method") == "textDocument/" + method]

    def redraw(text):
        # Force a complete row after the input. A server waiting at
        # the gate cannot record further didChange notifications yet.
        rendered(ed, lambda: text in ed.screen)

    def notice(words, *, quitting=False):
        # Rust can paint a single notice in runs separated by column
        # positioning. Read the actual runs before a resize retires them.
        token = words.lower().replace(" ", "").encode()

        def shown():
            text = re.sub(rb"\x1b\[[0-9;?]*[mH]| ", b"", ed.raw[start:]).lower()
            # Rust can retire the disk warning in the same frame when
            # the failed save also cancels a deferred quit.
            return token in text or (quitting and reference and b"quitcancelled:" in text)

        ed.wait(shown)

    try:
        ed.sees("xyz")
        ed.wait(lambda: calls("didOpen"))
        ed.send("A!", frame=False)
        ed.wait(lambda: calls("didChange"))
        ed.send("\x1b", frame=False)
        settle(ed, 0.09)
        ed.send(":wq\r" if action.startswith("quit") else ":w\r", frame=False)
        ed.wait(lambda: (root / "waiting-rust-retry").exists())
        requests = calls("formatting")
        assert len(requests) == 2 and requests[0]["id"] != requests[1]["id"]
        assert requests[0]["params"] == requests[1]["params"]
        assert source.read_bytes() == ORIGINAL and not calls("didSave")
        start = len(ed.raw)
        scenario = action.removeprefix("quit-")
        if scenario == "change":
            ed.send("0iQ", frame=False)
            redraw("Q👋xyz!")
            ed.send("\x1b", frame=False)
        elif action == "force":
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: source.read_bytes() == TYPED)
        elif scenario == "file":
            source.write_bytes(EXTERNAL)
        elif action == "focus":
            other.write_bytes(b"stay\n")
            ed.send(":e other.txt\r", frame=False)
            redraw("stay")
        elif action == "repeat":
            ed.send(":w\r", frame=False)
            notice("format-on-save is already pending for this buffer")

        disk, draft = CASES[action]
        assert ed.proc.poll() is None
        assert source.read_bytes() == (disk if scenario in ("file", "force") else ORIGINAL)
        release.touch()
        if action == "quit":
            ed.wait(lambda: ed.proc.poll() is not None)
            assert ed.proc.returncode == 0
        elif scenario == "file":
            ed.wait(lambda: len(calls("didChange")) == 2)
            notice("changed on disk", quitting=action == "quit-file")
        elif scenario in ("change", "malformed"):
            if scenario == "malformed":
                notice("invalid")
            else:
                notice("buffer changed" if reference else "document changed")
        else:
            ed.wait(lambda: calls("didSave"))
        assert source.read_bytes() == disk
        assert len(calls("didSave")) == int(scenario not in ("file", "change", "malformed"))
        if action == "focus":
            assert other.read_bytes() == b"stay\n" and "stay" in ed.screen
            ed.send(":bprevious\r", frame=False)
            redraw("rust!")
        if draft is not None:
            assert ed.proc.poll() is None, (action, "quit after an unsuccessful save")
            ed.send(":w! check.bin\r", frame=False)
            ed.wait(copy.exists)
            assert copy.read_bytes() == draft, (action, copy.read_bytes(), draft)
            ed.quit()
        assert len(calls("formatting")) == 2 and source.read_bytes() == disk
        return list(events(root))
    finally:
        release.touch(exist_ok=True)
        ed.close()


def compare(red, names):
    count = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-retry-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            old = run(red, True, root / "rust", name)
            new = run(BINARY, False, root / "port", name)
        assert old == new, (name, old, new)
        count += len(old)
    print(f"{len(names)} held retries, {count} document messages matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
