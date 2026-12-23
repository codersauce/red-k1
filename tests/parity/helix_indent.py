"""Check Helix's first indent decision, edits and undo using real terminal sessions."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from welcome import BINARY, first_launch


CASES = {}
for extension in ("md", "txt", "rs", "lua", "ts", "sh", "go", "xyz", "py", "c", "html", "json", "jsx", "diff", ""):
    name = "doc." + extension if extension else "doc"
    CASES[extension or "plain"] = (name, "", "", "")
for extension in ("rs", "lua", "py", "txt", "md"):
    for syntax in ("off", "lua", "rust"):
        CASES[extension + "-" + syntax] = ("doc." + extension, "", ":syntax " + syntax + "\r", "")
for extension in ("lua", "rs", "txt", "foo"):
    for setting, config in (
        ("global", "shiftwidth=7\n"),
        ("tabs", "expandtab=false\n"),
        ("local", f'[languages.custom]\nindent_width=3\nextensions=["{extension}"]\n'),
    ):
        CASES[extension + "-" + setting] = ("doc." + extension, config, "", "")
for label, prefix in (
    ("space", "first\n   nested\n"),
    ("tab", "first\n\tnested\n"),
    ("mixed", "first\n    item\n       \t  \n        nested\n"),
    ("unicode", "first\n   item\n     \u2003\u00a0\n      nested\n"),
    ("tie", "first\n  a\n     b\n"),
    ("long", "first\n" + " " * 257 + "ignored\n   active\n"),
    ("late", "first\n" * 1000 + "   ignored\n"),
):
    CASES["document-" + label] = ("doc.rs", "", "ge", prefix)


def run(exe, reference, root, case):
    name, config, keys, prefix = CASES[case]
    text = prefix + "hello\nworld\n"
    path = root / name

    def setup(home, env):
        target = home / ("config/red" if reference else "config/red-k1")
        target.mkdir(parents=True)
        (target / "config.toml").write_text(config)

    with first_launch(exe, reference, home=root, name=name, content=text, prepare=setup,
                      expect_welcome=False, options=["editing_model=helix", "formatting.on_save=false"]) as (ed, _):
        ed.sees("first" if prefix else "hello")
        if keys:
            ed.send(keys, frame=False)
            settle(ed, 0.13)
        ed.send(">", frame=False)
        ed.sees("[+]")
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: path.read_bytes() != text.encode())
        indented = path.read_bytes()
        ed.send("u", frame=False)
        ed.sees("[+]")
        ed.send(":w!\r", frame=False)
        ed.wait(lambda: path.read_bytes() == text.encode())
        return indented


def compare(red, cases):
    failed = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-unit-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            expected = run(red, True, root / "reference", case)
            actual = run(BINARY, False, root / "k1", case)
            if actual != expected:
                failed += 1
                print(case, "Rust", expected[-50:], "K1", actual[-50:], flush=True)
    print(f"{len(cases)-failed}/{len(cases)} Helix indents matched, with exact restoration after undo.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
