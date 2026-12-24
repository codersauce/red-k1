"""Compare Explore's sidebar, source overlays and trail, including all colors."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explore import SOURCE, NOTE
from git_dashboard import settle
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

FILES = Path(__file__).resolve().parents[2] / "runtime/themes"
SMALL = "fn main() {\n    foo();\n    foo();\n}\nfn foo() { }\n"
NESTED = """fn foo(a: i32) {
  let x = bar(1 + a);
  println!("{}",x);
  unknown(a);
  fn nested() { let x = 2; }
}
fn bar(j: i32) -> i32 { j }
"""
CASES = {
    "plain": ("memo.txt", "alpha beta\ngamma\n", [" ee", "j", " ed", " eq"]),
    "trim-tabs": ("indent.rs", "fn main() {\n\tprintln!(\"x\");\n\tconsume();\n}\n", [" es", "j", " ej", " eq"]),
    "comment": ("main.rs", "/// doc\nfn first() {\n    let n = 1;\n}\n\nfn main() { first(); }\n",
                [" ee", "j3l", " ef", " es", " eq"]),
    "macro": ("main.rs", "fn main() {\n  println!(\"hello\");\n  std::fs::read_to_string(filename);\n  other!();\n}\n",
              [" es", "2j12l", " ef", " eq"]),
    "small": ("main.rs", SMALL, [" es", (5, 4), (90, 16), (100, 9), (76, 17), (36, 15), (101, 27), " eq"]),
    "wrapped": ("main.rs", "fn main() {\n    let a = " + "bar(6) + " * 15 + "foo();\n}\nfn foo() { }\n",
                [" ee", "j", " es", (47, 12), "gj", "gl", (90, 17), " eq"]),
    "stray": ("f.rs", "fn main() { let x = 0; }\n", [" ej", " ek", " eq", " er", " ej", " ee", " eq"]),
    "blank-lines": ("f.rs", "fn run() {\n\n   \n    foo();\n\n}\nfn foo() {}\n", [" es", "3j4l", " ef", " ek", " eq"]),
    "incomplete": ("main.rs", "fn main() {\n    // start\n    helper(1);", [" es", "G", " eb", " eq"]),
    "cursor-column": ("f.rs", "fn first() { foo(); }\nfn foo() { first(); }\n", [" ee", "3l", " ef", " ej", " eq"]),
    "trail": ("main.rs", SOURCE, [" ee", "7j15l", " ef", " ej", " ek", " ed", " eb", " en", " eq"]),
    "outline": ("guide.md", NOTE, [" ee", "2j", "3j", "G", " eq"]),
    "nested": ("nested.rs", NESTED, [" es", "j", "3j", "kk", " es", " eq"]),
    "tabs": ("main.rs", SMALL.replace("    ", "\t"), [" es", "jl", " ef", " es", " eq"]),
    "multiline": ("main.rs", SMALL.replace("foo();", "foo(\n        other()\n    );"), [" es", "j", "jj", " eq"]),
    "blank": ("empty.rs", "", [" ee", " es", " eq"]),
    "narrow": ("main.rs", SMALL, [" ee", (68, 18), (36, 12), "j4l", " es", (112, 25), " eq"]),
    "helix": ("main.rs", SMALL, [" os", "j4l", " of", " oj", " ok", " od", " ob", " on", " oq"]),
}
STEPS = [" ee", "j4l", " ef", " es", " ed"]
THEMES = ["theme/" + path.stem for path in sorted(FILES.glob("*.json"))]
for name in THEMES:
    CASES[name] = ("main.rs", SMALL, STEPS)


def run(exe, reference, name):
    file, source, steps = CASES[name]
    opts = ["key_hints.enabled=false", "formatting.on_save=false"]
    if name == "helix":
        opts.append("editing_model=helix")
    if name in THEMES:
        opts.append(f'theme="{name.removeprefix("theme/")}.json"')
    with first_launch(exe, reference, name=file, content=source, options=opts) as (ed, cfg):
        ed.send("q", frame=False)
        ed.sees("NOR")
        frames = []
        for key in steps:
            if isinstance(key, tuple):
                resize_grid(ed, *key)
            else:
                ed.send(key, frame=False)
                if key in (" ee", " os"):
                    ed.sees("Explore")
                if key in (" eq", " oq"):
                    ed.sees("Code explore off.")
            settle(ed, .13)
            assert "[+]" not in ed.screen, (name, key)
            frames.append((*grid(ed), styled_cells(ed)))
        return frames


def compare(red, names):
    failed = total = 0
    for name in names:
        original = run(red, True, name)
        actual = run(BINARY, False, name)
        for key, old, new in zip(CASES[name][2], original, actual, strict=True):
            total += 1
            if why := difference(old, new):
                print(f"{name} {key!r} {why}", flush=True)
                failed += 1
    print(f"{total-failed}/{total} styled Explore screens and cursors across {len(names)} cases.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", action="store_true", help="exercise all bundled themes")
    args = parser.parse_args()
    focused = [name for name in CASES if name not in THEMES]
    compare(args.red.resolve(), args.cases or (THEMES if args.themes else focused))
