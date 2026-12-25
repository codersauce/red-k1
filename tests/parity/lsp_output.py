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
from lsp_ping import PING
from lsp_output_fixture import BARRIER, EXTRA, INCREMENTAL, WAIT, sample

SERVER = Path(__file__).resolve().parents[1] / "lsp_output_fixture.py"
CASES = {"normal": ("read",), "pause": ("burst",), "stalled": ("stall",),
         "companion": ("stall", "read"), "barrier": ("barrier",),
         "large": ("large",), "request": ("request",), "incremental": ("delta",),
         "blocked": ("halt",), "blocked-peer": ("halt", "delta")}


def run(exe, reference, case, *, legacy=False):
    with tempfile.TemporaryDirectory(prefix="rk-flow-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        src = root / "sample.rs"
        services = dict(zip(("rust", "peer"), CASES[case]))
        mode = services["rust"]
        keys, original = sample(mode)
        last = len(keys) + 1
        src.write_bytes(original.encode())
        flags = [*OFFLINE, "lsp.enabled=true", "formatting.on_save=false",
                 "completion.auto_trigger=false", "key_hints.enabled=false"]
        if mode == "request":
            flags.append('keys.normal.F6="DoPing"')
        settings = []
        for name, reader in services.items():
            prefix = f"lsp.servers.{name}"
            args = ["-B", str(SERVER), reader, name]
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
            first = PING if mode == "request" else ":w!\r"
            ed.send("i" + keys + "\x1b[27u" + first, frame=False)
            if mode != "request":
                ed.wait(lambda: src.read_bytes() == (keys + original).encode(), timeout=20)
            if mode in BARRIER:
                ed.send("0i" + EXTRA + "\x1b[27u:w!\r", frame=False)
                ed.wait(lambda: src.read_bytes() == (EXTRA + keys + original).encode(), timeout=10)
            written = time.monotonic() - started

            # The old client stopped a blocked reader even when a newer
            # full snapshot could replace older ones. Incremental changes
            # cannot be collapsed in either build.
            waits = mode in WAIT
            stopped = mode == "halt" or (legacy and waits and mode != "large")
            if stopped:
                if "peer" in services:
                    ed.wait(lambda: f"saved {last}" in records("peer"), timeout=12)
                ed.resize(210, 36)
                ed.wait(lambda: " NORMAL " in ed.lines.get(ed.rows - 1, ""))
                ed.send(":messages\r", frame=False)
                # Rust can patch the middle of a row (column seven in
                # the paired-server fixture). Ask for a full redraw of
                # the open dialog before checking its actual contents.
                ed.wait(lambda: b"Messages" in ed.raw or "Messages" in ed.screen, timeout=8)
                ed.resize(206, 35)
                ed.wait(lambda: "Messages" in ed.screen and "stopped" in ed.screen, timeout=8)
                assert "Language server rust:" in ed.screen, ed.screen
                pid = int(records("rust")[0].split()[1])

                def gone():
                    try:
                        os.kill(pid, 0)
                    except ProcessLookupError:
                        return True
                    return False

                if legacy:
                    (root / "release").touch()
                    ed.wait(lambda: "change 500" in records("rust"), timeout=5)
                    size, = [int(line.split()[1]) for line in records("rust") if line.startswith("released ")]
                    assert size < 499 * len(original)
                    print("released", size, "bytes in pipe, read through version 500", flush=True)
                else:
                    ed.wait(gone, timeout=5)
                    assert records("rust")[1:] == ["opened"], records("rust")
                ed.send("\x1b[27u")
                ed.resize(196, 34)
                ed.wait(lambda: " NORMAL " in ed.lines.get(ed.rows - 1, "") and "Messages" not in ed.screen)
            elif waits:
                ed.pump_for(1.25)
                assert records("rust")[1:] == ["opened"]
                (root / "release").touch()

            active = [n for n in services if n != "rust" or not stopped]
            versions = [] if mode == "request" else [last]

            def saved():
                return all([row for row in records(n) if row.startswith("saved ")]
                           == [f"saved {version}" for version in versions] for n in active)

            if mode in BARRIER:
                versions.append(last + len(EXTRA))
                ed.wait(saved, timeout=24 if mode == "large" else 12)
                ed.send("u:w!\r", frame=False)
                ed.wait(lambda: src.read_bytes() == (keys + original).encode(), timeout=10)
                versions.append(versions[-1] + 1)
            if mode != "large":
                ed.wait(saved, timeout=12)
            caught_up = time.monotonic() - started
            ed.send("u:w!\r", frame=False)
            ed.wait(lambda: src.read_bytes() == original.encode(), timeout=8)
            versions.append(versions[-1] + 1)
            # Quit with the large saves still in flight. The original
            # deadline must cover their delivery and the shutdown reply.
            if mode != "large":
                ed.wait(saved, timeout=8)
            ed.quit()
            assert saved()
            skipped = {}
            for name in active:
                log = records(name)
                if mode == "request":
                    assert [row for row in log if row.startswith("asked ")] == [f"asked {last}"]
                assert log[-2:] == ["shutdown", "exit"], log[-4:]
                gaps = [row for row in log if row.startswith("gap ")]
                skipped[name] = gaps
                if services[name] in INCREMENTAL:
                    assert not gaps
                elif services[name] in WAIT and not legacy:
                    assert gaps and any(int(row.split()[2]) == last for row in gaps)
            print(case, "reference" if reference else "port", round(written, 4),
                  round(caught_up, 4), {n: versions for n in active}, flush=True)
            return versions, skipped
        finally:
            (root / "release").touch()
            ed.close()


def compare(red, cases, strict, updated=False):
    differences = schedules = 0
    for case in cases:
        legacy = not updated
        old, readers = run(red, True, case, legacy=legacy)
        actual, active = run(BINARY, False, case)
        assert old == actual
        if legacy and CASES[case][0] in WAIT and case != "large":
            assert readers.keys() == active.keys() - {"rust"}
            differences += 1
        else:
            assert readers.keys() == active.keys()
        for name in readers:
            if readers[name] != active[name]:
                schedules += 1
                print(case, name, "full-snapshot gaps", readers[name][:4], active[name][:4])
    print(f"{len(cases)} write and undo runs, {differences} separate process checks, "
          f"{schedules} different full-snapshot sequences.")
    if strict and (differences or schedules):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require identical intermediate versions and process lifetimes")
    parser.add_argument("--updated", action="store_true", help="Use the isolated #612 client")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict, args.updated)
