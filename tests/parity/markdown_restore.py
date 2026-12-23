"""Restore a Markdown view cropped below the image's declaration in both directions."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from directory_restore import snapshot
from markdown_images import ROOT, TALL
from replay import CONFIG
from standalone import terminal_frames
from terminal_test import BINARY


def layout(data):
    document = json.loads(data)
    assert document["buffers"][0]["contents"] == TALL
    pane = document["window_layout"]["root"]
    # 18 exceeds the source length. It is a row inside a forty-row picture.
    assert (pane["vtop"], pane["skipcol"], pane["cx"], pane["cy"]) == (2, 18, 0, 2), pane
    return pane


def run(red, rust_first, home):
    first, second = (red, BINARY) if rust_first else (BINARY, red)
    root = home / "project"
    root.mkdir(parents=True)
    for name in ("red", "red-k1"):
        cfg = home / "config" / name
        cfg.mkdir(parents=True, mode=0o700)
        (cfg / "config.toml").write_text('markdown_images="halfblocks"\nmarkdown_image_max_height=40\n' + CONFIG)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
    path = root / "guide.md"
    path.write_text(TALL)
    (root / "b.png").write_bytes((ROOT / "packaging/icons/red-k1-128.png").read_bytes())
    frames = terminal_frames(first, home, root, [path.name], ["3j", "j"])
    saved = snapshot(home, rust_first)
    data = saved.read_bytes()
    original = layout(data)
    if not rust_first:
        # Rust reads only its own store. K1 can import the Rust snapshot.
        dest = home / "config/red/sessions/cropped"
        dest.mkdir(parents=True, mode=0o700)
        (dest / "latest.json").write_bytes(data)
        (dest / "latest.json").chmod(0o600)
    after = terminal_frames(second, home, root, ["--resume"], ["k", "j", "gg", "3j", "j"])
    assert after[0] == frames[-1] == after[-1]
    assert saved.read_bytes() == data and path.read_bytes() == TALL.encode()
    assert layout(snapshot(home, not rust_first).read_bytes()) == original
    return frames + after


def compare(red):
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-pics-") as tmp:
        home = Path(tmp).resolve() / "home"
        rust = run(red, True, home)
        home.rename(home.with_name("rust-first"))
        port = run(red, False, home)
        assert rust == port
        print(f"{len(rust)} matching terminal screens, two cross-editor restores, four checked layouts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    compare(args.red.resolve())
