"""Compare filter publication and undo against a local language server."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from format_save import events, options
from welcome import BINARY, first_launch

TEXT = b"fn main() {\r\n    // abc\r\n}\r\n"
CHANGED = TEXT.replace(b"abc", b"ABC")
CASES = {
    "apply": CHANGED,
    "unchanged": TEXT,
    "nonzero": TEXT,
    "background": CHANGED,
    "stale": b"Q" + TEXT,
    "closed": None,
}


def run(exe, reference, name):
    def setup(root, env):
        (root / "alt.txt").write_text("other\n")
        command = {"unchanged": "cat", "nonzero": "printf nope; exit 2"}.get(name, "tr a-z A-Z")
        (root / "filter.sh").write_text(
            "touch started\nwhile [ ! -f go ]; do sleep .02; done\n" + command + "\n"
        )
        env["SHELL"] = "/bin/sh"

    with tempfile.TemporaryDirectory(prefix="rk-filter-", dir="/tmp") as directory:
        root = Path(directory).resolve() / "home"
        flags = options(root, "disabled")[1::2]
        source = root / "demo.rs"
        result = CASES[name]

        def count(method):
            return sum(e[1] == method for e in events(root))

        with first_launch(exe, reference, home=root, name=source.name, content=TEXT.decode(),
                          options=flags, defaults=(), prepare=setup) as (ed, _):
            ed.send("q")
            ed.wait(lambda: count("didOpen") == 1 and "NORMAL" in ed.screen and "fn main" in ed.screen)
            ed.send(":2!sh filter.sh\r", frame=False)
            ed.wait(lambda: "Jobs · all" in ed.screen and (root / "started").is_file())
            ed.send("\x1b", frame=False)
            ed.wait(lambda: "Jobs ·" not in ed.screen and "fn main" in ed.screen)
            if name == "background":
                ed.send(":e alt.txt\r", frame=False)
                ed.sees("1 other")
            elif name == "stale":
                ed.send("iQ", frame=False)
                ed.sees("Qfn main")
                ed.send("\x1b", frame=False)
                ed.wait(lambda: "NORMAL" in ed.screen and count("didChange") == 1)
            elif name == "closed":
                ed.send(":bd!\r", frame=False)
                ed.wait(lambda: count("didClose") == 1)
            (root / "go").touch()
            expected = "Shell failed" if name in ("nonzero", "stale", "closed") else "Shell finished"
            ed.sees(expected)
            notice = ed.lines[ed.rows]
            if name == "background":
                assert "1 other" in ed.screen
                ed.send(":e demo.rs\r", frame=False)
                ed.sees("fn main")
            assert source.read_bytes() == TEXT
            changes = int(result is not None and result != TEXT)
            if changes:
                ed.wait(lambda: count("didChange") == 1)
            if result is not None:
                for n, contents in enumerate([result, TEXT], 1):
                    if n == 2:
                        ed.send("u", frame=False)
                        if changes:
                            ed.wait(lambda: count("didChange") == 2)
                    ed.send(":w!\r", frame=False)
                    ed.wait(lambda: count("didSave") == n and source.read_bytes() == contents)
                    ed.saved(source)
            assert count("didChange") == 2 * changes
            assert (root / "alt.txt").read_bytes() == b"other\n"
            return notice, list(events(root))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    names = args.cases or CASES
    messages = saves = 0
    for name in names:
        original = run(args.red.resolve(), True, name)
        port = run(BINARY, False, name)
        assert original == port, (name, original, port)
        messages += len(port[1])
        saves += sum(m[1] == "didSave" for m in port[1])
    print(f"{len(names)} shell filters, {messages} language messages, {saves} saves matched.")
