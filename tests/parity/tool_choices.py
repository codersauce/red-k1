"""Compare local executable selection, project scope and changed bytes without launching a tool."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from language_tool_setup import BINARY, enable_profiles, environment, setup
from cli_report import capture


def run(exe, root, profiles):
    root.mkdir()
    env = environment(root)
    env["TERM"] = "xterm-256color"
    pack, binary = setup(exe, root, env)
    if profiles:
        enable_profiles(pack / "red-tools.toml", binary, env)
    results = []

    def check(*args, code=0, tty=False):
        status, out, err = capture(
            [exe, "language", "tools", "demo", "--json", *args], root, env, (1, 2) if tty else ()
        )
        assert status == code, (args, status, err)
        results.append((args, status, out, err.replace(b"red-k1 language", b"red language")))
        if not code:
            return json.loads(out)[0]

    # A file in a new subdirectory has no marker. Discover the same
    # server scope that the editor will use when the document is opened.
    nested = Path("new") / "src" / "demo.demo"
    assert check("--file", nested)["project"] == str(root)
    unmarked = check("--file", nested, "--locate", binary, "--yes")
    assert unmarked["path"] == check("--file", "sibling.demo")["path"] == str(binary)
    assert not (root / nested).parent.exists()
    (root / nested).parent.mkdir(parents=True)
    (root / "new/build.demo").touch()
    distinct = check("--file", nested)
    assert distinct["project"] == str(root / "new")
    assert not distinct["can_forget"]
    assert check("--file", nested, "--locate", binary, "--yes")["can_forget"]
    assert check("--file", "sibling.demo")["path"] == str(binary)
    assert not (root / nested).exists()

    regular = root / "input.demo"
    regular.write_bytes(b"not executable\n")
    original = check()
    for target in ("missing", "missing/deeper/file", ".", "input.demo", "./new/../missing"):
        for tty in (False, True):
            check("--locate", target, code=1, tty=tty)
            check("--locate", target, "--yes", code=1, tty=tty)
    assert check() == original
    assert regular.read_bytes() == b"not executable\n"

    # The selected path has executable permissions, but contains only
    # inert bytes. None of the report commands may launch it.
    target = root / "selected tool"
    data = bytes(range(256)) * 513 + b"\r\nend"
    target.write_bytes(data)
    target.chmod(0o700)
    chosen = check("--locate", target.name, "--yes")
    assert chosen["path"] == str(target)
    target.write_bytes(data[:-1] + b"!")
    assert check()["status"] == "altered"
    target.write_bytes(data)
    assert check() == chosen
    assert not (root / "demo-lsp").exists()
    return results


def compare(red):
    count = 0
    for profiles in (False, True):
        with tempfile.TemporaryDirectory(prefix="rk-locate-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "project"
            before = run(red, root, profiles)
            root.rename(root.with_name("earlier"))
            after = run(BINARY, root, profiles)
            for a, b in zip(before, after, strict=True):
                count += 1
                if a != b:
                    for old, new in zip(a, b, strict=True):
                        if old != new:
                            raise AssertionError((profiles, a[0], old, new))
    print(f"{count} reports matched for single-tool and profile selections.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    compare(parser.parse_args().red.resolve())
