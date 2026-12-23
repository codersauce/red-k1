"""Check the path shown and both files saved during a fresh inline review."""

import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, first_launch

FIXTURE = Path(__file__).resolve().parents[1] / "agent_fixture.py"
FILE = "_src_/sample.txt"


def prepare(root, env):
    # Only this local fixture is on the provider path. It has no credentials.
    provider = root / "codex"
    shutil.copyfile(FIXTURE, provider)
    provider.chmod(0o755)
    env["PATH"] = f"{root}:/usr/bin:/bin"
    (root / "src").mkdir()
    (root / "src/sample.txt").write_bytes(b"untouched\n")


def review(exe, reference):
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"', "formatting.on_save=false"]
    with first_launch(exe, reference, options=options, name=FILE, content="red\n", prepare=prepare) as (ed, cfg):
        root = cfg.parent.parent
        source = root / FILE
        other = root / "src/sample.txt"
        ed.send("q")
        ed.sees("NORMAL")
        ed.send(" ireplace the color line\r", frame=False)
        ed.sees("Applied to buffer (unsaved)")
        assert "PROPOSED" not in ed.screen
        ed.send("\x1b")
        ed.wait(lambda: "Applied to buffer (unsaved)" not in ed.screen)
        assert source.read_bytes() == b"red\n"
        assert other.read_bytes() == b"untouched\n"

        def save(expected):
            ed.send(":w\r", frame=False)
            ed.wait(lambda: "written" in ed.lines.get(ed.rows, ""))
            ed.saved(source)
            assert source.read_bytes() == expected
            assert other.read_bytes() == b"untouched\n"

        save(b"Edited\n")
        ed.send(" v", frame=False)
        ed.sees("Change 1 of 1")
        shown = "src/sample.txt" if reference else FILE
        assert f"/{shown}:1" in ed.screen, ed.screen
        assert FILE in ed.lines[ed.rows - 1]
        ed.send("u", frame=False)
        ed.sees("Historical diff")
        assert f"/{shown}:1" in ed.screen, ed.screen
        assert source.read_bytes() == b"Edited\n"
        ed.send("\x1b")
        ed.wait(lambda: "Inline changes" not in ed.screen)
        save(b"red\n")
        messages = [json.loads(row) for row in (root / "provider.events").read_text().splitlines()]
        assert sum(m.get("method") == "turn/start" for m in messages) == 1
        return shown


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    print("Reference displays", review(args.red.resolve(), True))
    print("K1 displays", review(BINARY, False))
    print("Two isolated turns, four exact saves and unchanged sibling files.")
