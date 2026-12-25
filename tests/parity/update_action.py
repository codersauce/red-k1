"""Exercise the editor update action on disposable copies with no installation receipt."""

import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import rendered
from welcome import BINARY, Editor, OFFLINE

CASES = {"command": ":update\r", "binding": "\x1b[17~"}
UNMANAGED = "not managed by the standalone updater"


def check(binary, reference, key):
    with tempfile.TemporaryDirectory(prefix="rk-source-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        cfg = root / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        install = root / "app"
        install.mkdir()
        executable = install / ("red" if reference else "red-k1")
        shutil.copy2(binary, executable)
        digest = hashlib.sha256(executable.read_bytes()).digest()
        source = root / "doc.txt"
        source.write_bytes(b"sample file\n")
        options = [*OFFLINE, 'keys.normal.F6="UpdateRed"', "key_hints.enabled=false"]
        empty = root / "empty"
        empty.mkdir()
        ed = Editor(root, [*[arg for flag in options for arg in ("-c", flag)], source.name],
                    env={"PATH": str(empty)}, binary=executable, fresh=True)
        try:
            ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
            ed.send("idraft ", frame=False)
            rendered(ed, lambda: "draft sample file" in ed.screen, width=135)
            ed.send("\x1b", frame=False)
            rendered(ed, lambda: "NORMAL" in ed.screen and "[+]" in ed.screen, width=146)
            ed.send(key, frame=False)
            rendered(ed, lambda: UNMANAGED in ed.screen, width=192)
            assert "draft sample file" in ed.screen and "[+]" in ed.screen
            assert source.read_bytes() == b"sample file\n"
            ed.send("u", frame=False)
            rendered(ed, lambda: "sample file" in ed.screen and "draft" not in ed.screen and "[+]" not in ed.screen)
            ed.quit()
        finally:
            ed.close()
        assert source.read_bytes() == b"sample file\n"
        assert hashlib.sha256(executable.read_bytes()).digest() == digest
        assert list(install.iterdir()) == [executable]


def compare(red, cases):
    for case in cases:
        check(red, True, CASES[case])
        check(BINARY, False, CASES[case])
    print(f"{len(cases)} update refusals per editor. Drafts, undo, files and executable digests checked.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
