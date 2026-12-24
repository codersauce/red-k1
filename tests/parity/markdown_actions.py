"""Compare task toggles and fenced yanks, including file bytes and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare


CASES = {}
FILES = {}
UNCHANGED = set()


def add(name, source, steps, expected, ext="md"):
    CASES[name] = source, steps, expected
    FILES[name] = "note." + ext
    if source == expected:
        UNCHANGED.add(name)


for name, prefix, marker in (
    ("dash", "- ", " "),
    ("star", "* ", "x"),
    ("plus", "+ ", "X"),
    ("quoted", "> 1. ", " "),
    ("ordered", "10) ", "x"),
    ("nested", "- parent\n  * ", "X"),
    ("tab", "- ", "\t"),
    ("quoted-tab", "> 1. ", "\t"),
):
    for ending, separator in (("lf", "\n"), ("crlf", "\r\n")):
        line = f"{prefix}[{marker}] café 🌊\n"
        source = ("# Title\n\n" + line).replace("\n", separator)
        updated = " " if marker in "xX" else "x"
        cleaned = source.replace("[" + marker + "]", "[" + updated + "]")
        add("task-" + name + "-" + ending, source, ["G", "2l", "gT"], cleaned)


for label, text, key in (
    ("fenced", "~~~\n- [ ] literal\n~~~\n", "j"),
    ("indented", "    - [ ] code\n", "0"),
    ("escaped", "- \\[ ] text\n", "0"),
    ("inline", "`- [x] text`\n", "0"),
    ("continuation", "- [x] parent\n  continuation\n", "j"),
    ("plain", "ordinary line\n", "0"),
):
    add("refuse-" + label, text, [key, "gT"], text)
add("plain-file", "- [ ] text\n", ["gT"], "- [ ] text\n", "txt")
add("plain-outline", "plain\n", [":MarkdownOutline\r"], "plain\n", "txt")

for label, block, payload, row in (
    ("start", "~~~rust\nfn wave() {}\n~~~\n", "fn wave() {}\n", 2),
    ("inside", "~~~rust\nfn wave() {}\n~~~\n", "fn wave() {}\n", 3),
    ("close", "```js\nlet n = 1;\n```\n", "let n = 1;\n", 4),
    ("empty", "~~~\n~~~\n", "", 2),
    ("empty-line", "~~~\n\n~~~\n", "\n", 2),
    ("blank", "~~~\n \n\t\n~~~\n", " \n\t\n", 3),
    ("indented", "  ~~~ title\n  café\n   ~~~~\t\n", "  café\n", 3),
    ("short", "~~~~\n~~~\ninside\n~~~~ extra\n~~~~\n", "~~~\ninside\n~~~~ extra\n", 4),
    ("mixed", "~~~x\n```\ncode\n```\n~~~\n", "```\ncode\n```\n", 3),
    ("two", "~~~x\ninner\n~~~\n~~~\nΩ\n~~~\n", "Ω\n", 6),
    ("many", "~~~js\nfirst\n\n\nlast\n~~~\n", "first\n\n\nlast\n", 3),
    ("four-spaces", "    ~~~rust\nbody\n    ~~~\n", "first\n", 3),
    ("bad-label", "```ru`st\nbody\n```\n", "first\n", 3),
):
    # Seed the register before the command. An invalid fence leaves the
    # previous yank intact, an empty one replaces it with no contents.
    original = "first\n" + block + "end\n"
    for suffix, command in (("short", ":ycb\r"), ("full", ":yank-code-block\r")):
        add(f"fence-{label}-{suffix}", original, ["yy", f"{row}G", command, "G", "p"], original + payload)

for label, end in (("lf", "\n"), ("eof", "")):
    original = "first\n~~~rust\nfn wave() {}" + end
    add("open-" + label, original, ["G", ":ycb\r", "p"], original + ("\n" if not end else "") + "fn wave() {}" + end)
text = "a\r\n~~~x\r\ncafé\r\nlong\r\n~~~\r\nend\r\n"
add("closed-crlf", text, ["3G", ":ycb\r", "G", "p"], text + "café\nlong\n")
text = "~~~\ncopy me\n~~~\nend\n"
add("plain-fence", text, [":yank-code-block\r", "G", "p"], text + "copy me\n", "txt")
add("binding", text, ["\x1b[17~", "G", "p"], text + "copy me\n")
add("binding-alias", text, ["\x1b[17~", "G", "p"], text + "copy me\n")


def launch(name):
    bindings = {"binding": "yank-code-block", "binding-alias": "YankCodeBlock"}
    options = [f'keys.normal.F6="{bindings[name]}"'] if name in bindings else []
    # All task cases start above their target. A prefix frame for the
    # count in 2l may still show the beginning of the destination line.
    movement = ("G", "2l") if name.startswith("task-") else ()
    return dict(filename=FILES[name], overrides=options, wait_for_edit=name not in UNCHANGED,
                status_changes=movement)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=launch, unchanged=UNCHANGED)
