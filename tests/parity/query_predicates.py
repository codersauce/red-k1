"""Check custom function queries using a real delete, forced saves and undo."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference
from vim_objects import run
from welcome import BINARY

FIRST = "fn tag(tag: i32) {}"
SECOND = "fn pass(item: i32) {}"
SOURCE = FIRST + "\n" + SECOND + "\n"
REMOVE_FIRST = SECOND + "\n"
REMOVE_SECOND = FIRST
EMPTY = '#eq? @x "missing"'
BOTH = '#any-of? @x "pass" "item"'


@dataclass(frozen=True)
class Rule:
    predicate: str | None
    expected: str
    repeated: bool = False
    control: str = ""


CASES = {
    "empty-file": Rule(None, SOURCE),
    "no-match": Rule(EMPTY, SOURCE),
    "first": Rule('#eq? @x "tag"', REMOVE_FIRST),
    "second": Rule('#not-eq? @x "tag"', REMOVE_SECOND),
    "members": Rule(BOTH, REMOVE_SECOND),
    "excluded": Rule('#not-any-of? @x "tag" "absent"', REMOVE_SECOND),
    "regex": Rule('#match? @x "^tag$"', REMOVE_FIRST),
    "miss": Rule('#match? @x "^missing$"', SOURCE),
    "inverted": Rule('#not-match? @x "^tag$"', REMOVE_SECOND),
    "same-captures": Rule("#eq? @x @y", REMOVE_FIRST),
    "unequal-captures": Rule("#not-eq? @x @y", REMOVE_SECOND),
    "both-conditions": Rule('#match? @x "a") (#eq? @x @y', REMOVE_FIRST),
    "failed-condition": Rule('#match? @x "^p") (#eq? @x @y', SOURCE),
    "either-equal": Rule("#any-eq? @x @y", REMOVE_FIRST),
    "either-unequal": Rule("#any-not-eq? @x @y", REMOVE_SECOND, control=BOTH),
    "single-no": Rule('#any-eq? @x "missing"', SOURCE, control=EMPTY),
    "single-regex-no": Rule('#any-match? @x "^missing$"', SOURCE, control=EMPTY),
    "repeated-all": Rule('#eq? @x "tag"', REMOVE_FIRST, True),
    "repeated-none": Rule(EMPTY, SOURCE, True),
    "repeated-one": Rule('#eq? @x "item"', SOURCE, True),
    "repeated-list": Rule(BOTH, REMOVE_SECOND, True),
    "repeated-first": Rule('#any-eq? @x "tag"', REMOVE_FIRST, True),
    "repeated-second": Rule('#any-eq? @x "item"', REMOVE_SECOND, True, BOTH),
    "repeated-missing": Rule('#any-eq? @x "missing"', SOURCE, True, EMPTY),
    "repeated-negated": Rule('#any-not-eq? @x "tag"', REMOVE_SECOND, True, BOTH),
    "regex-second": Rule('#any-match? @x "^item$"', REMOVE_SECOND, True, BOTH),
    "regex-missing": Rule('#any-match? @x "^missing$"', SOURCE, True, EMPTY),
    "regex-negated": Rule('#any-not-match? @x "^tag$"', REMOVE_SECOND, True, BOTH),
}


def exercise(exe, reference, home, name, rule, predicate, expected):
    def prepare(root, env):
        folder = root / "config" / ("red" if reference else "red-k1")
        folder.mkdir(parents=True)
        (folder / "config.toml").write_text(
            '[languages.rust.grammar]\nbuiltin="rust"\ntextobjects=["objects.scm"]\n'
        )
        parameter = "x" if rule.repeated else "y"
        (folder / "objects.scm").write_text("" if predicate is None else
            "((function_item name: (identifier) @x parameters: "
            f"(parameters (parameter pattern: (identifier) @{parameter}))) "
            f"@function.outer ({predicate}))\n"
        )

    return run(exe, reference, home, name, (SOURCE, ["daf"], expected),
               changed=expected != SOURCE, filename="sample.rs", welcome=False, prepare=prepare,
               wait_for_edit=expected != SOURCE)


def compare(red, names, strict):
    direct = controls = different = 0
    for name in names:
        rule = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rk-query-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            use_control = rule.control and not strict
            original = REMOVE_FIRST if rule.control else rule.expected
            expected = exercise(red, True, root / "rust", name, rule, rule.predicate, original)
            if use_control:
                # The raw Rust edit and undo were checked against both files.
                # Compare K1 with a second query that selects the intended range.
                expected = exercise(red, True, root / "ctrl", name, rule, rule.control, rule.expected)
                controls += 1
            else:
                direct += 1
            actual = exercise(BINARY, False, root / "port", name, rule, rule.predicate, rule.expected)
            for i, (before, after) in enumerate(zip(expected[0], actual[0], strict=True)):
                if diff := difference(before, after):
                    different += 1
                    print(name, i, diff)
            if expected[1] != actual[1]:
                different += 1
                print(name, "saves", expected[1], actual[1])
    print(f"{direct} direct and {controls} control workflows, {4 * len(names)} grids, "
          f"{2 * len(names)} file comparisons, {different} differences.")
    if different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="compare the raw deletion even when no name matched")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
