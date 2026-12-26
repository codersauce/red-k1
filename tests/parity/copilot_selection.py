"""Pair locally selected words with a private inline completion recorder."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copilot_menu import (BINARY, FIXTURE, SOURCE, first_launch, snapshot, difference,
                          ESC, ACCEPT, DOWN, ALT, CLOSE, OPEN)

# Key, expected top line, selected text on the next request (None for no request),
# caret column, ordinary menu visibility. Only the last key can accept a suggestion.
FIRST = "Aa", "value_tail", "value", 3, True
NEXT = DOWN, "variable_tail", "variable", 3, True
BACK = "\x10", "value_tail", "value", 3, True
TAB = "\t", "value_tail", None, 6, False
ENTER = "\r", "variable_tail", None, 9, False
TAKE = ACCEPT, "value_tail_plain", "", 11, False
MORE = ACCEPT, "variable_tail_plain", "", 14, False
QUICK = ACCEPT, "va_plain_plain", "", 9, False

HELIX = "Aa" + OPEN, "va", None, 3, True
CHOOSE = "\t", "value_tail", "value", 3, True
CONFIRM = "\r", "value_tail", None, 6, False
CASES = {
    "helix-enter": ([HELIX, CHOOSE, CONFIRM, TAKE], "value_tail"),
    "helix-accept": ([HELIX, CHOOSE, TAKE], "value_tail"),
    "helix-second": ([HELIX, CHOOSE, NEXT, ENTER, MORE], "variable_tail"),
    "helix-dismiss": ([HELIX, CHOOSE, ("\x03", "va_plain", "", 3, False)], "va"),
    "tab": ([FIRST, TAB, TAKE], "value_tail"),
    "whole": ([FIRST, TAKE], "value_tail"),
    "choose": ([FIRST, NEXT, MORE], "variable_tail"),
    "enter": ([FIRST, NEXT, ENTER, MORE], "variable_tail"),
    "cycle": ([FIRST, NEXT, BACK, TAB, ("\t", "value_tail_plain", "", 11, False)], "value_tail"),
    "first": ([FIRST, ("\x10", "value_tail", None, 3, True), TAKE], "value_tail"),
    "manual": ([FIRST, (ALT, "va_plain", "", 3, False), QUICK], "va_plain"),
    "refresh": ([FIRST, (OPEN, "value_tail", None, 3, True), TAKE], "value_tail"),
    "close": ([FIRST, (CLOSE, "va_plain", "", 3, False), QUICK], "va_plain"),
    "filter": ([FIRST, ("z", "vaz_plain", "", 4, False), ("\x7f", "value_tail", "value", 3, True), TAKE],
               "value_tail"),
    "replace": ([FIRST, ("l", "value_tail", "value", 4, True), TAB, ("t", "valuet_plain", "", 7, False)], "valuet"),
    "escape": ([FIRST], "va"),
}


def run(exe, reference, name, root):
    steps, saved = CASES[name]
    log = root / "events"
    frames, queries = [], []

    def messages(method):
        data = log.read_bytes().split(b"\n")[:-1] if log.is_file() else []
        return [m["params"] for m in map(json.loads, data) if m.get("method") == method]

    helix = name.startswith("helix-")
    options = [
        "disable_ai=false", "copilot.enabled=true", "copilot.debounce_ms=160",
        f"copilot.command={json.dumps(sys.executable)}",
        f"copilot.args={json.dumps(['-B', str(FIXTURE), str(log), 'selected'])}",
        "key_hints.enabled=false", "formatting.on_save=false", "completion.inline_mode=coordinated",
        "completion.auto_trigger=true",
    ]
    if helix:
        options.append("editing_model=helix")
    with first_launch(exe, reference, home=root, name="main.txt", options=options, content=SOURCE) as (ed, _):
        source = root / "main.txt"
        ed.send("q", frame=False)
        normal = " NOR " if helix else "NORMAL"
        ed.sees(normal)
        for key, line, selected, col, menu in steps:
            ed.send(key, frame=False)
            if selected is not None:
                context = {"triggerKind": 1 if key == ALT else 2}
                if selected:
                    context["selectedCompletionInfo"] = {
                        "text": selected,
                        "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": col - 1}},
                    }
                queries.append(context)
                ed.wait(lambda: len(messages("textDocument/didShowCompletion")) >= len(queries))
            if helix and reference and menu and selected:
                line = selected
            ed.wait(lambda: line in ed.lines.get(1, "") and ("buffer│" in ed.screen) == menu and
                    ed.lines.get(ed.rows - 1, "").endswith(f" 1:{col}"))
            ed.pump_for(.08 if selected is not None else .32)
            assert line in ed.lines[1] and ("buffer│" in ed.screen) == menu, (name, ed.screen)
            calls = messages("textDocument/inlineCompletion")
            assert queries == [m["context"] for m in calls], (name, key, queries, calls)
            assert len(messages("textDocument/didShowCompletion")) == len(queries)
            assert source.read_bytes() == SOURCE.encode()
            frames.append(snapshot(ed))
        ed.send(ESC, frame=False)
        if helix:
            # Wait for the preview to leave before the common second Escape.
            ed.wait(lambda: ed.lines.get(1, "").strip() == "1 " + saved)
            ed.pump_for(.08)
            ed.send(ESC, frame=False)
        ed.sees(normal)
        ed.pump_for(.12)
        assert saved in ed.lines[1] and "_plain" not in ed.lines[1][ed.lines[1].index(saved) + len(saved):]
        commands = messages("workspace/executeCommand")
        count = int(name not in ("replace", "escape", "helix-dismiss"))
        assert len(commands) == count, (name, commands)
        frames.append(snapshot(ed))
        ed.send(":w\r", frame=False)
        expected = (saved + "\n" + SOURCE.split("\n", 1)[1]).encode()
        ed.wait(lambda: source.read_bytes() == expected)
        ed.saved(source)
        frames.append(snapshot(ed))
        first_undo = {"tab": "value", "enter": "variable", "cycle": "value", "replace": "value", "escape": "v"}
        first_undo.update({"helix-enter": "value", "helix-accept": "va", "helix-second": "variable",
                           "helix-dismiss": "v"})
        writes = [expected]
        for _ in range(4):
            ed.send("u", frame=False)
            ed.wait(lambda: ed.lines.get(1, "").strip() != "1 " + writes[-1].split(b"\n")[0].decode())
            ed.pump_for(.13)
            frames.append(snapshot(ed))
            previous = ed.frames
            ed.send(":w\r", frame=False)
            ed.wait_for_write(source, after=previous, previous=writes[-1])
            ed.saved(source)
            writes.append(source.read_bytes())
            frames.append(snapshot(ed))
            if writes[-1] == SOURCE.encode():
                break
        assert writes[1].split(b"\n")[0].decode() == first_undo.get(name, "va"), (name, writes)
        assert writes[-1] == SOURCE.encode(), (name, writes)
        return frames, queries, commands, writes


def compare(red, cases, strict):
    total = separate = requests = writes = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rkcoord", dir="/tmp") as directory:
            work = Path(directory).resolve() / "project"
            old = run(red, True, case, work)
            work.rename(work.with_name("reference"))
            new = run(BINARY, False, case, work)
            assert old[1:] == new[1:], (case, old[1:], new[1:])
            for i, (a, b) in enumerate(zip(old[0], new[0], strict=True)):
                if case.startswith("helix-") and i < len(CASES[case][0]) and not strict:
                    _, line, selected, _, menu = CASES[case][0][i]
                    if menu and selected:
                        assert a[0][0].endswith(" " + selected) and b[0][0].endswith(" " + line)
                        assert a[0][1:] == b[0][1:] and a[1:3] == b[1:3]
                        assert [v for v in a[3] if v[0] != 1] == [v for v in b[3] if v[0] != 1]
                        separate += 1
                        continue
                assert a == b, (case, i, difference(a, b))
                total += 1
            requests += len(new[1])
            writes += len(new[3])
    print(f"{len(cases)} histories, {total} direct screens, {separate} separate previews, "
          f"{requests} provider requests and {writes} writes per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
