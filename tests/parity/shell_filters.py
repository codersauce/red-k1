"""Compare Vim shell commands, full line boundaries and the next actual edit."""

import argparse
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from messages import snapshot
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

ESC = "\x1b"
TEXT = "one\nbravo\nalpha\nafter\n"
SORTED = "one\nalpha\nbravo\nafter\n"
ALL = "after\nalpha\nbravo\none\n"
HERE = "2j2l"
UPPER = "!tr a-z A-Z"
OTHER = (":edit other.txt\r", ":edit demo.txt\r")
ERROR = "× "
FINISHED = "✓ Shell finished:"
FAILED = "× Shell failed"


@dataclass(frozen=True)
class Case:
    commands: tuple
    prior: tuple = ()
    original: str = TEXT
    result: str | None = None
    notice: str = FINISHED
    delete: str | None = None


def one(command, position="", *, result=None, text=TEXT, notice=FINISHED, delete=None):
    prior = (position,) if position else ()
    return Case((command,), prior, text, result, notice, delete)


CASES = {
    "whole": one(":%" + UPPER, result=TEXT.upper()),
    "range": one(":2,3!sort", HERE, result=SORTED),
    "spaces": one(":2,3 !printf okay", HERE, result="one\nokay\nafter\n"),
    "middle": one(":2!printf middle", HERE, result="one\nmiddle\nalpha\nafter\n"),
    "last": one(":4!printf end", HERE, result="one\nbravo\nalpha\nend"),
    "delete": one(":4!true", HERE, result="one\nbravo\nalpha\n"),
    "missing-lf": one(":4!true", HERE, text=TEXT[:-1], result="one\nbravo\nalpha"),
    "remove-two": one(":2,4!true", "gg", text=TEXT[:-1], result="one", delete="on"),
    "partial": one(":3,99" + UPPER, "3j", result="one\nbravo\nALPHA\nAFTER\n"),
    "clamp": one(":1,96!printf hi", result="hi"),
    "visual": one(":!sort", "jvj", result=SORTED),
    "linewise": one(":!sort", "jVj", result=SORTED),
    "block": one(":!sort", "j\x16jl", result=SORTED),
    "marks": Case((":'<,'>!sort",), ("jVj", ESC, "gg"), result=SORTED),
    "point": one(":.!printf new", "j", notice=ERROR + "unknown command"),
    "dollar": one(":$!printf new", notice=ERROR + "unknown command"),
    "percent": one(":% !printf '%s'", result="{file}s"),
    "lf": one(r":2!printf 'first\r\nnext\r\n'", "G", result="one\nfirst\nnext\nalpha\nafter\n"),
    "crlf": one(r":2!printf 'first\nnext\n'", "G", text=TEXT.replace("\n", "\r\n"),
                result="one\r\nfirst\r\nnext\r\nalpha\r\nafter\r\n"),
    "crlf-output": one(r":%!printf 'first\r\nnext\r\n'", result="first\nnext\n"),
    "invalid": one(r":2!printf '\377'", notice=FAILED),
    "nonzero": one(":%!printf oops; exit 7", notice=FAILED),
    "stderr": one(":2!printf warn >&2; exit 3", notice=FAILED),
    "identical": one(":%!cat", "2j3l"),
    "empty": one(":!", notice=ERROR + "usage:"),
    "empty-filter": one(":%!", notice=ERROR + "usage:"),
    "no-history": one(":!!", notice=ERROR + "No previous"),
    "no-alternate": one(":!echo #", notice=ERROR + "No alternate"),
    "unnamed": one(":!echo %", ":enew\r", notice=ERROR + "No current"),
    "zero": one(":0!cat", notice=ERROR + "shell filter line numbers"),
    "backwards": one(":3,2!cat", notice=ERROR + "shell filter range start"),
    "past": one(":8!cat", notice=ERROR + "shell filter range starts"),
    "overflow": one(":111111111111111111111111111111111!cat", notice=ERROR + "number too large"),
    "no-marks": one(":'<,'>!cat", notice=ERROR + "last visual"),
    "bufdo": one(":bufdo %!cat", notice="bufdo does not support"),
    "simple": one(":!printf hello"),
    "leading": one(":!   printf hello"),
    "literal": one(r":!echo \% \# \!"),
    "repeat": Case((":!printf input", ":!!")),
    "substitution": Case((":!printf input", ":!echo !")),
    "prefix": Case((":!printf B", ":!echo A; !")),
    "reuse-for-filter": Case((":!sort", ":%!!"), result=ALL),
    "reuse-filter": Case((":2,3!sort", ":!!"), result=SORTED),
    "twice": Case((":2,3!sort", ":%!!"), result=ALL),
    "current": one(":!echo %"),
    "quoted": one(":!echo '%'"),
    "alternate": Case((":!echo '%' '#'",), OTHER),
    "relative": Case((":!echo #",), OTHER),
    "sort-target": one(":2,3!sort", HERE, result=SORTED, delete="one\nlpha\nbravo\nafter\n"),
    "filter-target": one(":2!printf middle", HERE, result="one\nmiddle\nalpha\nafter\n",
                         delete="one\niddle\nalpha\nafter\n"),
    "no-op-target": one(":%!cat", HERE, delete="ne\nbravo\nalpha\nafter\n"),
    "remove-target": one(":4!true", HERE, result="one\nbravo\nalpha\n", delete="one\nbravo\nlpha\n"),
}


# Coordinates in the file, starting at one. Check both caret cells and
# the whole rest of the screen, even on the intentional correction.
TARGETS = {
    "range": (2, 3, 1, "a"), "spaces": (2, 3, 1, "o"), "middle": (2, 3, 1, "m"),
    "last": (4, 3, 1, "e"), "delete": (3, 3, 1, "a"), "missing-lf": (3, 3, 5, "a"),
    "remove-two": (1, 1, 3, "e"), "identical": (1, 3, 1, "o"), "block": (2, 2, 1, "a"),
    "sort-target": (2, 3, 1, "a"), "filter-target": (2, 3, 1, "m"),
    "no-op-target": (1, 3, 1, "o"), "remove-target": (3, 3, 1, "a"),
}


def check_target(name, before, after):
    row, prior, target, char = TARGETS[name]
    assert before[0] == after[0] and before[2] == after[2] is None
    assert before[1] == (prior + 4, row) and after[1] == (target + 4, row)
    assert after[0][row - 1][target + 3] == char
    assert after[0][-2].endswith(f"{row}:{target}")
    changes = {}
    for left, right in zip(before[3], after[3], strict=True):
        assert left[:3] == right[:3]
        if left != right:
            changes[left[:2]] = left[3:], right[3:]
    assert set(changes) == {(row, prior + 3), (row, target + 3)}, changes
    caret = b"", b"16;16;20", b"229;72;77"
    assert changes[row, prior + 3][0] == changes[row, target + 3][1] == caret


def run(exe, reference, home, name):
    case = CASES[name]
    path = home / "demo.txt"

    def setup(root, env):
        path.write_bytes(case.original.encode())
        (root / "other.txt").write_text("other\n")
        env["SHELL"] = "/bin/sh"

    start = datetime.now()
    options = ["key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, home=home, name="idle", options=options,
                      prepare=setup, startup_args=[path.name]) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        frames, saves = [], []

        def capture():
            settle(ed, 0.14)
            frames.append(snapshot(ed, start))

        def save(text):
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows, "").startswith("✓ ") and path.read_bytes() == text.encode())
            ed.saved(path)
            saves.append(path.read_bytes())
            frames.append(saved_grid(ed, path))

        for keys in case.prior:
            ed.send(keys, frame=False)
            capture()
        for number, command in enumerate(case.commands, 1):
            old = ed.frames
            ed.send(command + "\r", frame=False)
            if case.notice in (FINISHED, FAILED):
                ed.wait(lambda: ed.frames > old and f"{number} retained" in ed.screen
                        and ed.lines.get(ed.rows, "").startswith(case.notice))
                capture()
                ed.send(ESC, frame=False)
                ed.wait(lambda: "Jobs ·" not in ed.screen)
            else:
                ed.wait(lambda: ed.frames > old and ed.lines.get(ed.rows, "").startswith(case.notice))
            capture()

        assert path.read_bytes() == case.original.encode()
        if name != "unnamed":
            result = case.result.replace("{file}", str(path)) if case.result is not None else case.original
            if case.delete is not None:
                ed.send("x", frame=False)
                capture()
                save(case.delete)
                ed.send("u", frame=False)
                capture()
            save(result)
            ed.send("u", frame=False)
            capture()
            save(SORTED if name == "twice" else case.original)
        assert (home / "other.txt").read_bytes() == b"other\n"
        return frames, saves


def compare(red, names, strict):
    matched = corrected = failed = saves = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-ex-", dir="/tmp") as directory:
            home = Path(directory).resolve() / "home"
            old, left = run(red, True, home, name)
            home.rename(home.with_name("previous"))
            new, right = run(BINARY, False, home, name)
        assert left == right, name
        saves += len(left)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if a == b:
                matched += 1
            elif not strict and name in TARGETS and i == 2:
                check_target(name, a, b)
                corrected += 1
            else:
                print(name, i, difference(a, b))
                failed += 1
    print(f"{matched}/{matched+corrected+failed} Ex shell screens, {corrected} cursor checks, {saves} saves.")
    if failed:
        raise SystemExit(1)


def large(exe, reference, rounds):
    # Cross both the former filter limit and the default child queue size.
    text = ("one two three four five six seven eight " * 25 + "\n") * rounds
    with first_launch(exe, reference, name="large.txt", content=text,
                      options=["key_hints.enabled=false", "formatting.on_save=false"],
                      extra_env={"SHELL": "/bin/sh"}) as (ed, cfg):
        path = cfg.parents[1] / "large.txt"
        ed.send("q")
        ed.sees("NORMAL")
        ed.send(":%!tr a-z A-Z\r", frame=False)
        ed.wait(lambda: FINISHED in ed.screen, timeout=90)
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Jobs ·" not in ed.screen and "ONE TWO" in ed.screen)
        assert path.read_bytes() == text.encode()
        for index, body in enumerate((text.upper().encode(), text.encode())):
            if index:
                ed.send("u", frame=False)
                ed.wait(lambda: "one two" in ed.screen, timeout=30)
            ed.send(":w!\r", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows, "").startswith('✓ "') and path.read_bytes() == body, timeout=45)
        print(f"{exe.name} {len(text)} bytes, filtered and restored exactly.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--large", action="store_true", help="Run two large filters and verify every saved byte")
    args = parser.parse_args()
    if args.large:
        for count in (9000, 36000):
            large(args.red.resolve(), True, count)
            large(BINARY, False, count)
    else:
        compare(args.red.resolve(), args.cases or CASES, args.strict)
