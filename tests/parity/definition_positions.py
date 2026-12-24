"""Check both directions of a definition jump with an independent UTF-16 location."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from line_sync import BINARY, replay, session
from terminal_test import visible_columns


# The four prefixes each occupy two UTF-16 units. Only some take two
# graphemes or two terminal cells. Padding puts a target beyond 3 KiB.
CASES = {
    "ascii": ("\n", "--", 0),
    "wide": ("\n", "雪a", 0),
    "emoji": ("\n", "💡", 0),
    "combining": ("\n", "e\u0301", 0),
    "cr": ("\r", "--", 0),
    "long-crlf": ("\r\n", "💡", 465),
    "long-cr": ("\r", "💡", 465),
    "long-control": ("\r\n", "--", 465),
}


def run(exe, reference, home, name, release):
    sep, lead, padding = CASES[name]
    head = f"first{sep}second\n" + "中٠\r\n" * padding
    original = head + f"{lead}target\n{lead}decoy\n🌊caller\n"
    reply = {"line": padding + 2, "character": 2}
    # The server ignores the incoming position. A bad request cannot
    # explain a second error when converting the destination to a cursor.
    shifted_line = reference and sep == "\r" and not release
    shifted_column = reference and lead in ("💡", "e\u0301")
    word = "decoy" if shifted_line else "target"
    index = int(shifted_column)
    edited = original.replace(word, word[:index] + word[index + 1:])
    with session(exe, reference, home, original, definition=reply) as (ed, opened, received):
        def cursor_line():
            return ed.lines.get(ed.cursor[1], "") if ed.cursor else ""

        ed.send("Gl", frame=False)
        ed.wait(lambda: "caller" in cursor_line() and ed.lines[ed.rows - 1].endswith(":2"))
        ed.send("gd", frame=False)
        request = received("definition")
        assert request["textDocument"]["uri"] == opened["uri"]
        position = request["position"]
        assert position == {"line": padding + 4 - shifted_line, "character": 2}, (name, position)
        ed.wait(lambda: "target" in cursor_line() or "decoy" in cursor_line())
        row = cursor_line()
        assert word in row, (name, word, row)
        assert ed.cursor[0] == visible_columns(row[:row.index(word)]) + 1 + index, (row, ed.cursor)
        updates = []
        mirror = original
        version = opened["version"]
        for i, (keys, expected) in enumerate((("x", edited), ("u", original)), 1):
            ed.send(keys, frame=False)
            change = received("didChange", i)
            doc = change["textDocument"]
            assert doc["uri"] == opened["uri"] and doc["version"] > version
            version = doc["version"]
            updates.append(change["contentChanges"])
            mirror = replay(mirror, updates[-1])
            ed.send(":w!\r", frame=False)
            saved = received("didSave", i)
            assert saved["textDocument"]["uri"] == opened["uri"] and saved["text"] == expected
            assert (home / "source.rs").read_bytes() == expected.encode(), (name, i)
            if reference and sep == "\r":
                # Both Rust builds currently send LF-only change ranges,
                # even when the older release navigates to the right row.
                assert updates[-1][0]["range"]["start"]["line"] == reply["line"] - release
                assert mirror != expected, (name, i)
            else:
                assert mirror == expected, (name, i)
        return position, word, index, updates


def compare(red, cases, release, strict):
    direct = different = 0
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-definition-") as folder:
            home = Path(folder) / "editor"
            before = run(red, True, home, name, release)
            home.rename(home.with_name("rust"))
            after = run(BINARY, False, home, name, release)
            if name in ("ascii", "wide", "long-control"):
                assert before == after, (name, before, after)
                direct += 1
            else:
                assert before != after, name
                different += 1
                if strict:
                    print(name, before, after)
    print(f"{direct} identical and {different} separately checked definition jumps, "
          f"{2 * len(cases)} changes and saves per editor.")
    if strict and different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--release-017", action="store_true", help="Check the published 0.17.0 row model")
    parser.add_argument("--strict", action="store_true", help="Report and fail on raw differences")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.release_017, args.strict)
