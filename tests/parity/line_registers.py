"""Linewise bytes in mapped actions, an in-memory clipboard, paste, and undo."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial


def binding(action):
    return (f"keys.normal.F12={action}", "clipboard.sync_on_paste=false")


CASES = {}
for verb, command in (
    ("delete", "DeleteCurrentLine"), ("yank", "YankCurrentLine"),
    ("deletes", "{DeleteCurrentLines=1}"), ("yanks", "{YankCurrentLines=1}"),
    ("change", "ChangeCurrentLine"),
):
    for name, ending in (("eof", ""), ("lf", "\n"), ("crlf", "\r\n")):
        last = "two" if verb == "change" and not ending else "  two"
        original = "one\n" + last + ending
        # Change excludes the line ending from its range. The register
        # therefore needs a new LF even when a CRLF remains on disk.
        copied = last + ("\n" if verb == "change" else ending or "\n")
        if verb.startswith("yank"):
            undone = original
            saved = original + ("" if ending else "\n") + "  two" + ending
        else:
            undone = "one\n" + (ending if verb == "change" else "")
            saved = undone + copied
        CASES[f"{verb}-{name}"] = Case(
            ("G", "<F12>", "\x1b", "p"), saved, original, undone, clipboard=None,
            reads=0, flags=binding(command), writes=(copied,),
        )

REPLACE = {}
for name, text in (("lf", "one\nxyz"), ("crlf", "one\r\ntwo"), ("three", "π ab\ncd\nlast")):
    prefix, final = text.rsplit("\n", 1)
    start = prefix.rfind("\n") + 1
    wrong = prefix[:start] + "Z" + prefix[start:] + "\n"
    title = f"replace-{name}"
    CASES[title] = Case(
        ("G", "<F12>", "Z\x1b"), prefix + "\nZ", text, clipboard=None, reads=0,
        flags=binding("ChangeCurrentLine"), writes=(final + "\n",),
    )
    REPLACE[title] = wrong


def compare(red, names, strict):
    frames = changes = writes = saved = raw = 0
    for name in names:
        case = CASES[name]
        before, events, original = trial(red, True, name, case)
        after, actual, files = trial(BINARY, False, name, case)
        expected = [case.saved.encode(), (case.undone if case.undone is not None else case.original).encode()]
        assert actual == events and len(events) == 1
        assert events[0][1] == {"type": "clipboard_write", "text": case.writes[0], "final_chunk": True}
        assert files == expected, (name, files, expected)
        writes += 1
        saved += len(files)
        if name in REPLACE or name == "change-eof":
            if name in REPLACE:
                assert original == [REPLACE[name].encode(), case.original.encode()], (name, original)
                raw += 1
            else:
                assert original == expected
                assert before[2][1] == [4, 0] and after[2][1] == [4, 1]
            # The counted action in Red keeps Insert on the intended row.
            fixed = replace(case, flags=binding("{ChangeCurrentLines=1}"))
            target, copies, wanted = trial(red, True, name, fixed)
            assert copies == events and wanted == expected, name
        else:
            assert original == expected, (name, original)
            target = before
        for i, (old, intended, current) in enumerate(zip(before, target, after, strict=True)):
            assert current == intended, (name, i, intended[1], current[1])
            if old == current:
                frames += 1
            else:
                changes += 1
                if strict:
                    print(name, i, old[1], current[1])
    print(f"{frames} same grids, {changes} corrected grids, {writes} clipboard writes, {saved} saves, "
          f"{raw} original saves differ.")
    if strict and (raw or changes):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
