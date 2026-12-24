"""Find, select and paste text from a live transcript. Check the save and undo."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import BINARY, Case, ESC, compare, trial
from terminal_views import difference

TEXT = "look A\nskip me\nlook B\nlook C"
ENTER = "\r"
NEXT = ("/", "look", ENTER)
BACK = ("?", "look", ENTER)
COPY = ("v", "$", "y")


def read(keys, expected, *, text=TEXT, kind="agent", **options):
    return Case(text, (*keys, *COPY), expected, kind=kind, **options)


CASES = {
    "first": read(NEXT, "look A"),
    "next": read((*NEXT, "n"), "look B"),
    "reverse": read((*NEXT, "N"), "look C"),
    "count": read((*NEXT, "2", "n"), "look C"),
    "large": read((*NEXT, "193N"), "look C"),
    "backward": read(BACK, "look C", composer=True),
    "back-next": read((*BACK, "n"), "look B", composer=True),
    "back-reverse": read((*BACK, "N"), "look A", composer=True),
    "incremental": read(("g", "/", "l", "o", "o", "k", " ", "C", ENTER), "look C"),
    "from-first": read(("g", *NEXT), "look B"),
    "at-tail": read(("G", *BACK), "look C"),
    "miss": read(("g", "jl", "/", "miss", ENTER, "n"), "kip me"),
    "cancel": read(("g", "/", "look", ESC), "look A", composer=True, kind="user"),
    "cancel-c": read(("g", "j", "?", "look", "\x03"), "skip me"),
    "cancel-g": read(("g", "jl", "/", "look", "\x07"), "kip me"),
    "cancel-repeat": read((*NEXT, "?", "skip", ESC, "n"), "look B"),
    "hidden": read((*NEXT, ESC, "n"), "look B"),
    "empty": read(("g", "jl", "/", ENTER), "kip me"),
    "reuse": read((*NEXT, "?", ENTER), "look C"),
    "no-last": read(("g", "n", "N"), "look A"),
    "case": read(("g", "/", "look", ENTER), "look C", text="look A\nLOOK B\nlook C"),
    "literal": read(("/", "[t].*", ENTER), "[t].* fin", text="first\n[t].* fin"),
    "backspace": read(("/", "looq", "\x7f", "k C", ENTER), "look C"),
    "middle": read(("/", "lok B", "\x01", "\x1b[C", "o", "\x05", ENTER), "look B"),
    "tab": read(("g", "j", "/", "look", "\t", "\t"), "skip me", composer=True),
    "user": read((*NEXT, "n"), "look B", kind="user"),
    "agent": read((*BACK, "2N"), "look B", kind="agent"),
    "text": read((*NEXT, "n"), "look A", kind="text"),
    "activity": read((*NEXT, "n"), "look A", kind="activity"),
    "queued": read((*NEXT, "n"), "look A", kind="queued"),
    "all": read(("/", "one", ENTER, "n"), "one 👋", load="Turns"),
    "last": read(("?", "Question", ENTER), "Question two", load="Turns"),
    "markdown": read(("/", "two words", ENTER), "two words!", text="start\n**two** words!", style="markdown"),
    "code": read(("/", "let", ENTER), "let val = 3", text="start\nlet val = 3", style="code"),
    "soft-prose": read(("/", "two three", ENTER), "two three", text="one two\nthree", style="markdown"),
    "soft-emphasis": read(("/", "two three", ENTER), "two three", text="one **two\nthree**", style="markdown"),
    "hard-slash": read(("/", "two three", ENTER), "one two", text="one two\\\nthree", style="markdown"),
    "two-spaces": read(("/", "two three", ENTER), "one two", text="one two  \nthree", style="markdown"),
    "paragraphs": read(("/", "two three", ENTER), "one two", text="one two\n\nthree", style="markdown"),
    "runner": read(("/", "two three", ENTER), "two three", text="one [two](file.rs)\nthree", style="markdown"),
    "cursor": read(("/", "look Q", "\x1b[D", "\x1b[3~", "B", ENTER), "look B"),
    "ctrl-u": read(("/", "wrong", "\x15", "look B", ENTER), "look B"),
    "ctrl-w": read(("/", "look wrong", "\x17", "C", ENTER), "look C"),
    "ctrl-j": read(("?", "look", "\n"), "look C"),
    "shift-tab": read(("g", "j", "?", "look", "\x1b[Z", "\x1b[Z"), "skip me", composer=True),
    "after-miss": read(("g", "/", "mis", "\x15", "look", ENTER), "look B"),
    "visual": read((*NEXT, "j", "v", ESC, "n"), "look B"),
    "resize": read(("/", "look", (113, 17), ENTER, "n"), "look B"),
    "narrow": read(((78, 18), "?", "look", ENTER, "N"), "look A", composer=True),
    "hscroll": read(("/", "a" * 40, "\x1b[D", "\x1b[D", "\x01", "\x05", ENTER), "a" * 40, text="a" * 40 + "a"),
    "stream": read(("/", "first", ENTER, ":PanelTail\r", "n"), "first", load="Text"),
    "paste": read(("/", "\x1b[200~look C\nlook B\x1b[201~", ENTER), "look C"),
    "wide": read(("/", "🌊", ENTER), "🌊 é", text="top\nhi 🌊 é", composer=True),
    "composed": read(("/", "e\u0301", ENTER), "e\u0301👋", text="top\nhi e\u0301👋"),
    "accent": read(("/", "\u0301", ENTER), "e\u0301👋", text="top\nhi e\u0301👋"),
    "soft-space": read(("/", "beta gamma", ENTER, "n"), "beta",
                       text="x" * 35 + " beta gamma\ny beta"),
    "word-wrap": read(("/", "target", ENTER), "target yes", text="alpha " * 9 + "target yes"),
    "hard-wrap": read(("/", "abcd", ENTER), "ab", text="x" * 38 + "abcdzz"),
    "hard-break": read(("/", "abcd", ENTER), "ab", text="ab\ncd"),
    "long": read(("/", "Reply 2", ENTER), "Reply 2", load="LongTurns"),
    "scroll": read(("g", "?", "Question", ENTER), "Question 12", load="LongTurns", composer=True),
    "restore": read(("g", "?", "Question", ESC), "Question 1", load="LongTurns"),
}



def controls(red, names, theme, strict):
    different = checked = extra = 0
    for name in names:
        case = CASES[name]
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-reader-") as tmp:
            root = Path(tmp).resolve() / "home"
            digits = name == "long"
            raw = trial(red, True, root, case._replace(expected="Reply 1") if digits else case, theme)
            root.rename(root.with_name("raw"))
            actual = trial(BINARY, False, root, case, theme)
            root.rename(root.with_name("k1"))
            if digits:
                # Red consumes the '2' as a Vim count. Bracketed paste reaches
                # the query, giving an independent target for the correct copy.
                assert raw[1][0][0].startswith(" /Reply ")
                assert "1/12" in raw[1][0][0] and raw[1][1:3] == ((9, 1), (9, 1))
                assert actual[1][0][0].startswith(" /Reply 2")
                assert "1/1 " in actual[1][0][0] and actual[1][1:3] == ((10, 1), (10, 1))
                keys = ("/", "\x1b[200~Reply 2\x1b[201~", *case.steps[2:])
                reference = trial(red, True, root, case._replace(steps=keys), theme)
                assert actual == reference
                extra += 2
            for i, (a, b) in enumerate(zip(raw, actual, strict=True)):
                checked += 1
                if a == b:
                    continue
                different += 1
                if digits:
                    continue
                # The active query is a single zero-width accent. Retain
                # a visible cell and place the insertion cursor after it.
                assert 1 <= i < len(case.steps) and a[0][0].startswith(" / ")
                rows = list(a[0])
                rows[0] = " /·" + rows[0][3:]
                cells = list(a[3])
                assert cells[2][:3] == (1, 2, " ")
                cells[2] = (1, 2, "·", *cells[2][3:])
                cursors = a[1:3]
                if i == 1:
                    assert cursors == ((3, 1), (3, 1))
                    cursors = ((4, 1), (4, 1))
                assert not (diff := difference((rows, *cursors, cells), b)), (name, i, diff)
            if not digits:
                assert actual[1][0][0].startswith(" /·") and actual[1][1] == (4, 1)
    print(f"{len(names)} search controls, {checked} screens, {different} raw differences, "
          f"{len(names) * 2} saves per editor and {extra} extra Rust saves.")
    if strict and different:
        raise AssertionError(f"{different} raw screen differences")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    names = args.cases or CASES
    themes = args.themes if args.themes is not None else [None]
    if not themes:
        themes = sorted(p.stem for p in (Path(__file__).resolve().parents[2] / "runtime/themes").glob("*.json"))
    guarded = [name for name in names if name in ("long", "accent")]
    direct = [name for name in names if name not in guarded]
    if guarded:
        for theme in themes:
            controls(args.red.resolve(), guarded, theme, args.strict)
    if direct:
        compare(args.red.resolve(), direct, themes, CASES)
