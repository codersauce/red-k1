"""A pointer must not activate a control covered by the transcript query."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import frame, settle, with_plugin
from panel_selection import BINARY, ESC, ORIGINAL, PLUGIN, pointer
from terminal_views import difference, resize_grid, send_step

CASES = {
    "editing": (False, 39, 1),
    "committed": (False, 39, 1),
    "visible": (False, 39, 1),
    "footer": (True, 39, 23),
    "footer-kept": (True, 26, 23),
    "prompt": (True, 8, 20),
    "body": (False, 3, 3),
}


def run(exe, reference, root, name):
    composer, x, y = CASES[name]
    with with_plugin(exe, reference, root, PLUGIN, content=ORIGINAL) as (ed, recorded):
        resize_grid(ed, 132, 25)
        for step in (":PanelCompose\r" if composer else ":PanelStart\r",
                     ":PanelTurns\r", ":PanelFocus\r", "/Question"):
            send_step(ed, step)
            settle(ed, .15)
        rail = 23 if composer else 1
        ed.wait(lambda: "1/2" in ed.lines.get(rail, ""))
        if name in ("committed", "footer-kept"):
            send_step(ed, "\r")
            ed.wait(lambda: "n/N · 1/2" in ed.lines.get(rail, ""))
        if name == "visible":
            send_step(ed, ESC)
            ed.wait(lambda: "First" in ed.lines.get(rail, ""))
        before = frame(ed)
        if name in ("editing", "committed"):
            assert ed.lines[1][38:41] == "1/2" and "First" not in ed.lines[1], ed.lines[1]
        ed.send(pointer(x, y) + pointer(x, y, release=True), frame=False)
        settle(ed, .24)
        after = frame(ed)
        if name.startswith("footer") and reference:
            if name == "footer":
                ed.sees("Tab scope")
                ed.send(ESC, frame=False)
                settle(ed, .18)
            else:
                ed.sees("Enter send")
        elif name in ("editing", "committed", "footer", "footer-kept"):
            assert before == after, (name, difference(before, after))
        elif name == "prompt":
            ed.sees("Enter send")
        elif name == "body":
            ed.sees("First")
        if name in ("editing", "committed", "footer", "footer-kept", "prompt"):
            ed.send(ESC, frame=False)
            settle(ed, .2)
        ed.send(":PanelReport\r", frame=False)
        ed.sees("report ready")
        report = recorded("report")
        actions = [e["action"] for e in report["events"]]
        # Escape takes a focused composer from Insert to Normal before
        # the report command. The owner observes that input after focus.
        prompt = ["composer_focus", "composer_input"]
        expected = {"visible": ["first"], "prompt": prompt, "body": ["select"]}
        if reference:
            expected.update({"editing": ["first"], "committed": ["first"], "footer-kept": prompt})
        assert actions == expected.get(name, []), (name, actions)
        assert "submit" not in actions and report["source"]["text"] == ORIGINAL
        assert (root / "work/sample.txt").read_bytes() == ORIGINAL.encode()
        return before, after, actions


def compare(red, names, strict):
    controls = differences = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-read-click-") as tmp:
            home = Path(tmp).resolve() / "home"
            a, b, old = run(red, True, home, name)
            home.rename(home.with_name("original"))
            c, d, new = run(BINARY, False, home, name)
            assert a == c, (name, difference(a, c))
            if name in ("editing", "committed", "footer", "footer-kept"):
                assert c == d and not new, (name, new)
                controls += 1
            else:
                assert old == new and b == d, (name, old, new, difference(b, d))
            if old != new or b != d:
                differences += 1
    print(f"{len(names)} transcript clicks, {controls} covered controls, {differences} different outcomes.")
    if strict and differences:
        raise AssertionError("The covered controls must stay inactive")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
