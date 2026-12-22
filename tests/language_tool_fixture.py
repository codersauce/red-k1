"""Write a local pack with an executable that records any unexpected launch."""

import hashlib


def demo_pack(root):
    pack = root / "pack"
    pack.mkdir()
    manifest = pack / "red-plugin.toml"
    manifest.write_text(
        '[plugin]\nid="demo"\nname="Demo"\nred_api="^0.12.0"\nversion="0.1.0"\n'
        '[languages.demo]\nextensions=["demo"]\ncomment="// %s"\n'
        '[languages.demo.lsp]\ncommand="demo-lsp"\nroot_markers=["build.demo"]\n'
    )
    binary = root / ".local/bin/demo-lsp"
    binary.parent.mkdir(parents=True)
    binary.write_text('#!/bin/sh\ntouch "$HOME/ran"\n')
    binary.chmod(0o755)
    tools = pack / "red-tools.toml"
    hash_ = hashlib.sha256(binary.read_bytes()).hexdigest()
    recipe = 'schema_version=1\n[languages.demo.lsp]\nmethod="archive"\nversion="v2.1.0"\nversion_scheme="semver"\n'
    for target in (
        "aarch64-apple-darwin",
        "x86_64-apple-darwin",
        "x86_64-unknown-linux-gnu",
    ):
        recipe += (
            f"[languages.demo.lsp.targets.{target}]\n"
            'url="https://github.com/demo/lsp/releases/download/v2.1.0/server.tar.gz"\n'
            f'sha256="{hash_}"\nexecutable="server"\nexecutable_sha256="{hash_}"\n'
        )
    tools.write_text(recipe)
    return pack, binary


def enable_profiles(tools, binary, env):
    tools.write_text("""schema_version = 2
[languages.demo]
default_profile="default"
[languages.demo.profiles.default]
primary="demo"
[languages.demo.profiles.other]
primary="alternative"
companions=["helper"]
[tools.demo]
command="demo-lsp"
[tools.alternative]
command="alt-lsp"
requires=["sdk","sdk-extra"]
[tools.sdk]
command="sdk"
[tools.sdk-extra]
command="sdk-extra"
requires=["sdk"]
[tools.helper]
command="helper-lsp"
""")
    env["PATH"] = f"{binary.parent}:/usr/bin:/bin"
    for name in ("alt-lsp", "sdk", "sdk-extra", "helper-lsp"):
        path = binary.with_name(name)
        path.write_text(f'#!/bin/sh\ntouch "$HOME/{name}"\nsleep 5\n')
        path.chmod(0o755)
