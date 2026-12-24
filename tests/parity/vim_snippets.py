"""Check Vim's LSP snippet selection, saved text and undo at each boundary."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from completion_server import SERVER
from lsp_server import digest
from terminal_views import difference, saved_grid
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, first_launch, settle


SOURCE = "foo foo\n"
# NEXT waits for a different field. The last Tab can leave the cursor in place.
NEXT = "next field"
TAB, BACK, BS = "\t", ESC + "[Z", "\x7f"


@dataclass(frozen=True)
class Case:
    trigger: str
    steps: tuple
    expanded: str
    final: str
    reference: tuple = ()
    options: tuple = ()
    commit_body: str = ""
    literal_control: str = ""


CASES = {
    "fill": Case("S", ("x", "y", NEXT, "!", TAB, "?"), "one=two", "xy=!?"),
    "back": Case("S", (NEXT, BACK, BS, "XY", NEXT, "!"), "one=two", "XY=!"),
    "unicode": Case("S", ("λ", "字", NEXT, "👋", TAB, "!"), "one=two", "λ字=👋!"),
    "nested": Case("N", (NEXT, "inside", NEXT, "last", TAB), "outer inner:end", "outer inside:last"),
    "first": Case("S", (BACK, "x", NEXT, "y", TAB), "one=two", "x=y"),
    "movement": Case("S", tuple(ESC + "[" + key for key in "CDABHF") + ("?", NEXT, "new", TAB),
                     "one=two", "?=new"),
    "delete": Case("S", (ESC + "[3~", "x", NEXT, "y", TAB), "one=two", "x=y"),
    "back-first": Case("S", ("x", BACK, "y", NEXT, "end", TAB), "one=two", "y=end"),
    "modified": Case("S", ("\x03", "\x17", ESC + "a", NEXT, "!"), "one=two", "cwa=!"),
    "paste": Case("S", (ESC + "[200~abc[200~λ" + ESC + "[201~", NEXT, "!"), "one=two", "abc[200~λ=!"),
    "indent": Case("S", ("x", ESC + "[9;3u", "Y", NEXT, "!"), "one=two", "x   Y=!"),
    "alt-tab": Case("S", (ESC + "[9;3u", "Y", "Z", "!", NEXT, "?"), "one=two", "YZ!=?",
                    ("one=two", "Y=?")),
    "ctrl-tab": Case("S", (ESC + "[9;5u", "Y", "Z", "!", NEXT, "?"), "one=two", "YZ!=?",
                     ("one=two", "Y=?")),
    "light": Case("S", ("x", NEXT, "y", TAB), "one=two", "x=y", options=('theme="red-light.json"',)),
    "outer": Case("N", ("word", NEXT, "tail", TAB), "outer inner:end", "word:tail",
                  ("outer inner:end", "tail:end")),
    "mirror": Case("M", ("x", "y", NEXT, "last", TAB), "one=one two", "xy=xy last",
                   ("one= two", "xy= last")),
    "mirror-delete": Case("M", (BS, NEXT, "z", TAB), "one=one two", "= z",
                          ("one= two", "= z")),
}
CASES.update({"multi-" + name: case for name, case in list(CASES.items()) if name not in ("movement", "alt-tab", "ctrl-tab", "indent")})


# A semicolon accepts these candidates. Place it at the final stop even
# when that lies inside the text or the first argument comes second.
CASES.update({
    "commit-end": Case("S", ("x", NEXT, "!"), "call(value);", "call(x);!",
                       commit_body="call(${1:value})$0"),
    "commit-implicit": Case("S", ("x", NEXT, "!"), "call(value);", "call(x);!",
                            commit_body="call(${1:value})"),
    "commit-tail": Case("S", ("x", NEXT, "!"), "call(value); /* keep */", "call(x);! /* keep */",
                        commit_body="call(${1:value})$0 /* keep */"),
    "commit-empty": Case("S", ("λ", NEXT, "!"), "call();", "call(λ);!",
                         commit_body="call($1)$0"),
    "commit-inside": Case("S", ("!", TAB), "call(;)", "call(;! )", commit_body="call($0)"),
    "commit-none": Case("S", ("!",), "call();", "call();!", commit_body="call()"),
    "commit-unicode": Case("S", ("λ", NEXT, "字", NEXT, "!"), "Σ(位置, 👋);", "Σ(字, λ);!",
                           commit_body="Σ(${2:位置}, ${1:👋})$0"),
    "commit-adjacent": Case("S", ("x", TAB, "!"), "let x = value;", "let x = x;!",
                            ("let x = value;", "let x = x!"), commit_body="let x = ${1:value}$0",
                            literal_control="let x = ${1:value};$0"),
    "commit-blank": Case("S", ("x", TAB, "!"), "let x = ;", "let x = x;!",
                         ("let x = ;", "let x = x!"), commit_body="let x = $1$0",
                         literal_control="let x = $1;$0"),
    "commit-before": Case("S", ("x", TAB, "!"), "call(;value)", "call(;x!)",
                          ("call(;value)", "call(x!)"), commit_body="call($0${1:value})",
                          literal_control="call(;$0${1:value})"),
    "commit-between": Case("S", ("x", TAB, "!"), "call(value;)", "call(x;!)",
                           ("call(value;)", "call(x!)"), commit_body="call(${1:value}$0)",
                           literal_control="call(${1:value};$0)"),
})


def run(exe, ref, name, control=None):
    case = CASES[name]
    expanded, last = case.reference if ref and case.reference else (case.expanded, case.final)
    if control is not None:
        assert ref
        if case.trigger in ("N", "S"):
            expanded, last = case.expanded, case.final
        else:
            expanded = "one=" + control + " two"
            last = "xy=" + control + " last" if case.steps[0] != BS else "=" + control + " z"
    multi = name.startswith("multi-")
    trigger = case.trigger

    def content(text):
        return (trigger + "foo " + text + "foo\n") if multi else (text + SOURCE)

    versions = [SOURCE, content(trigger), content(expanded), content(last)]
    frames, writes, phases = [], [], []
    args = [str(SERVER), "--mode", "incremental", "--state", "server.json", "--completion"]
    accept = TAB
    if case.commit_body:
        if control == "literal":
            args.extend(["--snippet", case.literal_control])
        else:
            args.extend(["--snippet", case.commit_body, "--commit-character", ";"])
            accept = ";"
    elif control not in (None, "plain"):
        body = "${1:outer inner}:${3:end}$0" if trigger == "N" else "${1:one}=" + control + " ${2:two}$0"
        args.extend(["--snippet", body])
    options = [*OPTIONS, *case.options, "lsp.enabled=true",
               f"lsp.servers.rust.command={json.dumps(sys.executable)}",
               f"lsp.servers.rust.args={json.dumps(args, ensure_ascii=False)}"]
    with first_launch(exe, ref, name="file.rs", content=SOURCE, options=options) as (ed, cfg):
        path = cfg.parents[1] / "file.rs"
        state = path.parent / "server.json"

        def status():
            return json.loads(state.read_text()) if state.exists() else {}

        def frame(phase):
            phases.append(phase)
            settle(ed, .09)
            frames.append(saved_grid(ed, path))

        def save(index):
            expected = versions[index]
            previous = path.read_bytes()
            before = ed.frames
            ed.send(SAVE, frame=False)
            ed.wait_for_write(path, after=before, previous=previous)
            ed.saved(path)
            data = path.read_bytes()
            assert data == expected.encode(), (name, ref, writes, data, expected)
            ed.wait(lambda: status()["sha256"] == digest(expected))
            writes.append((index, data))
            frame(index)

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait(lambda: status().get("opened"))
        ed.send(("\x0e\x0e" if multi else "") + "i" + trigger, frame=False)
        ed.sees(versions[1].rstrip())
        frame(1)
        ed.send("\x00", frame=False)
        ed.sees("Candidate")
        frame(1)
        ed.send(accept, frame=False)
        ed.sees(versions[2].rstrip())
        frame(2)
        for i, step in enumerate(case.steps):
            if i == 0 and name in ("alt-tab", "ctrl-tab"):
                if control != "plain":
                    ed.send(step, frame=False)
                frame("indent")
            else:
                before = ed.native_cursor
                row = ed.lines.get(1)
                ed.send(TAB if step == NEXT else step, frame=False)
                if step == NEXT:
                    ed.wait(lambda: ed.native_cursor is not None and ed.native_cursor != before)
                else:
                    # One write can yield a frame per character. Wait for
                    # the entire replacement before sampling the caret or
                    # using it as the starting position of the next Tab.
                    text = {"\x03": "c", "\x17": "w", ESC + "a": "a"}.get(step, step)
                    if text.isprintable():
                        ed.wait(lambda: ed.lines.get(1) != row and text in ed.lines.get(1, ""))
                frame("x" if i == 0 and step == "x" else 3)
        ed.send(ESC, frame=False)
        ed.sees("NORMAL")
        frame(3)
        save(3)
        # Inserting the trigger, applying the completion and filling it
        # produce three separate transactions. Check each in both directions.
        for key, order in (("u", (2, 1, 0)), ("\x12", (1, 2, 3)), ("u", (2, 1, 0))):
            for index in order:
                before = ed.frames
                ed.send(key, frame=False)
                ed.wait(lambda: ed.frames > before and ed.lines.get(1) == "  1 " + versions[index].rstrip())
                frame(index)
                save(index)
        report = status()
        assert report["completion_requests"] == 1 and report["answered"] == 1
        assert report["position"] == {"line": 0, "character": 6 if multi else 1}
        return frames, writes, (report["position"], report["context"]), phases


def body_for(name, phase):
    # Use the original server for every unmodified step. When a default
    # loses a nested stop, replay a flat default in a second Rust session.
    if not CASES[name].reference or phase in (0, 1):
        return None
    if CASES[name].literal_control:
        # A literal separator must stay outside the editable argument.
        return "literal"
    if CASES[name].trigger == "S":
        # A typed replacement removes the whole selected field, including
        # its indentation. Check the cursor against a fresh unindented run.
        return "plain" if phase == 3 else None
    if CASES[name].trigger == "N":
        return "flat"
    # Rust Vim leaves the second $1 empty. Run independent, literal
    # versions of that field to check each linked value on the full grid.
    if phase == 2:
        return "one"
    if name.endswith("-delete"):
        return None
    return "x" if phase == "x" else "xy"


def compare(red, cases, strict):
    matched = separate = failed = saves = different_files = 0
    for name in cases:
        old, before, request, phases = run(red, True, name)
        new, after, sent, actual = run(BINARY, False, name)
        assert request == sent and phases == actual
        controls = {None: (old, before)}
        if not strict:
            for phase in phases:
                variant = body_for(name, phase)
                if variant not in controls:
                    screens, data, wire, timeline = run(red, True, name, variant)
                    assert wire == sent and timeline == phases
                    controls[variant] = (screens, data)
        for i, (phase, data) in enumerate(after):
            if strict:
                if before[i] != (phase, data):
                    different_files += 1
                    print(name, "save", i, before[i][1], data)
            else:
                assert (phase, data) == controls[body_for(name, phase)][1][i]
            saves += 1
        for i, (left, right, phase) in enumerate(zip(old, new, phases, strict=True)):
            expected = left if strict else controls[body_for(name, phase)][0][i]
            if error := difference(expected, right):
                failed += 1
                print(name, i, error)
            elif left == right:
                matched += 1
            else:
                separate += 1
    print(f"{len(cases)} Vim snippets, {matched} identical screens, {separate} via controls, "
          f"{saves} saves per editor, {failed} differences.")
    if failed or different_files:
        print(f"{different_files} different saves")
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
