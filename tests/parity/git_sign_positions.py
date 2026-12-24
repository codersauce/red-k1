"""Check staged line numbers through local insertions, deletions and a final clean refresh."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import git, settle
from git_selected_lines import APART, BASE, FIRST, PAIR
from git_sign_colors import SignChecks, colors
from lua_host import frame
from welcome import BINARY, first_launch

HEADER = "heading\n"
# Contents of HEAD, index, and worktree. Expected marks are one-based.
CASES = {
    "insert": (APART, PAIR, HEADER + PAIR,
               {1: "+", 2: "┃", 13: "┃"}, {1: "+", 3: "┃", 14: "┃"}),
    "remove": (HEADER + APART, HEADER + PAIR, PAIR,
               {1: "‾", 3: "┃", 14: "┃"}, {1: "‾", 2: "┃", 13: "┃"}),
    "middle": (APART, PAIR, PAIR.replace("stable 05", "new middle\nstable 05"),
               {2: "┃", 8: "+", 13: "┃"}, {2: "┃", 8: "+", 14: "┃"}),
    "opposite": (APART, PAIR, HEADER + PAIR.replace("stable 05\n", ""),
                 {1: "+", 2: "┃", 8: "_", 13: "┃"}, {1: "+", 3: "┃", 8: "_", 13: "┃"}),
    "overlap": (APART, PAIR, PAIR.replace("one NEW", "one local"),
                {2: "~", 13: "┃"}, {2: "~", 13: "┃"}),
    "clean": (BASE, BASE, FIRST, {2: "~"}, {2: "~"}),
    "split": None,
}


def split_trial(exe, reference, root):
    # The two files move the same staged rows in opposite directions.
    fixtures = [CASES["insert"], CASES["remove"]]
    paths = [root / "a.txt", root / "b.txt"]

    def setup(home, env):
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        git(home, env, "init", "-qb", "main")
        (home / ".git/info/exclude").write_text("/config/\n/cache/\n/data/\n/state/\n")
        for step in range(3):
            for path, case in zip(paths, fixtures, strict=True):
                path.write_bytes(case[step].encode())
            if step != 2:
                git(home, env, "add", "a.txt", "b.txt", "demo.txt")
            if step == 0:
                git(home, env, "commit", "-qm", "Base")
        assert not git(home, env, "remote")

    def side(shot, left):
        # Split the entire grid, including its divider and status rows.
        x0 = 0 if left else 48
        rows = [row[x0:x0 + 48] for row in shot[0]]
        cells = [(y, x - x0, *rest) for y, x, *rest in shot[3] if x0 <= x < x0 + 48]
        return rows, shot[1], shot[2], cells

    with first_launch(exe, reference, home=root, prepare=setup, enable_plugins=("git",)) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        ed.send(":e a.txt\r", frame=False)
        ed.sees("a.txt")
        ed.sees("┃")
        ed.send(":vs b.txt\r", frame=False)
        ed.sees("b.txt")
        ed.send(":GitRefresh\r", frame=False)
        expected = {(line, pos): ch for pos, case in zip((0, 48), fixtures, strict=True)
                    for line, ch in case[3 if reference else 4].items()}

        def markers():
            return {(line, x): row[x] for line, row in ed.lines.items() if line <= 15
                    for x in (0, 48) if len(row) > x and row[x] in "+~┃_‾▁▔"}

        ed.wait(lambda: markers() == expected, timeout=10)
        settle(ed, .25)
        assert markers() == expected
        shot = frame(ed)
        for path, case in zip(paths, fixtures, strict=True):
            assert path.read_bytes() == case[2].encode()
            assert git(root, ed.env, "show", ":" + path.name) == case[1].encode()
            assert git(root, ed.env, "show", "HEAD:" + path.name) == case[0].encode()
        return [side(shot, left) for left in (True, False)]


def trial(exe, reference, root, name):
    if name == "split":
        return split_trial(exe, reference, root)
    base, staged, working, published, corrected = CASES[name]
    file = root / "sample.txt"
    shots = []

    def prepare(home, env):
        env["GIT_CONFIG_NOSYSTEM"] = "1"
        git(home, env, "init", "-qb", "main")
        (home / ".git/info/exclude").write_text("/config/\n/cache/\n/data/\n/state/\n")
        file.write_bytes(base.encode())
        git(home, env, "add", file.name, "demo.txt")
        git(home, env, "commit", "-qm", "Base")
        file.write_bytes(staged.encode())
        git(home, env, "add", file.name)
        file.write_bytes(working.encode())
        assert not git(home, env, "remote")

    flags = ["key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, home=root, options=flags, prepare=prepare, enable_plugins=("git",)) as (ed, _):
        def check(text, want):
            def marks():
                return {i: line[0] for i, line in ed.lines.items() if i <= len(text.splitlines())
                        and line and line[0] in "+~┃_‾▁▔"}

            ed.wait(lambda: marks() == want and all(ed.lines.get(i, "").endswith(f"{i} {line}")
                                                     for i, line in enumerate(text.splitlines(), 1)), timeout=8)
            settle(ed, .18)
            assert marks() == want, (name, marks(), want)
            shot = frame(ed)
            for y, x, ch, attr, fg, bg in shot[3]:
                if x or y not in want:
                    continue
                assert not attr and ch == want[y] and bg == b"16;16;20"
                palette = colors(False)
                if reference:
                    assert fg in (palette["_"], palette["▁"]), (name, y, fg)
                else:
                    assert fg == palette["change" if ch == "┃" else ch], (name, y, fg)
            assert file.read_bytes() == text.encode()
            assert git(root, ed.env, "show", ":sample.txt") == staged.encode()
            assert git(root, ed.env, "show", "HEAD:sample.txt") == base.encode()
            shots.append(shot)

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.send(":e sample.txt\r", frame=False)
        ed.sees("sample.txt")
        check(working, published if reference else corrected)
        if name == "clean":
            ed.send("j hr", frame=False)
            ed.sees("y Reset hunk")
            ed.send("y", frame=False)
            ed.sees("one old")
            ed.send(":GitRefresh\r", frame=False)
            settle(ed, .4)
            check(base, published if reference else {})
    return shots


def compare(red, names, strict):
    checked = 0
    marks = SignChecks(strict)
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="g-mark-") as folder:
            root = Path(folder).resolve() / "repo"
            original = trial(red, True, root, name)
            root.rename(root.with_name("first"))
            after = trial(BINARY, False, root, name)
        for index, (a, b) in enumerate(zip(original, after, strict=True)):
            which = ("insert", "remove")[index] if name == "split" else name
            old, new = CASES[which][-2:]
            if name == "clean" and index:
                new = {}
            moves = {row: (old.get(row, " "), new.get(row, " ")) for row in old.keys() | new.keys()
                     if old.get(row) != new.get(row)}
            assert not (diff := marks.check(a, b, moves=moves)), (name, diff)
            checked += 1
    marks.report()
    print(f"{len(names)} mixed Git histories, {checked} independently verified pane views, "
          f"{checked} working file, index and HEAD checks per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
