"""Exercise Vim multi-cursor selections and edits with both terminal clients."""

import argparse
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import BINARY, ESC, compare, first_launch, settle

DOWN, UP = "\x1b[1;5B", "\x1b[1;5A"
LEFT, RIGHT = "\x1b[1;2D", "\x1b[1;2C"
N, TAB, BS = "\x0e", "\t", "\x7f"
BLOCK = "\x16"
FOUR = "foo foo foo foo"
TWO = "foo foo"
LINES = "abcdef\nabcdef"
PAIR = [(N, "MULTI 1/1"), (N, "MULTI 2/2")]
EXIT = (ESC, ("NORMAL", "MULTI "))
CHANGE = ["c", "X", EXIT]
CASES = {
    "word": ("foo foo foo_bar foo", [*PAIR, "c", "bar", EXIT], "bar bar foo_bar foo"),
    "visual": ("foobar foo foobar", ["v", "ll", N, *CHANGE], "Xbar X foobar"),
    "backward": ("foobar foo foobar", ["ll", "v", "hh", N, "i", "X", EXIT], "Xfoobar Xfoo foobar"),
    "edge-flag": ("🇺🇺 🇰🇺🇺🇺", ["v", N, *CHANGE], "X 🇰🇺X"),
    "edge-family": ("👩👩 👨‍👩👩👩", ["vl", N, *CHANGE], "X 👨‍👩X"),
    "edge-nearest": ("👩👩\n👨‍👩👩👩\n👩👩\n", ["vl", N, *CHANGE], "X\n👨‍👩X\n👩👩\n"),
    "edge-backward": ("👩👩 👨‍👩👩👩 👩👩", ["vl", N, "N", "N", *CHANGE], "X 👨‍👩X X"),
    "edge-accent": ("aa aáaaa aaa", ["vl", N, *CHANGE], "X aáXa aaa"),
    "edge-tone": ("👋 👋🏾👋", ["v", N, *CHANGE], "X 👋🏾X"),
    "accent": ("a á a", ["v", N, *CHANGE], "X á X"),
    "seed": (TWO, ["v", "ll", (N, "MULTI"), (ESC, "NORMAL"), ("gv", "VISUAL"), *CHANGE], "X foo"),
    "multiline": ("foo\nfoo", ["v", "j", N, (ESC, "NORMAL"), "x"], "foo\noo"),
    "wrap": (TWO, [N, N, N, N, *CHANGE], "X X"),
    "next-prev": (FOUR, [*PAIR, "N", "N", "n", *CHANGE], "X X foo X"),
    "back-remove": (FOUR, [*PAIR, "N", "q", "Q", *CHANGE], "foo X foo foo"),
    "clear": (FOUR, [*PAIR, "N", "q", "Q", "Q", "x"], "foo fo foo foo"),
    "skip": (FOUR, [*PAIR, "q", *CHANGE], "X foo X foo"),
    "next": (FOUR, [N, "n", *CHANGE], "X X foo foo"),
    "first-case": ("foo FOO FoO", [N, N, *CHANGE], "X X FoO"),
    "exact-case": ("FOO foo FOO", [N, N, *CHANGE], "X foo X"),
    "word-boundaries": ("α_α α α2 β α", ["w", N, N, *CHANGE], "α_α X α2 β X"),
    "punctuation": ("a..c ;.d", ["l", N, N, *CHANGE], "aXc ;.d"),
    "space": ("a  c d", ["l", N, N, *CHANGE], "aXc d"),
    "insert": ("café café", [*PAIR, "i", "☕", EXIT], "☕café ☕café"),
    "append": (TWO, [*PAIR, "a", "_id", EXIT], "foo_id foo_id"),
    "change-input": (TWO, [*PAIR, "c", "ab", BS, "\x1b[200~Z\x1b[201~", EXIT], "aZ aZ"),
    "change-wide": (TWO, [*PAIR, "c", "雪", EXIT], "雪 雪"),
    "delete": ("café café café", [*PAIR, "d"], "  café"),
    "black-hole": (TWO, [*PAIR, "x"], " "),
    "adjacent": ("..x", [*PAIR, "d"], "x"),
    "overlap": ("foo foo xyz", [*PAIR, "0", "d"], "oo xyz"),
    "overlap-end": (FOUR, [*PAIR, "$", *CHANGE], "X"),
    "yank-put": ("foo FOO", [*PAIR, "y", "p"], "ffoooo FFOOOO"),
    "paste-after": (TWO, [*PAIR, "y", "p"], "ffoooo ffoooo"),
    "paste-before": (TWO, [*PAIR, "y", "P"], "foofoo foofoo"),
    "register": ("Z\nfoo foo", ["yl", "j", *PAIR, "p"], "Z\nZ Z"),
    "register-before": ("Z\nfoo foo", ["yl", "j", *PAIR, "P"], "Z\nZ Z"),
    "lines": ("AA\nfoo foo\ntail", ["yy", "j", *PAIR, "p"], "AA\nfoo foo\nAA\nAA\ntail"),
    "short-block": ("A\nBB\nfoo foo foo", [BLOCK, "jl", "y", "3G0", *PAIR, N, "p"], "A\nBB\nA BB foo"),
    "skip-short": ("abcdef\nab\n\nabcdef", ["4l", DOWN, "i", "X", EXIT], "abcdXef\nab\n\nabcdXef"),
    "direction": (
        "abcd\nabcd\nabcd\nabcd",
        ["jll", DOWN, UP, UP, "i", "X", EXIT],
        "abXcd\nabXcd\nabXcd\nabcd",
    ),
    "blank": ("a\n\nb", [DOWN, DOWN, "i", "X", EXIT], "Xa\nX\nXb"),
    "tabs": ("\tabc\n    abc\n\tabc", ["l", DOWN, DOWN, "i", "X", EXIT], "\tXabc\n    Xabc\n\tXabc"),
    "count-down": ("xx\n" * 4, ["2", DOWN, "c", "Z", EXIT], "Zxx\nZxx\nZxx\nxx\n"),
    "count-up": ("xx\n" * 4, ["G3", UP, "c", "Z", EXIT], "Zxx\n" * 4),
    "count-short": ("xxx\na\nbb\nxxy\nxxz\n", ["ll4", DOWN, "i", "Z", EXIT], "xxZx\na\nbb\nxxZy\nxxZz\n"),
    "count-end": ("a\nb\nc\n", ["3", DOWN, "i", "Z", EXIT], "Za\nZb\nZc\nZ"),
    "mapped-count-down": ("xx\n" * 4, ["2", "\x1b[18~", "c", "Z", EXIT], "Zxx\nZxx\nZxx\nxx\n"),
    "mapped-count-up": ("xx\n" * 4, ["G3", "\x1b[19~", "c", "Z", EXIT], "Zxx\n" * 4),
    "mapped-count-match": ("a a a a", ["3", "\x1b[17~", "c", "Z", EXIT], "Z Z Z a"),
    "trailing-word": ("x\nxy\nx\n", ["G", DOWN, TAB, N, *CHANGE], "x\nxy\nX\n"),
    "trailing-head": ("x\nxy\nx\n", ["G", DOWN, TAB, "o", *CHANGE], "x\nxy\nX\nX"),
    "trailing-promote": ("x\nxy\nx\n", ["G", DOWN, N, *CHANGE], "x\nxy\nX\nX"),
    "trailing-extend": ("x\nxy\nx\n", ["G", DOWN, TAB, "w", *CHANGE], "x\nxy\nX\nX"),
    "trailing-insert": ("x\nxy\nx\n", ["G", DOWN, TAB, TAB, "i", "Z", EXIT], "x\nxy\nZx\nZ"),
    "promote": ("foo bar\nfoo baz", [DOWN, N, *CHANGE], "X bar\nX baz"),
    "collapse": (LINES, ["ll", DOWN, TAB, "e", TAB, "i", "X", EXIT], "abcdeXf\nabcdeXf"),
    "cluster": ("a👨‍👩‍👧b\na👨‍👩‍👧b", ["l", DOWN, RIGHT, *CHANGE], "aX\naX"),
    "word-step": ("foo bar\nfoo baz", [DOWN, TAB, "w", *CHANGE], "Xar\nXaz"),
}
for label, motion, expected in (
    ("shift-right", [RIGHT], "abXef"),
    ("shift-left", [LEFT], "aXdef"),
    ("one", [TAB], "abXdef"),
    ("word-end", [TAB, "e"], "abX"),
    ("start", [TAB, "0"], "Xdef"),
    ("end", [TAB, "$"], "abX"),
    ("flip", [TAB, "l", "o", "h", "h"], "Xef"),
):
    CASES[label] = (LINES, ["ll", DOWN, *motion, *CHANGE], expected + "\n" + expected)


CASES.update(
    {
        "input-delete": ("a bc\ndefg\nlast", [DOWN, "i", "\x1b[3~", "Z", EXIT], "Za bc\nZdefg\nlast"),
        "input-right": ("a bc\ndefg\nlast", [DOWN, "i", "\x1b[C", "Z", EXIT], "Za bc\nZdefg\nlast"),
        "input-enter": ("a bc\ndefg\nlast", [DOWN, "i", "\r", "Z", EXIT], "a bc\n\nZdefg\nlast"),
        "input-tab": ("a bc\ndefg\nlast", [DOWN, "i", TAB, "Z", EXIT], "a bc\n    Zdefg\nlast"),
        "final-line": ("abc\ndef\n", ["G", DOWN, "i", "Z", EXIT], "abc\nZdef\nZ"),
        "mouse": ("foo foo\nline two", [*PAIR, "\x1b[<0;6;2M\x1b[<0;6;2m", "x"], "foo foo\nlne two"),
        "mouse-insert": (
            "foo foo\nline two",
            [*PAIR, "i", "\x1b[<0;6;2M\x1b[<0;6;2m", "X", EXIT],
            "foo foo\nlXine two",
        ),
        "mixed-case": ("éé ÉÉ éé", [*PAIR, *CHANGE], "X X éé"),
        "smart-unicode": ("ÉÉ éé ÉÉ", [*PAIR, *CHANGE], "X éé X"),
        "regex-literal": ("a+_ ++ a+", ["l", N, N, *CHANGE], "aX_ X+ a+"),
        "input-grapheme": ("éx\néx", ["l", DOWN, "i", BS, "Z", EXIT], "Zx\nZx"),
        "two-words": ("foo foo\nfoo foo", [N, "n", "n", "n", *CHANGE], "X X\nX X"),
        "more-overlap": (FOUR, [N, N, N, "$", *CHANGE], "X"),
        "overlap-rows": ("foo foo\nfoo foo", [N, N, N, "$", *CHANGE], "X\nX"),
        "two-heads": (TWO, [*PAIR, "$", TAB, TAB, *CHANGE], "foo foX"),
        "mapped-occurrence": (TWO, ["\x1b[17~", N, *CHANGE], "X X"),
        "mapped-vertical": (LINES, ["ll", "\x1b[18~", "i", "!", EXIT], "ab!cdef\nab!cdef"),
        "mapped-up": (LINES, ["jll", "\x1b[19~", "i", "!", EXIT], "ab!cdef\nab!cdef"),
        "mapped-visual": (TWO, ["v", "ll", "\x1b[17~", *CHANGE], "X X"),
        "mapped-overrides": (TWO, [*PAIR, "c", "X", EXIT], "X X"),
    }
)


def mappings(root, env):
    for editor in ("red", "red-k1"):
        config = root / "config" / editor
        config.mkdir(parents=True, exist_ok=True)
        (config / "config.toml").write_text("""[keys.normal]
F6 = "SelectNextOccurrence"
F7 = "AddCursorDown"
F8 = "AddCursorUp"
c = "MoveRight"
[keys.visual]
F6 = "SelectNextOccurrence"
""")


def options(name):
    # Every history edits the file. A prior cursor or selection redraw
    # cannot establish that the edit or the following save finished.
    opts = dict(wait_for_edit=True, status_changes=(LEFT, RIGHT, "i", "a", "c"))
    if name.startswith("mapped-"):
        opts.update(prepare=mappings, welcome=False)
    if name in ("first-case", "exact-case", "yank-put", "mixed-case", "smart-unicode"):
        opts["overrides"] = ["search.ignorecase=true", "search.smartcase=true"]
    return opts


def navigation_sample(exe, reference):
    source = "foo bar foo baz\n" * 65536
    samples = []
    with first_launch(
        exe,
        reference,
        name="corpus.txt",
        content=source,
        options=["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"],
    ) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        settle(ed, 0.2)
        for key, status in zip(
            (N, "N", "N", "N", "n", "n", "n", "n"),
            ("1/1", "2/2", "2/3", "2/4", "3/4", "4/4", "1/4", "2/5"),
            strict=True,
        ):
            start = perf_counter()
            ed.send(key, frame=False)
            ed.wait(lambda: f"MULTI {status} " in ed.lines.get(ed.rows - 1, ""), timeout=20)
            samples.append((perf_counter() - start) * 1000)
            settle(ed, 0.02)
        ed.send(ESC, frame=False)
        ed.sees("NORMAL")
    return samples


def time_navigation(red, trials):
    measurements = {"Rust": [], "K1": []}
    for index in range(trials):
        order = [("Rust", red), ("K1", BINARY)]
        if index % 2:
            order.reverse()
        for label, exe in order:
            samples = navigation_sample(exe, label == "Rust")
            measurements[label].append(samples)
    print("Median ms to the terminal status update for Ctrl-N, N N N, n n n n")
    for label, runs in measurements.items():
        print(label, *[f"{median(col):.2f}" for col in zip(*runs, strict=True)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--time-navigation", type=int, metavar="TRIALS")
    args = parser.parse_args()
    if args.time_navigation is None:
        compare(args.red.resolve(), args.cases or CASES, CASES, launch=options)
    elif args.time_navigation > 0 and not args.cases:
        time_navigation(args.red.resolve(), args.time_navigation)
    else:
        parser.error("Use --time-navigation with a positive trial count and no case names.")
