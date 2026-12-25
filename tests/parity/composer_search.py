"""Exercise Vim search inside a fileless draft and inspect the actual submitted text."""

import argparse
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from command_entry import MAP
from lua_host import BINARY, difference, frame, settle, with_plugin
from terminal_views import resize_grid, send_step
from terminal_test import visible_columns

PLUGIN = r'''
local red = require("red")
local sent = red.array()
local function record(text)
    table.insert(sent,text)
    red.storage.set("submissions",sent)
    red.ui.message("Submitted "..#sent)
end
red.command {name="ReviewDraft",run=function(ctx)
    ctx.ui.open_composer("Review", "", red.array(), {
        submitted=record,
        cancelled=function() ctx.ui.message("Cancelled") end
    })
end}
red.command {name="ReviewPane",run=function(ctx)
    ctx.ui.create_text_panel("draft", {
        side="left", title="Review", width=42, composer={rows=3,placeholder="Ask"}
    })
    ctx.ui.update_text_panel("draft", {{id="answer",kind="agent",text="one two one two"}})
    ctx.ui.focus_text_panel_composer("draft")
end}
red.on("panel:event:draft",function(ctx,event)
    if event.action=="submit" then record(event.text) end
end)
'''
WIDTH = 132
TEXT = "one two one two"
ESC, ENTER = "\x1b", "\r"
PASTE = "\x1b[200~two\x1b[201~"


class Search(NamedTuple):
    prefix: str
    term: str
    end: str = ENTER


class Case(NamedTuple):
    steps: tuple
    at: int
    text: str = TEXT
    edited: str = TEXT


FIND = Search("/", "two")
BACK = Search("?", "two")
DEL = Search("d/", "two")
EXAMPLES = {
    "delete-repeat": Case((DEL, "."), 0, edited="two"),
    "delete-repeat-undo": Case((DEL, ".", "u"), 0, edited="two one two"),
    "replace-count": Case(("2r", ENTER), 1, edited="\ne two one two"),
    "replace-undo": Case(("2r", ENTER, "u"), 0),
    "replace-line-visual": Case(("v", "l", "r", ENTER), 0, edited="\n\ne two one two"),
    "replace-line": Case(("r", ENTER), 1, edited="\nne two one two"),
    "number-delete": Case((Search("d2/", "two"),), 0, edited="two"),
    "op-next": Case((FIND, "dn"), 4, edited="one two"),
    "delete-right": Case((Search("d/", "one"),), 0, edited="one two"),
    "visual-delete": Case(("v", FIND, "d"), 0, edited="wo one two"),
    "word-noedit": Case(("f", ENTER), 0),
    "forward": Case((FIND,), 4),
    "next": Case((FIND, "n"), 12),
    "opposite": Case((FIND, "N"), 12),
    "wrap": Case((FIND, "nn"), 4),
    "back": Case((BACK,), 12),
    "back-next": Case((BACK, "n"), 4),
    "count": Case((Search("2/", "two"),), 12),
    "count-next": Case((FIND, "2n"), 4),
    "empty": Case((Search("/", ""),), 0),
    "miss": Case((Search("/", "missing"),), 0),
    "accept-empty": Case((FIND, Search("/", "")), 12),
    "cancel": Case(("w", Search("?", "one", ESC)), 4),
    "cancel-repeat": Case((FIND, Search("/", "one", ESC), "n"), 12),
    "case": Case((Search("/", "TWO"),), 0),
    "literal": Case((Search("/", "[."),), 4, "a.x [.", "a.x [."),
    "overlap": Case((Search("/", "aa"),), 1, "aaaa!", "aaaa!"),
    "number": Case((Search("/", "42"),), 6, "a4 b9 42", "a4 b9 42"),
    "alias": Case((Search("/", ";"),), 3, "one; two", "one; two"),
    "accent": Case((Search("/", "e\u0301"),), 2, "abe\u0301c", "abe\u0301c"),
    "wide": Case((Search("/", "🌊"),), 2, "π 🌊 文", "π 🌊 文"),
    "backspace": Case((Search("/", "tx\x7fwo"),), 4),
    "clear-word": Case((Search("/", "wrong\x17two"),), 4),
    "paste": Case((Search("/", PASTE),), 4),
    "paste-delete": Case((Search("/", "three"), "0", Search("d/", PASTE)), 0,
                         text="one two three", edited="two three"),
    "paste-undo": Case((Search("/", "three"), "0", Search("d/", PASTE), "u"), 0,
                       text="one two three", edited="one two three"),
    "delete": Case((DEL,), 0, edited="two one two"),
    "delete-undo": Case((DEL, "u"), 0),
    "delete-miss": Case((Search("d/", "absent"),), 0),
    "delete-cancel": Case((Search("d/", "two", ESC),), 0),
    "delete-back": Case(("$", Search("d?", "two")), 4, edited="one o"),
    "change": Case((Search("c/", "two"), "now ", ESC), 3, edited="now two one two"),
    "yank": Case((Search("y/", "two"),), 0),
    "visual": Case(("v", ENTER, ESC), 0),
    "lines": Case(("V", ENTER, ESC), 0),
    "pending": Case(("d", ENTER), 0),
    "selected": Case(("v", FIND, ESC), 4),
}
CASES = {kind + "-" + name: (kind, case) for kind in ("panel", "dialog") for name, case in EXAMPLES.items()}
# Ctrl-W starts a window command while docked. The floating field edits a word.
CASES["panel-clear-word"] = ("panel", Case((Search("/", "wrong\x17two"),), 0))


def run(exe, rust, home, name, *, typed=False):
    kind, case = CASES[name]
    if rust and not typed:
        # Red ignores the pasted term. An empty query reuses the previous
        # pattern even when the operation will delete the intervening words.
        if name.endswith("-paste"):
            case = case._replace(at=0)
        if name.endswith("-paste-delete"):
            case = case._replace(edited="three")
        # Rust reopens a search on dot, then moves without deleting
        # after an extra Enter. Undo still reverses the first edit.
        if name.endswith("-delete-repeat"):
            case = case._replace(at=8, edited="two one two")
        if name.endswith("-delete-repeat-undo"):
            case = case._replace(edited=TEXT)
    dialog = kind == "dialog"
    frames = []
    with with_plugin(exe, rust, home, PLUGIN, settings="[keys.normal]\n" + MAP + "\n") as (ed, read):
        resize_grid(ed, WIDTH, 25)
        ed.send(":ReviewDraft\r" if dialog else ":ReviewPane\r", frame=False)
        ed.sees("Review")
        ed.wait(lambda: ed.cursor == ((55, 6) if dialog else (4, 20)))
        send_step(ed, case.text)
        ed.sees(case.text)
        send_step(ed, ESC)
        ed.sees("NORMAL ·")
        send_step(ed, "0")
        settle(ed, .12)
        frames.append((frame(ed), None))

        def press(keys, query=None):
            send_step(ed, keys)
            settle(ed, .12)
            assert "Submitted" not in ed.screen and "Cancelled" not in ed.screen, (name, keys, ed.screen)
            frames.append((frame(ed), query))

        for step in case.steps:
            if rust and step == ".":
                if typed:
                    press("d/two" + ENTER)
                else:
                    send_step(ed, ".")
                    ed.sees("READ · Enter send" if dialog else "Enter find · Esc cancel")
                    row, col = (5, 54) if dialog else (19, 3)
                    assert frame(ed)[0][row][col:].startswith("two one two")
                    press(ENTER)
                continue
            if not isinstance(step, Search):
                press(step)
                continue
            # The footer shows the effective count before the operator.
            prefix = "2d/" if step.prefix == "d2/" else step.prefix
            press(step.prefix, prefix)
            if step.term:
                shown = {PASTE: "two", "tx\x7fwo": "two", "wrong\x17two": "two" if dialog else "wrongwo"}.get(step.term, step.term)
                press(shown if typed and step.term == PASTE else step.term, prefix + shown)
            press(step.end)
        # A separate edit makes the destination unambiguous, even when
        # the same word occurs several times in the same draft.
        press("i!")
        expected = case.edited[:case.at] + "!" + case.edited[case.at:]
        ed.send(ENTER, frame=False)
        ed.sees("Submitted 1")
        assert read("submissions") == [expected], (name, read("submissions"), expected)
        assert (home / "work/sample.txt").read_bytes() == b"untouched\n"
    return frames


def search_bar(name, original, actual, query):
    # The reference hides the typed text. Its floating prompt also
    # advertises Send while Enter belongs to the pending search.
    dialog = name.startswith("dialog-")
    y, left, width = (17, 54, 77) if dialog else (23, 1, 40)
    a, b = original[0][y - 1], actual[0][y - 1]
    assert original[1:3] == actual[1:3]
    assert original[0][:y-1] == actual[0][:y-1] and original[0][y:] == actual[0][y:]
    assert a[:left] == b[:left] and a.endswith("│") == b.endswith("│")
    assert ("READ · Enter send" if dialog else "Enter find · Esc cancel") in a, (name, a)
    assert b[left:].startswith(query + " · "), (name, query, b)
    assert "Enter find" in b and "Esc" in b and "Enter send" not in b and "F1" in b, (name, b)

    def split(screen):
        row = [cell for cell in screen[3] if cell[0] == y]
        # Cell tuples count code points. Only the query can contain a
        # wide or combining character on this row.
        end = len(row) - (WIDTH - left - width)
        return row[:left], row[left:end], [cell[2:] for cell in row[end:]]

    a0, _, a1 = split(original)
    b0, painted, b1 = split(actual)
    assert (a0, a1) == (b0, b1), name
    assert visible_columns("".join(c[2] for c in painted)) == width, name
    assert all(c[3] == b"1;" for c in painted[:len(query)]), painted[:len(query)]
    assert all(c[5] == painted[0][5] for c in painted)
    assert [c for c in original[3] if c[0] != y] == [c for c in actual[3] if c[0] != y]


def compare(red, names, strict):
    same = guarded = controls = raw = typed_matches = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-key-search-") as tmp:
            home = Path(tmp).resolve() / "home"
            original = run(red, True, home, name)
            home.rename(home.with_name("old"))
            actual = run(BINARY, False, home, name)
            # Compare against the original behavior first. Retyping a pasted
            # query or repeated operator gets its own exact submission check.
            raw += sum(a != b for (a, _), (b, _) in zip(original, actual, strict=True))
            retype = "-paste" in name or "-delete-repeat" in name
            if retype:
                home.rename(home.with_name("port"))
                original = run(red, True, home, name, typed=True)
                controls += 1
            for i, ((a, query), (b, term)) in enumerate(zip(original, actual, strict=True)):
                assert term == query
                if term is not None:
                    search_bar(name, a, b, term)
                    guarded += 1
                else:
                    assert not (diff := difference(a, b)), (name, i, diff)
                    if retype:
                        typed_matches += 1
                    else:
                        same += 1
    print(f"{len(names)} search histories, {same} direct screens, {typed_matches} typed controls, "
          f"{guarded} independent search bars, {len(names)} submissions per editor, "
          f"{controls} extra typed controls, {raw} raw differences.")
    if strict and raw:
        raise AssertionError(f"{raw} raw differences")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
