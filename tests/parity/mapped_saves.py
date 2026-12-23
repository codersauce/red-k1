"""Compare mapped writes against disk, independent undo and the next edit."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from mapped_files import ESC, F6
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

INITIAL = b"alpha\n"
FIRST = b"Xalpha\n"
OTHER = b"beta\n"
EXISTING = b"existing\n"
CASES = {}
ACTIONS = {
    "save": '"Save"',
    "force": '"ForceSave"',
    "all": '"SaveAll"',
    "all-force": '"ForceSaveAll"',
    "new": '{SaveAs="dest.txt"}',
    "new-force": '{ForceSaveAs="dest.txt"}',
    "refuse": '{SaveAs="dest.txt"}',
    "overwrite": '{ForceSaveAs="dest.txt"}',
    "open": '{SaveAs="dest.txt"}',
    "open-force": '{ForceSaveAs="dest.txt"}',
    "reload": "{ReloadFile=false}",
    "reload-force": "{ReloadFile=true}",
}
VISUAL = {"visual": "0vl", "visual_line": "0V", "visual_block": "0\x16l"}
for action in ACTIONS:
    for mode in ("normal", "insert", *VISUAL):
        CASES[action + "-" + mode] = (action, mode, False)
for mode in ("normal", "insert"):
    for action in ("all", "all-force"):
        CASES["two-" + action + "-" + mode] = (action, mode, True)


def run(exe, reference, home, case):
    action, mode, multiple = CASES[case]
    src = home / "a.txt"
    dest = home / "dest.txt"
    other = home / "b.txt"
    flags = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false",
             "formatting.trim_trailing_whitespace=false", f"keys.{mode}.F6={ACTIONS[action]}"]
    existing = action in ("refuse", "overwrite", "open", "open-force")
    startup = ["a.txt"]
    if action.startswith("open"):
        startup.append("dest.txt")
    if multiple:
        startup.append("b.txt")

    def prepare(root, env):
        src.write_bytes(INITIAL)
        other.write_bytes(OTHER)
        if existing:
            dest.write_bytes(EXISTING)

    frames, disk = [], []
    with first_launch(exe, reference, name="sentinel", home=home, content="untouched\n",
                      options=flags, prepare=prepare, startup_args=startup) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")

        def take(key):
            ed.send(key, frame=False)
            settle(ed, 0.16)
            frames.append((*grid(ed), styled_cells(ed)))
            disk.append((src.read_bytes(), other.read_bytes(), dest.read_bytes() if dest.exists() else None))

        if multiple:
            for key in (":bn\r", "iZ", ESC, ":bp\r"):
                take(key)
        take("iX")
        if mode != "insert":
            take(ESC)
        if mode in VISUAL:
            take(VISUAL[mode])
        if case == "reload-force-normal":
            # Match the column of the Insert caret before reloading.
            take("l")
        take(F6)
        expected_source = FIRST if action in ("save", "force", "all", "all-force") else INITIAL
        expected_other = b"Z" + OTHER if multiple else OTHER
        expected_target = FIRST if action in ("new", "new-force", "overwrite") else EXISTING if existing else None
        if reference:
            assert disk[-1] == (expected_source, expected_other, expected_target), (case, disk[-1])
        if mode == "insert":
            take("Y")
        if mode != "normal":
            take(ESC)
        for step in ("u", "u", "\x12"):
            take(step)
        if action == "reload-force" and mode == "insert":
            # The reload and first insertion must remain independent.
            # Rust merges them, losing the undo step containing X.
            assert frames[-3][0][0].strip() == "1 alpha"
            earlier = "alpha" if reference else "Xalpha"
            assert frames[-2][0][0].strip() == "1 " + earlier, (case, frames[-2][0][0])
    return frames, disk


def compare(red, names, strict):
    screens = corrected = snapshots = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-map-save-") as tmp:
            home = Path(tmp).resolve() / "test"
            before, original = run(red, True, home, name)
            home.rename(home.with_name("reference"))
            after, actual = run(BINARY, False, home, name)
            for i, (expected, observed) in enumerate(zip(original, actual, strict=True)):
                if expected != observed:
                    print(name, i, "files", expected, observed)
                    failures += 1
                    break
                snapshots += 1
            for i, (a, b) in enumerate(zip(before, after, strict=True)):
                if name == "reload-force-insert" and i == len(before) - 2 and not strict:
                    # An undo of the reload should match Red's Normal-mode
                    # control at the same column, including the dirty flag.
                    control, _ = run(red, True, home.with_name("control"), "reload-force-normal")
                    assert a[0][0].strip() == "1 alpha" and a[1] == (5, 1)
                    assert b[0][0].strip() == "1 Xalpha" and b[1] == (6, 1)
                    assert not difference(control[-3], b), difference(control[-3], b)
                    corrected += 1
                    continue
                diff = difference(a, b)
                if diff:
                    print(name, i, diff)
                    failures += 1
                else:
                    screens += 1
    print(f"{len(names)} mappings, {screens} matching screens, {corrected} corrected, "
          f"{snapshots} disk checks, {failures} differences.")
    return not failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
