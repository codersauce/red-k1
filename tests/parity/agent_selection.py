"""Check the selection, submitted context, local tool result, edit and undo together."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import tempfile

sys.path[:0] = [str(p) for p in Path(__file__).resolve().parents[:2]]
from agent_tools_test import replies, request
from git_dashboard import settle
from lua_host import frame
from terminal_views import difference, saved_grid
from vim_agent_keys import BINARY, CLOSE, DEFAULTS, ENABLED, TEXT, first_launch, messages, prepare
from vim_block_cells import check_cells


@dataclass(frozen=True)
class Case:
    text: str
    keys: str
    selected: str
    deleted: str
    bounds: tuple | None = None
    legacy: str | None = None


CASES = {
    "character": Case(TEXT, "vll", "fir", "st\nsecond\nthird\n"),
    "reverse": Case(TEXT, "jllvk", "rst\nsec", "fiond\nthird\n"),
    "lines": Case(TEXT, "Vj", "first\nsecond\n", "third\n"),
    "block": Case("abcde\nABCDE\n12345\n", "l\x162jl", "bc\nBC\n23\n", "ade\nADE\n145\n", (1, 3, 1, 3)),
    "short": Case("abcde\nX\n12345\n", "4l\x162j", "e\n\n5\n", "abcd\nX\n1234\n", (1, 3, 4, 5)),
    "indent": Case("abcde\n\tABCDE\n12345\n", "4l\x162j", "e\nA\n5\n", "abcd\n\tBCDE\n1234\n",
                   (1, 3, 4, 5), "e\nD\n5\n"),
    "reverse-indent": Case("abcde\n\tABCDE\n12345\n", "2j4l\x162k", "e\nA\n5\n", "abcd\n\tBCDE\n1234\n",
                           (1, 3, 4, 5), "e\nD\n5\n"),
    "wide": Case("abcde\n🌊ABCDE\n12345\n", "4l\x162j", "e\nC\n5\n", "abcd\n🌊ABDE\n1234\n",
                 (1, 3, 4, 5), "e\nD\n5\n"),
    "inside-tab": Case("abcde\nL\tABCDE\n12345\n", "2l\x162j", "c\n \n3\n", "abde\nL  ABCDE\n1245\n",
                       (1, 3, 2, 3), "c\nA\n3\n"),
    "inside-wide": Case("abcde\nA🌊BCDE\n12345\n", "2l\x162j", "c\n \n3\n", "abde\nA BCDE\n1245\n",
                        (1, 3, 2, 3), "c\nB\n3\n"),
    "full-tab": Case("\tZERO\nabcdefg\nlast\n", "\x16j", "\t\nabcd\n", "ZERO\nefg\nlast\n",
                     (1, 2, 0, 4), "\t\na\n"),
}


def run(exe, reference, root, name):
    case = CASES[name]
    body = case.legacy if reference and case.legacy else case.selected
    mode = "V-BLOCK" if case.bounds else "V-LINE" if name == "lines" else "VISUAL"
    path = root / "demo.txt"
    flags = [*ENABLED, "tabstop=4", "shiftwidth=4"]
    with first_launch(exe, reference, home=root, name=path.name, content=case.text, defaults=DEFAULTS,
                      prepare=prepare, options=flags) as (ed, _):
        (root / "tool-calls.json").write_text(json.dumps([request("get_editor_state")]))
        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.send(case.keys, frame=False)
        ed.sees(mode)
        settle(ed, .16)
        snapshots = [frame(ed)]
        ed.send(" A", frame=False)
        ed.sees("Agent prompt")
        ed.send("test note", frame=False)
        ed.sees("test note")
        assert not messages(root, "turn/start")
        ed.send("\r", frame=False)
        ed.sees("Fixture answer 1.")
        ed.sees("Ask a follow-up")
        calls = messages(root, "turn/start")
        assert len(calls) == 1, name
        prompt, context = calls[0]["input"]
        assert prompt["text"] == "test note"
        expected = "--- editor context ---\n" + body
        assert context["text"].endswith(expected + "\n```"), (name, context)
        response, = replies(root)
        state = response["result"]["contentItems"][0]["text"]
        assert state["context"]["text"].endswith(expected)
        selection = state["selection"]
        assert selection["text"] == body and selection["kind"] == (
            "block" if case.bounds else "line" if name == "lines" else "character"
        ), (name, selection)
        ed.send(CLOSE, frame=False)
        ed.wait(lambda: "Ask a follow-up" not in ed.screen and mode in ed.lines.get(ed.rows - 1, ""))
        settle(ed, .16)
        snapshots.append(frame(ed))
        assert path.read_bytes() == case.text.encode()
        for edit, expected_text in (("x", case.deleted), ("u", case.text)):
            prior, before = path.read_bytes(), ed.frames
            ed.send(edit + ":w!\r", frame=False)
            ed.wait_for_write(path, after=before, previous=prior)
            ed.saved(path)
            assert path.read_bytes() == expected_text.encode(), (name, edit, path.read_bytes())
            settle(ed, .12)
            snapshots.append(saved_grid(ed, path))
        return snapshots, selection


def compare(red, names, strict):
    direct = cells = controls = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-agent-range-", dir="/tmp") as temp:
            root = Path(temp).resolve() / "home"
            before, old = run(red, True, root, name)
            root.rename(root.with_name("reference"))
            after, current = run(BINARY, False, root, name)
        case = CASES[name]
        if case.legacy and not strict:
            assert old | {"text": case.selected} == current
            controls += 1
        else:
            assert old == current, (name, old, current)
        for i, (left, right) in enumerate(zip(before, after, strict=True)):
            if i < 2 and case.legacy and not strict:
                assert check_cells(left, right, case.bounds), name
                cells += 1
            else:
                assert not (diff := difference(left, right)), (name, i, diff)
                direct += 1
    print(f"{len(names)} local Agent submissions and tool results per editor, {controls} independent excerpts, "
          f"{direct} matching and {cells} separately checked screens, {2 * len(names)} saves per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
