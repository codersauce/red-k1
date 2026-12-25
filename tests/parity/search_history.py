"""Compare Vim search history, the selected match, edits and undo in real session owners."""

import argparse
from dataclasses import replace
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, Paste, trial

TEXT = "zero\nalpha-one\nbeta-two\nmiddle\nalpha-three\nomega\n"
SEED = "/alpha-one\r?beta-two\r/alpha-three\rgg"
UP, DOWN, LEFT, ESC = "<Up>", "<Down>", "<Left>", "\x1b"
OPTIONS = ("clipboard.enabled=false", "completion.enabled=false")
CASES = {}
CONTROLS = {}


def edit(name, *keys, original=TEXT, target="zero", flags=()):
    saved = original.replace(target, "Z" + target[1:], 1)
    assert original.count(target) == 1, name
    CASES[name] = Case((*keys, "rZ"), saved, original, flags=(*OPTIONS, *flags))


walk = (DOWN, *([UP] * 4), *([DOWN] * 4), ESC)
edit("shared", SEED, ":set number\r/", *walk, "?", *walk, ":", UP, ESC)
edit("prefix", SEED, "?", Paste("alp"), "\x10", UP, "\x0e", DOWN, ESC)
edit("left", SEED, "/alZ", LEFT, UP, DOWN, "pha-one\r")
for label, change in (("typed", "x"), ("erase", "<BS>"), ("paste", Paste("x\nignored"))):
    edit(label, SEED, "/alp", UP, change, UP, DOWN, ESC)
edit("middle", "/", Paste("alha"), LEFT, LEFT, "p", ESC)
edit("inverse", "/alpha\r4G?", UP, "\rnN/", UP, DOWN, UP, ESC, "n", target="alpha-three")
edit("unchanged", "/alpha\rgg/", UP, "\x07", UP, "\x14\r", target="alpha-one")
edit("disabled", "/alpha\rgg/", UP, "\r", target="alpha-one", flags=("search.incsearch=false",))
edit("multiline", "/", Paste("beta\r\nignored"), "\r", target="beta-two")
edit("no-pattern", "nN")
edit("cancel", "/alpha\x07", ESC)
edit("changed", "/alpha\x07-one\r", target="alpha-one")
edit("ex-caret", ":", Paste("ab界"), LEFT, "X", ESC)
for label, exit_keys in (("abandon", ("old", ESC)), ("empty", ("<BS>",)),
                         ("accept", ("\r",)), ("spaces", ("   \r",))):
    edit("ex-" + label, ":", *exit_keys, ":w", ESC)


MATCHES = "start\nalpha one\nbetween\nalpha two\nalpha three\nlast\n"
NO_WRAP = ("search.wrapscan=false",)


def keys(text):
    return tuple(re.findall(r"<[A-Za-z]+>|.", text))


def choose(name, prompt, independent, result="alpha two", *, after="rZ", flags=(), original=MATCHES):
    # Each independent route uses ordinary Vim motions to select the same
    # target without relying on the prompt's manual match navigation.
    saved = original.replace(result, "Z" + result[1:]) if after.endswith("rZ") else result
    CASES[name] = Case((*keys(prompt), "\r", after), saved, original, flags=(*OPTIONS, *flags))
    CONTROLS[name] = (1 + len(keys(prompt)), (*keys(independent), after))


choose("forward", "/alpha\x07", "/alpha\rn")
choose("twice", "/alpha\x07\x07", "/alpha\rnn", "alpha three")
choose("back-from-first", "/alpha\x14", "/alpha\rnn", "alpha three")
choose("backward", "G?alpha\x14", "G?alpha\rn")
choose("forward-from-last", "G?alpha\x07", "G?alpha\rnn", "alpha one")
choose("both", "/alpha\x07\x14\x07", "/alpha\rn")
choose("caret", "/alpha\x07<Left>", "/alpha\rn")
choose("recall", "/alpha\rgg/<Up>\x07<Up>", "/alpha\rgg/alpha\rn")
choose("no-preview", "/alpha\x07\x07", "/alpha\rn", flags=("search.incsearch=false",))
choose("no-wrap", "3G/alpha\x14", "3G?alpha\r", "alpha one", flags=NO_WRAP)
choose("last-hit", "/alpha\x07\x07\x07", "/alpha\rnn", "alpha three", flags=NO_WRAP)
choose("repeat", "/alpha\x07", "/alpha\rn", "alpha three", after="nrZ")
choose("delete", "d/alpha\x07", "d2/alpha\r", "alpha two\nalpha three\nlast\n", after="")
choose("delete-back", "Gd?alpha\x14", "Gd2?alpha\r", "start\nalpha one\nbetween\nlast\n", after="")
choose("change", "c/alpha\x07", "c2/alpha\r", "X\nalpha two\nalpha three\nlast\n", after="X\x1b")
choose("delete-opposite", "3Gd/alpha\x14", "3Gd?alpha\r", MATCHES.replace("alpha one\n", ""),
       after="", flags=NO_WRAP)
tail = "alpha four\nalpha five\n"
choose("dot", "d/alpha\x07", "d2/alpha\r", "alpha two\nalpha three\nlast\n" + tail,
       original=MATCHES + tail, after=".u")


def compare(red, names, strict):
    direct = separate = extra = failed = 0
    for name in names:
        case = CASES[name]
        old, events, writes = trial(red, True, name, case)
        new, sent, saved = trial(BINARY, False, name, case)
        assert not events and not sent, name
        assert saved == [case.saved.encode(), case.original.encode()], (name, saved)
        assert writes[1] == case.original.encode(), name
        assert len(old) == len(new), name
        if name in CONTROLS and not strict:
            start, steps = CONTROLS[name]
            other, calls, files = trial(red, True, name, replace(case, steps=steps))
            assert not calls and files == saved, name
            # The actual prefix includes every key up to Enter. Verify the
            # commit, edit, both saves and undo against the independent run.
            length = len(new) - start
            assert old[:start] == new[:start] and new[start:] == other[-length:], name
            direct += start
            separate += length
            extra += len(files)
        else:
            changed = [i for i, pair in enumerate(zip(old, new, strict=True)) if pair[0] != pair[1]]
            if changed or writes != saved:
                failed += 1
                print(name, "frames", changed, "same files", writes == saved)
            direct += len(new) - len(changed)
    print(f"{len(names)} histories, {direct} direct frames, {separate} independent frames, "
          f"{2*len(names)} saves per editor, {extra} extra writes, {failed} differences.")
    return int(failed != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="include raw preview commits and file differences")
    args = parser.parse_args()
    raise SystemExit(compare(args.red.resolve(), args.cases or CASES, args.strict))
