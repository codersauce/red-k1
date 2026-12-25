"""Drive Helix register copy through the command palette and a private client."""

import argparse
import base64
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, Paste, trial

ESC = "\x1b"
FLAGS = ("editing_model=helix", "completion.enabled=false", "formatting.on_paste=false")
TEXT = "a bb\n"
YANK = '"ay'
MULTI = '%s[ab]+\r"ay'
COPY = Paste("copy_between_registers")
CASES = {}


def read(name):
    return dict(type="primary_read" if name == "*" else "clipboard_read")


def write(name, data):
    return dict(type="register_write", target="primary" if name == "*" else "system",
                base64=base64.b64encode(data.encode()).decode())


def add(name, source, target, after, saved, *, before=YANK, clip="XY", disable=False, protect=False):
    steps = (before + " ?", COPY, "\r", source, target, ESC, after)
    flags = FLAGS + (("clipboard.enabled=false",) if disable else ())
    CASES[name] = Case(steps, saved, TEXT, clipboard=clip, flags=flags), protect


for dest in ("b", "a", "B", "7", "λ", '"', "/", "@"):
    add("named-" + dest, "a", dest, 'l"' + dest + "p", "a abb\n")
for dest in ("#", ".", "%", "_", ESC):
    add("unchanged-" + ("cancel" if dest == ESC else dest), "a", dest, 'l"ap', "a abb\n")
add("cancel-source", ESC, "", 'l"ap', "a abb\n")
for source, value in ((".", "a"), ("#", "1"), ("%", "demo.txt"), ("_", ""), ("+", "XY"), ("*", "PQ")):
    add("read-" + source, source, "a", 'l"ap', f"a {value}bb\n", before="")
for source, saved in (("a", "aa bbbb\n"), (".", "aa bbbb\n"), ("#", "a1 bb2\n"),
                      ("+", "aXY bbXY\n"), ("*", "aPQ bbPQ\n")):
    add("multi-" + source, source, "b", '"bp', saved, before=MULTI)
for target in ("+", "*"):
    add("write-" + target, "a", target, 'l"ap', "a abb\n")
    add("disabled-" + target, "a", target, 'l"ap', "a abb\n", disable=True)
    add("roundtrip-" + target, ".", target, '"' + target + "p", "aa bbbb\n", before=MULTI)
    for source in ("+", "*"):
        add("transfer-" + source + target, source, target, "l", TEXT, before="")

# A destination can already be queued when the source fails. In particular
# 'd' must never be handed back to the document as a selection deletion.
for name, source in (("missing", "x"), ("unnamed", '"'), ("unavailable", "*"),
                     ("refused", "+"), ("disabled", "+")):
    add(name, source, "d", "", TEXT, disable=name == "disabled", protect=True)
for name, clip in (("none", None), ("empty", ""), ("write-only", "outside")):
    add(name, "+", "a", 'l"ap', "a abb\n", clip=clip, protect=True)
for name, clip in (("unset", None), ("blank", "")):
    add(name, "+", "*", "", TEXT, clip=clip, protect=True)


# Source clipboard changes after the read must not change this copy.
EXTRA = {
    "snapshot": (('"ay ?', COPY, "\r+", "=new value", "b", ESC, 'l"bp'), TEXT, "a XYbb\n",
                 [(8, read("+"))]),
    "write-cache": ((' y ?', COPY, '\r+b', ESC, '"bp'), TEXT, "aa bb\n", [(2, write("+", "a"))]),
    "legacy": (('y ?', COPY, '\r"+', ESC), TEXT, TEXT,
               [(7, dict(type="clipboard_write", text="a", final_chunk=True))]),
    "selected-name": (('vl"ayl"ap', ESC), "abcd\n", "abcabd\n", []),
}
for label, command, requests in (
    ("cancel-palette", (ESC,), []),
    ("cancel-source", (COPY, "\r", ESC), []),
    ("cancel-target", (COPY, "\r.", ESC), []),
    ("selection", (COPY, "\r.b"), []),
    ("read", (COPY, "\r+b"), [(7, read("+"))]),
    ("write", (COPY, "\r.+"), [(8, write("+", "ab"))]),
):
    # 'l' extends a live Select range. Dropping to Normal would leave 'abd'.
    EXTRA["select-" + label] = (("vl ?", *command, "ld", ESC), "abcd\n", "d\n", requests)
for key, (steps, original, saved, requests) in EXTRA.items():
    CASES[key] = Case(steps, saved, original, flags=FLAGS, clipboard="XY"), False


def effects(name, case, guarded):
    if name in EXTRA:
        return EXTRA[name][3]
    prefix, _, _, source, target, _, after = case.steps
    at = len(prefix) + 3
    requests = []
    disabled = "clipboard.enabled=false" in case.flags
    if source in ("+", "*") and not disabled and name not in ("write-only", "unavailable"):
        requests.append((at, read(source)))
    if target in ("+", "*") and not disabled and not guarded:
        if name.startswith("roundtrip-"):
            value = "a\nbb"
        elif source == "+":
            value = case.clipboard or ""
        else:
            value = "PQ" if source == "*" else "a"
        requests.append((at + 1, write(target, value)))
        if after == '"' + target + "p":
            requests.append((at + 5, read(target)))
    return requests


def compare(red, names, strict):
    direct = differences = controls = 0
    for name in names:
        case, protect = CASES[name]
        client = "write-only" if name == "write-cache" else name
        old, sent, before = trial(red, True, client, case, primary="PQ")
        new, received, after = trial(BINARY, False, client, case, primary="PQ")
        assert received == effects(name, case, protect), (name, received)
        assert sent == effects(name, case, False), (name, sent)
        assert after == [case.saved.encode(), case.original.encode()], (name, after)
        if protect:
            _, _, _, source, target, _, _ = case.steps
            assert before == [b" bb\n" if target == "d" else TEXT.encode(), TEXT.encode()], (name, before)
            message = ("Register is empty" if source in ("x", '"') else "No clipboard text to copy")
            assert new[8][0][-1][0].strip() == new[9][0][-1][0].strip() == "Esc to resume · " + message
            # An explicit cancellation before the source is known should
            # keep exactly the same file, selection and undo state.
            cancel = replace(case, steps=(*case.steps[:3], ESC, case.steps[-1]))
            check, extra, preserved = trial(red, True, name, cancel, primary="PQ")
            assert not extra and preserved == after, (name, extra, preserved)
            assert new[8] == new[9] and new[10:] == check[8:], (name, "after Escape")
            assert new[8][0][:-1] == new[10][0][:-1] and new[8][1:] == new[10][1:], name
            if target == "d":
                assert old[9][0][0][0].strip() == "1  bb"
            else:
                count = 1 if case.clipboard == "" else 0
                suffix = "" if count == 1 else "s"
                assert old[9][0][-1][0].strip() == f"yanked {count} value{suffix} from register + to {target}"
            controls += 1
        else:
            assert before == after and sent == received, (name, before, after, sent, received)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if protect and i >= 8 and a != b:
                differences += 1
            else:
                assert a == b, (name, i, a[1:], b[1:], a[0][-1][0].strip(), b[0][-1][0].strip())
                direct += 1
    print(f"{len(names)} Helix register copies, {direct} direct screens, {differences} differing screens, "
          f"{controls} protected destinations, {2 * len(names)} saves per editor, {controls * 2} control saves")
    if strict:
        assert differences == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
