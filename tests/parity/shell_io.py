"""Compare Ex command I/O and the saved file after a filter and undo."""

import argparse
from datetime import datetime
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from messages import snapshot
from shell_filters import ESC, FAILED, FINISHED, TEXT
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

LARGE = b"x" * 70000 + b"\x1b[31mRAW\x1b[0m"
PAUSE = "while [ ! -f resume ]; do sleep .02; done\n"
CANCEL = "printf streaming\ntouch ready\nexec sleep 20"
CASES = {
    "stdin": ("", "if read value; then printf unexpected; else printf stdin-closed; fi"),
    "cwd": ("", "pwd > received"),
    "large": ("%", "cat payload"),
    "large-message": ("", "cat payload"),
    "binary-message": ("", r"printf 'a\377\200b'"),
    "stderr": ("", r"printf 'begin\r\nend\r\n'" + "\n" + PAUSE + "printf problem >&2; exit 2"),
    "cancel": ("%", CANCEL),
    "cancel-range": ("2,3", CANCEL),
    "external": ("", "printf external > demo.txt"),
    "conflict": ("", "printf external > demo.txt"),
    "stream": ("", "printf 'first part\\n'\n" + PAUSE + "printf 'last part\\n'"),
    "quoted": ("", r"printf '<\%s>' '%' >received"),
    "unquoted": ("", r"printf '<\%s>' % >received"),
    "echo-lf": ("%", "tee received"),
    "echo-crlf": ("%", "tee received"),
}
MIXED = {"echo-lf": b"one\ntwo\r\nthree", "echo-crlf": b"one\r\ntwo\nthree"}


def run(exe, reference, home, name, control=False):
    address, script = CASES[name]
    source = home / ("a path.txt" if name in ("unquoted", "quoted") else "demo.txt")
    original = MIXED.get(name, TEXT.encode())
    if control:
        # Exercise the same result via a quoted path or a read-only job.
        # Keep the visible command and transcript identical for comparison.
        if name == "unquoted":
            address, script = CASES["quoted"]
        else:
            assert name in MIXED
            address, script = "", "cat demo.txt | tee received"

    def setup(root, env):
        env["SHELL"] = "/bin/sh"
        source.write_bytes(original)
        (root / "test.sh").write_text(script)
        (root / "payload").write_bytes(LARGE)

    command = script if name in ("quoted", "unquoted") else "sh test.sh"
    options = ["key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, home=home, name="idle", prepare=setup, options=options,
                      startup_args=[source.name]) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        start = datetime.now()
        frames, writes = [], []

        def capture():
            settle(ed, 0.1)
            frames.append(snapshot(ed, start))

        if name == "conflict":
            ed.send("iZ", frame=False)
            ed.sees("Zone")
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")

        ed.send(f":{address}!{command}\r", frame=False)
        ed.sees("Jobs · all")
        if name.startswith("cancel"):
            ed.wait(lambda: (home / "ready").exists() and "streaming" in ed.screen)
            capture()
            ed.send("\x03", frame=False)
            ed.sees("Shell cancelled")
        else:
            if name in ("stream", "stderr"):
                ed.sees("begin" if name == "stderr" else "first part")
                capture()
                (home / "resume").touch()
            ed.wait(lambda: (FAILED if name == "stderr" else FINISHED) in ed.screen, timeout=10)

        checks = {
            "stdin": "stdin-closed", "binary-message": "a��b", "stream": "last part",
            "stderr": "problem", "conflict": "[CONFLICT]", "large": "Earlier output truncated",
            "large-message": "Earlier output truncated",
        }
        if name in checks:
            ed.sees(checks[name])
        capture()
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Jobs ·" not in ed.screen)
        if name in ("conflict", "external"):
            ed.sees("Zone" if name == "conflict" else "1 external")
            assert ("[CONFLICT]" in ed.screen) == (name == "conflict")
            assert source.read_bytes() == b"external"
        else:
            assert source.read_bytes() == original
        capture()
        received = home / "received"
        if name == "cwd":
            assert received.read_bytes() == f"{home}\n".encode()
        if name in ("quoted", "unquoted"):
            expected = f"<{source}>".encode()
            arg = received.read_bytes()
            if reference and not control and name == "unquoted":
                assert arg in (expected, expected.replace(b" ", b"><"))
            else:
                assert arg == expected
            writes.append(arg)

        if name in MIXED:
            assert received.read_bytes() == original
            if not reference or control:
                assert "[+]" not in ed.screen
        if address or name in MIXED:
            for undo in (False, True):
                if undo:
                    ed.send("u", frame=False)
                    capture()
                ed.send(":w!\r", frame=False)
                ed.saved(source)
                data = source.read_bytes()
                expected = LARGE if not undo and name == "large" else original
                if reference and not control and not undo and name in MIXED:
                    lf = original.replace(b"\r\n", b"\n")
                    normalized = lf if name == "echo-lf" else lf.replace(b"\n", b"\r\n")
                    assert data in (expected, normalized)
                else:
                    assert data == expected
                writes.append(data)
                frames.append(saved_grid(ed, source))
        return frames, writes


def compare(red, names, strict):
    matched = corrected = failed = writes = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-io-", dir="/tmp") as directory:
            home = Path(directory).resolve() / "work"
            before, left = run(red, True, home, name)
            home.rename(home.with_name("previous"))
            after, right = run(BINARY, False, home, name)
            writes += len(right)
            if (before, left) != (after, right) and (name in MIXED or name == "unquoted"):
                home.rename(home.with_name("candidate"))
                assert run(red, True, home, name, control=True) == (after, right), name
                if not strict:
                    corrected += len(after)
                    continue
            if left != right:
                print(name, "different output bytes")
                failed += 1
            for i, (a, b) in enumerate(zip(before, after, strict=True)):
                if a != b:
                    print(name, i, difference(a, b))
                    failed += 1
                else:
                    matched += 1
    print(f"{len(names)} shell I/O cases, {matched} matching screens, {corrected} control screens, {writes} writes.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
