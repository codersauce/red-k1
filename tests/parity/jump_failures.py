"""Check which line gets deleted when a mapped jump cannot reach its target."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from lua_host import frame
from terminal_views import difference
from welcome import BINARY, first_launch

TEXT = b"zero\none\ntwo\n"
FIRST = b"one\ntwo\n"
LAST = b"zero\none\n"
OPTIONS = [
    "key_hints.enabled=false", "formatting.on_save=false", "completion.auto_trigger=false",
    'keys.normal.Q=["JumpBack","DeleteCurrentLine"]',
    'keys.normal.W=["JumpForward","DeleteCurrentLine"]',
    'keys.normal.E=["JumpBack","JumpBack","DeleteCurrentLine"]',
]
# Preparatory motion, input, expected warning in K1, reference save.
CASES = {
    "back": ("", "Q", "at start", FIRST),
    "forward": ("", "W", "at end", FIRST),
    "macro": ("", "@a", "at start", FIRST),
    "nested": ("", "@b", "at start", FIRST),
    "last": ("G", "W", "at end", LAST),
    "partial": ("G", "E", "at start", FIRST),
    "reached": ("G", "Q", "", FIRST),
    "macro-reached": ("G", "@a", "", FIRST),
    "manual": ("", "\x0f", "", FIRST),
}


def trial(exe, reference, name, root):
    prefix, keys, warning, old = CASES[name]
    file = root / "trial.txt"
    expected = old if reference or not warning else TEXT
    with first_launch(exe, reference, name=file.name, home=root, options=OPTIONS, content=TEXT.decode()) as (ed, _):
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        if keys.startswith("@"):
            ed.send(":register a <C-o>dd\r")
            if keys == "@b":
                ed.send(":register b @a\r")
        if prefix:
            ed.send(prefix, frame=False)
        ed.sees("3:1" if prefix else "1:1")
        settle(ed, .12)
        ed.send(keys, frame=False)
        if name == "manual":
            ed.sees("at start of jump list")
            ed.send("dd", frame=False)
        if expected == TEXT:
            ed.sees(warning + " of jump list")
        else:
            ed.sees("[+]")
        settle(ed, .12)
        assert ("[+]" in ed.screen) == (expected != TEXT), (name, ed.screen)
        assert file.read_bytes() == TEXT
        result = frame(ed)
        ed.send(":w!\r", frame=False)
        ed.saved(file)
        assert file.read_bytes() == expected, (name, file.read_bytes())
        if expected != TEXT:
            n = ed.frames
            ed.send("u:w!\r", frame=False)
            ed.wait_for_write(file, after=n, previous=expected)
            assert file.read_bytes() == TEXT
        return result, expected


def compare(red, names, strict):
    controls = shared = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-jump-") as t:
            root = Path(t).resolve() / "trial"
            left, before = trial(red, True, name, root)
            root.rename(root.with_name("old"))
            right, after = trial(BINARY, False, name, root)
        if CASES[name][2] and not strict:
            assert before != after and after == TEXT, name
            controls += 1
        else:
            assert before == after, (name, before, after)
            assert not (diff := difference(left, right)), (name, diff)
            shared += 1
    print(f"{len(names)} jump histories, {shared} identical screens, {controls} protected targets, "
          f"{2 * len(names)} Rust and {2 * len(names) - controls} K1 saves including undo.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
