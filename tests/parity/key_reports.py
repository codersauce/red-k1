"""Compare both key inspectors with synthetic PTY input, including mode cleanup."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from key_protocol import capture
from terminal_test import BINARY

KITTY = b"\x1b[?1u\x1b[?1;2c"
DEVICE = b"\x1b[?1;2c"


def encoded(*codes):
    return "kitty", b"".join(b"\x1b[" + code.encode() + b"u" for code in codes), len(codes)


CASES = {
    "legacy": ("legacy", b"\r\n\x7f\x08\tZz", 7),
    "legacy-alt": ("legacy", b"\x1b\r\x1b\x7f\x1bx\x1bX\x1b\t", 5),
    "escape": ("legacy", b"\x1b", None),
    "cancel": ("legacy", b"\x03", None),
    "private": ("legacy", "qZsecretΩ7👋".encode(), 11),
    "arrows": ("legacy", b"\x1b[Z\x1b[1;4A\x1b[1;5D", 3),
    "enter": encoded(*(f"13;{n}" for n in range(1, 9))),
    "backspace": encoded("127;2", "127;3", "127;5", "8;1", "8;5"),
    "tabs": encoded("9;2", "9;5", "10;1", "13;1"),
    "ctrl-j": encoded("106;5", "106;6", "106;7", "106;8", "74;5"),
    "printable": encoded("65", "65;1", "65;2", "97;2", "97;8"),
    "modifiers": encoded("106;9", "97;17", "97;33", "97;65"),
    "escape-repeat": encoded("27;1:3", "27;1:2"),
    "functional": encoded("57345;1", "57347;1", "57346;1", "57414;1"),
    "arrow-repeat": ("kitty", b"\x1b[1;5:2A\x1b[1;2:3D", 2),
    "modifier-keys": encoded(*(f"{n};1" for n in range(57441, 57453))),
    "release": encoded("13;1:3", "127;5:2", "107;8:3", "67;5:3", "99;5:3", "99;5"),
    "masks": encoded("13;64", "13;128", "13;256", "13;9", "9;6"),
    "codes": encoded("0;1", "10;5", "8;5", "1;5", "3;1", "32;5", "13;1", "127", "27;3"),
    "shifted": encoded("65;2", "97:65;2", "97:65;1", "97;5:2", "106:74;6"),
    "xterm": ("xterm", b"\x1b[27;2;13~\x1b[27;4;13~\x1b[27;5;127~", 3),
    "xterm-char": ("xterm", b"\x1b[27;5;8~\x1b[27;5;10~\x1b[27;5;9~\x1b[27;5;106~\x1b[27;3;27~", 5),
}
for name, sample in (("unicode", "ⓎⓟⒶⅩⅠᾈǅℂⱢⅅÑĲ𝐌🄰🅰ÄÜÅ🇦"), ("case", "aZYäèÖΣ🙂ⱯẞⒹ²㉑")):
    CASES[name] = ("legacy", sample.encode(), len(sample))


def compare(red):
    trials = reports = 0

    def check(protocol, chunks, **options):
        nonlocal trials, reports
        expected = capture(red, protocol, chunks, **options)
        actual = capture(BINARY, protocol, chunks, **options)
        assert expected == actual, (protocol, options, expected, actual)
        assert b"secret" not in actual and "👋".encode() not in actual
        trials += 1
        reports += actual.count(b"code=")

    for protocol, data, count in CASES.values():
        check(protocol, [data], count=count)
    for protocol in ("legacy", "kitty", "xterm"):
        check(protocol, [], count=0)
    for term in ("dumb", "", "xterm", "xterm-256color", "xterminal", "rxvt-unicode",
                 "screen", "screen-256color", "screenfake", "tmux-256color", "vt100", "linux"):
        check("auto", [], count=0, term=term, reply=DEVICE)
    check("auto", [], count=0)
    check("auto", [b"\n"], reply=KITTY)
    check("auto", [b"\r"], term="vt100", reply=b"\x1b[?1u")
    for delay in (0.06, 0.36):
        for count in (0, 1):
            check("auto", [b"\r"], count=count, reply=KITTY, early=True, delay=delay)
    print(f"{trials} terminal streams and {reports} key reports matched. All terminal modes restored.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    compare(parser.parse_args().red.resolve())
