"""Confirm that each completed replacement reaches a local language server as one change."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import events, options
from git_dashboard import settle
from welcome import BINARY, first_launch

TEXT = "// 👋 key=a key=b\r\n// café key=c\r\n"
ALL = TEXT.replace("key=", "🔑:")
CASES = {
    "all": (r":%s/key=(\w)/🔑:$1/g", "", ALL),
    "confirm": (r":%s/key=(\w)/🔑:$1/gc", "yna", ALL.replace("🔑:b", "key=b")),
    "last": (r":%s/key=(\w)/🔑:$1/gc", "nl", TEXT.replace("key=b", "🔑:b")),
    "quit": (r":%s/key=(\w)/🔑:$1/gc", "yq", TEXT.replace("key=a", "🔑:a")),
    "lines": (r":%s/key=/\r/g", "", TEXT.replace("key=", "\r\n")),
    "cancel": (r":%s/key=(\w)/🔑:$1/gc", "nq", TEXT),
    "unchanged": (":%s/key/key/g", "", TEXT),
    "missing": (":%s/nope/X/ge", "", TEXT),
    "invalid": (":%s/key=/X/xyz", "", TEXT),
}


def run(exe, reference, name):
    command, decisions, result = CASES[name]
    with tempfile.TemporaryDirectory(prefix="rk-sub-", dir="/tmp") as directory:
        root = Path(directory).resolve() / "home"
        source = root / "demo.rs"

        def count(method):
            return sum(event[1] == method for event in events(root))

        flags = options(root, "disabled")[1::2]
        with first_launch(exe, reference, home=root, name=source.name, content=TEXT, options=flags, defaults=()) as (ed, _):
            ed.send("q")
            ed.wait(lambda: count("didOpen") == 1 and "NORMAL" in ed.screen)
            ed.send(command + "\r", frame=False)
            for decision in decisions:
                ed.sees("replace with")
                settle(ed, 0.09)
                assert count("didChange") == 0 and source.read_bytes() == TEXT.encode()
                ed.send(decision, frame=False)
            settle(ed, 0.16)
            assert "replace with" not in ed.screen
            changed = int(TEXT != result)
            if changed:
                ed.wait(lambda: count("didChange") == 1)
            assert source.read_bytes() == TEXT.encode()
            for number, body in enumerate([result, TEXT], 1):
                if number == 2:
                    ed.send("u", frame=False)
                    if changed:
                        ed.wait(lambda: count("didChange") == 2)
                ed.send(":w!\r", frame=False)
                ed.wait(lambda: count("didSave") == number and source.read_bytes() == body.encode())
                ed.saved(source)
            assert count("didChange") == 2 * changed
            return list(events(root))


def compare(red, names):
    total = 0
    for name in names:
        old = run(red, True, name)
        new = run(BINARY, False, name)
        assert old == new, (name, old, new)
        total += len(old)
    print(f"{len(names)} substitutions, {total} language messages and {2*len(names)} exact saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
