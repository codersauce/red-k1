"""Check the native backing pixels of a solid rectangle spanning many cells."""

import argparse
from collections import Counter
from pathlib import Path
import os
import subprocess
import tempfile

from PIL import Image


def verify(path):
    # Use the captured foreground, so different DPI, gutters, font metrics
    # and color profiles do not require a per-machine reference image.
    with Image.open(path) as image:
        pixels = image.load()
        width, height = image.size
        rows = {}
        for y in range(height // 12, height * 3 // 4):
            counts = Counter()
            for x in range(width // 4, width):
                rgb = pixels[x, y][:3]
                if min(rgb) > 150:
                    counts[rgb] += 1
            if counts:
                color, count = counts.most_common(1)[0]
                if count > width // 8:
                    rows[y] = color
        assert rows, "No bright block run in the editor"
        top, last = min(rows), max(rows)
        y = next(iter(rows))
        ink = rows[y]
        columns = [x for x in range(width // 4, width) if pixels[x, y][:3] == ink]
        left, right = min(columns), max(columns)
        assert last - top > height // 12, "Missing complete rows of blocks"
        # Include any dark rows between bright ones and check every column.
        for y in range(top, last + 1):
            for x in range(left, right + 1):
                assert pixels[x, y][:3] == ink, (path.name, x, y, ink, pixels[x, y])
        return right - left + 1, last - top + 1


def run(binary, directory):
    source = directory / "symbols.txt"
    initial = ("\n\n" + ("█" * 23 + "\n") * 5).encode()
    source.write_bytes(initial)
    for name, flags in [
        ("regular", []),
        ("fractional", ["--font-size", "14.75", "-c", "revide.padding=8.5"]),
    ]:
        home = directory / name
        home.mkdir()
        image = home / "blocks.png"
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
                   XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"),
                   XDG_CACHE_HOME=str(home / "cache"))
        if os.name == "nt":
            env["USERPROFILE"] = str(home)
        subprocess.run([binary, "--desktop-test", image, *flags, "-c", "disable_ai=true", "-c",
                        "updates.mode=off", "-c", "clipboard.enabled=false", source],
                       env=env, cwd=directory, capture_output=True, check=True, timeout=60)
        assert source.read_bytes() == initial
        width, height = verify(image)
        print(f"{name} {width}×{height} pixels filled without seams")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-cells-") as folder:
        run(args.binary.resolve(), Path(folder).resolve())
