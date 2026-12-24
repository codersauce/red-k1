#!/usr/bin/env python3
"""Import the pinned Red runtime, retaining exact bytes and theme notices."""

import argparse
import io
from pathlib import Path, PurePosixPath
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
# Runtime data includes fixes for early symbol input and Git message ownership.
# The executable used for behavioral comparisons can have an older revision.
RUNTIME_REVISION = "ee5bda74f80426cba47ed888e749e0e5b62fd7ff"
INPUTS = (
    "themes",
    "plugins",
    "src/plugin/host_api.json",
    "src/plugin/lua/templates",
    "src/plugin/lua/values.lua",
    "src/plugin/lua/sdk.lua",
    "src/queries/felix",
    "src/queries/textobjects",
    "src/queries/indents",
    "tests/fixtures/indent/bundled.json",
    "tests/fixtures/language_tools/versions.json",
    "src/language_tools/rust.toml",
    "src/language_tools/tool_installer.py",
    "default_config.toml",
)
SPECIAL = {
    "tests/fixtures/indent/bundled.json": "tests/indent.json",
    "tests/fixtures/language_tools/versions.json": "tests/parity/language_tools/versions.json",
    "src/language_tools/rust.toml": "runtime/rust-tools.toml",
    "src/language_tools/tool_installer.py": "runtime/tool_installer.py",
}


def source_files(red, revision):
    commit = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", "--end-of-options", f"{revision}^{{commit}}"],
        cwd=red, text=True, stdout=subprocess.PIPE, check=False,
    )
    if commit.returncode:
        raise SystemExit(f"Missing Red runtime revision {revision} in {red}. Fetch it in that clone first.")
    # Resolve before writing anything. Use a local object so checking out
    # the older editor cannot silently roll back the bundled plugin fixes.
    archive = subprocess.check_output(
        ["git", "archive", "--format=tar", commit.stdout.strip(), "--", *INPUTS], cwd=red,
    )
    with tarfile.open(fileobj=io.BytesIO(archive)) as tree:
        for item in tree:
            name = item.name
            if item.isdir() or (name.startswith("plugins/") and not name.endswith(".lua")):
                continue
            path = PurePosixPath(name)
            if not item.isfile() or path.is_absolute() or ".." in path.parts:
                raise SystemExit(f"Unexpected runtime entry: {name}")
            yield name, tree.extractfile(item).read()


def sync(red, check, revision=RUNTIME_REVISION):
    entries = []
    for name, data in source_files(red, revision):
        relative = name.removeprefix("src/plugin/").removeprefix("src/")
        output = ROOT / SPECIAL.get(name, "runtime/" + relative)
        if name.endswith((".json", ".lua")) and name.startswith(("themes/", "plugins/")):
            entries.append(name)
        if check:
            if output.read_bytes() != data:
                raise SystemExit(f"Runtime asset changed: {name}")
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(data)
    manifest = ROOT / "runtime/assets.txt"
    data = "".join(f"{name}\n" for name in sorted(entries))
    if check:
        if manifest.read_text() != data:
            raise SystemExit("Runtime asset inventory changed")
    else:
        manifest.write_text(data)
    print(f"{'Checked' if check else 'Imported'} {len(entries)} runtime assets from {revision} in {red}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("red", type=Path)
    p.add_argument("--check", action="store_true")
    p.add_argument("--revision", default=RUNTIME_REVISION, help="Use an explicit Red commit when reviewing an update")
    opts = p.parse_args()
    sync(opts.red, opts.check, opts.revision)
