"""Exercise standalone image protocols without writing graphics to the real terminal."""

import argparse
import base64
import hashlib
import io
import json
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import pty
import re
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
from time import monotonic

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from kitty_cells import check_large_tmux
from replay import CONFIG
from terminal_test import BINARY

SOURCE = "above\n![demo](photo-16.png)\nbelow\n"
QUERY = b"\x1b_Gi=31,s=1,v=1,a=q,t=d,f=24;AAAA\x1b\\"
CELL_QUERY = b"\x1b[16t"
KITTY = b"\x1b_Gi=31;OK\x1b\\"
REPLY = KITTY + b"\x1b[?1;2;4c\x1b[6;20;10t"
ATTRIBUTES = b"\x1b[?1;2c"


class Screen:
    def __init__(self, master, proc, path):
        self.master = master
        self.proc = proc
        self.path = path
        self.keyboard = False
        self.shutdown = b""

    def send(self, data):
        assert os.write(self.master, data) == len(data)

    def receive(self, *, reply=b"", start=False, timeout=5, until=b""):
        # Wait for a complete frame and drain delayed placement changes.
        # Answer keyboard discovery independently of the image probe.
        data = bytearray()
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if not select.select([self.master], [], [], 0.12)[0]:
                if self.proc.poll() is not None:
                    break
                if until in data and (not start or b"NORMAL" in data or b"INSERT" in data):
                    break
                continue
            data.extend(os.read(self.master, 65536))
            if not self.keyboard and b"\x1b[?u" in data:
                self.send(ATTRIBUTES)
                self.keyboard = True
            if reply and CELL_QUERY in data:
                self.send(reply)
                reply = b""
        assert not reply, "No cell-size query"
        assert until in data, ("Missing terminal response", until, bytes(data[-120:]))
        if start:
            assert b"NORMAL" in data or b"INSERT" in data, "Missing first editing frame"
        return bytes(data)

    def step(self, keys, *, until=b""):
        if isinstance(keys, tuple):
            cols, rows = keys
            fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
            self.proc.send_signal(signal.SIGWINCH)
        else:
            self.send(keys)
        return self.receive(until=until)


@contextmanager
def terminal(exe, reference, mode, text=SOURCE, env=None, pixels=(0, 0), *, extra=""):
    with tempfile.TemporaryDirectory(prefix="red-pixels-", dir="/tmp") as tmp:
        home = Path(tmp).resolve()
        cfg = home / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True, mode=0o700)
        settings = f'markdown_images="{mode}"\nkey_hints.enabled=false\n' + extra + CONFIG
        (cfg / "config.toml").write_text(settings)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        path = home / "photo.md"
        path.write_text(text)
        (home / "bad.png").write_bytes(b"not an image")
        for n in (16, 32, 128, 256):
            image = HERE.parents[1] / f"packaging/icons/red-k1-{n}.png"
            (home / f"photo-{n}.png").write_bytes(image.read_bytes())
        environment = dict(HOME=str(home), TERM="xterm-256color", PATH="/usr/bin:/bin",
                           XDG_CONFIG_HOME=str(home / "config"), XDG_STATE_HOME=str(home / "state"),
                           XDG_CACHE_HOME=str(home / "cache"), XDG_DATA_HOME=str(home / "data"))
        environment.update(env or {})
        master, slave = pty.openpty()
        before = termios.tcgetattr(slave)
        proc = None
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 60, *pixels))
            proc = subprocess.Popen([exe, path.name], env=environment, cwd=home, stdin=slave, stdout=slave,
                                    stderr=slave, start_new_session=True)
            screen = Screen(master, proc, path)
            yield screen
            screen.send(b":qa!\r")
            screen.shutdown = screen.receive()
            assert proc.wait(timeout=5) == 0
            assert path.read_bytes() == text.encode()
            select.select([slave], [], [], 0)
            assert termios.tcgetattr(slave) == before
        finally:
            if proc is not None and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=5)
            os.close(master)
            os.close(slave)


MUX = re.compile(rb"\x1bPtmux;\x1b((?:[^\x1b]|\x1b\x1b)*)\x1b\\")
PACKET = re.compile(rb"(\x1b\[\d+;\d+H)?\x1b_G(.*?)\x1b\\", re.S)
SPLIT = "top\n<img src=photo-128.png width=500 height=240>\nnext\n"
RESIZES = [(28, 11), (80, 25), (52, 20), (60, 18)]
LARGE = "intro\n\n![two](photo-128.png)\nend\n" + "ordinary\n" * 35


def unwrapped(data):
    return MUX.sub(lambda pair: pair[1].replace(b"\x1b\x1b", b"\x1b"), data)


def packets(data):
    return [(m[1], m[2]) for m in PACKET.finditer(unwrapped(data))]


def uploads(records):
    # Validate the encoding separately. Two truncated packets should
    # never pass even if the same bytes came out of both terminals.
    chunks = []
    images = []
    for _, payload in records:
        header, _, body = payload.partition(b";")
        params = dict(pair.split(b"=", 1) for pair in header.split(b","))
        if params.get(b"a") == b"t":
            assert not chunks and params[b"f"] == b"32"
            width, height = int(params[b"s"]), int(params[b"v"])
        elif b"m" not in params:
            continue
        assert len(body) <= 4096
        chunks.append(body)
        if params.get(b"m") == b"1":
            assert len(body) == 4096
            continue
        pixels = base64.b64decode(b"".join(chunks), validate=True)
        assert len(pixels) == width * height * 4
        images.append((width, height, hashlib.sha256(pixels).hexdigest()))
        chunks.clear()
    assert not chunks
    return images


def kitty_trial(exe, reference, text, steps, mode="kitty", env=None, reply=b"", extra="", *, frames=None):
    with terminal(exe, reference, mode, text, env, extra=extra) as screen:
        initial = screen.receive(reply=reply, start=True)
        assert QUERY in unwrapped(initial)
        if env and "TMUX" in env:
            assert b"\x1bPtmux;" in initial and QUERY not in initial
        stages = [packets(initial)]
        if frames is not None:
            frames.append(initial)
        # Scrolling off the image must remove its placement before gg
        # draws it again. A quiet PTY can still be waiting to repaint.
        jumps = {}
        if text == LARGE:
            jumps = {b"G": b"\x1b_Ga=d,", b"gg": b"\x1b_Ga=p,",
                     b"\x06": b"\x1b_Ga=d,", b"\x02": b"\x1b_Ga=p,"}
        for keys in steps:
            data = screen.step(keys, until=jumps.get(keys, b""))
            stages.append(packets(data))
            if frames is not None:
                frames.append(data)
    return [*stages, packets(screen.shutdown)]


def check_split(rust, port):
    # The same source appears in two panes. Red combines the rows
    # under one image ID even though each pane has a separate text area.
    def places(commands):
        return [(xy, header.split(b",c=")[1]) for xy, header in commands if header.startswith(b"a=p,")]

    assert places(rust) == [(b"\x1b[2;5H", b"25,r=12,q=2,z=-1")]
    assert places(port) == [(b"\x1b[2;5H", b"25,r=6,q=2,z=-1"), (b"\x1b[2;35H", b"26,r=6,q=2,z=-1")]
    assert uploads(rust) * 2 == uploads(port)
    ids = [c.split(b",")[1] for _, c in port if c.startswith(b"a=p,")]
    assert len(set(ids)) == 2


# After j reveals the declaration, the first source row is hidden.
# Older terminals round a single row down, losing pixels at the bottom.
KITTY_CROPS = {"fraction": (128, 15), "small": (16, 15)}


def check_kitty_crop(name, old, new):
    width, rows = KITTY_CROPS[name]
    top = width // rows

    def placement(height):
        data = f"a=p,i=1,p=1,x=0,y={top},w={width},h={height},c=50,r={rows - 1},q=2,z=-1"
        return [(b"\x1b[3;5H", data.encode())]

    assert old == placement((rows - 1) * top)
    assert new == placement(width - top)


def compare_kitty(red, strict):
    histories = {
        "reply": (SOURCE, [b"j", b"j", b"k", b"gg", b"l"], "auto", {}, REPLY),
        "hint": (SOURCE, [b"j", b"j"], "auto", {"TERM": "xterm-kitty"}),
        "tmux": (SOURCE, [b"j", b"j", b"k", b"G"], "auto", {"TMUX": "fixture"}, REPLY),
        "large-tmux": (SPLIT, [b"j", b"k"], "kitty", {"TMUX": "fixture"}),
        "fraction": (SPLIT.replace("240", "300"), [b"j", b"k"]),
        "small": (SPLIT.replace("240", "300").replace("photo-128", "photo-16"), [b"j", b"k"]),
        "resize": (SPLIT, RESIZES),
        "replace": (SOURCE, [b"j", b"f1", b"r3", b"k", b"u", b"gg"]),
        "split": (SPLIT, [b":help\r", b"q", b":vsplit\r", b"\x17l", b"gg"]),
        "scroll": (LARGE, [b"2j", b"j", b"j", b"k", b"k", b"G", b"gg", b"j", b"G", b"gg"]),
        "overlay": (LARGE, [b":help\r", b"q", b"j", b"k"]),
        "page": (LARGE, [b"\x0c", b"Q", b"\x06", b"\x02", b"\x0c", b"Q"],
                 "kitty", None, b"", 'keys.normal.Q="Refresh"\n'),
    }
    total = corrected = crops = tmux = failed = 0
    for name, args in histories.items():
        rust = kitty_trial(red, True, *args)
        frames = [] if name in ("large-tmux", "tmux") else None
        port = kitty_trial(BINARY, False, *args, frames=frames)
        if name == "tmux":
            # The fixture advertises tmux but has neither a real pane nor
            # a list of viewers. Check both complete histories separately.
            text, steps, _, env, reply = args
            blocks = []
            forced = kitty_trial(BINARY, False, text, steps, "halfblocks", env, reply, frames=blocks)
            assert port == forced and frames == blocks
            assert "▀".encode() in frames[0] and not any(uploads(stage) for stage in port)
            assert uploads(rust[0]) and rust == kitty_trial(red, True, text, steps, "kitty", env, reply)
        else:
            assert uploads(port[0]), name
        if name == "resize":
            for stage in port[1:-1]:
                assert stage[0][1] == b"a=d,d=i,i=1,p=1,q=2"
                assert uploads(stage) and stage[-1][1].startswith(b"a=p,")
        if name == "page":
            # Ctrl-L and a mapped Refresh both leave the resident image
            # alone. A page down removes just the placement. A page up
            # puts the same pixels back without a second upload.
            assert port[3] == [(None, b"a=d,d=i,i=1,p=1,q=2")]
            assert port[4] == [port[0][-1]] and port[4][0][1].startswith(b"a=p,")
            assert not any(port[i] for i in (1, 2, 5, 6))
        if name == "large-tmux":
            # This 128×128 image needs more than one batch of 16 chunks.
            assert len(port[0]) > 16
            assert uploads(port[0])[0][:2] == (128, 128)
            assert uploads(port[0]) == uploads(rust[0])
            check_large_tmux(rust, port, frames)
        if name == "reply":
            assert uploads(port[0]) == [(16, 16, "d7afffaeb874d47ea0d95b222a5b436779fc857c3bd69d0f472c00746bb1970d")]
            assert all(not uploads(stage) for stage in port[1:])
            assert port[1] == [(b"\x1b[3;5H", b"a=p,i=1,p=1,x=0,y=2,w=16,h=14,c=16,r=7,q=2,z=-1")]
            assert not port[-2]
        for step, (left, right) in enumerate(zip(rust, port, strict=True)):
            total += 1
            if left == right:
                continue
            if not strict and name in ("large-tmux", "tmux"):
                tmux += 1
                continue
            if not strict and name in KITTY_CROPS and step == 1:
                check_kitty_crop(name, left, right)
                crops += 1
                continue
            if not strict and name == "split" and step == 3:
                check_split(left, right)
                corrected += 1
                continue
            failed += 1
            print(name, step, "packet counts", len(left), len(right), "uploads", uploads(left), uploads(right))
    print(f"{total-corrected-crops-tmux-failed}/{total} identical Kitty stages, "
          f"{corrected} checked splits, {crops} checked crops and {tmux} checked tmux stages.")
    if failed:
        raise SystemExit(1)


SIXEL = re.compile(rb"(\x1b\[\d+;\d+H)\x1bP((?:0;1;0)?q.*?)\x1b\\", re.S)
ITERM = re.compile(rb"(\x1b\[\d+;\d+H)\x1b\]1337;File=([^:]+):([^\x07]+)\x07")
DUET = "before\n![one](photo-16.png)\nbetween\n![two](photo-32.png)\nafter\n"
DA_SIXEL = b"\x1b[?1;2;4c\x1b[6;20;10t"


def sixel_payloads(data):
    frames = SIXEL.findall(data)
    assert len(frames) == data.count(b"\x1bPq") + data.count(b"\x1bP0;1;0q")
    for _, body in frames:
        if body.startswith(b"q#"):
            assert body.endswith(b"$-")
            continue
        header = re.match(rb'0;1;0q"1;1;(\d+);(\d+)#', body)
        assert header and body.endswith(b"$"), body[:45]
        width, height = map(int, header.groups())
        assert 1 <= width <= 4096 and 1 <= height <= 4096
        assert body.count(b"-") == (height - 1) // 6
    return frames


def rasters(data, mode):
    data = unwrapped(data)
    if mode == "sixel":
        return sixel_payloads(data)

    # Encoders can choose different PNG filters and compression levels.
    from PIL import Image

    images = []
    for position, tag, payload in ITERM.findall(data):
        with Image.open(io.BytesIO(base64.b64decode(payload, validate=True))) as image:
            assert image.format == "PNG" and image.mode == "RGBA"
            images.append((position, tag, image.size, image.tobytes()))
    assert len(images) == data.count(b"\x1b]1337;File=")
    return images


def raster_trial(exe, reference, mode, text, steps, reply=b"", env=None):
    with terminal(exe, reference, mode, text, env) as screen:
        first = screen.receive(reply=reply, start=True)
        if env and "TMUX" in env:
            assert b"\x1bPtmux;" in first and QUERY not in first
        stages = [rasters(first, mode)]
        for keys in steps:
            stages.append(rasters(screen.step(keys), mode))
        return stages


def sixel_fingerprint(stages):
    # Separate complete frames, including frames without an upload.
    # Sixel commands and cursor positions contain no newline or NUL.
    data = b"\n".join(b"\0".join(pos + body for pos, body in frame) for frame in stages)
    return hashlib.sha256(data).hexdigest()


def check_sixel(name, rust, port, strict=False):
    assert all(body.startswith(b'0;1;0q"1;1;') for stage in port for _, body in stage)
    different = sum(a != b for a, b in zip(rust, port, strict=True))
    if not different:
        return 0
    assert not strict, (name, different)
    # Plain Pq builds leave the source at its original size. Require
    # the exact same placements and verify BOTH complete payload streams
    # against independent Rust captures. See README for their provenance.
    for old, new in zip(rust, port, strict=True):
        assert [p for p, _ in old] == [p for p, _ in new], name
    expected = json.loads((HERE / "sixel.json").read_text())[name]
    assert sixel_fingerprint(rust) == expected["80d78e10"], name
    assert sixel_fingerprint(port) == expected["with_595"], name
    return different


def raster_histories():
    return {
        "simple": (SOURCE, [b"l", b"j", b"j", b"k", b"gg"]),
        "resize": (SPLIT, RESIZES),
        "duet": (DUET, [b"j", b"V", b"\x1b", b"j", b"j", b"k", b"G", b"gg"]),
        "box": (SPLIT, [b":help\r", b"q", b"j", b"k"], b"\x1b[6;18;9t"),
        "popup": (SPLIT, [b":messages\r", b"q", b":help\r", b"q", b"j", b"V", b"\x1b", b"gg"]),
        "tall": (LARGE, [b"j", b"j", b"V", b"\x1b", b"j", b"j", b"\x04", b"\x15", b"G", b"gg"]),
        "tmux": (SPLIT, [b"j", b"j", b"k", b"gg"], b"", {"TMUX": "fixture"}),
    }


def check_iterm_crop(first, old, new):
    # Both PNGs must contain exactly these rows of the full source.
    [(position, tag, dimensions, pixels)] = first
    assert position == b"\x1b[2;5H" and dimensions == (128, 128)
    assert tag == b"inline=1;width=50;height=12;preserveAspectRatio=1"
    for stage, bottom in ((old, 120), (new, 128)):
        assert stage == [(b"\x1b[3;5H", tag.replace(b"height=12", b"height=11"),
                          (128, bottom - 10), pixels[10 * 512:bottom * 512])]


def compare_rasters(red, strict=False):
    for mode in ("iterm2", "sixel"):
        count = corrected = 0
        for name, args in raster_histories().items():
            rust = raster_trial(red, True, mode, *args)
            port = raster_trial(BINARY, False, mode, *args)
            assert len(port[0]) == (2 if name == "duet" else 1), (mode, name)
            if name == "resize":
                assert all(len(frame) == 1 for frame in port)
            if mode == "sixel":
                corrected += check_sixel(name, rust, port, strict)
            else:
                for step, (left, right) in enumerate(zip(rust, port, strict=True)):
                    if not strict and name == "popup" and step == 6 and left != right:
                        check_iterm_crop(rust[0], left, right)
                        corrected += 1
                        continue
                    assert left == right, (mode, name, step, len(left), len(right))
            count += len(port)
        print(f"{count - corrected} {mode} stages matched, {corrected} separately checked sizing changes.")


def protocol(exe, reference, mode, env, reply):
    with terminal(exe, reference, mode, env=env) as screen:
        first = screen.receive(reply=reply, start=True)
        data = unwrapped(first)
        assert (QUERY in data) == (mode != "off")
        assert (b"\x1bPtmux;" in first) == ("TMUX" in env)
    markers = {
        "kitty": b"\x1b_Ga=t,", "iterm2": b"\x1b]1337;File=", "sixel": b"\x1bPq" if b"\x1bPq" in data else b"\x1bP0;1;0q",
        "blocks": "▀".encode(), "label": b"[image:",
    }
    selected, = (name for name, marker in markers.items() if marker in data)
    return selected, packets(screen.shutdown)


def compare_protocols(red, strict=False):
    cases = [
        ("iterm2", {"TERM_PROGRAM": "iTerm2"}, b""),
        ("iterm2", {"TERM_PROGRAM": "vscode"}, b""),
        ("sixel", {"WT_SESSION": "fixture"}, b""),
        ("sixel", {"TERM": "foot"}, b""),
        ("iterm2", {"TERM_PROGRAM": "iTerm.app"}, DA_SIXEL),
        ("kitty", {"TERM_PROGRAM": "iTerm.app"}, REPLY),
        ("sixel", {"TERM_PROGRAM": "iTerm.app", "ZELLIJ": "fixture"}, DA_SIXEL),
        ("sixel", {"TMUX": "fixture", "TERM_PROGRAM": "iTerm.app"}, DA_SIXEL),
        ("blocks", {"TMUX": "fixture", "TERM_PROGRAM": "iTerm.app"}, b""),
        ("blocks", {"TERM": "screen", "TERM_PROGRAM": "iTerm.app"}, b""),
        ("blocks", {"HERDR_ENV": "1", "GHOSTTY_RESOURCES_DIR": "fixture"}, b""),
        ("label", {}, b""),
        ("label", {"TERM": "xterm-kitty"}, b"", "off"),
    ]
    uncertain = 0
    for expected, env, reply, *override in cases:
        mode = override[0] if override else "auto"
        rust = protocol(red, True, mode, env, reply)
        port = protocol(BINARY, False, mode, env, reply)
        if "TMUX" in env and reply and not strict:
            assert rust == ("sixel", [])
            assert port == ("blocks", []) == protocol(BINARY, False, "halfblocks", env, reply)
            uncertain += 1
        else:
            assert rust == port and port[0] == expected, (mode, env, expected, rust[0], port[0])
    print(f"{len(cases)-uncertain} matching choices and shutdown sequences, {uncertain} unconfirmed tmux fallback.")


def compare_invalid(red):
    document = "top\n![broken](bad.png)\nbottom\n"
    for mode in ("kitty", "iterm2", "sixel"):
        for exe, reference in ((red, True), (BINARY, False)):
            with terminal(exe, reference, mode, document) as screen:
                first = screen.receive(start=True)
                assert b"[image: broken (bad.png) - unsupported image]" in first, mode
                assert not uploads(packets(first))
                assert not SIXEL.search(first) and not ITERM.search(first)
    print("Three invalid image fallbacks showed the error and transmitted no pixels.")


def measure(exe, reference, pixels, answer):
    document = "above\n<img src=photo-128.png width=40 height=80>\nbelow\n"
    with terminal(exe, reference, "halfblocks", document, pixels=pixels) as screen:
        data = screen.receive(reply=answer, start=True)
        assert QUERY in data and CELL_QUERY in data
        assert data.count(b"below") == 1, "Image jumped after first paint"
        preceding = data[:data.index(b"below")]
        positions = re.findall(rb"\x1b\[(\d+);(\d+)H", preceding)
        return int(positions[-1][0])


def compare_cells(red):
    for pixels, reply, row in (
        ((0, 0), b"", 6), ((0, 0), b"\x1b[6;10;8t", 10),
        ((480, 180), b"", 10), ((480, 180), b"\x1b[6;8;20t", 12),
    ):
        assert measure(red, True, pixels, reply) == measure(BINARY, False, pixels, reply) == row
    print("Four cell-size cases matched, including the first draw and ioctl fallback.")


def input_trial(exe, reference, timing):
    answer = {"before": b"i" + REPLY, "during": REPLY + b"i", "after": REPLY}[timing]
    with terminal(exe, reference, "auto") as screen:
        first = screen.receive(reply=answer, start=True)
        if timing == "after":
            screen.step(b"i")
        screen.step(b"dd")
        screen.step(b"\x1b")
        screen.step(b":w!\r")
        saved = screen.path.read_bytes()
        screen.step(b"u")
        screen.step(b":w!\r")
        assert screen.path.read_bytes() == SOURCE.encode()
        if reference and timing != "after" and b"INSERT" not in first:
            assert saved == SOURCE.removeprefix("above\n").encode(), saved
            return False
        assert saved == ("dd" + SOURCE).encode(), saved
    return True


def compare_input(red, strict):
    corrected = 0
    for timing in ("before", "during", "after"):
        observed = input_trial(red, True, timing)
        assert input_trial(BINARY, False, timing)
        corrected += not observed
    print(f"Three startup input trials, {corrected} checked corrections, six saves and six exact undos.")
    if strict and corrected:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true", help="Require identical keys and placements too.")
    parser.add_argument("--only", choices=("probe", "kitty", "raster", "modes"))
    args = parser.parse_args()
    if args.only in (None, "probe"):
        compare_input(args.red.resolve(), args.strict)
        compare_cells(args.red.resolve())
    if args.only in (None, "kitty"):
        compare_kitty(args.red.resolve(), args.strict)
    if args.only in (None, "raster"):
        compare_rasters(args.red.resolve(), args.strict)
    if args.only in (None, "modes"):
        compare_protocols(args.red.resolve(), args.strict)
        compare_invalid(args.red.resolve())
