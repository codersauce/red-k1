"""Compare user highlight queries, including unmatched text after edit and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from query_predicates import SOURCE
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

RULES = {
    "empty-file": None,
    "equal": "#eq? @comment @p",
    "different": "#not-eq? @comment @p",
    "regex": '#match? @comment "^p"',
    "literal": '#eq? @comment "tag"',
    "except": '#not-any-of? @comment "tag" "skip"',
    "both": '#match? @comment "^p") (#not-eq? @comment @p',
}
CASES = {f"{theme}-{label}": (theme, rule)
         for theme in ("red", "red-light", "nord") for label, rule in RULES.items()}


def run(exe, reference, name):
    theme, rule = CASES[name]

    def prepare(root, env):
        cfg = root / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text(
            '[languages.rust.grammar]\nbuiltin="rust"\nhighlights=["theme.scm"]\n'
        )
        (cfg / "theme.scm").write_text("" if rule is None else
            "((function_item name: (identifier) @comment parameters: "
            f"(parameters (parameter pattern: (identifier) @p))) ({rule}))\n"
        )

    frames = []
    opts = [f"theme={theme}.json", "completion.auto_trigger=false", "key_hints.enabled=false"]
    with first_launch(exe, reference, name="example.rs", content=SOURCE, options=opts,
                      prepare=prepare, expect_welcome=False) as (ed, _):
        ed.sees("fn tag")
        for keys, marker in (("G$", "fn pass"), ("gg0wciwpass", "fn pass(tag:"),
                             ("\x1b", "NORMAL"), ("G$", "fn pass(tag:"), ("u", "fn tag(tag:")):
            ed.send(keys, frame=False)
            ed.sees(marker)
            settle(ed, 0.16)
            frames.append((*grid(ed), styled_cells(ed)))
    return frames


def compare(red, names):
    total = 0
    for name in names:
        before = run(red, True, name)
        after = run(BINARY, False, name)
        for index, (a, b) in enumerate(zip(before, after, strict=True)):
            if diff := difference(a, b):
                raise AssertionError((name, index, diff))
            total += 1
    print(f"{total} styled frames across {len(names)} user highlight workflows matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
