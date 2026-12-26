"""Build the isolated Flare comparison tree in a new local clone. Do not distribute it."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare_insert_reference import BASE, pinned_checkout

SOURCE = "f55a71a0a38aac0a6867c254749608f4a0b48c92"
TREE = "bd98d1b5eaf9c8395e8f1b21072d5ac7605effe1"
NO_GRAPHICS = """// Offline Flare comparison only. No terminal graphics or terminal probes.
use crate::images::GraphicsProtocol;
pub(super) struct Detection;
impl Detection {
    pub(super) fn from_env() -> Self { Self }
    #[cfg(test)]
    pub(super) fn for_test(_: &[(&str, &str)]) -> Self { Self }
    pub(super) fn ask(&mut self) {}
    pub(super) fn cell(&self) -> Option<(u16, u16)> { None }
    pub(super) fn ask_viewers(&mut self) {}
    pub(super) fn poll_viewers(&mut self) -> bool { false }
    pub(super) fn in_multiplexer(&self) -> bool { false }
    pub(super) fn in_tmux(&self) -> bool { false }
    pub(super) fn truecolor(&self) -> bool { false }
    pub(super) fn graphics(&self) -> Option<GraphicsProtocol> { None }
}
"""


def replace(text, search, replacement):
    if text.count(search) != 1:
        raise ValueError(f"Ambiguous or missing input: {search!r}")
    return text.replace(search, replacement)


def prepare(source, target):
    git = pinned_checkout(source, target)
    git("checkout", "--quiet", "--detach", SOURCE)
    print(target.resolve(), git("rev-parse", "HEAD").decode().strip())

    # Use already locked package versions. The editor needs the termios API,
    # shell tokenization and, on Linux, the math functions from libm.
    manifest = git("show", BASE + ":Cargo.toml").decode()
    manifest = replace(manifest, 'default = ["helix"]',
                       'default = ["helix"]\nterminal = [] # Disabled in this comparison.')
    manifest = replace(manifest, '["fs", "process", "signal"]', '["fs", "process", "signal", "term"]')
    manifest = replace(manifest, 'sha2 = "0.10"', 'sha2 = "0.10"\nshlex = "1.3.0"')
    manifest = replace(manifest, "[dev-dependencies]",
                       """[target.'cfg(all(target_os = "linux", target_env = "gnu"))'.dependencies]
libm = "0.2.16"

[dev-dependencies]""")
    lock = git("show", BASE + ":Cargo.lock").decode()
    red = lock[lock.index('name = "red"\n'):].split("\n[[package]]", 1)[0]
    direct = replace(red, ' "libc",', ' "libc",\n "libm",')
    direct = replace(direct, ' "sha2",', ' "sha2",\n "shlex",')
    (target / "Cargo.toml").write_text(manifest)
    (target / "Cargo.lock").write_text(replace(lock, red, direct))

    # Only the text-only, non-tmux path is in scope. A diagram in a fixture
    # would invalidate a comparison, so fail immediately if one is drawn.
    detector = "src/images/terminal/asked.rs"
    mermaid = "src/mermaid.rs"
    (target / detector).write_text(NO_GRAPHICS)
    body = git("show", SOURCE + ":" + mermaid).decode()
    body = body[:body.index("use merman::")] + body[body.index("use crate::unicode_utils::display_width;"):]
    excluded = """fn draw(_: &str, _: usize, _: bool, _: Duration) -> Result<TextDiagram, String> {
    panic!("No Mermaid diagrams in the offline Flare comparison")
}

"""
    body = body[:body.index("fn draw(body:")] + excluded + body[body.index("/// merman already"):]
    (target / mermaid).write_text(body)

    git("add", "--", "Cargo.toml", "Cargo.lock", detector, mermaid)
    git("diff", "--exit-code")
    git("diff", "--check", SOURCE)
    git("diff", "--exit-code", SOURCE, "--", "src/editor/guide*", "src/guide", "src/ui/guide*")
    actual = git("write-tree").decode().strip()
    if actual != TREE:
        raise ValueError(f"Expected {TREE}, got {actual}")
    print(f"Isolated Flare comparison ready at {target}, tree {actual}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="local Rust Red clone containing f55a71a0")
    parser.add_argument("target", type=Path, help="new directory for this comparison")
    args = parser.parse_args()
    prepare(args.source, args.target)
