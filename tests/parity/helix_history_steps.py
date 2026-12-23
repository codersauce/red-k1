"""Compare counted history commands with separate one-step invocations."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_typed import BINARY, EDITS, INITIAL, ONE, TWO, Case, check_bytes, difference, run

CASES = {
    command + "-" + count: (command, count)
    for command in ("earlier", "ear", "later", "lat")
    for count in ("2", "+2", "3")
}


def compare(red, names, strict):
    checked = 0
    differences = 0
    for name in names:
        command, count = CASES[name]
        older = command.startswith("ear")
        prefix = EDITS if older else (*EDITS, "uu")
        step = ":" + command
        request = Case(INITIAL, (*prefix, step + " " + count),
                       INITIAL if older else TWO, INITIAL if older else ONE)
        # Check the actual reference result, then replay the equivalent
        # single steps from a fresh editor to establish the intended end.
        original, saved = run(red, True, request)
        assert saved == [ONE.encode(), INITIAL.encode()]
        assert original[len(prefix)][0][-1] == "document or selection changed before Helix input"
        control = replace(request, steps=(*prefix, *([step] * int(count))))
        expected, correct = run(red, True, control)
        check_bytes(name, control, correct)
        actual, result = run(BINARY, False, request)
        check_bytes(name, request, result)
        # Compare every setup frame, the target, the save, undo and second
        # save. Only the control's intermediate history steps are omitted.
        frames = expected[:len(prefix)] + expected[-4:]
        for i, (a, b) in enumerate(zip(frames, actual, strict=True)):
            assert a == b, (name, i, difference(a, b))
            checked += 1
        if saved != result:
            differences += 1
            if strict:
                print(name, "Red", saved, "K1", result)
    print(f"{checked} history control screens, {differences} corrected commands, {2*len(names)} exact saves.")
    if strict and differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
