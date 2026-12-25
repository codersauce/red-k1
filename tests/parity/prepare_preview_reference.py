"""Prepare only the Rust picker and Markdown path checks on the locked base."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, pinned_checkout

CHANGE = "61a8e0b5108a30ae9fd3c14fa4b2c0a3cb29c937"
TREE = "c7703702b9020d11475544e2c4da3fa412b0f221"


def prepare(source, target):
    git = pinned_checkout(source, target)

    def delta(*paths):
        return git("diff", "--no-ext-diff", "--no-color", CHANGE + "^", CHANGE, "--", *paths)

    git("apply", "--index", input=delta("src/local_paths.rs", "src/ui/picker.rs"))
    entry = target / "src/lib.rs"
    entry.write_text(entry.read_text().replace("pub mod logger;", "mod local_paths;\npub mod logger;"))
    git("add", "--", "src/lib.rs")
    # The earlier image parser names the same local path variant Local.
    patch = delta("src/editor/markdown_images.rs").replace(b"ImageSource::File", b"ImageSource::Local")
    git("apply", "--index", "-C1", input=patch)
    git("diff", "--check", BASE)
    git("diff", "--exit-code", BASE, "--", "Cargo.lock", "Cargo.toml")
    git("diff", "--exit-code")
    actual = git("write-tree").decode().strip()
    if actual != TREE:
        raise RuntimeError(f"Unexpected comparison tree {actual}, expected {TREE}")
    print(f"Preview comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Red clone containing 61a8e0b5")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    args = parser.parse_args()
    prepare(args.source, args.target)
