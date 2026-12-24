"""Check accepted prompt histories in independent windows sharing one profile."""

import argparse
from contextlib import contextmanager, ExitStack
import fcntl
import json
from pathlib import Path
import stat
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, Editor, OFFLINE

CASES = {
    "ordered": "search", "late-write": "search", "damaged": "search",
    "search": "search", "same": "search", "command": "command", "picker": "picker",
    "full-search": "search", "full-command": "command", "full-picker": "picker",
    "quit": "command",
    "recall-command": "command", "recall-search": "search", "recall-picker": "picker",
}
NOTE = {"value": 17}
SOURCE = b"top\nalpha\nbeta\ngamma\n"


def open_editor(exe, config, work):
    args = [a for option in OFFLINE for a in ("-c", option)]
    env = {"XDG_CONFIG_HOME": str(config.parent), "XDG_CACHE_HOME": str(work / "cache")}
    return Editor(work, [*args, "demo.txt"], env=env, fresh=True, binary=exe)


@contextmanager
def windows(exe, reference, count, seed):
    with tempfile.TemporaryDirectory(prefix="rk-window-", dir="/tmp") as folder, ExitStack() as stack:
        root = Path(folder).resolve()
        config = root / "config" / ("red" if reference else "red-k1")
        config.mkdir(mode=0o700, parents=True)
        (config / "config.toml").touch()
        prefs = config / "preferences.json"
        prefs.write_text(json.dumps(dict(welcome_completed=True, last_seen_version="99.0.0", **seed)))
        prefs.chmod(0o600)
        editors = []
        sources = {}
        for i in range(count):
            work = root / f"window-{i}"
            work.mkdir()
            for name, data in (("demo", SOURCE), ("alpha", b"first choice\n"), ("beta", b"second choice\n")):
                path = work / f"{name}.txt"
                path.write_bytes(data)
                sources[path] = data
            ed = open_editor(exe, config, work)
            stack.callback(ed.close)
            ed.sees(" NORMAL ")
            ed.sees("demo.txt")
            editors.append(ed)
        yield prefs, editors
        for path, source in sources.items():
            assert path.read_bytes() == source, path


@contextmanager
def writer(prefs):
    lock = prefs.with_name(".preferences.lock")
    lock.touch(mode=0o600, exist_ok=True)
    with lock.open("r+") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def rendered(ed, condition):
    # A scan can finish by repainting only the middle of an old row. Request
    # a full frame until that row includes the actual choice or recalled text.
    refresh = 0
    start = ed.rows

    def ready():
        nonlocal refresh
        if ed.rows > start and ed.rows in ed.lines and condition():
            return True
        if time.monotonic() >= refresh:
            ed.resize(96 if ed.cols == 97 else 97, ed.rows + 1 if not refresh else ed.rows)
            refresh = time.monotonic() + .12
        return False

    ed.wait(ready)


def choice(ed, entry):
    return f"/ {entry}" in ed.screen and any(
        "›" in row and f"{entry}.txt" in row for row in ed.screen.splitlines()
    )


def prepare(ed, kind, entry):
    prefix = {"command": ":", "search": "/", "picker": "\x10"}[kind]
    ed.send(prefix + entry, frame=False)
    if kind == "picker":
        rendered(ed, lambda: choice(ed, entry))
    else:
        rendered(ed, lambda: prefix + entry in ed.lines.get(ed.rows, ""))


def recall(editors, kind, entries):
    for ed, entry in zip(editors, entries):
        if kind == "picker":
            rendered(ed, lambda: entry + ".txt" in ed.lines.get(ed.rows - 1, "")
                     and "Find Files" not in ed.screen)
            ed.send("\x10draft\x1b[104;5u", frame=False)
            rendered(ed, lambda: choice(ed, entry))
        else:
            prefix = ":" if kind == "command" else "/"
            ed.send(prefix + "\x1b[A", frame=False)
            rendered(ed, lambda: prefix + entry in ed.lines.get(ed.rows, ""))
        # Accept the same query again. A local duplicate must not jump past
        # a later entry from the other editor in the shared history.
        ed.send("\r", frame=False)
        rendered(ed, lambda: " NORMAL " in ed.lines.get(ed.rows - 1, "")
                 and "Find Files" not in ed.screen)


def read(prefs):
    assert stat.S_IMODE(prefs.stat().st_mode) == 0o600
    return json.loads(prefs.read_bytes())


def replaced(exe, reference, damaged):
    with windows(exe, reference, 1, {"search_history": ["seed"]}) as (prefs, editors):
        ed, = editors
        prepare(ed, "search", "alpha")
        replacement = (b'{"welcome_completed":true,"search_history":["late"],'
                       b'"plugin_storage":{"notes":{"value":17}},"unfinished":')
        prefs.write_bytes(replacement if damaged else replacement + b'0}')
        ed.send("\r", frame=False)
        rendered(ed, lambda: " NORMAL " in ed.screen and "2:1" in ed.lines.get(ed.rows - 1, ""))
        ed.quit(":q\r")
        if damaged:
            if prefs.read_bytes() == replacement:
                return "retained"
            data = read(prefs)
            assert reference and data["search_history"] == ["seed", "alpha"], data
            assert "notes" not in data["plugin_storage"], data
            return "replaced"
        data = read(prefs)
        assert data["plugin_storage"]["notes"] == NOTE, data
        assert data["search_history"] == ["late", "alpha"], data
        return data["search_history"]


def run(exe, reference, case):
    if case in ("late-write", "damaged"):
        return replaced(exe, reference, case == "damaged")
    kind = CASES[case]
    initial = [f"item-{i}" for i in range(100)] if case.startswith("full-") else ["zero"]
    seed = {"plugin_storage": {"notes": NOTE}, "picker_history": {"unrelated": ["keep"]}}
    field = kind + "_history"
    if kind == "picker":
        seed[field]["find_files"] = initial
    else:
        seed[field] = initial

    def history():
        value = read(prefs)[field]
        return value["find_files"] if kind == "picker" else value

    with windows(exe, reference, 1 if case == "quit" else 2, seed) as (prefs, editors):
        first = editors[0]
        entries = ["2", "3"] if kind == "command" else ["alpha", "beta"]
        if case == "ordered" or case.startswith("recall-"):
            if case == "ordered":
                entries.append("gamma")
            for ed, entry in zip([*editors, first], entries):
                prepare(ed, kind, entry)
                ed.send("\r", frame=False)
                ed.wait(lambda: entry in history())
            if case.startswith("recall-"):
                recall(editors, kind, entries)
            assert history() == ["zero", *entries], history()
        else:
            if case == "quit":
                entries = ["qa!"]
            elif case == "same":
                entries = ["alpha", "alpha"]
            for ed, entry in zip(editors, entries):
                prepare(ed, kind, entry)
            with writer(prefs):
                for ed in editors:
                    ed.send("\r", frame=False)
                # Deliberately keep the lock past several non-blocking retries.
                first.pump_for(.15)
                assert history() == initial
            if case == "quit":
                first.wait(lambda: first.proc.poll() is not None)
                assert first.proc.returncode == 0
                first.check_modes()
            else:
                for ed, entry in zip(editors, entries):
                    if kind == "picker":
                        rendered(ed, lambda: entry + ".txt" in ed.lines.get(ed.rows - 1, ""))
                    ed.wait(lambda: entry in history())
            # The scheduler can choose either writer first. Only the two new
            # entries may switch places. Every older entry stays in order.
            expected = (initial + list(dict.fromkeys(entries)))[-100:]
            actual = history()
            assert actual == expected or (
                len(set(entries)) == 2 and actual == expected[:-2] + entries[::-1]
            ), actual
        saved = history()
        if case != "quit":
            for ed in editors:
                ed.quit()
        final = read(prefs)
        assert final["plugin_storage"]["notes"] == NOTE
        assert final["picker_history"]["unrelated"] == ["keep"]
        assert history() == (saved + (["qa!"] if kind == "command" and case != "quit" else []))[-100:]
        return saved


def compare(red, cases, strict=False):
    reordered = corrected = 0
    for case in cases:
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        if expected == actual:
            continue
        if case == "damaged":
            assert (expected, actual) == ("replaced", "retained")
            corrected += 1
        else:
            assert expected[:-2] == actual[:-2] and expected[-2:] == actual[-2:][::-1]
            reordered += 1
    print(f"{len(cases)} shared profile checks. Writer order changes = {reordered}. "
          f"Damaged profiles preserved only by K1 = {corrected}.")
    if strict and (reordered or corrected):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
