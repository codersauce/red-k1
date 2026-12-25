"""Replay representative Rust motion-resolver inputs through ordinary Vim keys."""

import argparse
from itertools import product
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from editor import compare_cases


def actions(label, text, prefix, commands):
    for command in commands:
        keys = re.findall(r"<Esc>|<C-r>|.", prefix + command)
        assert "".join(keys) == prefix + command
        yield dict(id=f"{label}-{command}", initial=text, keys=keys)


def cases():
    # The same word operation with and without Unicode before its row.
    words = ("", "word", "word  next", "  next", "\tword", "word,next", ",,word",
             "word\r\nnext", "\r\nnext", "\nnext", "word  \nnext", "first second\r\n  third, fourth",
             "first\n\n\tsecond third", "écho,  next")
    for i, text in enumerate(words):
        for label, before, keys in (("first", "", ""), ("after", "λ\n", "j0")):
            yield from actions(f"operator-{label}-{i}", before + text, keys,
                               ("dwu", "cwx<Esc>u", "dWu", "cWx<Esc>u", "d2wu", "c3Wx<Esc>u",
                                "ldwu", "l2dWu", "$dwu", "$cwX<Esc>u"))
    for i, text in enumerate(("aXaXaX trailing", "λ終λ終λ終 source", "écho 👋 éclair\r\nsecond aXaX",
                              "\r\nnext", "")):
        for char in ("X", "終", "👋", "a"):
            yield from actions(f"find-{i}-{char}", text, "",
                               (f"f{char};,", f"2t{char}", f"$2F{char}", f"$T{char}",
                                f"d2f{char}u", f"v3f{char}du"))
    for i, text in enumerate(("ordinary final source", "first\r\nfinal\r\n", "first\nfinal é",
                              "first\nfinal 👨‍👩‍👧", "first\nfinal 🇧🇷", "first\nfinal 終")):
        yield from actions(f"end-{i}", text, "G$", ("xu", "dlu", "deu", "dwu", "dBu", "bwe", "dhu"))
    for letter, length, escapes in product(("a", "λ"), (0, 511, 512, 1023, 1024, 2047, 2048), range(4)):
        source = letter * length + '"selected ' + "\\" * escapes + '" tail" remainder\r\n'
        yield from actions(f"escape-{letter}-{length}-{escapes}", source, f"{length + 2}l",
                           ('di"u', 'da"u'))
    prefix = "ordinary_identifier " * 512
    yield from actions("long-offset", prefix + "écho,  終わり", f"{len(prefix)}l",
                       ("dwu", "cwx<Esc>u", "dWu", "wwe", "2wb"))
    for i, (text, start, obj) in enumerate((
        ("(alpha)", "2l", "("), ("outer (before (inside) after)", "16l", "("),
        ("before [one [two] three] after", "14l", "["), (")unmatched (open", "12l", "("),
        ('prefix "first" between "second"', "25l", '"'), ('prefix "a \\" quote" suffix', "14l", '"'),
        ('é (👨‍👩‍👧 [漢字]) "🇧🇷 quoted"', "6l", "["), ('é (👨‍👩‍👧 [漢字]) "🇧🇷 quoted"', "6l", "("),
    )):
        yield from actions(f"object-{i}", text, start, (f"di{obj}u", f"da{obj}u", f"ci{obj}X<Esc>u"))
    for i, text in enumerate(("", "word", "alpha beta", "  leading and trailing  ", "alpha,beta... gamma",
                              "\talpha\tbeta\t", "___ symbols + punctuation", "éclair, 👨‍👩‍👧 tail")):
        yield from actions(f"boundary-{i}", text, "",
                           ("diwu", "dawu", "wdiWu", "wd2iwu", "2wdawu", "$diwu", "$daWu"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    compare_cases(args.oracle.resolve(), args.report, list(cases()))
