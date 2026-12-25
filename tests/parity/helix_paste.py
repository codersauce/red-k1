"""Compare Helix counts and bracketed paste through a private protocol 5 client."""

import argparse
import base64
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_clipboard import BINARY, Case, Paste, trial

ESC = "\x1b"
TEXT = "0123456789\nghi\nxyz\n"
FLAGS = ("editing_model=helix", "completion.enabled=false", "formatting.on_paste=false")
CASES = {}

for group, prefix in (("space", " "), ("window", "\x17"), ("nested", " w"), ("hunks", " z"),
                      ("view", "z"), ("sticky", "Z"), ("before", "["), ("after", "]"),
                      ("match", "m"), ("goto", "g")):
    for name, keys, count in (
        ("prior", "2" + prefix, 2), ("later", prefix + "2", 2), ("both", "2" + prefix + "3", 23),
        ("zero", "2" + prefix + "0", 20), ("cancel", "2" + prefix + "3" + ESC, 1),
    ):
        # A following l must move once. A surviving prefix can move
        # several positions or interpret that key as a panel action.
        CASES[f"{group}-{name}"] = Case(
            (keys, Paste("λ"), "l", ESC), "λ" * count + TEXT, TEXT, flags=FLAGS, reads=0,
        )

for label, source in (("lf", "abc\nabc\n"), ("crlf", "abc\r\nabc\r\n"), ("glyph", "👋 b 👋\n")):
    for name, prefix in (("normal", ""), ("select", "v"), ("unbound", "V"), ("insert", "i"),
                         ("cancel", "2 " + ESC), ("replace", "r"), ("find", "f")):
        CASES[f"{label}-{name}"] = Case(
            (prefix, Paste("Qλ"), ESC), "Qλ" + source, source, flags=FLAGS, reads=0,
        )

# An ordinary yank leaves the system clipboard alone. The explicit copy keeps the two selection boundaries.
CASES["fragments"] = Case(
    ("%s[ab]+\r", "y", " y", " p", Paste("é"), ESC),
    "aéa bbébb\n", "a bb\n", "aa bbbb\n", clipboard="system", flags=FLAGS,
)


def compare(red, names):
    frames = effects = 0
    for name in names:
        case = CASES[name]
        old, sent, before = trial(red, True, name, case)
        new, received, after = trial(BINARY, False, name, case)
        expected = [case.saved.encode(), (case.undone or case.original).encode()]
        assert before == after == expected, (name, before, after, expected)
        events = []
        if name == "fragments":
            values = base64.b64encode(b"a\nbb").decode()
            events = [(11, dict(type="register_write", target="system", base64=values)),
                      (13, dict(type="clipboard_read"))]
        assert sent == received == events, (name, sent, received)
        effects += len(sent)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            assert a == b, (name, i, a[1], b[1], a[0][-1][0].strip(), b[0][-1][0].strip())
            frames += 1
    print(f"{len(names)} Helix paste histories, {frames} styled screens, {effects} clipboard events, "
          f"{2 * len(names)} exact saves per editor")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
