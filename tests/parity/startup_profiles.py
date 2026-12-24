"""Compare startup diagnostics, resolved settings, small stacks and utility side effects."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(Path(__file__).resolve().parent)]
from cli_report import capture
from launch import compare_config
from terminal_test import BINARY


CONFIG = 'theme="red.json"\nscrolloff=9\nrelative_line_numbers=false\n'
EXTENDS = {"name": "mine", "extends": "red.json", "type": "light",
           "colors": {"editor.background": "#FFFFFF"}, "tokenColors": []}
CONTENT = "one\nα placed 👋\r\n"
OVERRIDES = [
    "-c", "theme=onedark.json", "--config", "languages.rust.indent_width=2",
    "-c", "scrolloff=8", "-c", "scrolloff=4", "-c", "relative_line_numbers=true",
    "-c", 'disabled_plugins=["fidget"]',
]
SCENARIOS = {
    "empty": ("", ["--check-config"]),
    "plain": (CONFIG, ["--check-config"]),
    "mistyped": ("themee='red.json'\n", ["--check-config"]),
    "language": ('[languages.rust]\nindent_width=0\ncomment=1\n', ["--check-config"]),
    "server": ('[lsp.servers.demo]\ncommand="red-fixture-none"\nfile_extensions=["demo"]\n', ["--check-config"]),
    "invalid": ("tabstop=0\nwrap=42\n[search]\nsmartcase=0\n", ["--check-config"]),
    "syntax": ("[config\n", ["--check-config"]),
    "unknown-override": ("", ["--print-config", "-c", "themee=onedark", "-c", "scrolloff=4"]),
    "malformed": ("", ["--print-config", "--config", "nope"]),
    "precedence": (CONFIG, ["--print-config", *OVERRIDES]),
    "inherited": ('theme="mine.json"\n', ["--print-config"]),
    "unresolved": ('theme="fixture-missing.json"\n', ["--print-config"]),
    "print-and-check": ("wrap=1", ["--check-config", "--print-config"]),
    "checked-override": ("", ["--check-config", "--config-override", "tabstop=4"]),
    "replace": ("", ["--process-editor-replace", "draft"]),
    "absent": ("", ["--process-editor-replace", "draft"]),
    "missing-parent": ("", ["--process-editor-replace", "absent/draft"]),
    "directory": ("", ["--process-editor-replace", "config"]),
    "self": ("", ["--self-check"]),
    "self-small": ("", ["--self-check"]),
    "self-small-unchecked": ("", ["--self-check", "--no-typecheck"]),
}


def run(exe, home, name, fds, reference):
    config, args = SCENARIOS[name]
    folder = home / "config" / ("red" if reference else "red-k1")
    folder.mkdir(parents=True)
    (folder / "config.toml").write_text(config)
    if name == "inherited":
        (folder / "themes").mkdir()
        (folder / "themes/mine.json").write_text(json.dumps(EXTENDS))
    target = home / "draft"
    target.write_bytes(b"old")
    env = {
        "PATH": "/usr/bin:/bin", "HOME": str(home), "TERM": "xterm-256color",
        **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("DATA", "STATE", "CONFIG", "CACHE")},
    }
    if name in ("replace", "missing-parent", "directory"):
        env["RED_PROCESS_EDITOR_CONTENT"] = CONTENT
    command = [exe, *args]
    if name.startswith("self-small"):
        # Exercise the main thread stack without changing this process.
        command = ["/bin/sh", "-c", 'ulimit -s 1024 && exec "$@"', "check-stack", *command]
    code, out, err = capture(command, home, env, fds)
    success = name.startswith("self") or name in {
        "empty", "plain", "precedence", "inherited", "print-and-check", "checked-override", "replace",
    }
    assert code == int(not success), (name, code, err)
    assert target.read_bytes() == (CONTENT.encode() if name == "replace" else b"old")
    assert (folder / "config.toml").read_text() == config
    text = out.decode()
    if "--print-config" in args and text.startswith("# effective configuration\n"):
        text = compare_config(text, exe)
        _, effective, resolved = json.loads(text)
        if name == "unresolved":
            assert effective["theme"] == "fixture-missing.json" and resolved is None
        elif name == "precedence":
            assert effective["scrolloff"] == 4 and effective["relative_line_numbers"]
            assert effective["languages"]["rust"]["indent_width"] == 2
            assert effective["disabled_plugins"] == ["fidget"] and effective["theme"] == "onedark.json"
        elif name == "inherited":
            assert resolved[1]["colors"]["editor.background"] == "#FFFFFF"
            assert resolved[1]["type"] == "light" and "extends" not in resolved[1]
    if args[0] == "--self-check":
        assert code == 0 and len(text.splitlines()) == 14 and not err, (exe, code, err)
        if reference:
            text = text.replace("red self-check ok", "red-k1 self-check ok")

    def clean(data):
        return data.replace(str(folder), "<config>").replace(str(home), "<home>")

    return code, clean(text), clean(err.decode())


def compare(red, names):
    count = failed = 0
    for name in names:
        for streams in ((), (1,), (2,), (1, 2)):
            with tempfile.TemporaryDirectory(prefix="rk-start-", dir="/tmp") as tmp:
                home = Path(tmp).resolve() / "work"
                old = run(red, home, name, streams, True)
                home.rename(home.with_name("original"))
                new = run(BINARY, home, name, streams, False)
            count += 1
            if old != new:
                print(name, streams, old[0], new[0])
                for left, right in zip(old[1:], new[1:]):
                    if left != right:
                        index = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b),
                                     min(len(left), len(right)))
                        print("  Rust", repr(left[max(index-12, 0):index+132]))
                        print("  K1  ", repr(right[max(index-12, 0):index+132]))
                failed += 1
    print(f"{count-failed}/{count} initialization reports with file checks matched.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("scenarios", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.scenarios or SCENARIOS)
