"""Prepare only the line-ending corrections for the Rust cursor comparison."""

import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, JOIN, pinned_checkout

TREE = "f60f61b409367bbb8a00cad1e2dab7253dbdaec8"


def prepare(source, target):
    git = pinned_checkout(source, target)

    def delta(path):
        return git("diff", "--no-color", "--no-ext-diff", "-U3", JOIN + "^", JOIN, "--", path)

    # The same upstream commit changes Visual Block and plugin APIs
    # that need a later Vimlet. Keep the pinned dependency graph.
    header, *hunks = re.split(rb"(?m)(?=^@@ -)", delta("src/editor.rs"))
    selected = [h for h in hunks if re.search(rb"(?m)^\+.*(trim_line_ending|line_text_len)", h)]
    if len(selected) != 36:
        raise RuntimeError(f"Expected 36 line-ending hunks in editor.rs, got {len(selected)}")
    git("apply", "--index", input=delta("src/buffer.rs") + header + b"".join(selected))
    git("diff", "--exit-code")
    git("diff", "--check", BASE)
    git("diff", "--exit-code", BASE, "--", "Cargo.toml", "Cargo.lock")
    actual = git("write-tree").decode().strip()
    if actual != TREE:
        raise RuntimeError(f"Expected {TREE} for the line-ending comparison, got {actual}")
    print(f"Cursor comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Rust Red clone containing 3d23e0d8")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    args = parser.parse_args()
    prepare(args.source, args.target)
