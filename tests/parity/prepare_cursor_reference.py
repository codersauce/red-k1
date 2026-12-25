"""Prepare isolated Rust cursor comparisons with the pinned dependencies."""

import argparse
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, JOIN, pinned_checkout

TREE = "f60f61b409367bbb8a00cad1e2dab7253dbdaec8"
VISIBLE = "95317fb300f346bed2adc17afe4ff5db4e7d711a"
SPLIT = "c5a0879daf22e4b3c18f811da40ad7f29aa85f8a"
WRAP = "119a2d73e5fb648f51fb914213ff77eeecd8c841"
WRAPPED_TREE = "fae77dfc7106fa659121ed80211fe9f8e0a101cd"


def prepare(source, target, wrapped=False):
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
    if wrapped:
        # The scroll margin check relies on the earlier cursor reveal.
        # Use two context lines because an adjacent comment changed.
        for commit, files in (
            (VISIBLE, ("src/editor.rs",)),
            (SPLIT, ("src/editor.rs", "src/window.rs")),
            (WRAP, ("src/editor.rs", "tests/movement.rs")),
        ):
            patch = git("diff", "--no-color", "--no-ext-diff", "-U2", commit + "^", commit, "--", *files)
            git("apply", "--index", input=patch)
        git("diff", "--exit-code")
        git("diff", "--check", BASE)
        git("diff", "--exit-code", BASE, "--", "Cargo.toml", "Cargo.lock")
        actual = git("write-tree").decode().strip()
        if actual != WRAPPED_TREE:
            raise RuntimeError(f"Expected {WRAPPED_TREE} for the wrapped comparison, got {actual}")
    print(f"Cursor comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path,
                        help="local clone containing 3d23e0d8, and 119a2d73 for --wrapped")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    parser.add_argument("--wrapped", action="store_true", help="Add the cursor and split changes through 119a2d73.")
    args = parser.parse_args()
    prepare(args.source, args.target, args.wrapped)
