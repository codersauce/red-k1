"""Prepare the isolated Vim Insert comparison from a local Rust Red clone."""

import argparse
from pathlib import Path
import re
import subprocess

BASE = "80d78e105c2412f0e28e207764455e62c98f24f0"
JOIN = "3d23e0d852a6859823ead110951f084b4c7bf5bf"
REGISTERS = "0479d2da87d19033b1a8225046432ae74315c951"
KEYS = "e377d27e2185ad91443a099c45ab6e2e5c562bc5"
ARROWS = "a84185303649cf6cde4c5dec94bf90ee68fa2f4e"
SUGGESTIONS = "b6baa4b75f53fa90947f4a7a1bdc30d4e329d118"
LINE_ENDINGS = "014e2811c7591f2aff7329597d815b2707f27fe0"
PUTS = "4f83339081b69719cd04a04c08087f55ff052ca1"
ESCAPE = "0021e85f35f360334fed5e4f713ae0b8260dd7a5"
ESCAPE_TREE = "a36bff8e3bf5059f945dbd5810c517f5bd7581ce"
TREE = "08127d7ee3a276f387bab2e6e4262cfe42c98071"
SUGGESTIONS_TREE = "6cc004b5b146289e9da8b767fa7607d932ca4f92"
LINE_ENDINGS_TREE = "01a155d6699fba780f43b4089046caab1215fd56"
JOIN_TREE = "735c8420a402cea3e3e8e352cedc63cebd024735"
PUT_TREE = "8b73851dfa3820d7f0042a236fc983e5676c5784"


def pinned_checkout(source, target):
    # Never check out or apply patches in the source or an existing path.
    source = source.resolve(strict=True)
    target = target.absolute()
    target.mkdir(mode=0o700)
    subprocess.run(["git", "clone", "--quiet", "--local", "--no-hardlinks", "--no-checkout",
                    "--", source, target], check=True)

    def git(*args, **options):
        return subprocess.check_output(["git", *args], cwd=target, **options)

    git("checkout", "--quiet", "--detach", BASE)
    print(target.resolve(), git("rev-parse", "HEAD").decode().strip())

    return git


def prepare(source, target, after_suggestions=False, line_endings=False,
            block_joins=False, puts=False, escape_counts=False):
    block_joins = block_joins or puts
    if escape_counts and block_joins:
        raise ValueError("The Escape comparison starts at --line-endings without --block-joins or --puts")
    line_endings = line_endings or block_joins or escape_counts
    git = pinned_checkout(source, target)

    def apply(start, end, *paths, conflict=None):
        patch = git("diff", "--no-color", "--no-ext-diff", start, end, "--", *paths)
        try:
            git("apply", "--3way", input=patch, stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as error:
            pending = git("diff", "--name-only", "--diff-filter=U").decode().splitlines()
            if not conflict or pending != [conflict]:
                raise RuntimeError(error.stderr.decode()) from error
            path = target / conflict
            left, both = path.read_text().split("<<<<<<< ours\n")
            _, right = both.split("=======\n")
            incoming, tail = right.split(">>>>>>> theirs\n")
            if conflict == "src/editor.rs":
                # Keep just the new line-ending helpers. The pinned source
                # has no users of the adjacent rope line-length helper.
                marker = "/// `text` with `ending`" if end == PUTS else "/// Rewrites the line feeds"
                incoming = incoming[incoming.index(marker):]
            else:
                # Block insertion uses TextPosition. The old host has no
                # case-transform or block-range methods needing these imports.
                incoming = incoming.replace("CaseTransform, ", "").replace("use std::ops::Range;\n", "")
            path.write_text(left + incoming + tail)
            git("add", "--", conflict)

    apply(REGISTERS + "^", REGISTERS, "src", "default_config.toml", conflict="src/editor.rs")
    apply(REGISTERS, KEYS + "^", "src/editor/file_vim.rs", "src/editor/file_vim/apply.rs",
          conflict="src/editor/file_vim.rs")
    apply(KEYS + "^", KEYS, "src", "default_config.toml")
    apply(ARROWS + "^", ARROWS, "src", "default_config.toml")
    expected, tip = TREE, ARROWS
    if after_suggestions or line_endings:
        apply(SUGGESTIONS + "^", SUGGESTIONS, "src")
        expected, tip = SUGGESTIONS_TREE, SUGGESTIONS
    if line_endings:
        apply(LINE_ENDINGS + "^", LINE_ENDINGS, "src")
        expected, tip = LINE_ENDINGS_TREE, LINE_ENDINGS
    if block_joins:
        # Bring over only the Backspace hunk. The rest of #572 needs
        # block APIs introduced after the pinned Vimlet dependency.
        changes = git("diff", "--no-color", "--no-ext-diff", "-U3", JOIN + "^", JOIN, "--", "src/editor.rs")
        header, *hunks = re.split(rb"(?m)(?=^@@ -)", changes)
        join, = [h for h in hunks if b"+                    let previous_line = trim_line_ending(&previous_line);" in h]
        if join.count(b"\n-") != 1 or join.count(b"\n+") != 1:
            raise RuntimeError("Expected one changed line in the Backspace hunk")
        git("apply", "--index", input=header + join)
        expected = JOIN_TREE
    if puts:
        apply(PUTS + "^", PUTS, "src", conflict="src/editor.rs")
        expected, tip = PUT_TREE, PUTS
        git("diff", "--exit-code", tip, "--", "src/editor/file_vim/apply.rs")
    git("diff", "--exit-code")
    git("diff", "--check", BASE)
    git("diff", "--exit-code", BASE, "--", "Cargo.toml", "Cargo.lock")
    git("diff", "--exit-code", tip, "--", "src/editor/insert_keys.rs",
        "src/editor/insert_keys/tests.rs", "src/editor/file_vim/insertion.rs")
    actual = git("write-tree").decode().strip()
    if actual != expected:
        raise RuntimeError(f"Unexpected comparison tree {actual}, expected {expected}")
    if escape_counts:
        # The pinned test file lacks the register fixture used by these three tests.
        patch = git("diff", "--no-color", "--no-ext-diff", ESCAPE + "^", ESCAPE, "--", "src")
        git("apply", "--index", input=patch)
        incoming = git("show", ESCAPE + ":tests/editing.rs")
        start = incoming.index(b"async fn type_register_keys(")
        helpers = incoming[start:incoming.index(b"#[tokio::test]", start)].rstrip()
        first = incoming.index(b"/// The results are those of Neovim 0.12 for the same keys. ", start)
        tests = incoming[first:incoming.index(b"/// The results are those of Neovim 0.12 for the same keys.\n", first)]
        path = target / "tests/editing.rs"
        path.write_bytes(b"\n\n".join((path.read_bytes().rstrip(), helpers, tests.rstrip())) + b"\n")
        git("add", "--", "tests/editing.rs")
        git("diff", "--check", BASE)
        git("diff", "--exit-code", BASE, "--", "Cargo.toml", "Cargo.lock")
        git("diff", "--exit-code", ESCAPE, "--", "src/editor/insert_keys.rs", "src/editor/file_vim/registers.rs")
        actual = git("write-tree").decode().strip()
        if actual != ESCAPE_TREE:
            raise RuntimeError(f"Unexpected comparison tree {actual}, expected {ESCAPE_TREE}")
    print(f"Vim Insert comparison ready at {target} with tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Red clone containing the requested commits")
    parser.add_argument("target", type=Path, help="new directory for the comparison only")
    parser.add_argument("--after-suggestions", action="store_true",
                        help="also apply the Insert repeat fix from b6baa4b7")
    parser.add_argument("--line-endings", action="store_true",
                        help="include both the Insert repeat fix and the CRLF changes from 014e2811")
    parser.add_argument("--block-joins", action="store_true",
                        help="include --line-endings and the CRLF Backspace hunk from 3d23e0d8")
    parser.add_argument("--puts", action="store_true",
                        help="include --block-joins and the register line ending changes from 4f833390")
    parser.add_argument("--escape-counts", action="store_true",
                        help="apply 0021e85f and its Escape tests on top of --line-endings")
    args = parser.parse_args()
    prepare(args.source, args.target, args.after_suggestions, args.line_endings,
            args.block_joins, args.puts, args.escape_counts)
