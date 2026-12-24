"""Compare active, committed and repeated transcript searches on each theme."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bracket_themes import CASES
from lua_host import BINARY, difference, frame, settle, with_plugin
from lua_transcript import PLUGIN
from terminal_views import resize_grid, send_step


def run(exe, rust, home, theme):
    assert theme in CASES
    with with_plugin(exe, rust, home, PLUGIN, options=[f"theme={theme}.json"]) as (ed, _):
        resize_grid(ed, 132, 25)
        for name in ("Compose", "Turns", "Focus"):
            send_step(ed, f":Panel{name}\r")
            settle(ed, .12)
        shots = []
        for key, result in (("/one", "1/2"), ("\r", "n/N · 1/2"), ("n", "n/N · 2/2")):
            send_step(ed, key)
            ed.wait(lambda: result in ed.lines.get(23, ""))
            shots.append(frame(ed))
        return shots


def compare(red, themes):
    checked = 0
    for theme in themes:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-find-theme-") as tmp:
            home = Path(tmp).resolve() / "home"
            original = run(red, True, home, theme)
            home.rename(home.with_name("original"))
            candidate = run(BINARY, False, home, theme)
            for i, (a, b) in enumerate(zip(original, candidate, strict=True)):
                if diff := difference(a, b):
                    print(theme, i, diff)
                else:
                    checked += 1
    print(f"{checked}/{len(themes)*3} transcript search screens across {len(themes)} themes.")
    if checked != len(themes)*3:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("themes", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.themes or CASES)
