"""Compare manual inline proposals, their review controls and the exact edited bytes."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from inline_review import prepare
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

SOURCE = "first\nsecond\nthird\n"
ESC = "\x1b"
ROUTES = {
    "hide": [ESC],
    "decline": ["d"],
    "decline-diff": ["v", "d"],
    "back": ["\r", ESC, "v", ESC, ESC],
    "apply": ["\r", "a", ESC],
    "undo": ["v", "a", "u"],
    "keep": ["v", "a", "k"],
    "keys": ["a", "s", "q", "\x03", ESC],
    "paste": ["\x1b[200~va\x1b[201~", "v", "\x1b[200~a\x1b[201~", ESC, ESC],
    "help": [ESC + "OP", ESC, ESC],
    "diff-help": ["v", ESC + "OP", ESC, ESC, ESC],
    "agent-off": ["A", ESC],
    "recheck": ["r", ESC, "d"],
    "quit-diff": ["v", "q", ESC],
    "narrow": [(45, 15), "v", (93, 27), ESC, ESC],
    "resize": ["v", (58, 16), (126, 38), "a", "u"],
}
CASES = {f"{scope}-{route}": (scope, route) for scope in ("line", "wider") for route in ROUTES}


def run(binary, reference, root, scope, route, filename="sample.txt"):
    options = ["disable_ai=false", "agent.backend=codex", 'agent.command="codex"',
               "agent.auto_apply_inline_edits=false", "formatting.on_save=false"]
    prompt = "wider" if scope == "wider" else "replace the color line"
    with first_launch(binary, reference, options=options, home=root, name=filename,
                      content=SOURCE, prepare=prepare) as (ed, _):
        source = root / filename
        ed.send("q")
        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        ed.send(" i", frame=False)
        ed.sees("Inline assist")
        ed.send(prompt + "\r", frame=False)
        ed.sees("Review required" if scope == "wider" else "Result ready")
        frames = []
        for index, step in enumerate([None, *ROUTES[route]]):
            if isinstance(step, tuple):
                ed.resize(*step)
            elif step is not None:
                ed.send(step, frame=False)
            if index == len(ROUTES[route]):
                # A dialog can be gone before its underlying status is repainted.
                ed.wait(lambda: "NORMAL" in ed.screen and not any(
                    marker in ed.screen for marker in ("Enter review", "Applied to buffer", "Unsent inline prompt")
                ))
            settle(ed, .18)
            frames.append((*grid(ed), styled_cells(ed)))
            assert source.read_bytes() == SOURCE.encode()
        assert "NORMAL" in ed.screen and "Enter review" not in ed.screen, (scope, route, ed.screen)
        expected = SOURCE
        if route in ("apply", "keep"):
            expected = "red\nblue\nthird\n" if scope == "wider" else "Edited\nsecond\nthird\n"
        copy = root / "reviewed.txt"
        ed.send(":w reviewed.txt\r", frame=False)
        ed.wait(lambda: copy.exists() and "written" in ed.lines.get(ed.rows, ""))
        assert copy.read_bytes() == expected.encode(), (route, copy.read_bytes())
        assert source.read_bytes() == SOURCE.encode()
        events = (root / "provider.events").read_text().splitlines()
        assert sum(json.loads(row).get("method") == "turn/start" for row in events) == 1
        return frames


def literal_paths(red):
    # The status line and the edit must refer to the same target even when
    # marker characters would be valid emphasis in ordinary Markdown.
    for directory in ("_src_", "tail_", "xsrcx"):
        with tempfile.TemporaryDirectory(prefix="rkready", suffix="xx", dir="/tmp") as folder:
            root = Path(folder).resolve() / "work"
            filename = f"{directory}/sample.txt"
            trials = []
            for binary, reference in ((red, True), (BINARY, False)):
                frames = run(binary, reference, root, "wider", "apply", filename)
                lines, _, _, cells = frames[1]
                shown = "src" if reference and directory == "_src_" else directory
                target = f"{root}/{shown}/sample.txt:1–2"
                assert sum(target in line for line in lines) == 2, lines
                assert filename in lines[-2]
                underlined = "".join(c for _, _, c, flags, *_ in cells if b"4;" in flags)
                if reference and directory == "_src_":
                    assert underlined == "/sample.txt:1–2" * 2, underlined
                elif reference and directory == "tail_":
                    assert underlined == target.replace("tail_", "tail") * 2, underlined
                else:
                    assert underlined == target * 2, underlined
                assert (root / "src/sample.txt").read_bytes() == b"untouched\n"
                if reference:
                    root.rename(root.with_name("reference"))
                trials.append(frames)
            assert trials[0][0] == trials[1][0]
            assert trials[0][2:] == trials[1][2:]
            assert (trials[0][1] == trials[1][1]) == (directory == "xsrcx")
    print("3 wider path reviews, 10 direct frames, 2 independent path checks and 3 writes per editor.")


def compare(red, names):
    total = 0
    for name in names:
        # Keep the random component inside a word. The path tests below
        # exercise ending underscores explicitly instead of by chance.
        with tempfile.TemporaryDirectory(prefix="rkready", suffix="xx", dir="/tmp") as directory:
            root = Path(directory).resolve() / "work"
            old = run(red, True, root, *CASES[name])
            root.rename(root.with_name("reference"))
            new = run(BINARY, False, root, *CASES[name])
            for i, (left, right) in enumerate(zip(old, new, strict=True)):
                assert left == right, (name, i, difference(left, right))
                total += 1
    print(f"{len(names)} inline reviews, {total} styled screens and {len(names)} explicit writes per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--paths", action="store_true")
    args = parser.parse_args()
    if args.paths:
        literal_paths(args.red.resolve())
    else:
        compare(args.red.resolve(), args.cases or CASES)
