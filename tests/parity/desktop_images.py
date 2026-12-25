"""Compare Revide's pre-render scene with the K1 desktop's image rectangles."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SMALL = "alpha\n![icon](16.png)\nbeta\n"
LARGE = "intro\n\n![two](128.png)\nend\n" + "normal\n" * 35
BOX = "top\n<img src=128.png width=500 height=240>\nnext\n"
DUET = "top\n![one](16.png)\nmiddle\n![two](32.png)\nend\n"
RESIZES = [[28, 11], [80, 25], [52, 20], [60, 18]]
ESC = "<Esc>"
ENTER = "<Enter>"


def examples():
    for mode in ("auto", "kitty", "sixel", "iterm2", "halfblocks", "off"):
        yield mode, SMALL, ["j", "j", "k", "g", "g"], mode
    yield "table", DUET, ["j", "V", ESC, "j", "j", "k", "G", "g", "g"], "auto"
    yield "crop", LARGE, ["2", "j", "j", "k", "<C-d>", "<C-u>", "G", "g", "g"], "auto"
    yield "resize", BOX, RESIZES, "auto"
    yield "popup", BOX, [*":help", ENTER, "q", "j", "k"], "auto"
    yield "resized popup", BOX, [*":help", ENTER, *RESIZES, "q", *RESIZES], "auto"
    yield "percent", BOX.replace("500", "50%"), ["j", *RESIZES, "j", "k"], "auto"
    yield "wide", BOX.replace("500", "925").replace("240", "40"), [*RESIZES, "j", "k"], "auto"
    yield "broken", SMALL.replace("16.png", "bad.png"), ["j", "k"], "auto"
    yield "fenced", "top\n```\n" + SMALL + "```\n", ["j", "j", "j", "k"], "auto"
    yield "edit", SMALL, ["j", "f", "1", "r", "3", "k", "u", "g", "g"], "auto"
    yield "scroll", LARGE, ["j", "j", "V", ESC, "j", "j", "k", "k", "g", "g"], "auto"
    yield "command", BOX, [":", "s", "e", "t", " ", "w", "r", ESC, "j", "k"], "auto"
    yield "small-rows", DUET, [[21, 10], "j", "j", "k", [60, 18], "G", "g", "g"], "auto"
    yield "source-wrap", BOX, [[27, 16], "j", "l", "$", "k", "j", "0", "j", "k"], "auto"
    yield "few-pixels", SMALL.replace("16.png", "32.png"), [[51, 13], "j", "i", ESC, "j", "k", [22, 11]], "auto"
    yield "split", BOX, [*":vsplit", ENTER, "<C-w>", "l", "g", "g"], "auto"
    yield "stack", SMALL, [*":split", ENTER, "<C-w>", "j", "g", "g"], "auto"
    yield "finder", BOX, [":", "h", "e", "l", "p", " ", "s", ENTER, "q"], "auto"
    yield "duet-popup", DUET, [*":help", ENTER, "q", "j", "k"], "auto"
    yield "search", LARGE, ["/", "o", "r", "d", ENTER, "n", "N", ESC, "g", "g"], "auto"
    yield "scroll-count", LARGE, ["G", "g", "g", "2", "5", "j", "k", "g", "g"], "auto"
    yield "reveal", BOX, ["j", "i", ESC, "V", ESC, "k"], "auto"


def event(key):
    if isinstance(key, list):
        return key
    modifiers = []
    if key.startswith("<C-"):
        modifiers = ["control"]
        key = key[3:-1]
    code = {"character": key} if len(key) == 1 else {ESC: "escape", ENTER: "enter"}[key]
    return {"kind": "key", "code": code, "modifiers": modifiers}


def prepare(home):
    for width in (16, 32, 36, 128):
        n = 32 if width == 36 else width
        data = (ROOT / f"packaging/icons/red-k1-{n}.png").read_bytes()
        (home / f"{width}.png").write_bytes(data)
    (home / "bad.png").write_bytes(b"not an image")
    cases = []
    for i, (name, text, steps, mode) in enumerate(examples()):
        path = home / f"example-{i}.md"
        path.write_text(text)
        cases.append(dict(name=name, file=str(path), initial=text, mode=mode,
                          steps=steps, events=list(map(event, steps))))
    return cases


def geometry(piece):
    x, y, width, height = piece["pixels"]
    cols, rows = piece["raster"]
    return [x / cols, y / rows, (x + width) / cols, (y + height) / rows]


def equal(left, right):
    if len(left) != len(right):
        return False
    for source, native in zip(left, right):
        if any(source[key] != native[key] for key in ("area", "size", "digest")):
            return False
        if any(abs(x - y) > 1e-7 for x, y in zip(source["uv"], geometry(native), strict=True)):
            return False
    return True


def check_split(name, reference, pieces):
    # One source can have a different visible extent in each pane.
    if name == "split":
        merged, areas = [4, 1, 25, 12], [[4, 1, 25, 6], [34, 1, 26, 6]]
        heights = [1, 1]
    else:
        merged, areas = [4, 1, 16, 13], [[4, 1, 16, 6], [4, 9, 16, 7]]
        heights = [6 / 8, 7 / 8]
    assert [image["area"] for image in reference] == [merged]
    assert reference[0]["uv"] == [0, 0, 1, 1]
    assert [image["area"] for image in pieces] == areas
    for piece, height in zip(pieces, heights, strict=True):
        assert piece["digest"] == reference[0]["digest"]
        assert piece["size"] == reference[0]["size"]
        assert geometry(piece) == [0, 0, 1, height]


def check_crop(name, step, original, pieces):
    # One hidden row of a twelve-row box. The smaller fixture also
    # clips one row at the bottom of its nine-row image.
    if name == "few-pixels" and step == 7:
        side, old, new = 32, [0, 3, 32, 21], [0, 3, 32, 25]
    elif step in {"popup": (8,), "percent": (1, 3, 4, 5, 7), "command": (9,),
                   "reveal": range(1, 6)}.get(name, ()):
        side, old, new = 128, [0, 10, 128, 110], [0, 10, 128, 118]
    else:
        return False
    [piece] = pieces
    assert piece["pixels"] == new and piece["raster"] == [side, side]
    # Compare every other field unchanged, including the original UVs.
    return equal(original, [dict(piece, pixels=old)])


def compare(oracle, home, strict):
    cases = prepare(home)
    inputs = json.dumps(cases)
    path = home / "cases.json"
    path.write_text(inputs)
    env = dict(HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
               XDG_CACHE_HOME=str(home / "cache"), XDG_DATA_HOME=str(home / "data"),
               XDG_STATE_HOME=str(home / "state"), PATH="/usr/bin:/bin")
    reference = subprocess.run([oracle], env=env, cwd=home, input=inputs, stdout=subprocess.PIPE,
                               text=True, check=True, timeout=60)
    rust = json.loads(reference.stdout)
    port = subprocess.run([ROOT / "tools/k1", "test", ".", "--show-output", "--", "native-scene-replay"],
                          cwd=ROOT, env=dict(os.environ, RED_K1_IMAGE_CASES=str(path)),
                          stdout=subprocess.PIPE, text=True, check=True, timeout=240)
    records = [json.loads(line.split("PICTURES ", 1)[1])
               for line in port.stdout.splitlines() if "PICTURES " in line]
    offset = failed = count = corrected = crops = 0
    for case, frames in zip(cases, rust, strict=True):
        assert len(frames) == len(case["steps"]) + 1
        assert Path(case["file"]).read_text() == case["initial"]
        actual = records[offset:offset + len(frames)]
        offset += len(frames)
        for step, (left, right) in enumerate(zip(frames, actual, strict=True)):
            count += len(left)
            if not equal(left, right):
                split = case["name"] == "split" and 8 <= step <= 12
                stack = case["name"] == "stack" and 7 <= step <= 11
                if not strict and (split or stack):
                    check_split(case["name"], left, right)
                    corrected += 1
                    continue
                if not strict and check_crop(case["name"], step, left, right):
                    crops += 1
                    continue
                failed += 1
                print(case["name"], step, left, right)
    assert len(records) == offset and count > 0
    print(f"{offset-failed-corrected-crops}/{offset} native frames, {corrected} checked splits, {crops} checked crops, "
          f"{count} Rust pieces across {len(cases)} histories.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path, help="Red example built from tools/native_images.rs")
    parser.add_argument("--strict", action="store_true", help="Require identical split placements and image crops")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-desktop-images-") as name:
        compare(args.oracle.resolve(), Path(name).resolve(), args.strict)
