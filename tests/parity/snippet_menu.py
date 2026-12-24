"""Request another completion while filling Vim snippet arguments."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_snippets import BACK, BINARY, BS, ESC, OPTIONS, SAVE, SERVER, TAB, digest, first_launch, settle
from terminal_views import difference, saved_grid


MENU, DISMISS = "\x00", "\x05"
BODY = "call(${1:value}, ${2:next}, ${3:last})$0"
EXPANDED = "call(value, next, last)"
FIRST = "call(a, next, last)"
CHOSEN = "call(alpha, next, last)"
FINISH = (TAB, "XY", TAB, "z", TAB, "!")
CASES = {
    "accept": (("a", MENU, TAB, *FINISH), [FIRST, CHOSEN, "call(alpha, XY, z)!"]),
    "filter": (("a", MENU, "l", TAB, *FINISH), ["call(al, next, last)", CHOSEN, "call(alpha, XY, z)!"]),
    "further": (("a", MENU, TAB, "Q", *FINISH), [FIRST, CHOSEN, "call(alphaQ, XY, z)!"]),
    "next": (("a", MENU, "zzz", *FINISH), ["call(azzz, XY, z)!"]),
    "previous": ((TAB, "a", MENU, "zzz", BACK, "7", *FINISH), ["call(7, XY, z)!"]),
    "first": (("a", MENU, "z", BACK, "Q", *FINISH), ["call(Q, XY, z)!"]),
    "restore": (("a", MENU, "z", BS, TAB, *FINISH), [FIRST, CHOSEN, "call(alpha, XY, z)!"]),
    "dismiss": (("a", MENU, DISMISS, "b", *FINISH), ["call(ab, XY, z)!"]),
    "retry": (("a", MENU, DISMISS, "l", MENU, TAB, *FINISH),
              ["call(al, next, last)", CHOSEN, "call(alpha, XY, z)!"]),
    "escape": (("a", MENU), [FIRST]),
    "server": (("a", MENU, TAB, *FINISH), [FIRST, "call(apple, next, last)", "call(apple, XY, z)!"]),
    "import": (("a", MENU, TAB, *FINISH),
               [FIRST, "// λ\ncall(apple, next, last)", "// λ\ncall(apple, XY, z)!"]),
}


def run(exe, ref, name):
    steps, versions = CASES[name]
    words = name not in ("server", "import")
    more = []
    if not words:
        item = dict(label="apple", kind=6, insertText="apple")
        if name == "import":
            top = dict(line=0, character=0)
            item["additionalTextEdits"] = [dict(range=dict(start=top, end=top), newText="// λ\n")]
        more.append(item)
    args = [str(SERVER), "--mode", "incremental", "--state", "server.json", "--completion",
            "--snippet", BODY, "--next-completions", json.dumps(more, ensure_ascii=False)]
    options = [*OPTIONS, "lsp.enabled=true", "completion.buffer_words=" + str(words).lower(),
               f"lsp.servers.rust.command={json.dumps(sys.executable)}",
               f"lsp.servers.rust.args={json.dumps(args, ensure_ascii=False)}"]
    history = [row + "\nalpha\n" for row in ("", "S", EXPANDED, *versions)]
    frames, writes, calls = [], [], []
    with first_launch(exe, ref, name="call.rs", content=history[0], options=options) as (ed, cfg):
        path = cfg.parents[1] / "call.rs"
        state = path.parent / "server.json"

        def status():
            return json.loads(state.read_text()) if state.exists() else {}

        def frame():
            settle(ed, .105)
            frames.append(saved_grid(ed, path))

        def save(text):
            old, before = path.read_bytes(), ed.frames
            ed.send(SAVE, frame=False)
            ed.wait_for_write(path, after=before, previous=old)
            ed.saved(path)
            data = path.read_bytes()
            assert data == text.encode(), (name, ref, data, text, writes)
            ed.wait(lambda: status()["sha256"] == digest(text))
            writes.append(data)
            frame()

        ed.send("q", frame=False)
        ed.sees("NORMAL")
        ed.wait(lambda: status().get("opened"))
        for key in ("iS", MENU, TAB, *steps, ESC):
            before = ed.native_cursor
            ed.send(key, frame=False)
            if key == MENU:
                ed.wait(lambda: status().get("answered", 0) >= len(calls) + 1)
                data = status()
                calls.append((data["position"], data["context"]))
                ed.sees("SnippetCandidate" if len(calls) == 1 else "alpha" if words else "apple")
                ed.sees("╭─")
            elif key == ESC:
                ed.sees("NORMAL")
            elif key == DISMISS:
                ed.wait(lambda: "╭─" not in ed.screen)
            elif key == "iS":
                ed.sees("INSERT")
            else:
                # Each remaining step changes a field or moves to the next one.
                # An in-flight menu repaint can still show the previous caret.
                ed.wait(lambda: ed.native_cursor is not None and ed.native_cursor != before)
                if key in ("XY", "zzz"):
                    ed.wait(lambda: key in ed.lines.get(ed.native_cursor[1], ""))
                if key == TAB and len(calls) == 1:
                    ed.sees(EXPANDED)
            frame()
        save(history[-1])
        undo = history[-2::-1]
        for key, versions in (("u", undo), ("\x12", history[1:]), ("u", undo)):
            for text in versions:
                old = ed.frames
                ed.send(key, frame=False)
                rows = text.splitlines()
                ed.wait(lambda: ed.frames > old and all(
                    ed.lines.get(i) == f"{i:3} {row}".rstrip() for i, row in enumerate(rows, 1)))
                frame()
                save(text)
        assert status()["completion_requests"] == len(calls) == 1 + steps.count(MENU)
    return frames, writes, calls


def compare(red, names):
    count = saves = requests = failed = 0
    for name in names:
        old, data, sent = run(red, True, name)
        new, files, actual = run(BINARY, False, name)
        assert data == files and sent == actual, (name, sent, actual)
        saves += len(data)
        requests += len(sent)
        for index, (a, b) in enumerate(zip(old, new, strict=True)):
            if error := difference(a, b):
                print(name, index, error)
                failed += 1
            else:
                count += 1
    print(f"{len(names)} snippet menus, {count} matching screens, {saves} saves per editor, "
          f"{requests} requests, {failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
