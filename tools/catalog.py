#!/usr/bin/env python3
"""Refresh static language-server data and shell scripts from the pinned CLI."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def zsh_positionals(script):
    # Red treats the first word as a command or a filename. Two optional
    # positional specs make Zsh look for the command in the second word.
    files = "'::files -- Files to edit:_default' \\"
    commands = '":: :_red_commands" \\'
    first = """'1: :_alternative "commands:command:_red_commands" "files:file:_files"' \\"""
    pair = files + "\n" + commands
    end = "        esac\n    ;;\nesac\n}\n\n(( $+functions[_red_commands]"
    if script.count(pair) != 1 or script.count(end) != 1 or script.count("$line[2]") != 3:
        raise ValueError("Review the top-level Zsh command and file arguments")
    entry = "_red_k1() {\n"
    if script.count(entry) != 1:
        raise ValueError("Review the Zsh entry point")
    script = script.replace(entry, entry + '''    # After --, even a filename such as "language" is a path.
    if (( ${words[(i)--]} < CURRENT )); then
        _files
        return
    fi
''')
    script = script.replace(pair, first).replace("$line[2]", "$line[1]")
    return script.replace(end, "(*) _files && ret=0 ;;\n" + end)


def generate(red, home):
    def run(*args):
        return subprocess.check_output(
            [red, *args],
            cwd=home,
            env={
                "PATH": "/bin:/usr/bin",
                "HOME": str(home),
                "XDG_CONFIG_HOME": str(home),
            },
            text=True,
        )

    report = json.loads(run("plugin", "api", "list", "--json"))
    assert report["ok"] and report["host_api"] == "0.24.0"
    assert report["red_version"] == "0.17.0"
    symbols = report["data"]
    yield "api.json", json.dumps(
        symbols, indent=2, sort_keys=True, ensure_ascii=False
    ) + "\n"
    yield "events.json", json.dumps(
        json.loads(run("plugin", "api", "events", "--json"))["data"],
        indent=2,
        sort_keys=True,
        ensure_ascii=False,
    ) + "\n"
    # Keep the palette and command router available before any VM starts.
    # The local bundle can include a safety fix newer than the reference
    # executable. Use its checker on the Lua sources that K1 actually ships.
    plugins = {}
    directory = ROOT / "runtime/plugins"
    for entry in sorted(directory.glob("*.lua")):
        info = json.loads(run("plugin", "check", entry, "--json"))["data"]
        declarations = {key: info[key] for key in ("commands", "events", "hooks")}
        for records in declarations.values():
            for record in records:
                if "source" in record:
                    relative = Path(record["source"]).relative_to(directory)
                    record["source"] = "red-bundled:///plugins/" + relative.as_posix()
        plugins[entry.stem] = declarations
    yield "plugins.json", json.dumps(
        plugins, indent=2, sort_keys=True, ensure_ascii=False
    ) + "\n"
    run("plugin", "sdk", "export", ".")
    sdk = (home / ".red-sdk/red.lua").read_text()
    yield "red.lua", sdk
    yield "sdk-version.txt", hashlib.sha256(sdk.encode()).hexdigest()[:16] + "\n"
    for name in ("author", "port", "use"):
        body = run("plugin", "skill", "show", name)
        yield f"guides/{name}.md", body.replace("red plugin ", "red-k1 plugin ")
    for shell in ("bash", "zsh", "fish", "powershell", "elvish"):
        source = run("completions", shell)
        # Preserve function identifiers but make them specific to this binary.
        source = source.replace("__fish_red_", "__fish_red_k1_")
        source = re.sub(r"\b_red\b", "_red_k1", source)
        source = re.sub(r"(?<![\w-])red(?![\w-])", "red-k1", source)
        # K1 requires explicit approval for new and changed native code,
        # including interactive installs. Only the descriptions differ.
        source = source.replace(
            "Approve native grammars without asking. Packs from the official catalog are approved by default in an interactive terminal",
            "Explicitly approve the current verified native grammars shipped by the package",
        ).replace(
            "Skip native grammar approval even in an interactive terminal",
            "Skip approval of new or changed native grammars",
        )
        if shell == "zsh":
            source = zsh_positionals(source)
        yield "completions/" + shell, source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("red", type=Path)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for path, data in generate(args.red.resolve(), Path(tmp)):
            dest = ROOT / "runtime" / path
            if tmp in data or "/Users/" in data:
                raise ValueError(f"unexpected host path in {path}")
            if args.check:
                if dest.read_text() != data:
                    raise SystemExit(f"Generated data changed: {path}")
            else:
                dest.parent.mkdir(exist_ok=True, parents=True)
                dest.write_text(data)


if __name__ == "__main__":
    main()
