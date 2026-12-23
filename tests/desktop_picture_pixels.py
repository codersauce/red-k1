"""Use the hidden window to verify a Markdown image against known pixels."""

import argparse
from collections import Counter
import io
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

# Solid corners expose mirrored rows, swapped channels and accidental transparency.
COLORS = ((249, 9, 23), (4, 237, 20), (10, 26, 242), (241, 213, 12))
TEXT = b"Title\nSecond\n\n![demo](alpha.png)\n\nLast\n"


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def fixture(root):
    samples = bytearray()
    for y in range(16):
        samples.append(0)  # PNG scanline without a filter.
        for x in range(16):
            color = COLORS[2 * (y // 8) + x // 8]
            alpha = 0 if 5 <= x <= 10 and 5 <= y <= 10 else 255
            samples.extend((*color, alpha))
    header = struct.pack(">IIBBBBB", 16, 16, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(samples)) + chunk(b"IEND", b"")
    (root / "alpha.png").write_bytes(png)
    source = root / "photo.md"
    source.write_bytes(TEXT)
    return source


def verify(path, off=False):
    from PIL import Image, ImageCms

    with Image.open(path) as image:
        # Map expected sRGB samples to the capture's color space. A
        # saturated channel can be clipped and cannot be inverted.
        profile = image.info.get("icc_profile")
        if profile:
            monitor = ImageCms.getOpenProfile(io.BytesIO(profile))
            transform = ImageCms.buildTransform(ImageCms.createProfile("sRGB"), monitor, "RGB", "RGB")

        def expected(rgb):
            if not profile:
                return rgb
            sample = Image.new("RGB", (1, 1), rgb)
            return ImageCms.applyTransform(sample, transform).getpixel((0, 0))

        def close(a, b):
            return all(abs(x - y) <= 2 for x, y in zip(a, b, strict=True))

        # Find the solid runs without assuming a font, DPI or gutter size.
        width, height = image.size
        samples = image.load()
        counts = Counter(samples[x, y] for y in range(0, height, 3) for x in range(0, width, 3))
        flat = [color for color, count in counts.items() if count > 25]
        targets = [expected(color) for color in COLORS]
        matches = [[c for c in flat if close(c[:3], target)] for target in targets]
        if off:
            assert not any(matches), "Disabled images still painted their corners"
            return
        assert all(matches), (path, matches)
        colors = [max(group, key=counts.get) for group in matches]
        positions = {c: [] for c in colors}
        for y in range(height):
            for x in range(width):
                color = samples[x, y]
                if color in positions:
                    positions[color].append((x, y))
        left, top = min(positions[colors[0]])
        right, bottom = max(positions[colors[3]])
        w, h = right + 1 - left, bottom + 1 - top
        assert w >= 64 and h >= 64, (w, h)
        for index, color in enumerate(colors):
            x0 = left + (index % 2) * w * 3 // 4
            y0 = top + (index // 2) * h * 3 // 4
            for y in range(y0, y0 + h // 4):
                for x in range(x0, x0 + w // 4):
                    assert samples[x, y] == color, (x, y, samples[x, y], color)
            if len(color) == 4:
                assert color[3] == 255
        center = samples[left + w // 2, top + h // 2]
        assert center == samples[right + 2, top + h // 2], "Transparent center did not show the paper"
        print(f"{path.name} {w}×{h} opaque corners, row seams, orientation and transparent center passed")


def run(binary, folder, server=None):
    for name, flags in [
        ("normal", []),
        ("fractional", ["--font-size", "14.75", "-c", "revide.padding=8.5"]),
        ("forced", ["-c", 'markdown_images="sixel"']),
        ("off", ["-c", 'markdown_images="off"']),
    ]:
        home = folder / name
        home.mkdir()
        source = fixture(home)
        text = TEXT
        if server is not None:
            server.requests.clear()
            server.image = (home / "alpha.png").read_bytes()
            text = TEXT.replace(b"alpha.png", f"{server.url}/alpha.png".encode())
            source.write_bytes(text)
        image = home / (name + ".png")
        env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
                   XDG_DATA_HOME=str(home / "data"), XDG_STATE_HOME=str(home / "state"),
                   XDG_CACHE_HOME=str(home / "cache"))
        if server is not None:
            env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
        if os.name == "nt":
            env["USERPROFILE"] = str(home)
        subprocess.run([binary, "--desktop-test", image, *flags, "-c", "disable_ai=true",
                        "-c", "updates.mode=off", "-c", "clipboard.enabled=false", source],
                       cwd=home, env=env, check=True, capture_output=True, timeout=60)
        assert source.read_bytes() == text
        if server is not None:
            assert server.requests == ([] if name == "off" else ["/alpha.png"]), server.requests
        verify(image, off=name == "off")
    print("All four captures preserved the original Markdown. Disabled images stayed hidden.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("--http", action="store_true", help="Load the image from a local HTTP fixture")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-picture-") as root:
        folder = Path(root).resolve()
        if args.http:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from picture_server import pictures

            with pictures() as server:
                run(args.binary.resolve(), folder, server)
        else:
            run(args.binary.resolve(), folder)
