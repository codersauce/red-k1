"""Exchange cropped Markdown views and split panes with transient link routes."""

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


GRAPH = "alpha\nbefore\n```mermaid\ngraph TD\n A-->B-->C-->D-->E-->F-->G\n```\nafter\ntail\n"
ROUTE = "[one](#one)\n[two](#two)\n# one\n# two\n"
# Neither offset is a column in the source. Keep it even past the
# final grapheme in the image declaration or opening fence.
VIEWS = (
    (TALL, ["3j", "j"], (2, 18, 0, 2)),
    (GRAPH, ["2j", "j"], (2, 17, 0, 5)),
    (ROUTE, ["C-w", "x"], (0, 0, 0, 0)),
)


def layout(data, source, expected):
    document = json.loads(data)
    assert document["buffers"][0]["contents"] == source
    pane = root = document["window_layout"]["root"]
    if source == ROUTE:
        assert document["window_layout"]["active_window_id"] == 0
        assert root["kind"] == "vertical" and root["ratio"] == .5
        pane, other = root["left"], root["right"]
        assert pane["buffer_index"] == other["buffer_index"] == 0
        assert (other["cx"], other["cy"]) == (0, 2)
    assert (pane["vtop"], pane["skipcol"], pane["cx"], pane["cy"]) == expected, pane
    return root


def run(red, rust_first, home, source, steps, expected):
    first, second = (red, BINARY) if rust_first else (BINARY, red)
    root = home / "project"
    root.mkdir(parents=True)
    for name in ("red", "red-k1"):
        cfg = home / "config" / name
        cfg.mkdir(parents=True, mode=0o700)
        (cfg / "config.toml").write_text('markdown_images="halfblocks"\nmarkdown_image_max_height=40\n' + CONFIG)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
    path = root / "guide.md"
    path.write_text(source)
    (root / "b.png").write_bytes((ROOT / "packaging/icons/red-k1-128.png").read_bytes())
    frames = terminal_frames(first, home, root, [path.name], steps)
    saved = snapshot(home, rust_first)
    data = saved.read_bytes()
    original = layout(data, source, expected)
    if not rust_first:
        # Rust reads only its own store. K1 can import the Rust snapshot.
        dest = home / "config/red/sessions/cropped"
        dest.mkdir(parents=True, mode=0o700)
        (dest / "latest.json").write_bytes(data)
        (dest / "latest.json").chmod(0o600)
    if source == ROUTE:
        # The layout should survive but the destination is session-local.
        # gx must now move the source, leaving the other cursor on line 3.
        assert "[links → 2]" in frames[-1][0][-2]
        after = terminal_frames(second, home, root, ["--resume"],
                                ["j", "gx", "C-o", "C-w", "w", "C-w", "w", "gg"])
        assert all("[links →" not in view[0][-2] for view in after)
        for i, location in ((0, "1:1 [1/2]"), (2, "4:1 [1/2]"), (3, "2:1 [1/2]"),
                            (5, "3:1 [2/2]"), (7, "2:1 [1/2]")):
            assert after[i][0][-2].endswith(location), (i, after[i][0][-2])
        assert after[0] == after[-1]
    else:
        after = terminal_frames(second, home, root, ["--resume"], ["k", "j", "gg", *steps])
        assert after[0] == frames[-1] == after[-1]
    assert saved.read_bytes() == data and path.read_bytes() == source.encode()
    assert layout(snapshot(home, not rust_first).read_bytes(), source, expected) == original
    return frames + after


def compare(red):
    total = 0
    for view in VIEWS:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-block-") as tmp:
            home = Path(tmp).resolve() / "home"
            rust = run(red, True, home, *view)
            home.rename(home.with_name("rust-first"))
            port = run(red, False, home, *view)
            assert rust == port
            total += len(rust)
    print(f"{total} matching terminal screens, {2 * len(VIEWS)} cross-editor restores, {4 * len(VIEWS)} checked layouts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    args = parser.parse_args()
    compare(args.red.resolve())
