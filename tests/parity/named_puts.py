"""Compare opt-in Vim register names, counts and puts using a private protocol 5 client."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, trial

ESC = "\x1b"
FLAGS = ("clipboard.sync_on_yank=false", "completion.auto_trigger=false", "formatting.on_paste=false")
TEXT = "abc\ndef\nghi\n"
LONG = TEXT + "jkl\nmno\npqr\nstu\nvwx\n"
CASES = {}


def add(name, keys, *, source=TEXT, register="+", answer="X", expected="", client="", flags=(), reads=1):
    primary = register == "*" and client != "unavailable"
    event = "primary_read" if primary else "clipboard_read"
    case = Case((keys, ESC), expected, source, clipboard="other" if primary else answer,
                reads=reads, flags=(*FLAGS, *flags))
    assert name not in CASES
    CASES[name] = case, client, answer if primary else "other", event


for register in "+*":
    for key in "pP":
        prefix = f"{register}-{key}-"
        for label, position in (("first", ""), ("twice", "2"), ("next", "l"), ("single", "v"),
                                ("two", "vl"), ("whole", "V"), ("rows", "Vj"), ("block", "\x16j"),
                                ("middle", "j0"), ("last", "G0")):
            for kind, text in (("word", "abc"), ("lines", "uno\ndos\n"), ("part", "A\nβ"), ("blank", "\n")):
                add(f"{prefix}{label}-{kind}", position + '"' + register + key,
                    source=TEXT.replace("\n", "\r\n"), register=register, answer=text)
        for label, before, after, copies in (("both", "3", "2", 6), ("after", "", "2", 2),
                                             ("ten", "1", "10", 10), ("replace", '2"a2', "2", 8)):
            expected = ("a" + "X" * copies + TEXT[1:]) if key == "p" else "X" * copies + TEXT
            add(prefix + label, before + '"' + register + after + key, register=register, expected=expected)
        for label in ("disabled", "write-only", "unavailable", "missing", "empty", "refused"):
            if label == "refused" and register == "*":
                continue
            clip = {"empty": "", "missing": None}.get(label, "X")
            inserted = ("aX" + TEXT[1:]) if key == "p" else "X" + TEXT
            add(prefix + label, '"' + register + key, client=label, register=register, answer=clip,
                expected=inserted if label == "unavailable" else TEXT,
                flags=("clipboard.enabled=false",) if label == "disabled" else (),
                reads=int(label not in ("write-only", "disabled")))
        for select, keys in (("one", "v"), ("both", "vl"), ("row", "V"), ("block", "\x16j")):
            for kind in ("missing", "empty"):
                add(f"guard-{prefix}{select}-{kind}", keys + '"' + register + key, register=register,
                    answer=None if kind == "missing" else "", expected=TEXT)
            if register == "+":
                add(f"refused-{key}-{select}", keys + '"+' + key, client="refused", expected=TEXT)

for name in 'aA09_-':
    add("unused-" + name, '2"' + name + "3P", expected=TEXT, reads=0)
for name in ".%#:/=":
    add("unsupported-" + name, '2"' + name + "p", expected=TEXT, reads=0)
add("count-delete", '2"b2dd', source=LONG, expected=LONG[len("abc\ndef\nghi\njkl\n"):], reads=0)
add("count-unnamed", '2""3p', expected="aXXXXXX" + TEXT[1:])


def compare(red, names, strict):
    direct = checked = saves = controls = requests = failures = 0
    for name in names:
        case, client, primary, event = CASES[name]
        left, sent, saved = trial(red, True, client, case, primary=primary)
        local = replace(case, flags=(*case.flags, "vim_register_prefix=true"))
        right, received, actual = trial(BINARY, False, client, local, primary=primary)
        keys = case.steps[0]
        wanted = [(len(keys), {"type": event})] if case.reads else []
        assert sent == received == wanted, (name, sent, received)
        requests += len(sent)
        assert actual[1] == saved[1] == case.original.encode(), name
        if case.saved:
            assert actual[0] == case.saved.encode(), (name, actual)
        if name.startswith("guard-") and not strict and saved != actual:
            # Check the older removal separately. The failed put in K1
            # must keep the selection and both writes must be unchanged.
            before = keys[:-3]
            removed = {"v": "bc\ndef\nghi\n", "vl": "c\ndef\nghi\n", "\x16j": "bc\nef\nghi\n",
                       "V": ("\n" if name.endswith("empty") else "") + "def\nghi\n"}
            assert saved[0] == removed[before].encode(), (name, saved)
            assert "NORMAL" in left[len(keys)][0][-2][0]
            unchanged = right[len(before)]
            after = right[len(keys)]
            assert unchanged[0][:-1] == after[0][:-1] and unchanged[1:] == after[1:], name
            message = "nothing in register " + keys[-2] if name.endswith("missing") else ""
            assert after[0][-1][0].strip() == message, name
            assert left[:len(keys)] == right[:len(keys)], name
            direct += len(keys)
            checked += 1
            controls += 1
            saves += 1
        elif left == right and saved == actual:
            direct += len(left)
            saves += 2
        else:
            gaps = [i for i, (l, r) in enumerate(zip(left, right, strict=True)) if l != r]
            print(name, "frames", gaps, "differing writes", sum(x != y for x, y in zip(saved, actual)))
            failures += 1
    print(f"{len(names)} histories, {direct} direct screens and {checked} selection checks, "
          f"{saves} direct saves and {controls} separate writes per editor, {requests} reads, {failures} failures")
    return int(failures > 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
