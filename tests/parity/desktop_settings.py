"""Compare effective native settings and diagnostics without opening a window."""

import argparse
from pathlib import Path
import difflib
import os
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
if sys.platform == "darwin":
    BINARY = ROOT / "bin/Red K1.app/Contents/MacOS/red-k1-desktop"
elif sys.platform == "win32":
    BINARY = ROOT / "bin/red-k1-desktop.exe"
else:
    BINARY = ROOT / "bin/red-k1-desktop"

CASES = {}


def add(name, *, shared="", local="", args=(), check=True):
    CASES[name] = shared, local, args, check


add("defaults")
add("terminal-only", shared="tabstop=5\n[agent]\nenabled=false")
add("font", args=("--font", "JetBrains Mono", "--font-weight=515", "--font-size", "12.25"))
add("empty-family", args=("--font=",))
add("layers", local='font="Mono"\nfont_size=14.5\nmotion=false\n[cursor]\ntrail_size=0.7',
    shared="[revide]\nfont_size=16\n[revide.cursor]\nsmooth_blink=true",
    args=("-c", "revide.font_weight=500", "--font-size", "20.5", "-c", "revide.font_size=11"))
add("override-font", shared='[revide]\nfont="first"\nfont_size=18.5',
    args=("-c", 'revide.font="middle"', "-c", 'revide.font="last"'))
add("motion", local="motion=true\noption_as_alt=false", args=("--no-motion",))
add("home", local='default_directory="~/code/水"\nremember_workspaces=false\nbox_drawing=false')
add("cursor", local="[cursor]\ncell_color_fallback=true\nanimate_in_insert_mode=false\n"
                    "animate_command_line=false\nantialiasing=false\nunfocused_outline_width=0.33")
add("one-effect", shared='[revide.cursor]\nvfx_mode="sonicboom"')
add("clear-effects", local='cursor.vfx_mode=["ripple","railgun"]', args=("--cursor-effect", "none"))
add("effect-order", local='cursor.vfx_mode=["pixiedust","torpedo","pixiedust","none",""]')
add("replace-effects", local='cursor.vfx_mode="torpedo"',
    shared='[revide.cursor]\nvfx_mode=["sonicboom","wireframe","pixiedust"]')
add("multiple-flags", local='cursor.vfx_mode="torpedo"',
    args=("--cursor-effect", "ripple,none,ripple", "--cursor-effect=railgun,wireframe", "--no-motion"))
add("dotted-config", args=("-c", "revide.cursor.vfx_mode=ripple", "-c", "revide.cursor.trail_size=0.5"))
add("override-range", local="font_weight=0\nfont_size=90", args=("--font-weight", "500", "--font-size", "17"))
add("invalid-shared", shared='[revide]\nfont_size="small"')
add("bad-theme", shared='theme="missing.json"')
add("bad-key", args=("-c", "foo=1"))
add("both-modes", args=("--check-config",), check=False)
for mode in ("auto", "download", "notify", "off", "never"):
    add(f"updates-{mode}", local=f'updates="{mode}"')

add("escaped", local=r'font="A\\B"')
add("quoted", args=("--font", 'Code "Book"'))
add("fraction", args=("--font-size", "14.3"))
if os.name != "nt":
    add("linked", local='font="linked"\nfont_size=18.5')
add("empty-mode", local='cursor.vfx_mode=""')
add("effect-under-reset", local='cursor.vfx_mode=["railgun"]', shared='[revide.cursor]\nvfx_mode=[]')
add("override-malformed", local='font_size="large"', args=("--font-size=18",))
add("whitespace", args=("--font", " Long Name "))
add("invalid-shared-file", shared="[revide\nfont_size=15")
add("unfinished-header", shared="scrolloff=2\n  [revide.cursor  # missing bracket")
add("double-bracket", shared="[[plugin]")
add("trailing-header", shared="[revide.cursor ] ]")
add("plus-size", args=("--font-size", "+12"))
add("negative-exponent", args=("--font-size", "1e-500"))
add("missing-effect", args=("--cursor-effect",), check=False)
add("effect-typo", args=("--cursor-effect", "rippl"), check=False)
add("effect-mixed", args=("--cursor-effect", "ripple,invalid"), check=False)
add("weight-elided", args=("--font-weight=-1",), check=False)
add("large-number", args=("--font-size", "1e400"), check=False)
add("type-size", local='font_size="10"')
add("weight-real", local="font_weight=400.0")
add("file-name", args=("fn.rs",))
add("name-first", args=("buffer.rs", "--font-size=14"))
add("workspace", args=("--root", "untouched"))
add("config-space", args=("-c", "revide.font=Code Mono"))
add("directory-alias", shared='[revide]\ndefault_directory="~/src"\nfont_weight=460',
    local='font_weight=600\n[cursor]\nvfx_mode="torpedo"\nshort_animation_length=0.09')
add("literal-star", local="cursor.vfx_mode=1")
add("both-invalid", local='bogus=7\nfont_size="abc"')
add("weight-exponent", args=("--font-weight", "1e3"))
add("config-override-font", args=("-c", "revide.font_size=17", "-c", "revide.font=Code"))

LIMITS = {
    "font_weight": (1, 1000),
    "font_size": (8, 64),
    "padding": (0, 48),
    "cursor.animation_length": (0, 5),
    "cursor.short_animation_length": (0, 5),
    "cursor.trail_size": (0, 1),
    "cursor.unfocused_outline_width": (0, 1),
    "cursor.vfx_opacity": (0, 255),
    "cursor.vfx_particle_lifetime": (0, 10),
    "cursor.vfx_particle_highlight_lifetime": (0, 10),
    "cursor.vfx_particle_density": (0, 100),
    "cursor.vfx_particle_speed": (0, 1000),
    "cursor.vfx_particle_phase": (-100, 100),
    "cursor.vfx_particle_curl": (-100, 100),
}
for key, (lo, hi) in LIMITS.items():
    for value in (lo - 1, lo, hi, hi + 1):
        add(f"{key}-{value}", local=f"{key}={value}")

for key, snippet in {
    "wrong-weight": "font_weight=420.0", "large-weight": "font_weight=65536",
    "bad-padding": "padding=true", "bad-font": "font=23", "bad-motion": "motion=1",
    "bad-folder": "default_directory=false", "bad-type": "cursor=2", "bad-updates": "updates=1",
    "bad-cursor": "cursor.trail_size='big'", "bad-effect": "cursor.vfx_mode='not-real'",
    "bad-list": "cursor.vfx_mode=['ripple',2]", "unknown": "bogus=false",
    "unknown-cursor": "cursor.bogus=true", "wrapped-table": "[revide]\nfont_size=11",
    "not-a-number": "font_size=nan", "infinite": "cursor.animation_length=inf",
}.items():
    add(key, local=snippet)
for key, flags in {
    "weight": ["--font-weight", "0"], "size": ["--font-size", "70"],
    "not-numeric": ["--font-size=oops"], "noninteger": ["--font-weight=x"],
    "large": ["--font-weight=66777"], "effect": ["--cursor-effect", "invalid"],
    "repeated": ["--font-size=10", "--font-size", "15"], "missing": ["--font-size"],
    "duplicate": ["--no-motion", "--no-motion"], "negative": ["--font-size", "-3"],
}.items():
    add("flag-" + key, args=flags, check=False)


def invoke(binary, ref, root, name, flag):
    shared, local, args, _ = CASES[name]
    directory = root / ("config/red" if ref else "config/red-k1")
    directory.mkdir(parents=True)
    for filename, text in (("config.toml", shared), ("revide.toml", local)):
        if text:
            if name == "linked" and filename == "revide.toml":
                (root / "source.toml").write_text(text + "\n")
                (directory / filename).symlink_to(root / "source.toml")
            else:
                (directory / filename).write_text(text + "\n")
    originals = {p: p.read_bytes() for p in directory.iterdir()}
    env = dict(HOME=str(root), XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"),
               XDG_DATA_HOME=str(root / "data"), XDG_CACHE_HOME=str(root / "cache"), PATH="/usr/bin:/bin")
    if os.name == "nt":
        env.update(SystemRoot=os.environ["SystemRoot"], USERPROFILE=str(root))
    run = subprocess.run([binary, flag, *args], cwd=root, env=env, text=True,
                         capture_output=True, timeout=8)
    assert all(p.read_bytes() == before for p, before in originals.items())
    assert set(directory.iterdir()) - originals.keys() <= {directory / "red.log"}
    if flag == "--print-config" and "--check-config" not in args and run.returncode == 0:
        assert not (directory / "red.log").exists()
        tomllib.loads(run.stdout)
    # The two programs have distinct names and isolated settings roots.
    stderr = run.stderr.replace(str(directory), "<config>")
    stderr = stderr.replace("Usage: red-k1-desktop ", "Usage: revide ")
    return run.returncode, run.stdout, stderr


def compare(red, k1, names):
    failed = total = 0
    for name in names:
        flags = ("--print-config", "--check-config") if CASES[name][3] else ("--print-config",)
        for flag in flags:
            with tempfile.TemporaryDirectory(dir="/tmp" if os.name != "nt" else None) as tmp:
                root = Path(tmp).resolve()
                left = invoke(red, True, root / "rust", name, flag)
                right = invoke(k1, False, root / "port", name, flag)
            total += 1
            if left == right:
                continue
            failed += 1
            print(f"FAIL {name} {flag} (Revide {left[0]}, K1 {right[0]})")
            for stream in (1, 2):
                if left[stream] != right[stream]:
                    lines = difflib.unified_diff(left[stream].splitlines(True), right[stream].splitlines(True), n=0)
                    print("".join(lines)[:320])
    print(f"{total - failed}/{total} desktop settings checks matched in {len(names)} cases.")
    return not failed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revide", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--k1", type=Path, default=BINARY)
    args = parser.parse_args()
    if not compare(args.revide.resolve(), args.k1.resolve(), args.cases or CASES):
        raise SystemExit(1)
