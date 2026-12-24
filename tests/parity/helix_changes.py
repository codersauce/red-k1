"""Compare Helix Git navigation to the committed file in disposable repositories."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import ESC, git, settle
from helix_parents import file_options
from terminal_views import difference, saved_grid, send_step
from welcome import BINARY, first_launch

BASE = "one\nold\nthree\nfour\nfive\nsix\nseven\neight\nnine\nten\n"
WORK = "one\nFRESH\nthree\nfour\nADD\nfive\nsix\neight\nNINE\nten\n"
FIRST = WORK.replace("FRESH\n", "")
LAST = WORK.replace("NINE\n", "")
INSERT = WORK.replace("ADD\n", "")
GAP = WORK.replace("eight", "ight")
BACK, FORWARD = "\x0f", "\t"
MISSING = "Diff is not available in current buffer"


class Case(NamedTuple):
    steps: list
    expected: str | None
    text: str = WORK
    committed: str | None = BASE
    staged: str | None = None
    edits: tuple = ()
    path: str = "example.txt"
    auto: str = "false"
    attributes: str = ""


CASES = {
    "next": Case(["]g"], FIRST),
    "previous": Case(["9j", "[g"], LAST),
    "first": Case(["5j", "[G"], FIRST),
    "last": Case(["j", "]G"], LAST),
    "count": Case(["2]g"], INSERT),
    "past-end": Case(["99]g"], LAST),
    "past-start": Case(["9j", "99[g"], FIRST),
    "gap": Case(["3]g"], GAP),
    "gap-prev": Case(["3]g", "[g"], INSERT),
    "gap-next": Case(["3]g", "]g"], LAST),
    "history": Case(["]g", "]g", BACK], FIRST),
    "forward": Case(["]g", "]g", BACK, FORWARD], INSERT),
    "edge-history": Case(["2]g", "]G", BACK], INSERT),
    "multi": Case(["C", "]g"], FIRST.replace("ADD\n", "")),
    "multi-edge": Case(["C", "]G"], LAST),
    "range": Case(["v", "2]g", ESC], WORK[WORK.index("five"):]),
    "range-back": Case(["9j", "v", "2[g", ESC], WORK.replace("eight\nNINE\n", "")),
    "around": Case(["j", "3l", "mag"], FIRST),
    "inside": Case(["4j", "mig"], INSERT),
    "on-gap": Case(["7j", "mig"], GAP),
    "off-change": Case(["2j", "mag"], WORK.replace("three", "hree")),
    "clean": Case(["]g", "2j", BACK, "j", "[G", "l", BACK], BASE.replace("old", "od"), BASE),
    "untracked": Case(["]g", "[g", "]G", "[G", "mig", "mag"], None, committed=None),
    "odd-name": Case(["]g"], FIRST, path="src/-touch 🌊.txt"),
    "crlf": Case(["]g"], FIRST.replace("\n", "\r\n"), WORK.replace("\n", "\r\n"), BASE.replace("\n", "\r\n")),
    "no-eol": Case(["]G"], "one\ntwo\n", "one\ntwo\nNEW", "one\ntwo\nold"),
    "insert-blank": Case(["]g"], "one\ntwo\n", "one\n\ntwo\n", "one\ntwo\n"),
    "deleted-end": Case(["]g", BACK, FORWARD], None, "one\ntwo\n", "one\ntwo\nthree\n"),
    "deleted-top": Case(["[G"], "wo\nthree\n", "two\nthree\n", "one\ntwo\nthree\n"),
    "wide-gap": Case(["]g"], "a\nword\n", "a\n🌊word\n", "a\nb\n🌊word\n"),
    "combining-gap": Case(["]g"], "a\nword\n", "a\néword\n", "a\nb\néword\n"),
    "multiple-lines": Case(["]g"], "a\nc\n", "a\none\ntwo\nc\n", "a\nb\nc\n"),
}

CASES.update({
    "select-first": Case(["9j", "v", "[G", ESC], FIRST),
    "select-last": Case(["v", "]G", ESC], LAST),
    "repeat-lines": Case(["]g"], "a\nx\na\nx\na\n", "a\nx\na\nx\na\nx\na\n", "a\nx\na\nx\na\n"),
    "duplicate": Case(["]g"], "one\na\nb\nthree\n", "one\nb\na\na\nb\nthree\n", "one\na\nb\nb\na\nthree\n"),
    "moved": Case(["]g"], "zero\n\nc\na\ne\nd\nlater\n", "zero\nb\nc\na\ne\nd\nlater\n", "zero\na\nb\nc\nd\ne\nlater\n"),
    "cluster": Case(["]g"], "top\nthree\n", "top\n👩‍💻élan\nthree\n", "top\nold\nthree\n"),
    "memory": Case(["j", "iX", ESC, "gg", "]g"], "one\nthree\n", "one\ntwo\nthree\n",
                   "one\ntwo\nthree\n", edits=("one\nXtwo\nthree\n",)),
})

# HEAD uses LF. A CRLF buffer either changes every line or contains
# only the individual changes above, depending on checkout settings.
for suffix, auto, attrs, converts in (
    ("default", "false", "", False),
    ("auto", "true", "", True),
    ("input", "input", "", False),
    ("binary", "false", "-text", False),
    ("lf", "true", "text eol=lf", False),
    ("crlf", "input", "text eol=crlf", True),
    ("off", "true", "-text", False),
    ("detect", "false", "text=auto eol=crlf", True),
    ("attribute", "false", "eol=crlf", True),
):
    result = FIRST if converts else WORK[1:]
    CASES["checkout-" + suffix] = Case(["]g"], result.replace("\n", "\r\n"), WORK.replace("\n", "\r\n"),
                                       auto=auto, attributes=attrs)

COMMITTED = "top\nfirst\nmiddle\nlast\nend\n"
STAGED = "top\nsaved\nmiddle\nlast\nend\n"
EDITED = STAGED.replace("last", "unsaved")
DIRTY = ["3j", "xd", "iunsaved\r", ESC, "gg"]
for name, keys, remove in (
    ("staged", ["]g"], "saved\n"),
    ("dirty", ["8]g"], "unsaved\n"),
    ("staged-back", ["]g", "8]g", "[g"], "saved\n"),
    ("dirty-object", ["3j", "mig"], "unsaved\n"),
):
    # Recording the deletion and insertion separately checks that a
    # navigation request never starts an additional undo transaction.
    CASES[name] = Case(DIRTY + keys, EDITED.replace(remove, "", 1), STAGED, COMMITTED, STAGED,
                       (STAGED.replace("last\n", ""), EDITED))

# The published release splits bare CR, the newer pin counts LF when
# displaying and counts CR again in the diff. Verify each delete by its
# actual saved bytes. The three outcomes may have different line numbers.
BARE = "one\rfirst\nfresh\nthree\nfour\n"
BASE_CR = BARE.replace("fresh", "old")
REMOVE_TWO = BARE.replace("fresh\n", "")
REMOVE_THREE = BARE.replace("three\n", "")
BARE_CASES = {
    "next": (["]g"], "2:6", REMOVE_TWO, "3:6", REMOVE_THREE, "3:6", REMOVE_TWO),
    "first": (["[G"], "2:6", REMOVE_TWO, "3:6", REMOVE_THREE, "3:6", REMOVE_TWO),
    "last": (["]G"], "2:6", REMOVE_TWO, "3:6", REMOVE_THREE, "3:6", REMOVE_TWO),
    "previous": (["9j", "[g"], "2:1", REMOVE_TWO, "3:1", REMOVE_THREE, "3:1", REMOVE_TWO),
    "inside": (["j", "mig"], "2:6", REMOVE_TWO, "2:1", BARE.replace("fresh", "resh"), "3:6", REMOVE_TWO),
    "around": (["2j", "mag"], "3:1", BARE.replace("three", "hree"), "3:6", REMOVE_THREE,
               "4:1", BARE.replace("three", "hree")),
}


def bare_controls(red, release, strict):
    styles = writes = total = 0
    for name, (keys, pos, target, pin_pos, pin, old_pos, old) in BARE_CASES.items():
        original = Case(keys, old if release else pin, BARE, BASE_CR)
        fixed = Case(keys, target, BARE, BASE_CR)
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-change-") as tmp:
            home = Path(tmp).resolve() / "work"
            a, before = run(red, True, home, original, name, release)
            home.rename(home.with_name("ref"))
            b, after = run(BINARY, False, home, fixed, name)
            assert a[len(keys)-1][0][-2].endswith(" " + (old_pos if release else pin_pos))
            assert b[len(keys)-1][0][-2].endswith(" " + pos)
            writes += before != after
            for x, y in zip(a, b, strict=True):
                styles += bool(difference(x, y))
                total += 1
    print(f"{len(BARE_CASES)} bare CR cases, {styles}/{total} differing screens, "
          f"{writes} different deletions, {2 * len(BARE_CASES)} checked saves per editor.")
    if strict and (styles or writes):
        raise SystemExit(1)


def run(exe, rust, root, case, name, release=False):
    path = root / case.path
    frames, writes = [], []

    def prepare(home, env):
        file_options("txt")["prepare"](home, env)
        git(home, env, "init", "-q", "-b", "fixture")
        git(home, env, "config", "core.autocrlf", "false")
        if case.committed is not None:
            path.write_bytes(case.committed.encode())
            git(home, env, "add", "--", case.path)
            git(home, env, "commit", "-qm", "base")
        if case.staged is not None:
            path.write_bytes(case.staged.encode())
            git(home, env, "add", "--", case.path)
        if case.attributes:
            (home / ".gitattributes").write_text("*.txt " + case.attributes + "\n")
        if case.auto != "false":
            git(home, env, "config", "core.autocrlf", case.auto)
        path.write_bytes(case.text.encode())

    options = ["editing_model=helix", "key_hints.enabled=false", "completion.auto_trigger=false",
               "formatting.on_save=false", "formatting.on_paste=false"]
    with first_launch(exe, rust, home=root, name=case.path, content=case.text, options=options,
                      prepare=prepare, expect_welcome=False) as (ed, _):
        ed.sees("NOR")
        def index():
            return git(root, ed.env, "ls-files", "--stage", "-z")
        before = index()
        for step in case.steps:
            send_step(ed, step)
            if step == ESC:
                ed.wait(lambda: ed.lines[ed.rows - 1].strip().startswith("NOR"))
            if case.committed is None:
                ed.sees(MISSING)
            settle(ed, .13)
            frames.append(saved_grid(ed, path))
        assert index() == before and path.read_bytes() == case.text.encode()
        if case.expected is not None:
            def write(expected):
                previous, num = path.read_bytes(), ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait_for_write(path, after=num, previous=previous)
                if release:
                    count = expected.count("\n") + expected.count("\r")
                    notice = f"✓ {json.dumps(str(path))} {count}L, {len(expected.encode())}B written"
                    assert ed.lines[ed.rows] == notice, (ed.lines[ed.rows], notice)
                else:
                    ed.saved(path)
                assert path.read_bytes() == expected.encode(), (name, path.read_bytes()[:140], expected[:140])
                writes.append(expected)
                frames.append(saved_grid(ed, path))
            ed.send("d", frame=False)
            ed.wait(lambda: "[+]" in ed.screen)
            settle(ed, .1)
            frames.append(saved_grid(ed, path))
            write(case.expected)
            for expected in reversed((case.text, *case.edits)):
                ed.send("u", frame=False)
                ed.wait(lambda: "[+]" in ed.screen)
                settle(ed, .1)
                frames.append(saved_grid(ed, path))
                write(expected)
        assert index() == before and path.read_bytes() == case.text.encode()
    return frames, writes


def compare(red, names):
    total = saves = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-change-") as tmp:
            root = Path(tmp).resolve() / "work"
            old, files = run(red, True, root, CASES[name], name)
            root.rename(root.with_name("reference"))
            new, edited = run(BINARY, False, root, CASES[name], name)
            assert edited == files
            saves += len(files)
            for i, (a, b) in enumerate(zip(old, new, strict=True)):
                assert not (diff := difference(a, b)), (name, i, diff)
                total += 1
    print(f"{len(names)} Git change histories, {total} styled grids and {saves} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--bare-cr", choices=("current", "release"), help="Check the corresponding historical behavior")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if args.bare_cr:
        bare_controls(args.red.resolve(), args.bare_cr == "release", args.strict)
    else:
        compare(args.red.resolve(), args.names or CASES)
