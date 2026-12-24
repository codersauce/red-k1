"""Check file links, headings, target pane reuse and jump ownership over v5."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import capture, difference, grid, styled_cells
from welcome import BINARY, first_launch


SOURCE = """[first](#part)
[second](guide%20%23a.md#next)
[back][alias]
[missing](not-there.md)

## Part

[alias]: #part-1

## Part
"""


def run(exe, reference):
    with first_launch(exe, reference, name="links.md", content=SOURCE) as (ed, cfg):
        folder = cfg.parent.parent
        target = folder / "guide #a.md"
        target.write_text("# Elsewhere\n\n## Next\n\ntext\n")
        ed.send("q")
        ed.send("gx")
        ed.sees("6:1")
        ed.send("\x0f")
        ed.sees("1:1")
        ed.send("j\x17x")
        ed.sees("Elsewhere")
        ed.sees("2:1 [1/2]")
        ed.send("\x17w")
        ed.sees("3:1 [2/2]")
        ed.send("iDRAFT ")
        ed.sees("DRAFT ## Next")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.send("\x17w")
        ed.sees("2:1 [1/2]")
        ed.send("jgx")
        ed.sees("3:1 [1/2]")
        ed.send("\x17w")
        ed.sees("10:1 [2/2]")
        ed.send("\x0f")
        ed.sees("DRAFT")
        ed.send("\x17w")
        ed.sees("3:1 [1/2]")
        ed.send("j\x17x")
        ed.sees("Cannot open linked file")
        ed.sees("4:1 [1/2]")
        assert not (folder / "not-there.md").exists()
        assert target.read_text() == "# Elsewhere\n\n## Next\n\ntext\n"


W = "\x17"
CLEAR = "\x1bOR"
ROUTES = {
    "reuse": ("source", (W+"x", W+"w", W+"w", "j", "gx", W+"w", "\x0f", W+"w", CLEAR, W+"o")),
    "reorder": ("source", (W+"x", W+"H", W+"x", W+"p", "gg", W+"w", W+"L", W+"w")),
    "close": ("source", (W+"x", W+"w", W+"c", "j", "gx", "\x0f")),
    "focus": ("target", (W+"x", W+"H", W+"w", "j", "gx", "\x0f", W+"w", CLEAR, "gx", "\x0f")),
    "dirty": ("source", (W+"x", "A!", "\x1b", "j", "gx", W+"w", W+"w", CLEAR, "u")),
    "missing": ("source", ("2j", W+"x", "gg", W+"x", "2j", "gx", CLEAR)),
}


def wait_for_route(ed, step, before, focus):
    """Require visible progress before comparing the whole screen."""
    def status():
        return ed.lines.get(ed.rows - 1, "")

    old = before[0][-2] if before else ""
    if step in (W+"x", "gx") and " 3:1" in old:
        ed.sees("Cannot open linked file")
    elif step == W+"x":
        ed.wait(lambda: "/2]" in status())
    elif step in (W+"c", W+"o"):
        ed.wait(lambda: "/2]" not in status())
    elif step in (W+"w", W+"p"):
        ed.wait(lambda: ("links.md" in status()) != ("links.md" in old))
    elif step == "gx" and (focus == "target" or "[links →" not in old):
        ed.wait(lambda: "more.md" in status() and " 3:1" in status())
    elif step == "\x0f":
        ed.wait(lambda: " 3:1" not in status())
    elif step == CLEAR:
        ed.wait(lambda: "[links →" not in status())
    elif step in ("j", "2j", "gg"):
        row = {"j": 2, "2j": 3, "gg": 1}[step]
        ed.wait(lambda: f" {row}:" in status())
    elif step == "A!":
        ed.wait(lambda: "INSERT" in status() and "[+]" in status())
    elif step == "\x1b":
        ed.wait(lambda: "NORMAL" in status())


def routes(exe, reference, focus, steps, home):
    source = "[A](more.md#first)\n[B](more.md#second)\n[hidden](absent.md)\n"
    target = "# First\n\n# Second\n"
    options = ["key_hints.enabled=false", "keys.normal.F3=ClearLinkDestination",
               "markdown_link_split_focus=" + focus]
    with first_launch(exe, reference, name="links.md", content=source, home=home, options=options) as (ed, _):
        other = home / "more.md"
        other.write_text(target)
        frames = capture(
            ed, steps, lambda view: (*grid(view), styled_cells(view)),
            after_key=lambda view, key, previous: wait_for_route(view, key, previous, focus),
        )
        assert other.read_text() == target and (home / "links.md").read_text() == source
        assert not (home / "absent.md").exists()
        return frames


def compare_routes(red):
    count = 0
    for name, (focus, steps) in ROUTES.items():
        # The failure notice includes the absolute path. Give each process a
        # fresh home at the same address so the whole notice can be compared.
        with tempfile.TemporaryDirectory(prefix="rk-l-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "home"
            old = routes(red, True, focus, steps, home)
            home.rename(home.with_name("first"))
            new = routes(BINARY, False, focus, steps, home)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                mismatch = difference(a, b)
                assert mismatch is None, f"{name} step {i} {steps[i]!r} {mismatch}"
                count += 1
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    run(args.red.resolve(), True)
    run(BINARY, False)
    count = compare_routes(args.red.resolve())
    print(f"Markdown anchors, unsaved edits and {count} styled link routing screens matched.")
