"""Compare registers, caret, bytes and undo when pasting into a selection."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import check_visual_end, compare_cases
from vim_objects import check_write_size, compare

BLOCK = "\x16"
SOURCE = "dog 🐈\nfrog two\nroses are red\nviolets\nblue\ncloud\n"
CASES = {}
# Independently reconstruct the text through the last selected LF,
# including any prefix above the selection, in both undo states.
ENDINGS = {}
YANKS = {"word": "dog", "letters": "do", "multiline": "dog 🐈\nfr",
         "line": "dog 🐈\n", "lines": "dog 🐈\nfrog two\n", "block": "do\nfr"}
for reg, yank in (
    ("word", "yiw"), ("letters", "vly"), ("multiline", "vjly"),
    ("line", "yy"), ("lines", "2yy"), ("block", BLOCK + "jly"),
):
    for label, select in (
        ("one", "v"), ("word", "viw"), ("back", "3lv2h"), ("rows", "lvjl"),
        ("whole", "V"), ("two", "Vj"), ("count", "vll2"), ("two-lines", "V2"),
    ):
        for op in "pP":
            name = f"{reg}-{label}-{op}"
            CASES[name] = (SOURCE, [yank, "3G0", select, op])
            if select.startswith("V"):
                prefix = "dog 🐈\nfrog two\n"
                old = "roses are red\n" + ("violets\n" if select == "Vj" else "")
                inserted = YANKS[reg] * (2 if select == "V2" else 1)
                ENDINGS["put-" + name] = (prefix + old, prefix + inserted.rstrip("\n") + "\n")

for tag, source in (
    ("eof", "dog\nlast"), ("spaces", "  dog \n  last\n"), ("wide", "𝔾ø雪\nabc\n"),
    ("end", "dog\nlast\n"), ("tab", "\t  dog\nlast\n"),
):
    for reg, yank in (("letters", "vly"), ("line", "yy")):
        for label, select in (("char", "vl"), ("line", "V")):
            for op in "pP":
                name = f"{tag}-{reg}-{label}-{op}"
                CASES[name] = (source, [yank, "G0", select, op])
                if select == "V" and source.endswith("\n"):
                    first = source.split("\n")[0]
                    copied = first if reg == "line" else first[:2]
                    ENDINGS["put-" + name] = (source, first + "\n" + copied + "\n")

for label, source in (
    ("empty", "dog\n\n\nend\n"),
    ("wide-row", "é👋🐈\n🪐🐈aa\tb\nβλ\n"),
    ("crlf", "dog\r\nabra\r\ncadabra\r\n"),
):
    for reg, yank in (("letters", "vly"), ("line", "yy"), ("block", BLOCK + "jly")):
        for selection, at in (("chars", ["2G0", "vl"]), ("last", ["G0", "v"])):
            for op in "pP":
                CASES[f"{label}-{reg}-{selection}-{op}"] = (source, [yank, *at, op])


for op in "pP":
    ENDINGS[f"put-empty-line-chars-{op}"] = ("dog\n\n", "dog\n\ndog\n")


CRLF = {}
for position, prefix, tail in (
    ("chars", "dog\r\n", "ra\r\ncadabra\r\n"),
    ("last", "dog\r\nabra\r\n", "adabra\r\n"),
):
    for key in "pP":
        CRLF[f"crlf-line-{position}-{key}"] = tuple(
            (prefix + nl + "dog\r\n" + tail).encode() for nl in ("\n", "\r\n")
        )


def check_size(name, step, old, new):
    return check_write_size(CASES, CRLF, name, step, old, new)


def visual_end(name, step, key, gaps):
    # Older builds add just LF before a linewise register. Undo keeps
    # that edit in history. Redo restores both the bytes and the mark.
    case = name.removeprefix("put-")
    if gaps and case in CRLF and key in ("p", "P", "u", "<C-r>"):
        original, fixed = CRLF[case]
        inserted = "\ndog\r\n"
        expected = {
            ("session", "buffers", 0, "undo_history", "nodes", 0, "transaction", "edits", 0, "new_text"):
                (inserted, "\r" + inserted),
        }
        if key != "u":
            text = original.decode(), fixed.decode()
            end = text[0].index(inserted) + len(inserted)
            expected[("session", "buffers", 0, "contents")] = text
            expected[("state", "text")] = text
            expected[("session", "special_marks", 2, "char_index")] = (end, end + 1)
        assert {g["path"]: (g["red"], g["k1"]) for g in gaps} == expected, (name, step, gaps)
        return True
    if name not in ENDINGS or key not in ("p", "P", "u", "<C-r>"):
        return False
    before, after = ENDINGS[name]
    return check_visual_end(gaps, before if key == "u" else after)


def histories(names):
    cases = []
    for name in names:
        text, inputs = CASES[name]
        keys = ["<C-v>" if ch == BLOCK else ch for ch in "".join(inputs)]
        cases.append(dict(id="put-" + name, initial=text, keys=keys + ["u", "<C-r>"]))
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--oracle", action="store_true", help="Use the per-key reference instead of live Red")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--strict", action="store_true", help="Require identical line endings and raw Visual end marks")
    args = parser.parse_args()
    names = args.cases or CASES
    if args.oracle:
        compare_cases(args.red.resolve(), args.report, histories(names),
                      correction=None if args.strict else visual_end)
    else:
        # These two cases replace two spaces with the same two spaces.
        unchanged = {"spaces-letters-char-p", "spaces-letters-char-P"}
        compare(args.red.resolve(), names, CASES, unchanged=unchanged,
                correction=None if args.strict else check_size, correction_label="CRLF byte counts",
                expected_edits=None if args.strict else CRLF,
                launch=lambda name: dict(wait_for_edit=name not in unchanged))
