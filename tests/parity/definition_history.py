"""Delay a definition and verify navigation order, cursor positions, edits and undo."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_language import SERVER, requests, settle
from lua_host import frame
from terminal_views import difference
from welcome import BINARY, first_launch

TEXT = "zero\n  bar();\nlast\nend\n"
BACK, FORWARD = "\x0f", "\t"
F6 = "\x1b[17~"
CASES = {
    "back": ("", BACK, "hold", "1:1", "2:3"),
    "forward": ("", FORWARD, "hold", "2:3", "2:3"),
    "return": ("", BACK + FORWARD, "hold", "2:3", "2:3"),
    "older": ("G", BACK, "hold", "4:1", "2:3"),
    "two": ("G", BACK * 2, "hold", "1:1", "4:1"),
    "count": ("G", "2" + BACK, "hold", "1:1", "4:1"),
    "mapped": ("G", F6, "hold", "4:1", "2:3"),
    "mapped-empty": ("G", F6, "hold-empty", "1:1", "4:1"),
    "mapped-return": ("G", F6 + FORWARD, "hold", "2:3", "2:3"),
    "mapped-back": ("G", F6 + BACK, "hold", "1:1", "4:1"),
    "mapped-twice": ("G", F6 + F6, "hold", "1:1", "4:1"),
    "encoded": ("G", "\x1b[111;5u", "hold", "4:1", "2:3"),
    "empty": ("G", BACK, "hold-empty", "1:1", "4:1"),
    "empty-end": ("G", FORWARD, "hold-empty", "4:1", "4:1"),
    "error": ("G", "", "hold-error", "4:1", "4:1"),
    "error-waiting": ("G", BACK, "hold-error", "4:1", "4:1"),
}
OPTIONS = ["key_hints.enabled=false", "lsp.enabled=true", "formatting.on_save=false",
           "completion.auto_trigger=false", 'keys.normal.F6="JumpBack"',
           f"lsp.servers.rust.command={json.dumps(sys.executable)}"]


def trial(exe, reference, name, root):
    initial, waiting, behavior, landed, next_step = CASES[name]
    file = root / "trial.rs"
    options = [*OPTIONS, f"lsp.servers.rust.args={json.dumps([str(SERVER), behavior])}"]
    rejected = behavior == "hold-error"
    with first_launch(exe, reference, name=file.name, options=options, home=root, content=TEXT) as (ed, _):
        def position():
            parts = ed.lines.get(ed.rows - 1, "").split()
            return parts[-1] if parts else ""

        def at(want):
            ed.wait(lambda: position() == want)
            settle(ed, .12)
            assert position() == want and "[+]" not in ed.screen, (name, want, ed.screen)
            return frame(ed)

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait((root / "opened").exists)
        if initial:
            ed.send(initial, frame=False)
        start = "4:1" if initial else "1:1"
        screens = [at(start)]
        ed.send("gd", frame=False)
        ed.wait((root / "blocked").exists)
        if waiting:
            ed.send(waiting, frame=False)
        screens.append(at(start))
        assert file.read_bytes() == TEXT.encode()
        (root / "release").touch()
        ed.wait((root / "sent").exists)
        if rejected:
            ed.sees("Go to definition failed")
        settle(ed, .22)
        screens.append(at(landed))
        method, params = requests(root)[0]
        assert len(requests(root)) == 1 and method == "textDocument/definition"
        assert params["textDocument"]["uri"] == file.as_uri()
        assert params["position"] == {"line": (3 if initial else 0), "character": 0}

        # A failed result can strand later jump commands in Red. Check
        # the next real edit at the visible location in each editor.
        if rejected:
            ed.send(BACK, frame=False)
            screens.append(at("4:1" if reference else "1:1"))
            expected = TEXT.replace("end", "nd") if reference else TEXT.replace("zero", "ero")
        else:
            ed.send(FORWARD, frame=False)
            screens.append(at(next_step))
            expected = TEXT.replace("end", "nd") if next_step == "4:1" else TEXT.replace("bar", "ar")

        for key, body in (("x", expected), ("u", TEXT)):
            n, old = ed.frames, file.read_bytes()
            ed.send(key + ":w!\r", frame=False)
            ed.wait_for_write(file, after=n, previous=old)
            assert file.read_bytes() == body.encode(), (name, body, file.read_bytes())
            ed.saved(file, badge="[1 missed · :messages]" if rejected else "")
        return screens, expected


def compare(red, names, strict):
    same = controls = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-j-") as t:
            root = Path(t).resolve() / "src"
            original, left = trial(red, True, name, root)
            root.rename(root.with_name("previous"))
            current, right = trial(BINARY, False, name, root)
        for i, (a, b) in enumerate(zip(original, current, strict=True)):
            if name.startswith("error") and i == 3 and not strict:
                assert left != right and a[1] == (5, 4) and b[1] == (5, 1)
                controls += 1
            else:
                assert not (diff := difference(a, b)), (name, i, diff)
                same += 1
    print(f"{len(names)} delayed jumps, {same} direct screens, {controls} separate targets, "
          f"{len(names) * 2} verified saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
