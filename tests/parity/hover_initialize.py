"""Record hover capabilities from disposable local language servers."""

import argparse
import json
from pathlib import Path
import shlex
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import BINARY, SERVER, SOURCE, first_launch, records

CASES = {
    "custom": ("test-server", [], False),
    "direct": ("rust-analyzer", [], True),
    "glancer": ("rust-glancer", ["lsp"], True),
    "suffix": ("rust-glancer.exe", ["lsp"], True),
    "executable": ("rust-analyzer.exe", ["--check"], True),
    "case": ("Rust-Glancer.EXE", ["lsp"], False),
    "extra": ("test-rust-analyzer", [], False),
    "wrapper": ("custom-rust-lsp", ["rust-glancer"], False),
    "run": ("rustup", ["run", "stable", "--", "rust-glancer", "lsp"], True),
    "install": ("rustup.exe", ["run", "stable", "--install", "rust-analyzer"], True),
    "leading": ("rustup", ["run", "--install", "stable", "--", "rust-analyzer.exe"], True),
    "indirect": ("rustup", ["run", "nightly", "other", "rust-analyzer"], False),
    "toolchain": ("rustup", ["run", "rust-analyzer"], False),
    "other": ("rustup", ["component", "rust-analyzer"], False),
}


def trial(exe, rust, case):
    name, args, navigation = CASES[case]
    with tempfile.TemporaryDirectory(prefix="rk-hover-init-", dir="/tmp") as temp:
        # Only the filename and argument shape vary. Never forward anything
        # to rustup or an installed language server.
        stub = Path(temp).resolve() / name
        fixture = shlex.join([sys.executable, "-B", str(SERVER), "hover-links"])
        stub.write_text("#!/bin/sh\nexec " + fixture + "\n")
        stub.chmod(0o700)
        flags = ["lsp.enabled=true", "key_hints.enabled=false",
                 f"lsp.servers.rust.command={json.dumps(str(stub))}",
                 f"lsp.servers.rust.args={json.dumps(args)}"]
        with first_launch(exe, rust, name="sample.rs", content=SOURCE, options=flags,
                          expect_welcome=False) as (ed, config):
            root = config.parents[1]
            ed.wait((root / "opened").exists)
            initial, = [m for m in records(root) if m.get("method") == "initialize"]
            caps = initial["params"]["capabilities"]
            hover = caps["textDocument"].get("hover")
            extra = caps.get("experimental")
            assert hover == dict(contentFormat=["markdown", "plaintext"], dynamicRegistration=False), (case, hover)
            expected = {"hoverActions": True}
            if navigation:
                expected["commands"] = {"commands": ["rust-analyzer.gotoLocation"]}
            assert extra == expected, (case, extra)
            assert (root / "sample.rs").read_bytes() == SOURCE.encode()
            return hover, extra


def compare(red, names):
    for case in names:
        assert trial(red, True, case) == trial(BINARY, False, case), case
    print(f"{len(names)} hover initializations with {sum(CASES[n][2] for n in names)} navigation advertisements")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
