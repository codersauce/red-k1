"""Compare Agent session rows, active scope and a local conversation preview per theme."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bracket_themes import CASES
from vim_agent_keys import BINARY, ESC, TEXT, first_launch, grid, messages, prepare, settle, styled_cells
from terminal_views import difference
from vim_agent_keys import DEFAULTS, ENABLED


def run(exe, reference, home, theme):
    frames = []
    options = [*ENABLED, f"theme={theme}.json"]
    with first_launch(exe, reference, home=home, name="demo.txt", content=TEXT, options=options,
                      defaults=DEFAULTS, prepare=prepare) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        for key, label in (
            (ESC + "s", "▌ Cafe notes"),
            (ESC + "[B", "▌ Plan a trail"),
            (ESC + "p", "Question about trail"),
            (ESC, "NAV · a edit"),
        ):
            ed.send(key, frame=False)
            ed.wait(lambda: label in ed.screen and "Loading sessions" not in ed.screen
                    and "Searching " not in ed.screen, timeout=10)
            settle(ed, .12)
            assert "Temporary chat" not in ed.screen and "OMIT THIS" not in ed.screen
            frames.append((*grid(ed), styled_cells(ed)))
        assert not messages(home, "turn/start")
        assert not messages(home, "thread/start")
        assert messages(home, "thread/turns/list")[-1]["threadId"] == "trail"
    return frames


def compare(red, themes):
    matched = failed = 0
    for theme in themes:
        assert theme in CASES
        with tempfile.TemporaryDirectory(prefix="rk-session-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "project"
            old = run(red, True, home, theme)
            home.rename(home.with_name("rust"))
            new = run(BINARY, False, home, theme)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if error := difference(a, b):
                print(theme, i, error)
                failed += 1
            else:
                matched += 1
    print(f"{len(themes)} themes, {matched} styled session screens matched, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("themes", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.themes or CASES)
