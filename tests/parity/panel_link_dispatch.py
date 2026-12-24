"""Route an explicit panel web action only to an argument recorder on a private PATH."""

import argparse
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_links import BINARY, SAMPLE, Case, click, plugin, resize_grid, send_step, settle, with_plugin

URL = "https://example.invalid/doc?section=one&version=two"
CASES = {
    "enter": ("]l", "\r"),
    "control": ("", click(8, code=16)),
    "double": ("", click(8) + click(9)),
}


def trial(exe, rust, home, steps):
    if sys.platform not in ("darwin", "linux"):
        raise RuntimeError("Requires a PATH-based opener")
    tools = home.parent / ("rust-tools" if rust else "k1-tools")
    tools.mkdir(mode=0o700)
    # The detached reference owner asks tput for its initial rows and columns.
    if size_tool := shutil.which("tput", path="/usr/bin:/bin"):
        (tools / "tput").symlink_to(size_tool)
    result = tools / "received"
    recorder = tools / ("open" if sys.platform == "darwin" else "xdg-open")
    recorder.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> \"$PANEL_RESULT\"\n")
    recorder.chmod(0o700)
    # No directory containing a real opener appears in this process's PATH.
    env = {"PATH": str(tools), "PANEL_RESULT": str(result)}
    case = Case(f"see [document]({URL})")
    with with_plugin(exe, rust, home, plugin(case), content=SAMPLE, extra_env=env) as (ed, _):
        resize_grid(ed, 132, 25)
        for token in (":PanelOpen\r", ":PanelLinks\r", ":PanelFocus\r", *steps):
            if not token:
                continue
            assert not result.exists()
            send_step(ed, token)
            settle(ed, .16)
        ed.wait(result.exists)
        settled = (["--"] if sys.platform == "darwin" else []) + [URL]
        ed.wait(lambda: result.read_text().splitlines() == settled)
        settle(ed, .2)
        assert result.read_text().splitlines() == settled
        assert (home / "work/sample.txt").read_bytes() == SAMPLE.encode()
    return settled


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    names = args.cases or CASES
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-opener-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            ref = trial(args.red.resolve(), True, root / "reference", CASES[name])
            assert trial(BINARY, False, root / "port", CASES[name]) == ref
    print(f"{len(names)} local opener recordings per editor, one literal URL argument per action.")
