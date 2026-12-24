"""Compare matching delimiters while the completion filter has no hits."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, saved_grid, send_step
from welcome import BINARY, first_launch


CASES = {
    "heading": ("md", "[next](c.md)\n", "I# N"),
    "link": ("md", "[next](c.md)\n", "iN"),
    "reference": ("md", "[next]\n", "iN"),
    "rust": ("rs", "[next]\n", "iN"),
    "plain": ("txt", "[next]\n", "iN"),
    "round": ("txt", "(next)\n", "iN"),
    "curly": ("txt", "{next}\n", "iN"),
    "second": ("txt", "next\n[]\n", "jiN"),
    "lua": ("lua", "(next)\n", "iN"),
    "match": ("txt", "now\n[]\n", "jiN"),
}
for name in ("heading", "plain", "second"):
    CASES["off-" + name] = CASES[name]


def run(exe, rust, case, home):
    ext, source, opening = CASES[case]
    automatic = not case.startswith("off-")
    options = ["key_hints.enabled=false", "formatting.on_save=false",
               f"completion.auto_trigger={str(automatic).lower()}"]
    row = 2 if opening.startswith("j") else 1
    left = source.splitlines()[row - 1][0]
    prefix = "# " if opening.startswith("I") else ""
    path = home / ("file." + ext)
    frames, writes = [], []
    with first_launch(exe, rust, home=home, name=path.name, content=source, options=options) as (ed, _):
        ed.send("q", frame=False)
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)

        def capture(letters, popup):
            wanted = prefix + letters
            ed.wait(lambda: (wanted + left in ed.lines.get(row, "") and ("╭─" in ed.screen) == popup))
            settle(ed, .13)
            frames.append(saved_grid(ed, path))

        def save(expected):
            before, previous = ed.frames, path.read_bytes()
            ed.send(":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=previous)
            ed.saved(path)
            assert path.read_bytes() == expected
            writes.append(expected)
            frames.append(saved_grid(ed, path))

        send_step(ed, opening)
        capture("N", automatic)
        for key, letters in (("o", "No"), ("w", "Now"), (" ", "Now "),
                             ("\x7f", "Now"), ("\x7f", "No"), ("\x7f", "N"), ("o", "No")):
            send_step(ed, key)
            capture(letters, automatic and (letters == "N" or (case == "match" and letters != "Now ")))
        if automatic:
            send_step(ed, "\x05")
            capture("No", False)
        ed.send("\x1b", frame=False)
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NORMAL"))
        save(source.replace(left, prefix + "No" + left, 1).encode())
        ed.send("u", frame=False)
        ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
        save(source.encode())
    return frames, writes


def compare(red, names):
    seen = wrong = saves = 0
    for case in names:
        with tempfile.TemporaryDirectory(prefix="rk-filter-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            before, files = run(red, True, case, home)
            home.rename(home.with_name("old"))
            after, results = run(BINARY, False, case, home)
            assert files == results
            saves += len(files)
            for index, (a, b) in enumerate(zip(before, after, strict=True)):
                seen += 1
                if diff := difference(a, b):
                    print(case, index, diff)
                    wrong += 1
    print(f"{len(names)} completion filters, {seen-wrong}/{seen} styled screens, {saves} saves per editor.")
    if wrong:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
