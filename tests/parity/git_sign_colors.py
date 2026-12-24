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
        " ": b";".join(str(c).encode() for c in bytes.fromhex(palette["editorLineNumber.foreground"][1:])),
        "+": color("added"), "~": color("modified"), "_": color("deleted"), "‾": color("deleted"),
        "add": color("added", True), "change": color("modified", True),
        "▁": color("deleted", True), "▔": color("deleted", True),
    }


class SignChecks:
    """Bundled Rust Git paints every mark with the last diff's deletion color."""

    def __init__(self, strict=False):
        self.strict = strict
        self.screens = self.cells = self.positions = 0

    def check(self, old, new, *, light=False, staged_additions=(), moves=None):
        reason = difference(old, new)
        if self.strict or old[1:3] != new[1:3] or len(old[3]) != len(new[3]) or len(old[0]) != len(new[0]):
            return reason
        if not reason:
            return "Missing expected Git marker change" if moves else None
        palette = colors(light)
        # Map exact file lines to visible screen rows. A scroll can shift
        # the viewport independently of insertions in the working file.
        expected = dict(moves or {})
        rows = {}
        for y, (before, after) in enumerate(zip(old[0], new[0], strict=True), 1):
            if before == after:
                continue
            marker = re.match(r"^. +([0-9]+)(?: |$)", before)
            if not marker or before[1:] != after[1:] or not after:
                return reason
            pair = expected.pop(int(marker[1]), None)
            if pair != (before[0], after[0]):
                return reason
            rows[y] = pair
        if expected:
            return reason
        changed = 0
        for left, right in zip(old[3], new[3], strict=True):
            if left == right:
                continue
            y, x, char, flags, fg, bg = left
            marker = re.match(r"^([ +~_‾┃▁▔]) +([0-9]+)(?: |$)", old[0][y - 1])
            if x != 0 or flags or not marker or marker[1] != char:
                return reason
            if char == " ":
                if y not in rows or fg != palette[" "]:
                    return reason
            elif fg not in (palette["_"], palette["▁"]):
                return reason
            glyph = rows.pop(y, (char, char))[1]
            kind = glyph
            if glyph == "┃":
                kind = "add" if int(marker[2]) in staged_additions else "change"
            if right != (y, x, glyph, flags, palette[kind], bg):
                return reason
            changed += 1
        if not changed or rows:
            return reason
        self.screens += 1
        self.cells += changed
        self.positions += len(moves or {})
        return None

    def report(self):
        if self.screens:
            print(f"Verified {self.cells} Git sign cells separately on {self.screens} screens, "
                  f"including {self.positions} placements. Use --strict for raw differences.")
