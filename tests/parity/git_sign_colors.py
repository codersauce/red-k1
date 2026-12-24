"""Check Git sign color changes independently, preserving every other cell and both cursors."""

from functools import cache
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference


@cache
def colors(light):
    theme = "red-light.json" if light else "red.json"
    source = Path(__file__).resolve().parents[2] / "runtime" / "themes" / theme
    palette = json.loads(source.read_bytes())["colors"]
    background = bytes.fromhex(palette["editor.background"][1:])

    def color(name, staged=False):
        rgb = bytes.fromhex(palette[f"gitDecoration.{name}ResourceForeground"][1:])
        if staged:
            rgb = [(fg + bg + 1) // 2 for fg, bg in zip(rgb, background, strict=True)]
        return b";".join(str(x).encode() for x in rgb)

    return {
        "+": color("added"), "~": color("modified"), "_": color("deleted"), "‾": color("deleted"),
        "add": color("added", True), "change": color("modified", True),
        "▁": color("deleted", True), "▔": color("deleted", True),
    }


class SignChecks:
    """Bundled Rust Git paints every mark with the last diff's deletion color."""

    def __init__(self, strict=False):
        self.strict = strict
        self.screens = self.cells = 0

    def check(self, old, new, *, light=False, staged_additions=()):
        reason = difference(old, new)
        if not reason or self.strict or old[:3] != new[:3] or len(old[3]) != len(new[3]):
            return reason
        palette = colors(light)
        changed = 0
        for left, right in zip(old[3], new[3], strict=True):
            if left == right:
                continue
            # Only a foreground on the first cell preceding a line number
            # may differ. Never accept changed text, flags or backgrounds.
            y, x, char, flags, fg, bg = left
            marker = re.match(r"^([+~_‾┃▁▔]) +([0-9]+)(?: |$)", old[0][y - 1])
            if x != 0 or flags or not marker or marker[1] != char:
                return reason
            if fg not in (palette["_"], palette["▁"]):
                return reason
            # A replacement can combine modifications and new rows.
            # The fixture supplies the added line numbers in the index.
            kind = char
            if char == "┃":
                kind = "add" if int(marker[2]) in staged_additions else "change"
            if right != (y, x, char, flags, palette[kind], bg):
                return reason
            changed += 1
        if not changed:
            return reason
        self.screens += 1
        self.cells += changed
        return None

    def report(self):
        if self.screens:
            print(f"Verified {self.cells} Git sign colors separately on {self.screens} screens. "
                  "Use --strict for raw differences.")
