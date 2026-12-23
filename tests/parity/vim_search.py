"""Compare edits resolved from search prompts and later repeats, including all undo fields."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import compare_cases


def cases():
    text = "abcEND defEND xEND zz"
    for op in ("d", "c", "y", "gu", "gU", "g~", ">", "<", "gq", "gc"):
        for label, prefix, motion in (
            ("ahead", "", "/"), ("back", "$", "?"), ("wrap", "$", "/"),
            ("previous", "", "?"), ("count", "", "2/"), ("prefix", "2", "/"),
        ):
            tail = {"c": ["Z", "<Esc>"], "y": ["p"]}.get(op, [])
            keys = [*prefix, *op, *motion, *"END", "<Enter>", *tail, "u", "<C-r>"]
            yield dict(id=f"operator-{op}-{label}", initial=text, keys=keys)

    text = "alpha first\nEND🙂 xyz\nabc next🌊 END zz\n"
    prompts = {
        "indent": ([], [*"END"]), "middle": (["l"], [*"END"]),
        "blank": ([], []), "reject": ([], ["["]), "self": ([], [*"alpha"]),
        "miss": ([], [*"nomatch"]), "partial": ([], [*"a..h"]),
        "unicode": ([], ["🌊"]), "corrected": ([], ["E", "D", "<Left>", "N"]),
        "cancel": ([], [*"END", "<Esc>"]), "control": ([], ["E", "N", "<C-c>"]),
        "earlier": (["2", "j"], [*"END"]), "twice": (["2"], [*"END"]),
        "other": ([], [*"END"]), "previous-query": ([*"/END", "<Enter>", *"gg0"], []),
    }
    for label, (start, prompt) in prompts.items():
        for op in ("c", "d", "y"):
            keys = [*start, op, "/", *prompt]
            if keys[-1] not in ("<Esc>", "<C-c>"):
                keys.append("<Enter>")
                if op == "c":
                    keys.extend(["X", "<Esc>"])
            if label in ("other", "previous-query"):
                keys.extend([*"/next", "<Enter>", "."])
            yield dict(id=f"query-{op}-{label}", initial=text, keys=[*keys, "u"])

    yield dict(id="operator-change-history", initial="abcEND defEND zz",
               keys=[*"c/ED", "<Left>", "N", "<Enter>", "X", "<Esc>", *"/def", "<Enter>", ".", "u"])

    words = {
        "inside": "one only someone one more", "case": "one ONE someone one",
        "stop": "one ! one", "keyword": "abc abcd abc", "underscore": "_foo_ foo _foo_",
        "space": " + a b +", "one": "one", "empty": "", "wide": "あ魚 かあ魚 あ魚 💡",
        "combining": "éname éname  food",
    }
    repeats = ["RepeatSearch", "RepeatSearchOpposite", "FindNext", "FindPrevious"]
    for label, source in words.items():
        for name in ("*", "#", "SearchWordUnderCursor"):
            first = name if len(name) == 1 else {"action": name}
            keys = [first, "n", "N", *({"action": action} for action in repeats)]
            yield dict(id=f"keyword-{label}-{name}", initial=source, keys=keys)
    for name in ("n", "N", "<C-g>", *repeats):
        action = {"action": name} if name in repeats else name
        keys = [action, "/", "z", "<Enter>", action, "?", "x", "<Enter>", action]
        yield dict(id="repeat-" + name, initial="abc xyz abc xyz", keys=keys)


def visible_target(name, step, key, gaps):
    # Red keeps the old column after an indent search starting on the
    # last letter. The next x acts at column zero in both editors.
    if name not in {"operator->-back", "operator->-wrap", "operator-<-back", "operator-<-wrap"}:
        return False
    end = 7 if name.startswith("operator->") else 9
    if not 7 <= step <= end:
        return False
    assert key == ("<Enter>", "u", "<C-r>")[step - 7]
    assert gaps == [{"path": ("caret", 0), "red": 24, "k1": 4}], (name, step, gaps)
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="Compare all original cursor columns too.")
    args = parser.parse_args()
    compare_cases(args.oracle.resolve(), args.report, list(cases()),
                  correction=None if args.strict else visible_target)
