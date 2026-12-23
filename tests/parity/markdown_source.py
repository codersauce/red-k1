"""Check Markdown source styling as blocks and nested spans change."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from markdown_images import BINARY, ESC, SAVE, Case, difference, run

HEADINGS = """top

# First
## Second
### Third
#### Fourth
##### Fifth
###### Sixth

One
===

Two
---

- [x] finished
+ [ ] todo
1. ordered
3) next

> quote

---
"""

SAMPLES = {
    "headings": HEADINGS,
    "emphasis": "Intro\n\n**two** *three* ***both*** _four_ __five__ ~~six~~.\n\nEnd\n",
    "links": "Intro\n\n[**bold** and *em*](#next) and [`code`](here)\n\n## Next\n\nEnd\n",
    "image": "Intro\n\n![alt](local-file.png)\n\nA ![second](some-file.png) stays here.\n\nEnd\n",
    "code": "Intro\n\nNormal `x+y` and *`other`*.\n\nEnd\n",
    "lists": "Intro\n\n- [x] Done\n- [ ] Not yet\n- [X] Done too\n\n1. First\n2. Second\n\n> # Quoted\n\nEnd\n",
    "html": 'Intro\n\n<b>bold</b> and <kbd>K</kbd>\n\n<div id="test">box</div>\n\nEnd\n',
    "reference": 'Intro\n\n[first][x] and [x][]\n\n[x]: guide.md "Title"\n\nEnd\n',
    "heading-link": "Intro\n\n# A [link](#x) and *y* and **z**\n\nEnd\n",
    "quote": "Intro\n\n> [!NOTE]\n> Text\n\n---\n\nIntro *one* _more_ __bold__ [two](guide.md)\n",
}
RAW = ("markdown_conceal=false",)
CASES = {name: Case(text, ((90, 35), "2j", "l", "i", ESC, "V", ESC, "gg"), RAW)
         for name, text in SAMPLES.items()}

for name, old, new in [
    ("code", "Normal", "Zormal"),
    ("links", "[**bold", "Z**bold"),
    ("html", "<b>", "Zb>"),
    ("heading-link", "# A", "Z A"),
]:
    text = SAMPLES[name]
    CASES["change-" + name] = Case(text, ("", "2j", "rZ", SAVE, "u", SAVE, "gg"),
                                  RAW, (text.replace(old, new), text))


def restored_code(before, rust, port):
    """Keep the original emphasis after undo and check every other cell."""
    assert rust[:3] == port[:3]
    assert len(rust[3]) == len(port[3])
    assert [c for c in before[3] if c[0] == 3] == [c for c in port[3] if c[0] == 3]
    changes = [(x, y) for x, y in zip(rust[3], port[3], strict=True) if x != y]
    assert [x[:3] for x, y in changes] == [
        (3, col, char) for col, char in zip((21, 23, 24, 25, 26, 27, 29), "*other*", strict=True)
    ]
    for x, y in changes:
        assert x[:3] == y[:3]
        if x[2] == "*":
            assert x[3] == y[3] == b"" and x[5] == y[5]
            assert (x[4], y[4]) == (b"216;216;222", b"122;122;134")
        else:
            assert x[3] == b"" and y[3] == b"3;" and x[4:] == y[4:]


def compare(red, names, strict):
    total = failed = saves = corrected = 0
    for name in names:
        case = CASES[name]
        left = run(red, True, case)
        right = run(BINARY, False, case)
        saves += len(case.writes)
        for step, (a, b) in enumerate(zip(left, right, strict=True)):
            total += 1
            if reason := difference(a, b):
                if not strict and name == "change-code" and step in (4, 5, 6):
                    restored_code(left[0 if step == 6 else 1], a, b)
                    corrected += 1
                    continue
                print(name, step, repr(case.steps[step]), reason)
                failed += 1
    print(f"{total-failed-corrected}/{total} Markdown source frames, {corrected} restored styles and {saves} exact saves.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require the same style changes after undo")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
