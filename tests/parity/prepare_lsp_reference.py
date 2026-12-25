"""Prepare the Rust language-server client comparison without changing the source clone."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, pinned_checkout

HANDSHAKE = "2a3dceae668b8d6273d1b76b5ac1111f76fb84d7"
RESTART = "17a2279de034b843f0b2b6d6def80bd02c028945"
TIMEOUT = "4c391cf558ed862b0ac9ca6bf0ee135ad5e84dc6"
LIMITS = "8afb7a307b29a633782d17abb68a08834c92ac5b"
CLIENT = "src/lsp/client.rs"
TREE = "cdd0a717cba5b76c5ed8005227b57a5209af1df3"


def prepare(source, target):
    git = pinned_checkout(source, target)

    def apply(commit, context=3):
        patch = git("diff", "--no-color", "--no-ext-diff", f"-U{context}", commit + "^", commit, "--", CLIENT)
        git("apply", "--index", input=patch)

    apply(HANDSHAKE)
    # Only end() from the restart patch is needed. The stderr watcher
    # and its manager events require other parts of the newer editor.
    path = target / CLIENT
    before = path.read_bytes()
    if before != git("show", f"{RESTART}^:{CLIENT}"):
        raise RuntimeError("Unexpected input to the server restart change")
    restart = git("show", f"{RESTART}:{CLIENT}")
    first = restart.index(b"    /// Ends the process, also if it doesn't answer.")
    anchor = b"    /// Gives up on every request without a response,"
    method = restart[first:restart.index(anchor, first)]
    if before.count(anchor) != 1:
        raise RuntimeError("Missing or ambiguous client method")
    path.write_bytes(before.replace(anchor, method + anchor))
    git("add", "--", CLIENT)

    apply(TIMEOUT)
    apply(LIMITS, context=1)
    git("diff", "--exit-code")
    git("diff", "--check", BASE)
    if git("diff", "--name-only", BASE).splitlines() != [CLIENT.encode()]:
        raise RuntimeError("The comparison must change only the client")
    actual = git("write-tree").decode().strip()
    if actual != TREE:
        raise RuntimeError(f"Expected {TREE}, got {actual}")
    print(f"Client comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Rust Red clone containing 8afb7a30")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    args = parser.parse_args()
    prepare(args.source, args.target)
