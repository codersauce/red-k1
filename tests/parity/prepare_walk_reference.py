"""Build inputs for the isolated Rust workspace walk and search checks."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, pinned_checkout
from prepare_preview_reference import CHANGE

TREE = "1ffcdaa76d66748af4568eb93f37ac40b53f49da"


def prepare(source, target):
    git = pinned_checkout(source, target)
    # workspace_paths.rs also needs the earlier handling of walk errors
    # from 9521de7c. Take its complete change since the comparison base.
    paths = git("diff", "--no-color", "--no-ext-diff", BASE, CHANGE, "--", "src/workspace_paths.rs")
    walk = git("diff", "--no-color", "--no-ext-diff", CHANGE + "^", CHANGE, "--",
               "src/local_paths.rs", "src/local_walk.rs", "src/lib.rs", "src/utils.rs",
               "crates/red-workspace-search/src", "src/editor/workspace_search.rs",
               "src/buffer/directory.rs", "src/inline_context.rs")
    git("apply", "--index", "-C1", input=paths + walk)
    git("diff", "--check", BASE)
    git("diff", "--exit-code")
    git("diff", "--exit-code", BASE, "--", "Cargo.toml", "Cargo.lock")
    git("diff", "--exit-code", CHANGE, "--", "src/workspace_paths.rs", "crates/red-workspace-search")
    actual = git("write-tree").decode().strip()
    if actual != TREE:
        raise RuntimeError(f"Unexpected comparison tree {actual}, expected {TREE}")
    print(f"Workspace comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Red clone containing 61a8e0b5")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    args = parser.parse_args()
    prepare(args.source, args.target)
