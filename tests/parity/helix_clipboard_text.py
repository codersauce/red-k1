"""Check the next edit, undo and exact bytes after a Helix clipboard read."""

import argparse
from dataclasses import replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_paste import BINARY, Case, ESC, FLAGS, trial

SELECT = "%s[ab]+\r"
CLIPS = {
    "mixed": "x\ry\nz\r\n", "return": "x\r", "line": "x\n", "newline": "\n", "unicode": "α\nβ",
    "emoji": "👋\r\n🙃\r\n", "empty": "", "none": None,
}
KEYS = {"replace": "2 R", "after": "2 p", "before": "2 P",
        "named": '2"+R', "system": '2"+p', "primary": '2"*P'}
CASES = {}


def expected(key, clip, end):
    source = "aa bb" + end
    if not clip:
        return source
    newline = end or "\n"
    # A register selection consumes its own count. A Space command
    # uses the count on the clipboard operation itself.
    count = 1 if '"' in key else 2
    value = clip.replace("\r\n", "\n").replace("\r", "\n").replace("\n", newline) * count
    if key.endswith("R"):
        return value + " " + value + end
    if clip.endswith("\n"):
        if key.endswith("P"):
            return value * 2 + source
        return source + (("" if end else "\n") + value) * 2
    if key.endswith("p"):
        return "aa" + value + " bb" + value + end
    return value + "aa " + value + "bb" + end


for row, end in (("lf", "\n"), ("crlf", "\r\n"), ("last", "")):
    for label, clip in CLIPS.items():
        for action, keys in KEYS.items():
            source = "aa bb" + end
            saved = expected(keys, clip, end)
            old = " " + end if clip == "" and keys.endswith("R") else saved
            case = Case((SELECT, keys, ESC), saved, source, clipboard=clip, flags=FLAGS)
            CASES[f"{row}-{label}-{action}"] = case, old, source

for name, key in (("after", " p"), ("before", " P"), ("replace", " R"), ("named", '"+R'),
                  ("primary", '"*R'), ("before-system", '"+P'), ("after-primary", '"*p')):
    source = "aa bb\n"
    old, undo = {"R": ("", " \n"), "p": ("aabb", source), "P": ("a b\n", source)}[key[-1]]
    CASES["delete-" + name] = Case((SELECT, key, "d", ESC), " \n", source, clipboard="", flags=FLAGS), old, undo


def compare(red, names, strict):
    direct = controlled = changes = extra = 0
    for name in names:
        case, first, undo = CASES[name]
        options = dict(primary=case.clipboard)
        rust, sent, before = trial(red, True, name, case, **options)
        k1, received, after = trial(BINARY, False, name, case, **options)
        keys = case.steps[1]
        read = "primary_read" if "*" in keys else "clipboard_read"
        assert sent == received == [(len(SELECT + keys), dict(type=read))], (name, sent, received)
        assert before == [first.encode(), undo.encode()], (name, before)
        assert after == [case.saved.encode(), case.original.encode()], (name, after)
        changes += sum(x != y for x, y in zip(before, after, strict=True))
        if case.clipboard == "":
            # A real no-value reply must match the guarded edit at every
            # key. Check the following deletion too, even when paste alone
            # wouldn't write any bytes.
            idle = replace(case, clipboard=None)
            frames, events, saved = trial(red, True, name, idle)
            assert frames == k1 and events == received and saved == after, (name, "no-value control")
            extra += 1
        else:
            assert rust == k1, (name, [i for i, (a, b) in enumerate(zip(rust, k1)) if a != b])
        for a, b in zip(rust, k1, strict=True):
            if a == b:
                direct += 1
            else:
                controlled += 1
    print(f"{len(names)} clipboard histories, {direct} direct screens, {controlled} independent screens, "
          f"{len(names) * 2} saves per editor, {changes} different files, {extra} extra Rust controls")
    if strict:
        assert not controlled and not changes


def bare_returns(red, release, strict):
    # A final bare return is visible in K1. Check the bytes for each
    # editor independently, including both edits at the same position.
    sources = (("", "", "word"), ("ST\n", "j", "word"), ("ST\r\n", "j", "word"), ("", SELECT, "aa bb"))
    total = different = 0
    for prefix, motion, word in sources:
        end = "\r\n" if prefix.endswith("\r\n") else "\n"
        source = prefix + word + "\r"
        count = 2 if motion == SELECT else 1
        line = "xy" + end
        for key, clip in ((" p", "xy\n"), (" p", "xy\r\n"), (" P", "xy\n")):
            if key == " P":
                expected = legacy = prefix + line * count + word + "\r"
            else:
                expected = source + (end + line) * count
                legacy = prefix + word + (line if count == 1 else "xxy\ny\n") + "\r"
                if release:
                    legacy = source + line * count
            case = Case((motion, key, ESC), expected, source, flags=FLAGS, clipboard=clip)
            for exe, ref, result in ((red, True, legacy), (BINARY, False, expected)):
                frames, events, saves = trial(exe, ref, "bare", case)
                assert events == [(len(motion + key), dict(type="clipboard_read"))]
                assert saves == [result.encode(), source.encode()], (source, key, ref, saves)
                if not ref:
                    assert any(word + "·" in row for row, _ in frames[0][0])
            total += 1
            different += expected != legacy
    print(f"{total} bare CR histories, {total * 2} saves per editor, {different} different files")
    if strict:
        assert not different


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--bare", action="store_true", help="Only run the final bare CR checks")
    parser.add_argument("--release", action="store_true", help="Use 0.17.0 for bare CR expectations")
    args = parser.parse_args()
    if args.bare:
        if args.cases:
            parser.error("--bare takes no case names")
        bare_returns(args.red.resolve(), args.release, args.strict)
    else:
        compare(args.red.resolve(), args.cases or CASES, args.strict)
