"""Compare the line opened by Helix, its visible indentation and the next edit."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

ESC = "\x1b"
TAB = "\tindented\nnext\n"
DOC = "/// example\nfn foo() {}\n"
CASES = {
    "below": ("txt", TAB, "o"),
    "above": ("txt", "one\n\tindented\n", "jO"),
    "start": ("txt", "\tindented\n", "O"),
    "eof": ("txt", "\tlast", "o"),
    "end-newline": ("txt", "\tlast\n", "o"),
    "typed": ("txt", "\t x\n", "oz"),
    "count": ("txt", TAB, "3o"),
    "count-top": ("txt", TAB, "3O"),
    "spaces": ("rs", "fn main() {\n    f();\n}\n", "jo"),
    "back": ("txt", TAB, "oz\x7f"),
    "motion": ("txt", TAB, "o" + ESC + "[D"),
    "enter": ("txt", TAB, "o\r"),
    "multiple": ("txt", "\tindented\n\tsecond\nnext\n", "Co"),
    "insert-return": ("txt", TAB, "A\r"),
    "before": ("txt", TAB, "i\r"),
    "split-middle": ("txt", TAB, "li\r"),
    "indent-blank": ("txt", "one\n\nlast\n", "ji\t"),
    "indent-blank-crlf": ("txt", "one\r\n\r\nlast\r\n", "ji\t"),
    "enter-empty": ("txt", "one\n\nlast\n", "ji\r\t"),
    "checkpoint": ("txt", TAB, "o\x13"),
    "typed-spaces": ("txt", TAB, "o  "),
    "unicode-spaces": ("txt", TAB, "o\u00a0"),
    "rewind": ("txt", TAB, "iX\x7f" + ESC + "[F\r"),
    "moved-back": ("txt", TAB, "o" + ESC + "[D" + ESC + "[C"),
    "cross-typed": ("txt", TAB, "o" + ESC + "[Aq\x7f" + ESC + "[B"),
    "doc": ("rs", DOC, "o"),
    "comment-rs": ("rs", "// comment\nnext\n", "o"),
    "comment-c": ("c", "// hello\nvalue\n", "o"),
    "comment-go": ("go", "// hello\nvalue\n", "o"),
    "comment-lua": ("lua", "-- hello\nnext\n", "o"),
    "comment-rs-crlf": ("rs", "\t//! hello\r\nnext\r\n", "o"),
    "comment-rs-in": ("rs", DOC, "A\r"),
    "comment-pair": ("rs", "/// ()\nnext\n", "4la\r"),
    "comment-js": ("js", "/// body\nnext\n", "o"),
    "comment-mid-token": ("rs", "/// body\nnext\n", "li\r"),
    "comment-above": ("rs", "fn run() {}\n    //! body\n", "jO"),
    "comment-blood": ("blood", "/// hello\nfn main() {}\n", "o"),
    "comment-join": ("rs", "/// first\n/// second\n", "J"),
    "comment-different": ("rs", "/// first\n//! second\n", "J"),
    "comment-join-alt": ("rs", "//! first\n//! second\n", ESC + "J"),
    "markup": ("md", "- list\n  - test\n", "jo"),
    "joined-blank": ("rs", "  /// alpha\n  /// beta\n", "o"),
}
# Opening and leaving the line produces exactly the same bytes. In
# the reference editor, the post-Escape CRLF selection can extend to
# the next character. Test the next command and every undo separately.
for action in ("d", "rQ"):
    for ending in ("lf", "crlf", "no-indent"):
        eol = "\n" if ending == "lf" else "\r\n"
        lead = "" if ending == "no-indent" else "\t"
        CASES[f"next-{ending}-{action}"] = "txt", lead + eol.join(("first", "second", "third", "")), "o"


# Typing locks in the indentation. Without it, Escape can erase the
# generated prefix and hide an incorrect Insert-mode column.
for lang, text in {
    "rs": "fn main() {\n}\n",
    "blood": "fn main() {\n}\n",
    "py": "def foo():\n    pass\n",
    "lua": "if ok then\nend\n",
    "sh": "if true; then\nfi\n",
    "fish": "if true\nend\n",
    "ps1": "if ($true) {\n}\n",
    "js": "const a = {\n};\n",
    "jsx": "const a = {\n};\n",
    "ts": "function run() {\n}\n",
    "tsx": "function run() {\n}\n",
    "json": "{\n}\n",
    "jsonc": "{\n}\n",
    "toml": "items = [\n]\n",
    "yaml": "items:\n  name: thing\n",
    "go": "func main() {\n}\n",
    "txt": "{\n}\n",
}.items():
    for action, keys in (("below", "oX"), ("above", "jOX"), ("return", "A\rX")):
        CASES[f"break-{lang}-{action}"] = lang, text, keys

CASES.update({
    "break-nested": ("rs", "fn main() {\n    if true {\n    }\n}\n", "joX"),
    "break-closer": ("rs", "fn main() {\n    call();\n}\n", "joX"),
    "break-tab": ("rs", "fn main() {\n\tif ok {\n\t}\n}\n", "joX"),
    "break-narrow": ("rs", "fn main() {\n  if ok {\n  }\n}\n", "joX"),
    "break-start": ("rs", "    fn main() {\n}\n", "OX"),
    "break-unclosed": ("rs", "fn main() {\n", "oX"),
    "break-eof": ("rs", "fn main() {", "oX"),
    "break-pair": ("rs", "fn run() {}\n", "10li\rX"),
    "break-parens": ("rs", "fn run() {}\n", "7li\rX"),
    "break-ctrl-j": ("rs", "fn run() {\n}\n", "A\nX"),
    "break-string": ("rs", 'let msg = r#"start {\nend"#;\n', "oX"),
    "break-comment": ("rs", "fn run() { // start\n}\n", "oX"),
    "break-doc": ("rs", "/// fn run() {\n/// }\n", "oX"),
    "break-two-cursors": ("rs", "{\n{\n}\n}\n", "CoX"),
    "break-three-cursors": ("rs", "{\n{\n{\n}\n}\n}\n", "2CA\rX"),
    "break-two-sites": ("py", "def f():\n    if v:\n        pass\n", "CoX"),
    "break-same-row": ("rs", "fn f() {\n    foo foo\n}\n", "%sfoo\roX"),
    "break-counted": ("rs", "fn main() {\n}\n", "2oX"),
    "break-crlf": ("rs", "fn main() {\r\n}\r\n", "oX"),
    "break-nbsp": ("rs", "fn main() {\u00a0\n}\n", "A\rX"),
    "break-unicode": ("py", "def f(β):\n    pass\n", "A\rX"),
    "break-hanging": ("py", "call(abc,\n     other)\n", "oX"),
    "break-ignored": ("py", "# if ok:\npass\n", "A\rX"),
    "break-blank": ("py", "def f():\n    \n    pass\n", "jA\rX"),
    "break-mid": ("ts", "const a = {foo: 1};\n", "11li\rX"),
    "break-array": ("json", "{\n  \"items\": [\n  ]\n}\n", "jA\rX"),
    "break-empty": ("rs", "fn run() {\n}\n", "o"),
    "break-above-empty": ("rs", "fn run() {\n}\n", "jO"),
    "break-erased": ("rs", "fn run() {\n}\n", "oX\x7f"),
})

# Source, keys and expected bytes before undo. The last CR must survive
# even when the first row supplies a two-byte newline for a new row.
FINAL_CR = {
    "cr-append": ("one\r", "AX", b"oneX\r"),
    "cr-open": ("one\r", "oX", b"one\nX\r"),
    "cr-end": ("one\r\ntwo\r", "ji" + ESC + "[FX", b"one\r\ntwoX\r"),
    "cr-split": ("one\r\ntwo\r", "jA\rX", b"one\r\ntwo\r\nX\r"),
}
for name, (text, action, _) in FINAL_CR.items():
    CASES[name] = "txt", text, action


def visible_final_cr(frame, contents):
    # Only the final cell changes. Keep the original cursor, row number,
    # selection, save size and every other color from the reference.
    rows, cursor, native, cells = frame
    line = contents.count(b"\n") + 1
    col = 4 + len(contents.rsplit(b"\n", 1)[-1]) - 1
    assert len(rows[line - 1]) == col
    # Insert cursor, Normal cursor, and the dim marker away from the cursor.
    colors = {
        (b"16;16;20", b"229;72;77"): (b"16;16;20", b"242;164;166"),
        (b"160;160;161", b"101;32;34"): (b"224;224;224", b"178;56;60"),
        (b"216;216;222", b"22;22;27"): (b"142;142;157", b"22;22;27"),
    }
    marked = cells.copy()
    for i, (y, x, ch, flags, fg, bg) in enumerate(cells):
        if (y, x) == (line, col):
            assert ch == " "
            marked[i] = y, x, "·", flags, *colors[fg, bg]
            break
    else:
        raise AssertionError((line, col))
    visible = rows.copy()
    visible[line - 1] += "·"
    return visible, cursor, native, marked


def run(exe, reference, case, *, manual=False):
    ext, src, keys = CASES[case]
    options = ["editing_model=helix", "formatting.on_save=false", "completion.auto_trigger=false"]
    with first_launch(exe, reference, name="example." + ext, content=src, options=options) as (ed, cfg):
        ed.send("q", frame=False)
        ed.sees("NOR")
        path = cfg.parents[1] / ("example." + ext)
        frames, saved = [], []

        def press(key):
            before = ed.frames
            previous = path.read_bytes() if key == ":w!\r" else None
            ed.send(key, frame=False)
            if previous is not None:
                ed.wait_for_write(path, after=before, previous=previous)
                ed.saved(path)
                saved.append(path.read_bytes())
            elif key in ("u", "d", "rQ"):
                # Each follows a completed save. The same row and column
                # can survive an undo, so require the new dirty marker.
                ed.wait(lambda: ed.frames > before and "[+]" in ed.lines.get(ed.rows - 1, ""))
            elif key == ESC:
                ed.wait(lambda: ed.frames > before and ed.lines.get(ed.rows - 1, "").startswith(" NOR "))
            elif key == keys and key not in ("J", ESC + "J"):
                ed.wait(lambda: ed.frames > before and ed.lines.get(ed.rows - 1, "").startswith(" INS "))
            settle(ed, .12)
            frames.append(saved_grid(ed, path))

        press(keys)
        if manual:
            # Backspace removes the generated tab before Escape in a
            # separate Rust session. The following edit then covers
            # exactly one line ending and leaves the next word intact.
            ed.send("\x7f", frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith("2:1"))
        if keys not in ("J", ESC + "J"):
            press(ESC)
        press(":w!\r")
        if case in FINAL_CR:
            assert saved[-1] == FINAL_CR[case][2], (case, saved)
        if case.startswith("next-"):
            eol = "\r\n" if "\r\n" in src else "\n"
            extra = reference and not manual and case.startswith("next-crlf-")
            assert ed.lines[ed.rows - 1].endswith("3:1" if extra else "2:1"), ed.screen
            opened = src.replace(eol, eol * 2, 1).encode()
            assert saved[-1] == opened
            command = case.rsplit("-", 1)[1]
            press(command)
            press(":w!\r")
            after = ("econd" if extra else "second") if command == "d" else ("QQecond" if extra else "Qsecond")
            assert saved[-1] == src.replace("second", after).encode()
            press("u")
            press(":w!\r")
            assert saved[-1] == opened
        press("u")
        press(":w!\r")
        assert saved[0] != saved[-1] == src.encode()
        return frames, saved


def compare(red, cases, strict):
    direct = checks = saved = failed = 0
    for case in cases:
        left, old = run(red, True, case)
        right, new = run(BINARY, False, case)
        protected = case.startswith("next-crlf-")
        control = left
        if protected and not strict:
            control, restored = run(red, True, case, manual=True)
            assert restored == new, (case, restored, new)
        if case in FINAL_CR and not strict:
            control = [visible_final_cr(frame, old[int(i >= 3)]) for i, frame in enumerate(left)]
        for i, (a, b, expected) in enumerate(zip(left, right, control, strict=True)):
            if b != expected:
                print(case, i, difference(expected, b))
                failed += 1
            elif a == b:
                direct += 1
            else:
                checks += 1
        if old != new:
            assert protected and old[:1] == new[:1] and old[2:] == new[2:], (case, old, new)
        saved += len(new)
    print(f"{len(cases)} histories, {direct} direct screens, {checks} separate line-ending checks, "
          f"{saved} saves per editor, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="show raw cursor and control-marker differences")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
