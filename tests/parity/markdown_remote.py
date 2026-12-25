"""Compare Markdown GETs, loading and final grids in isolated terminal sessions."""

import argparse
from pathlib import Path
import sys
from time import monotonic

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, saved_grid, styled_cells
from welcome import BINARY, first_launch
from picture_server import pictures

PIXELS = "▗▄▟"
STEPS = ("", "2j", "gg", (52, 18), (96, 26))
LABEL = "[image: pic"
CASES = {
    # Route, requested presentation and the settled screen marker.
    "image": ("/ok", "halfblocks", PIXELS),
    "auto": ("/ok", "auto", LABEL),
    "kitty": ("/ok", "kitty", None),
    "sixel": ("/ok", "sixel", None),
    "iterm2": ("/ok", "iterm2", None),
    "loading": ("/hold", "halfblocks", PIXELS),
    "redirect": ("/redirect", "halfblocks", PIXELS),
    "broken": ("/corrupt", "halfblocks", "unsupported image]"),
    "empty": ("/status/204", "halfblocks", "unsupported image]"),
    "not-found": ("/status/404", "halfblocks", "http 404 Not Found]"),
    "gone": ("/status/410", "halfblocks", "http 410 Gone]"),
    "retry": ("/status/503", "halfblocks", "http 503 Service Unavailable]"),
    "large": ("/oversize", "halfblocks", "too large]"),
    "chunked": ("/large-stream", "halfblocks", "too large]"),
    "disconnect": ("/disconnect", "halfblocks", "download failed]"),
    "encoded": ("/a%20b?x=1&y=2", "halfblocks", PIXELS),
    "html": ("/html?x=1&y=2", "halfblocks", PIXELS),
    "duplicate": ("/shared", "halfblocks", PIXELS),
    "fenced": ("/real", "halfblocks", PIXELS),
    "split": ("/split", "halfblocks", PIXELS),
    "certificate": ("/private", "halfblocks", "download failed]"),
}


def source(server, name, route):
    target = server.url + route
    item = f"![pic]({target})"
    if name == "html":
        item = f'<img src="{target.replace("&", "&amp;")}" alt="pic">'
    if name == "duplicate":
        item += f'\n\n<img src="{target}" alt="second">'
    if name == "fenced":
        item += f"\n\n```\n![literal]({server.url}/ignore)\n```\n\ntext ![inline]({server.url}/ignore)"
    return "first\n\n" + item + "\n\nafter\n"


def run(exe, reference, server, name):
    server.requests.clear()
    server.release.clear()
    route, mode, marker = CASES[name]
    text = source(server, name, route)
    options = [f"markdown_images={mode}", "key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, name="photo.md", content=text, options=options) as (ed, cfg):
        path = cfg.parents[1] / "photo.md"
        frames = []
        expected = [route]
        if name == "redirect":
            expected.append("/pixel")
        if name == "certificate":
            expected = []
        if expected:
            # Nothing has been typed. The document behind Welcome is open.
            ed.wait(lambda: bool(server.requests), timeout=6)
        ed.send("q")
        ed.sees("NORMAL")
        if name == "loading":
            ed.sees(" - loading]")
            settle(ed, 0.12)
            frames.append((*grid(ed), styled_cells(ed)))
            server.release.set()
        if marker is None:
            # The attached client reserves eight rows for a 16×16 bitmap.
            # Its grid does not transmit the graphics protocol itself.
            ed.wait(lambda: ed.lines.get(12) == "  5 after", timeout=9)
        else:
            ed.wait(lambda: marker in ed.screen and " - loading]" not in ed.screen, timeout=9)
        steps = (*STEPS, "\x17v", "\x17w", "\x17o") if name == "split" else STEPS
        for step in steps:
            if isinstance(step, tuple):
                ed.resize(*step)
            elif step:
                ed.send(step, frame=False)
            settle(ed, 0.13)
            frames.append((*grid(ed), styled_cells(ed)))
        assert path.read_text() == text
        ed.send(":w!\r", frame=False)
        ed.saved(path)
        frames.append(saved_grid(ed, path))
        assert path.read_bytes() == text.encode()
    return frames, list(server.requests), expected


def compare(red, names):
    total = failed = 0
    for name in names:
        with pictures(tls=name == "certificate") as server:
            left, before, expected = run(red, True, server, name)
            right, after, wanted = run(BINARY, False, server, name)
            assert before == expected, (name, "Red", before, expected)
            assert after == wanted, (name, "K1", after, wanted)
            assert before == after, name
            for i, (a, b) in enumerate(zip(left, right, strict=True)):
                total += 1
                if a != b:
                    failed += 1
                    print(name, i, difference(a, b))
    print(f"{total-failed}/{total} styled remote image screens, {len(names)} saves.")
    if failed:
        raise SystemExit(1)


def remote_rasters(exe, reference, mode, server):
    import terminal_graphics as graphics

    def decode(data):
        if mode == "kitty":
            return graphics.uploads(graphics.packets(data))
        return graphics.rasters(data, mode)

    server.requests.clear()
    server.started.clear()
    server.release.clear()
    text = graphics.SOURCE.replace("photo-16.png", server.url + "/hold-graphics")
    with graphics.terminal(exe, reference, mode, text) as screen:
        start = screen.receive(start=True)
        assert server.started.wait(4) and not decode(start)
        server.release.set()
        data = b""
        deadline = monotonic() + 6
        while monotonic() < deadline:
            data += screen.receive()
            if decode(data):
                break
        ready = decode(data)
        assert len(ready) == 1 and server.requests == ["/hold-graphics"]
        frames = [ready]
        for key in (b"j", b"k", (40, 13), (80, 24)):
            frames.append(decode(screen.step(key)))
        assert server.requests == ["/hold-graphics"]
        return frames


def check_graphics(red, strict):
    from terminal_graphics import check_sixel

    for mode in ("kitty", "iterm2", "sixel"):
        with pictures() as server:
            before = remote_rasters(red, True, mode, server)
            after = remote_rasters(BINARY, False, mode, server)
            if mode == "sixel":
                changes = check_sixel("remote", before, after, strict)
                if changes:
                    print(f"sixel positions matched, {changes} separately checked sizing changes")
                    continue
            assert before == after, mode
            print(mode, "matched loading, delivery, reveal, hide and two resizes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--graphics", action="store_true", help="Compare standalone image payloads")
    parser.add_argument("--strict", action="store_true", help="Require identical Sixel bytes with --graphics")
    args = parser.parse_args()
    if args.graphics:
        check_graphics(args.red.resolve(), args.strict)
    else:
        compare(args.red.resolve(), args.cases or CASES)
