"""Check the cursor after typed components combine into one displayed character."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, encoded, first_launch, settle
from terminal_views import difference, saved_grid


SOURCE = "foo\nsecond\n"
CASES = {}
for name, cluster in (("accent", "e\u0301"), ("skin", "👋🏽"), ("flag", "🇧🇷"), ("joined", "👩‍💻"),
                      ("precomposed", "é")):
    for action in ("type", "backspace"):
        CASES[f"{name}-{action}"] = (cluster, action, False)
        if name == "accent":
            CASES[f"alt-{name}-{action}"] = (cluster, action, True)


def run(exe, ref, case, paste=False):
    cluster, action, alt = CASES[case]
    typing = action == "type"
    prior = ref and not paste and len(cluster) > 1
    if prior and cluster == "👩‍💻":
        initial = "Z👩‍f💻oo"
        result = "Z👩‍f💻Qoo" if typing else "Z👩‍foo"
    else:
        initial = "Z" + cluster + "foo"
        if prior:
            result = "Z" + cluster + ("fQoo" if typing else "oo")
        else:
            result = ("Z" + cluster + "Qfoo") if typing else "Zfoo"

    with first_launch(exe, ref, content=SOURCE, options=OPTIONS) as (ed, cfg):
        path = cfg.parents[1] / "demo.txt"
        frames = []
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.send("iZ", frame=False)
        ed.sees("Zfoo")

        def frame():
            settle(ed, .12)
            frames.append(saved_grid(ed, path))

        def save(expected):
            before, old = ed.frames, path.read_bytes()
            ed.send(SAVE, frame=False)
            ed.wait_for_write(path, after=before, previous=old)
            ed.saved(path)
            assert path.read_bytes() == expected.encode(), (case, ref, paste, path.read_bytes())
            frame()

        frame()
        if paste:
            ed.send(ESC + "[200~" + cluster + ESC + "[201~", frame=False)
        else:
            for ch in cluster:
                ed.send(encoded(ch, 3) if alt else ch)
        ed.sees(initial)
        frame()
        ed.send("Q" if typing else "\x7f", frame=False)
        ed.sees(result)
        frame()
        ed.send(ESC, frame=False)
        ed.sees("NORMAL")
        frame()
        save(result + "\nsecond\n")
        for key, line in (("u", "foo"), ("\x12", result), ("u", "foo")):
            ed.send(key, frame=False)
            ed.wait(lambda: ed.lines.get(1) == "  1 " + line)
            frame()
            save(line + "\nsecond\n")
        return frames


def compare(red, cases, strict):
    direct = controls = failed = 0
    for name in cases:
        old = run(red, True, name)
        current = run(BINARY, False, name)
        # A second reference session inserts precisely the same scalars
        # together. Compare every caret and the next edit in both histories.
        separate = len(CASES[name][0]) > 1
        expected = run(red, True, name, paste=True) if separate else old
        for i, (raw, actual, target) in enumerate(zip(old, current, expected, strict=True)):
            if error := difference(raw if strict else target, actual):
                failed += 1
                print(name, i, error)
            elif raw == actual:
                direct += 1
            else:
                controls += 1
    print(f"{len(cases)} typing histories, {direct} direct screens, {controls} via paste controls, "
          f"{4*len(cases)} saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="also require the raw typed cursor and bytes")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
