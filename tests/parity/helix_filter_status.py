"""Check that Helix never treats diagnostics as replacement text or success."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_shell import BINARY, ESC, OPTIONS, TEXT, WORDS, first_launch, record, save, setup, submit

FAIL = "printf note >&2; exit 2"
SECOND = 'v=$(/bin/cat); if [ "$v" = baz ]; then printf failed >&2; exit 2; fi'
REJECT = "Shell command failed: status 2"
ONLY = "Shell command returned only diagnostics. No changes applied"

# Check both outcomes independently. All inputs and outputs are local fixtures.
# A subsequent change makes the selections retained by $ directly observable.
CASES = {
    # Initial keys, command route, shell input, Rust save, K1 save, K1 notice.
    "whole": ("%", "|", FAIL, "note", TEXT, REJECT),
    "typed": ("%", ":pipe", FAIL, "note", TEXT, REJECT),
    "point": ("", "|", FAIL, "noteoo bar\nfoo baz\n", TEXT, REJECT),
    "before": ("", "!", FAIL, "note" + TEXT, TEXT, REJECT),
    "after": ("", ESC + "!", FAIL, "fnoteoo bar\nfoo baz\n", TEXT, REJECT),
    "later": (WORDS, "|", SECOND + "; printf OK", "foo OK\nfoo failed\n", TEXT, REJECT),
    "keep": (WORDS, "$", SECOND, "foo Ω\nfoo Ω\n", "foo Ω\nfoo baz\n", ""),
    "both": ("%", "|", "printf ready; printf warning >&2; exit 2", "warning", TEXT, REJECT),
    "success": ("%", "|", "printf ready; printf warning >&2", "warning", "ready", ""),
    "only": ("%", "|", "printf diagnostic >&2", "diagnostic", TEXT, ONLY),
}


def selection(frame):
    # Exclude only the prompt row. Check the entire document, status, both
    # cursors and all remaining colors, including every selection and anchor.
    rows, cursor, native, cells = frame
    return rows[:-1], cursor, native, [c for c in cells if c[0] < len(rows)]


def trial(exe, reference, case):
    before, key, command, rust, k1, refusal = case
    body = rust if reference else k1
    with first_launch(exe, reference, options=OPTIONS, content=TEXT, prepare=setup) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"
        ed.send("q")
        ed.sees("NOR")
        frames = []
        # Moving away and back materializes the one-character selection
        # before taking its baseline. The launch caret alone has no range.
        record(ed, frames, before or "lh")
        submit(ed, frames, key, command)
        if key == "$":
            ed.sees("1/2" if reference else "1/1")
            record(ed, frames)
            ed.send("cΩ" + ESC, frame=False)
        if not reference and refusal:
            ed.sees(refusal)
            record(ed, frames)
            assert frames[-1][0][-1] == refusal
            assert selection(frames[0]) == selection(frames[-1]), (command, ed.screen)
        else:
            ed.wait(lambda: ed.lines.get(1, "") == "  1 " + body.partition("\n")[0])
            record(ed, frames)
        assert path.read_bytes() == TEXT.encode()
        save(ed, frames, path, body)
        if body != TEXT:
            ed.send("u", frame=False)
            ed.wait(lambda: ed.lines.get(1, "") == "  1 foo bar")
            record(ed, frames)
            save(ed, frames, path, TEXT)
        return body


def compare(red, names, strict):
    different = 0
    for name in names:
        case = CASES[name]
        before = trial(red, True, case)
        after = trial(BINARY, False, case)
        if before != after:
            different += 1
            if strict:
                print(name, "Red", repr(before), "K1", repr(after))
    print(f"{len(names)} Helix filter checks, {different} separate saved-text corrections.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
