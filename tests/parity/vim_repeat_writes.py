"""Check Vim repeat, both saves, and both independent undo steps in real terminals."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor_views import check_shift_cursor
from terminal_views import difference, saved_grid
from vim_objects import BINARY, ESC, first_launch, settle

BS, BLOCK = "\x7f", "\x16"
LINES = "abcd\nefgh\nijkl\nmnop\n"
SHIFT = "  abcd\n   efghij\n0123456789\nmore text\n"
SAVE = ":w!\r"
# Each history produces two independently undoable edits. Saving after
# the initial shift resets the preferred column before the next move.
CASES = {
    "break-repeat": ("abc\ndef\n", ["r\r"], ["j."], "\nbc\n\nef\n"),
    "break-short": ("abcd\nef\nghij\n", ["3r\r"], ["j.", "j."], "\nd\nef\n\nj\n"),
    "break-count": ("abc\ndef\n", ["2r\r"], ["j."], "\nc\n\nf\n"),
    "comment-bang": ("/// a b c d e f\nother\n", ["A!", ESC], ["j."],
                     "/// a b c d e\n/// f!\nother!\n"),
    "comment-short": ("/// alpha\n/// bravo\n", ["A beta", ESC], ["j."],
                      "/// alpha\n/// beta\n/// bravo\n/// beta\n"),
    "comment-multiple": ("/// alpha\n/// bravo\n", ["A beta gamma", ESC], ["j."],
                         "/// alpha\n/// beta\n/// gamma\n/// bravo\n/// beta\n/// gamma\n"),
    "comment-plain": ("/// alpha\nplain\n", ["A beta gamma", ESC], ["j."],
                      "/// alpha\n/// beta\n/// gamma\nplain beta gamma\n"),
    "format": ("alpha beta gamma delta\none two three four five\n", ["gqq"], ["j."],
               "alpha beta\ngamma delta\none two three\nfour five\n"),
    "format-lines": ("alpha beta gamma delta\none two three four five\n", ["Vgq"], ["j."],
                     "alpha beta\ngamma delta\none two three\nfour five\n"),
    "comment": ("alpha beta\ngamma delta\n", ["gcc"], ["j."], "// alpha beta\n// gamma delta\n"),
    "comment-lines": ("alpha beta\ngamma delta\n", ["Vgc"], ["j."], "// alpha beta\n// gamma delta\n"),
    "comment-object": ("// alpha\n// beta\n\n// gamma\n// delta\n", ["gcgc"], ["3j."],
                       "alpha\nbeta\n\ngamma\ndelta\n"),
    "delete-comments": ("// alpha\n// beta\n\n// gamma\n// delta\n", ["dgc"], ["j."], "\n\n"),
    "direct": ("abc\ndef", ["x"], ["j."], "bc\nef"),
    "insert": ("one\ntwo", ["iX", ESC], ["j."], "Xone\nXtwo"),
    "period": ("one\ntwo", ["i.foo", ESC], ["j."], ".fooone\ntw.fooo"),
    "replace": ("ab\ncd", ["r."], ["j."], ".b\n.d"),
    "find": ("a.b\nc.d", ["df."], ["j."], "b\nd"),
    "operator": ("alpha beta\ngamma delta", ["dw"], ["j."], "beta\ndelta"),
    "count": ("abcdef", ["x"], ["2."], "def"),
    "failed": ("a\n\nbc", ["x"], ["jxj."], "\n\nc"),
    "object": ("alpha beta\ngamma delta", ["diw"], ["j."], " beta\n delta"),
    "replace-count": (LINES, ["3rX"], ["j.", "0."], "XXXd\nXXXh\nijkl\nmnop\n"),
    "paste": ("one\ntwo\nthree\nfour", ["yyjp"], ["j."], "one\ntwo\none\nthree\none\nfour"),
    "join": ("one\n  two\nthree\n  four", ["J"], ["j."], "one two\nthree four"),
    "backwards": (LINES, ["lvhd"], ["3G0."], "cd\nefgh\nkl\nmnop\n"),
    "backwards-case": (LINES, ["lvhU"], ["3G0."], "ABcd\nefgh\nIJkl\nmnop\n"),
    "change": (LINES, ["lvhcZ", ESC], ["3G0."], "Zcd\nefgh\nZkl\nmnop\n"),
    "line-change": (LINES, ["VjcX", ESC], ["j0."], "X\nX\n"),
    "block": ("a\nb\nc\nd", [BLOCK, "jIX", ESC], ["jj."], "Xa\nXb\nXc\nXd"),
    "block-end": (LINES, [BLOCK, "jlA!", ESC], ["3G0."], "ab!cd\nef!gh\nij!kl\nmn!op\n"),
    "block-delete": (LINES, [BLOCK, "jld"], ["3G0."], "cd\ngh\nkl\nop\n"),
    "block-case": (LINES, [BLOCK, "jl~"], ["3G0."], "ABcd\nEFgh\nIJkl\nMNop\n"),
    "block-replace": (LINES, [BLOCK, "jlrZ"], ["3G0."], "ZZcd\nZZgh\nZZkl\nZZop\n"),
    "shift-lines": (LINES, ["Vj>"], ["2j."], "    abcd\n    efgh\n    ijkl\n    mnop\n"),
    "shift-back": (LINES, ["jVk>"], ["j."], "    abcd\n        efgh\n    ijkl\nmnop\n"),
    "shift-level": (LINES, ["Vj>"], ["2j2."], "    abcd\n    efgh\n        ijkl\n        mnop\n"),
    "shift-motion": (SHIFT, ["2l>>"], ["jrx"], "      abcd\nx  efghij\n0123456789\nmore text\n"),
    "open-above": (LINES, ["O+", ESC], ["j2."], "+\n+\n+\nabcd\nefgh\nijkl\nmnop\n"),
    "open-below": (LINES, ["2o+", ESC], ["j."], "abcd\n+\n+\nefgh\n+\n+\nijkl\nmnop\n"),
    "break": ("a\n  b\n    c\n", ["jA\rx", ESC], ["j."], "a\n  b\n  x\n    c\n  x\n"),
    "tab": ("word\n  abc\n", ["i\t", ESC], ["j."], "    word\n  a    bc\n"),
    "erase": ("abc\ndef", ["i", BS, "X", ESC], ["j."], "Xabc\nXdef"),
    "erase-existing": ("abc\ndef\n", ["jli", BS, ESC], ["kl."], "bc\nef\n"),
    "erase-count": ("abc\ndef", ["2a", BS, "hi", ESC], ["j."], "hihibc\ndehihi"),
    "unicode": ("α🌊π éë\n水波β 🏔x\n", ["lrλ"], ["j."], "αλπ éë\nλ波β 🏔x\n"),
}


# Run dot in both editors. Where it deletes more than was selected,
# also replay the bounded replacement in Red as an independent control.
VISUAL = {}


def visual(name, source, keys, unsafe, control, wanted):
    CASES[name] = source, [keys], ["j."], wanted
    VISUAL[name] = unsafe, control


for key, put in [("p", "second"), ("P", "first")]:
    original = "first\nsecond\nthird\nfourth\n"
    visual("line-" + key, original, "yyjV" + key, "first\nfirst\nfourth\n",
           "jV" + key, f"first\nfirst\n{put}\nfourth\n")
    for label, ending in [("lf", "\n"), ("crlf", "\r\n")]:
        visual(f"word-{label}-{key}", original.replace("\n", ending), "yiwjviw" + key,
               ending.join(["first", "first", "thirfourth", ""]), "jv" + key,
               ending.join(["first", "first", f"thir{put}", "fourth", ""]))
    middle = "xxx" if key == "p" else "foo"
    visual("middle-" + key, "foo bar\nxxx yy\naoo bbb\nlast\n", "yiwjviw" + key,
           "foo bar\nfoo yy\naobb\nlast\n", "jvll" + key, f"foo bar\nfoo yy\nao{middle}bb\nlast\n")

visual("wide-P", "foob\n雪国\n山\nend\n", "yiwjviwP", "foob\nfoob\nend\n",
       "jvP", "foob\nfoob\nfoob\nend\n")
visual("empty-p", "first\nsecond\n\nfourth\n", "yiwjviwp", "first\nfirst\nfourth\n",
       "jP", "first\nfirst\nsecond\nfourth\n")
visual("short-delete", "abcdef\na\nzzz\n", "vld", "cdef\nzzz\n", "jvd", "cdef\n\nzzz\n")
visual("short-change", "abcdef\na\nzzz\n", "vlc!" + ESC, "!cdef\n!zzz\n",
       "jvc!" + ESC, "!cdef\n!\nzzz\n")


# Re-type the insertion to check how the destination wraps it.
WRAPPED = {
    "comment-bang": "/// a b c d e\n/// f!\nother\n/// f!\n",
    "comment-short": "/// alpha\n/// beta\n/// bravo bet\n/// beta\n",
    "comment-multiple": "/// alpha\n/// beta\n/// gamma\n/// bravo bet\n/// beta gamm\n/// gamma\n",
    "comment-plain": "/// alpha\n/// beta\n/// gamma\nplain bet\n/// beta gamm\n/// gamma\n",
}


def run(exe, reference, home, name, *, retype=False):
    source, first, repeat, expected = CASES[name]
    if reference and name in WRAPPED:
        if retype:
            repeat = ["j" + "".join(first)]
        else:
            expected = WRAPPED[name]
    if reference and name in VISUAL:
        raw, control = VISUAL[name]
        if retype:
            repeat = [control]
        else:
            expected = raw
    frames, writes = [], []
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    comments = name.startswith(("format", "comment")) or name == "delete-comments"
    path = home / ("file.rs" if comments else "file.txt")
    if comments:
        options.append("commenting.text_width=13")
    with first_launch(exe, reference, name=path.name, home=home, options=options, content=source) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        for key in (*first, SAVE, *repeat, SAVE, "u", SAVE, "u", SAVE):
            before = ed.frames
            ed.send(key, frame=False)
            if key == SAVE:
                # A count can leave the preceding write notice on screen.
                previous = writes[-1] if writes else source.encode()
                ed.wait(lambda: ed.frames > before and path.read_bytes() != previous)
                ed.saved(path)
                writes.append(path.read_bytes())
            settle(ed, 0.13)
            frames.append(saved_grid(ed, path))
        assert writes[0] == writes[2] and writes[3] == source.encode(), (name, reference, writes)
        assert writes[1] == expected.encode(), (name, reference, writes)
    return frames, writes


def compare(red, names, strict):
    total = mismatches = saved = corrected = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-repeat-") as tmp:
            home = Path(tmp).resolve() / "work"
            old, wanted = run(red, True, home, name)
            if not strict and (name in WRAPPED or name in VISUAL):
                home.rename(home.with_name("dot"))
                control, writes = run(red, True, home, name, retype=True)
                if name in VISUAL:
                    # A fresh selection moves the undo cursor to its far end.
                    # Use the manual result only for the replacement and save.
                    # Compare both undo steps with the actual dot command.
                    assert len(old) == len(control) == 8
                    assert wanted[0] == writes[0] and wanted[2:] == writes[2:]
                    old[2:4] = control[2:4]
                    wanted[1] = writes[1]
                else:
                    old, wanted = control, writes
                print(f"Verified the original repeat and the separate {name} manual control.")
            home.rename(home.with_name("reference"))
            new, actual = run(BINARY, False, home, name)
            assert wanted == actual, (name, wanted, actual)
            saved += len(wanted)
            for step, (a, b) in enumerate(zip(old, new, strict=True)):
                if not strict and name == "shift-motion" and step == 0 and a != b:
                    check_shift_cursor(a, b, (7, 1))
                    corrected += 1
                    continue
                total += 1
                if diff := difference(a, b):
                    mismatches += 1
                    print(name, step, diff)
    if corrected:
        print(f"Verified {corrected} separate Vim cursor check (#535).")
    print(f"{total - mismatches}/{total} repeat grids and {saved}/{saved} saves matched.")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
