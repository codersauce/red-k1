"""Run both geometry implementations on the same logical cells and compare triangles."""

import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
# Left, top, right, bottom and physical pixels per point. Include a
# collapsed cell, odd pixel sizes, fractional edges and either side of zero.
CELLS = [
    (0, 0, 1, 1, 1), (0, 0, 3, 7, 1), (0, 0, 5, 11, 1),
    (0, 0, 7, 15, 1), (1, 4, 9, 20, 1), (6, 6, 15, 23, 1),
    (0.25, 0.5, 9.75, 21.5, 1.25), (10.5, 6, 21, 29, 1.5),
    (21, 6, 31.5, 29, 1.5), (31.5, 6, 42, 29, 1.5),
    (0, 0, 12, 23, 2), (6.25, 7.125, 15.875, 29.75, 2),
    (6, 6, 45.5, 84, 2), (5.25, 5, 19.75, 32, 3),
    (-4.5, -2.5, 8.5, 21.25, 1.25), (0, 0, 0.1, 12, 1),
]
SYMBOLS = [chr(n) for n in (*range(0x2500, 0x25A0), *range(0xE0B0, 0xE0B4))]
CONTROLS = ["", "x", "á", "波", "┼️", "▌x", "🟥", "\ue0b4"]
GLYPHS = SYMBOLS + CONTROLS

# Revide's production module imports egui through eframe. Re-export the
# same locked egui types without building a second native window.
RUST = """
extern crate self as eframe;
pub extern crate egui;
mod box_drawing;
use egui::{pos2, Rect, Mesh, Color32};
use std::io::Write;

fn main() {
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    for [x,y,right,bottom,scale] in CELLS {
        let rect = Rect::from_min_max(pos2(x,y), pos2(right,bottom));
        for glyph in GLYPHS {
            let mut mesh = Mesh::default();
            let drawn = box_drawing::draw(&mut mesh, glyph, rect, scale, Color32::from_rgb(221,88,41));
            let mut color = 0xdd5829;
            if let Some(first) = mesh.vertices.first() {
                let [r,g,b,a] = first.color.to_array();
                let over = |n:u8, base:u32| u32::from(n) + (base * (255 - u32::from(a)) + 127) / 255;
                color = over(r,21) << 16 | over(g,32) << 8 | over(b,45);
            }
            write!(out, "{} {}", u8::from(drawn), color).unwrap();
            for &index in &mesh.indices {
                let p = mesh.vertices[index as usize].pos;
                write!(out, " {} {}", p.x.to_bits(), p.y.to_bits()).unwrap();
            }
            writeln!(out).unwrap();
        }
    }
}
"""

K1 = """
fn main(): i32 {
  let mesh = boxes/mesh.0
  for cell in CELLS: span[array[f32, 5]] {
    let bounds = boxes/bounds.{ left = cell.[0], top = cell.[1], right = cell.[2], bottom = cell.[3] }
    for glyph in GLYPHS: span[string] {
      let drawn = mesh.draw(glyph, bounds, cell.[4])
      let line = string-builder/new()
      line.write(if drawn "1 " else "0 ")
      line.write("${mesh.color(0xdd5829, 0x15202d)}")
      for point in mesh.vertices {
        line.write(" ${bitcast[f32, u32](point.x)} ${bitcast[f32, u32](point.y)}")
      }
      println(line.build())
    }
  }
  0
}
"""


def code(template):
    cells = json.dumps([[float(n) for n in cell] for cell in CELLS])
    return template.replace("CELLS", cells).replace("GLYPHS", json.dumps(GLYPHS, ensure_ascii=False))


def packages(lock):
    return {(s["name"], s["version"], s.get("source"), s.get("checksum"))
            for s in tomllib.loads(lock)["package"] if s.get("source")}


def build_reference(source, work):
    crate = work / "src"
    crate.mkdir()
    module = source / "crates/revide/src/grid/box_drawing.rs"
    (crate / "box_drawing.rs").write_bytes(module.read_bytes())
    (crate / "main.rs").write_text(code(RUST))
    lock = (source / "Cargo.lock").read_text()
    (work / "Cargo.lock").write_text(lock)
    version, = {v for name, v, _, _ in packages(lock) if name == "egui"}
    (work / "Cargo.toml").write_text(
        '[package]\nname = "red-box-trial"\nedition = "2021"\nversion = "0.0.0"\n'
        f'[dependencies]\negui = {{ version = "={version}", default-features = false }}\n'
    )
    subprocess.run(["cargo", "build", "--offline", "--quiet", "--target-dir", work / "target"], cwd=work, check=True)
    dependencies = packages((work / "Cargo.lock").read_text())
    assert dependencies <= packages(lock), "The drawing comparison drifted from Red's locked crates"
    return subprocess.check_output([work / "target/debug/red-box-trial"], cwd=work).splitlines()


def build_port(work, optimize):
    sample = work / "native-boxes.k1"
    sample.write_text((ROOT / "desktop/box-drawing.k1").read_text() + code(K1))
    args = [ROOT / "tools/k1", "run", sample]
    if optimize:
        args.append("--optimize")
    return subprocess.check_output(args, cwd=work).splitlines()


def decode(line):
    drawn, color, *xy = map(int, line.split())
    assert len(xy) % 6 == 0
    values = struct.unpack(f"<{len(xy)}f", struct.pack(f"<{len(xy)}I", *xy))
    assert all(map(math.isfinite, values)), "Non-finite coordinate"
    points = list(zip(values[::2], values[1::2], strict=True))
    return drawn, color, points


def delta(x, y):
    return max(abs(x[0] - y[0]), abs(x[1] - y[1]))


def compare(reference, port):
    matched = triangles = 0
    worst = 0
    assert len(reference) == len(port) == len(GLYPHS) * len(CELLS), (len(reference), len(port))
    for i, (before, after) in enumerate(zip(reference, port, strict=True)):
        cell, index = divmod(i, len(GLYPHS))
        expected, fg, left = decode(before)
        actual, ink, right = decode(after)
        ok = expected == actual == (index < len(SYMBOLS)) and fg == ink and len(left) == len(right)
        if ok:
            triangles += len(left) // 3
            for j in range(0, len(left), 3):
                # K1 uses one winding direction for native nonzero-fill paths.
                a, b, c = left[j:j + 3]
                d, e, f = right[j:j + 3]
                distance = max(delta(a, d), min(max(delta(b, e), delta(c, f)), max(delta(b, f), delta(c, e))))
                worst = max(worst, distance)
                if distance > 0.0001:
                    ok = False
                    break
        if ok:
            matched += 1
        elif i - matched < 10:
            print(f"FAIL {GLYPHS[index]!r} {CELLS[cell]} ref {fg:x} {left[:3]} K1 {ink:x} {right[:3]}")
    print(f"{matched}/{len(port)} drawing checks, {triangles} triangles, maximum difference {worst:g} pt")
    return matched == len(port)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--optimize", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="rk-box-") as folder:
        work = Path(folder)
        if not compare(build_reference(args.source.resolve(), work), build_port(work, args.optimize)):
            raise SystemExit(1)
