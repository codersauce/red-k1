"""Exercise bounded output with a local reader, a short pause and a stopped reader."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import BINARY, Editor, OFFLINE
from lsp_output_fixture import KEYS, ORIGINAL

SERVER = Path(__file__).resolve().parents[1] / "lsp_output_fixture.py"
CASES = {"normal": ("read",), "pause": ("burst",), "stalled": ("stall",),
         "companion": ("stall", "read")}


def run(exe, reference, case):
    with tempfile.TemporaryDirectory(prefix="rk-flow-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        src = root / "sample.rs"
        src.write_bytes(ORIGINAL.encode())
        services = dict(zip(("rust", "peer"), CASES[case]))
        flags = [*OFFLINE, "lsp.enabled=true", "formatting.on_save=false",
                 "completion.auto_trigger=false", "key_hints.enabled=false"]
        settings = []
        for name, mode in services.items():
            prefix = f"lsp.servers.{name}"
            args = ["-B", str(SERVER), mode, name]
            settings.extend([f"[{prefix}]", f"command={json.dumps(sys.executable)}",
                             f"args={json.dumps(args)}", 'file_extensions=["rs"]',
                             f'language_id="{name}"'])
        (cfg / "config.toml").write_text("\n".join(settings) + "\n")
        ed = Editor(root, [*[arg for option in flags for arg in ("-c", option)], src.name],
                    fresh=True, binary=exe)

        def records(name):
            path = root / name
            if not path.exists():
                return []
            return path.read_bytes().decode().split("\n")[:-1]

        try:
            ed.wait(lambda: all("opened" in records(n) for n in services), timeout=12)
            ed.sees("let x = 1;")
            assert "WELCOME TO RED" not in ed.screen
            started = time.monotonic()
            ed.send("i" + KEYS + "\x1b[27u:w!\r", frame=False)
            ed.wait(lambda: src.read_bytes() == (KEYS + ORIGINAL).encode(), timeout=20)
            written = time.monotonic() - started
            reading = [n for n in services if services[n] != "stall"]
            if reading:
                ed.wait(lambda: all(f"saved {len(KEYS) + 1}" in records(n) for n in reading), timeout=12)
            caught_up = time.monotonic() - started
            if "stall" in services.values():
                ed.resize(210, 36)
                ed.send(":messages\r", frame=False)
                ed.wait(lambda: "Messages" in ed.screen and "stopped" in ed.screen, timeout=8)
                assert "Language server rust:" in ed.screen, ed.screen
                pid = int(records("rust")[0].split()[1])

                def gone():
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        return True
                    return False

                if not reference:
                    ed.wait(gone, timeout=5)
                (root / "release").touch()
                if reference:
                    ed.wait(lambda: "change 500" in records("rust"), timeout=5)
                    size, = [int(line.split()[1]) for line in records("rust") if line.startswith("released ")]
                    assert size < 499 * len(ORIGINAL)
                    print("released", size, "bytes in pipe, read through version 500", flush=True)
                else:
                    assert records("rust")[1:] == ["opened"], records("rust")
                ed.send("\x1b[27u")
                # Direct terminals may clear the dialog with partial rows.
                ed.resize(196, 34)
                ed.wait(lambda: " NORMAL " in ed.lines.get(ed.rows - 1, "") and "Messages" not in ed.screen)
            ed.send("u:w!\r", frame=False)
            ed.wait(lambda: src.read_bytes() == ORIGINAL.encode(), timeout=8)
            if reading:
                ed.wait(lambda: all(f"saved {len(KEYS) + 2}" in records(n) for n in reading), timeout=8)
            ed.quit()
            for name in reading:
                assert records(name)[-2:] == ["shutdown", "exit"], records(name)
            print(case, "reference" if reference else "port", round(written, 4),
                  round(caught_up, 4), {n: records(n)[-3:] for n in services}, flush=True)
            return {n: records(n)[1:] for n in reading}
        finally:
            (root / "release").touch()
            ed.close()


def compare(red, cases, strict):
    differences = 0
    for case in cases:
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        assert expected == actual, (case, expected, actual)
        if "stall" in CASES[case]:
            differences += 1
    print(f"{len(cases)} write and undo runs, {differences} separate stalled-process checks.")
    if strict and differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Fail when stopped process lifetimes differ")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
