#!/usr/bin/env python3
"""Import grammar queries and Red's TextMate-to-Tree-sitter scope names."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from sources import archive_name


def assets(red):
    theme = (red / "src/theme/vscode.rs").read_text()
    mapping = theme.split("static SYNTAX_HIGHLIGHTING_MAP", 1)[1].split("\n});", 1)[0]
    aliases = dict(re.findall(r'm\.insert\("([^"]+)", "([^"]+)"\);', mapping))
    assert len(aliases) == mapping.count("m.insert(") and aliases["entity.name.function"] == "function"
    yield "syntax-scopes.json", (json.dumps(aliases, indent=2, sort_keys=True) + "\n").encode()

    # Check the same package archive used for the native grammar. K1 embeds
    # these sources so syntax highlighting works with an empty user cache.
    sources = json.loads((ROOT / "vendor/sources.json").read_text())
    locked = tomllib.loads((red / "Cargo.lock").read_text())["package"]
    for lang, name in (("rust", "tree-sitter-rust"), ("toml", "tree-sitter-toml-ng"),
                       ("lua", "tree-sitter-lua"), ("json", "tree-sitter-json"),
                       ("bash", "tree-sitter-bash"), ("blood", "tree-sitter-blood"),
                       ("python", "tree-sitter-python"),
                       ("html", "tree-sitter-html"), ("powershell", "tree-sitter-powershell")):
        dep = next(d for d in sources if d["name"] == name)
        if lang != "blood":
            assert any(p["name"] == name and p["version"] == dep["version"]
                       and p["checksum"] == dep["checksum"] for p in locked), name
        package = name + "-" + dep["version"]
        archive = ROOT / ".cache/sources" / archive_name(dep)
        if hashlib.sha256(archive.read_bytes()).hexdigest() != dep["checksum"]:
            raise SystemExit(f"Checksum mismatch for {package}")
        with tarfile.open(archive, "r:gz") as data:
            notice = (ROOT / "licenses" / (name + ".txt")).read_bytes()
            if name in ("tree-sitter-toml-ng", "tree-sitter-lua", "tree-sitter-json", "tree-sitter-html"):
                # These archives declare MIT and omit the license file.
                # Red K1 ships the upstream notices with the parsers.
                manifest = tomllib.loads(data.extractfile(package + "/Cargo.toml").read().decode())
                assert manifest["package"]["license"] == "MIT" and b"The MIT License" in notice
            else:
                assert data.extractfile(package + "/LICENSE").read() == notice
            if lang == "blood":
                # Red vendors this revision and ships its own capture names.
                grammar = red / "vendor" / name
                for path in (grammar / "src").rglob("*"):
                    if path.is_file():
                        member = package + "/" + path.relative_to(grammar).as_posix()
                        assert data.extractfile(member).read() == path.read_bytes(), path
                query = (red / "src/queries/highlights/blood.scm").read_bytes()
            else:
                query = data.extractfile(package + "/queries/highlights.scm").read()
            if lang == "python":
                # Red applies its pack refinements after the base captures.
                query += b"\n" + (red / "src/queries/highlights/python.scm").read_bytes()
            yield f"queries/highlights/{lang}.scm", query


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, data in assets(args.red):
        path = ROOT / "runtime" / name
        if args.check:
            if data != path.read_bytes():
                raise SystemExit(f"Highlight asset changed: {name}")
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        print(f"Verified {name}")


if __name__ == "__main__":
    main()
