"""Compare Welcome commands, focus, styled cells and safe resizing in disposable profiles."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, resize_grid, saved_grid, send_step
from welcome import BINARY, first_launch, state

ESC, HELP = "\x1b", "\x1bOP"
FOOTER = ESC + "[<0;84;22M" + ESC + "[<0;84;22m"
CHOOSE = "WELCOME TO RED"
NOTES = "What’s new in Red"
CASES = {
    "select": ["j", "q"],
    "pointer": [FOOTER, "j", "j", "\r", ESC, "q"],
    "pointer-release": ["v", FOOTER, "j", "\r", ESC, "q", "q"],
    "catalog": [HELP, "\t", "/create config", ESC, "\t", ESC, "q"],
    "paging": ["release"],
    "down": ["j", "\r", "q", "k", "j", "k", "q"],
    "up": ["k", "\r", ESC, "k", "q"],
    "arrow": [ESC + "[B", "\r", ESC, ESC + "[A", "q"],
    "reverse": [ESC + "[Z", "\r", "q", "\t", "q"],
    "horizontal": [ESC + "[C", "\r", ESC, ESC + "[D", "q"],
    "help": [HELP, ESC, "v", HELP, ESC, "q", "q"],
    "filter": [HELP, "/toggle", ESC, ESC, "q"],
    "again": ["q", ":welcome\r", "v", ESC, "q"],
    "narrow": [(38, 14), "j", "k", (36, 14), (75, 18), (76, 18), (96, 26), "q"],
    "odd": [(77, 19), (87, 20), (87, 21), (127, 35), "j", "q"],
    "compact": [(60, 20), "j", "\r", ESC, (60, 26), "q"],
}
for key in ("j", "k", ESC + "[A", ESC + "[B", "\t", ESC + "[Z"):
    CASES["toggle-" + key.encode().hex()] = [key, key, "q"]


def frame(ed, path, rust):
    rows, cursor, native, cells = saved_grid(ed, path)
    # Check the complete installed title before compensating for the single
    # extra digit in Red's version. The cell that follows it must be a rule.
    if CHOOSE in ed.screen:
        row = next(i for i, text in enumerate(rows) if CHOOSE in text)
        version = "0.17.0" if rust else "0.1.0"
        label = f"╭ {CHOOSE} · v{version} ─"
        assert label in rows[row], rows[row]
        if rust:
            x = rows[row].index(label) + label.index("7")
            y = row + 1
            rows[row] = rows[row].replace("v0.17.0 ", "v0.1.0 ─")
            start = next(i for i, item in enumerate(cells) if item[:2] == (y, x))
            for i in range(start, start + 4):
                cells[i] = (*cells[i][:2], *cells[i + 1][2:])
    return rows, cursor, native, cells


def check_release(ed, cfg, rust):
    """Page through the local build's own installed notes, with network off."""
    resize_grid(ed, 60, 18)
    ed.send("v", frame=False)
    ed.sees(NOTES)
    version = "0.17.0" if rust else "0.1.0"
    ed.sees(f"Release {version}")

    def body(key=""):
        if key:
            send_step(ed, key)
        settle(ed, .09)
        assert NOTES in ed.screen and "Esc back" in ed.screen
        return tuple(ed.lines[y] for y in range(7, 13))

    top = body()
    assert "▍ Features" in top[0]
    rows = [body("j") for _ in top]
    for previous, current in zip([top, *rows[:-1]], rows, strict=True):
        assert previous[1:] == current[:-1] and previous != current
    page = rows[-1]
    assert body("k") == rows[-2]
    assert body("g") == top
    assert body(ESC + "[6~") == page
    assert body(ESC + "[5~") == top
    assert body("\x04") == page
    assert body("\x15") == top
    assert body(ESC + "[<65;9;7M") == rows[2]
    assert body(ESC + "[<64;9;7M") == top
    bottom = body("G")
    assert body("j") == bottom != top
    assert body(ESC + "[H") == top
    assert body(ESC + "[F") == bottom
    preferences = cfg / "preferences.json"
    assert state(preferences) is None
    ed.send("o", frame=False)
    ed.sees("RELEASE NOTES")
    ed.wait(lambda: state(preferences) == (True, None))
    assert json.loads(preferences.read_bytes())["last_seen_version"] == version
    ed.send("q", frame=False)
    ed.wait(lambda: "RELEASE NOTES" not in ed.screen and "untouched" in ed.screen)


def run(exe, rust, root, keys, theme):
    pages = []
    options = [f"theme={theme}.json"] if theme else []
    with first_launch(exe, rust, home=root, options=options) as (ed, cfg):
        for key in ["", *keys]:
            if key == "release":
                check_release(ed, cfg, rust)
            elif isinstance(key, tuple):
                resize_grid(ed, *key)
            elif key:
                send_step(ed, key)
            settle(ed, .12)
            if key == "\r" and FOOTER not in keys:
                ed.sees(NOTES)
            if key in (HELP, FOOTER):
                ed.sees("Keyboard shortcuts")
            assert "[+]" not in ed.screen
            if NOTES in ed.screen and "Keyboard shortcuts" not in ed.screen:
                assert "Release " + ("0.17.0" if rust else "0.1.0") in ed.screen
                assert "Esc back" in ed.screen
                pages.append(None)
            else:
                pages.append(frame(ed, root / "demo.txt", rust))
        ed.sees("untouched")
        assert CHOOSE not in ed.screen
        assert state(cfg / "preferences.json") == (True, None)
        assert not (cfg / "config.toml").exists()
    return pages


def compare(red, names, themes):
    screens = notes = histories = 0
    for theme in themes:
        for name in names:
            with tempfile.TemporaryDirectory(prefix="rk-welcome-", dir="/tmp") as tmp:
                root = Path(tmp).resolve() / "work"
                old = run(red, True, root, CASES[name], theme)
                root.rename(root.with_name("reference"))
                new = run(BINARY, False, root, CASES[name], theme)
                for n, (a, b) in enumerate(zip(old, new, strict=True)):
                    if a is None or b is None:
                        assert a is b, (theme, name, n)
                        notes += 1
                    else:
                        assert not (diff := difference(a, b)), (theme, name, n, diff)
                        screens += 1
                histories += 1
    print(f"{histories} Welcome histories, {screens} styled screens with version checks, {notes} local releases.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--themes", nargs="*")
    args = parser.parse_args()
    themes = args.themes
    if themes is not None:
        folder = Path(__file__).resolve().parents[2] / "runtime/themes"
        themes = themes or sorted(p.stem for p in folder.glob("*.json"))
        assert themes and all((folder / f"{name}.json").is_file() for name in themes)
    compare(args.red.resolve(), args.names or CASES, themes or [None])
