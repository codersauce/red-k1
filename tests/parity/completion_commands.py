"""Check completion edits, server ownership and deliberate acceptance in both modes."""

import argparse
from dataclasses import dataclass, replace
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from completion_command_fixture import operation
from completion_resolve import SOURCE, WITH_IMPORT
from lsp_server import digest
from terminal_views import difference, saved_grid
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, first_launch, settle


SERVER = HERE.parent / "completion_command_fixture.py"


@dataclass(frozen=True)
class Case:
    helix: bool
    reply: str
    action: str = "enter"
    pair: bool = False


CHANGED_ITEM = {"wrong-label": "Other", "wrong-token": "Widget", "wrong-kind": "Widget",
                "wrong-text": "Different", "wrong-range": "Swapped"}
CASES = {}
for mode in ("vim", "helix"):
    for reply in ("simple", "missing-args", "resolve-only", "normal", "snippet", "error", "bad",
                  *CHANGED_ITEM, "shuffled", "omit", "empty", "hold-ready", "hold-type", "hold-escape"):
        CASES[f"{mode}-{reply}"] = Case(mode == "helix", reply)
    for action in ("cancel", "commit", "tab"):
        CASES[f"{mode}-{action}"] = Case(mode == "helix", "simple", action)
    CASES[f"{mode}-resolved-commit"] = Case(mode == "helix", "normal", "commit")
    CASES[f"{mode}-pair"] = Case(mode == "helix", "normal", pair=True)
    CASES[f"{mode}-pair-commit"] = Case(mode == "helix", "simple", "commit", True)
CASES["vim-automatic"] = Case(False, "simple", "auto")
CASES["vim-automatic-tab"] = Case(False, "simple", "auto-tab")
CASES["vim-refresh"] = Case(False, "normal", "filter", True)
CASES["helix-typed"] = Case(True, "simple", "typed")
CASES["helix-escape"] = Case(True, "simple", "escape")


def prepare(root, case):
    servers = [("zulu", case.reply, "server.json")]
    if case.pair:
        servers.append(("alfa", "observer", "observer.json"))
    settings = []
    for server, scenario, state in servers:
        argv = ["-B", str(SERVER), scenario, state]
        settings.extend([f"[lsp.servers.{server}]", f"command={json.dumps(sys.executable)}",
                         f"args={json.dumps(argv)}", f'language_id="{server}"', 'file_extensions=["dualtest"]'])
    for host in ("red", "red-k1"):
        folder = root / "config" / host
        folder.mkdir(parents=True)
        (folder / "config.toml").write_text("\n".join(settings) + "\n")


def result(case, rust):
    if case.action == "cancel" or case.reply in ("hold-type", "hold-escape", "bad-edit"):
        word = "WQ" if case.reply == "hold-type" else "W"
        return SOURCE.replace("0", word + "0"), []
    wrong = case.reply in CHANGED_ITEM and rust
    imported = wrong or case.reply in ("resolve-only", "normal", "hold-ready", "shuffled")
    word = "Widget(item)" if case.reply == "snippet" else "Widget"
    if wrong:
        word = CHANGED_ITEM[case.reply]
    extra = ";" if case.action in ("commit", "auto") else "!" if case.action == "typed" else ""
    text = (WITH_IMPORT if imported else "") + SOURCE.replace("0", word + "0")
    final = text.replace("0", extra + "0")
    fallback = case.reply in ("bad", "error", "empty", "malformed") or case.reply in CHANGED_ITEM
    if not rust and (extra or case.action == "escape" or fallback):
        return final, []
    cmd = operation("resolved" if imported or case.reply == "omit" else "initial")
    if case.reply == "missing-args":
        cmd["arguments"] = []
    if case.reply == "empty":
        cmd["command"] = ""
    # Helix handles a typed suffix after accepting the preview.
    at_command = text if case.helix else final
    return final, [(dict(command=cmd["command"], arguments=cmd["arguments"]), at_command)]


def run(exe, rust, case, home):
    settings = [*OPTIONS, "completion.buffer_words=false", "lsp.enabled=true"]
    if case.action.startswith("auto"):
        settings.remove("completion.auto_trigger=false")
        settings.append("completion.auto_trigger=true")
    if case.helix:
        settings.append("editing_model=helix")
    expected, commands = result(case, rust)
    frames, files = [], []
    name = "sample.dualtest"
    with first_launch(exe, rust, name=name, content=SOURCE, home=home, options=settings,
                      prepare=lambda root, env: prepare(root, case), expect_welcome=False) as (ed, _):
        src = home / name

        def read(path="server.json"):
            file = home / path
            data = json.loads(file.read_text()) if file.exists() else {}
            assert "error" not in data, (case, data.get("error"))
            return data

        def frame():
            settle(ed, .10)
            frames.append(saved_grid(ed, src))

        def save():
            old, before = src.read_bytes(), ed.frames
            ed.send(SAVE, frame=False)
            ed.wait_for_write(src, after=before, previous=old)
            ed.saved(src)
            files.append(src.read_bytes())
            ed.wait(lambda: read()["sha256"] == digest(files[-1].decode()))
            frame()

        ed.wait(lambda: "NOR" in ed.screen and read().get("opened"))
        if case.pair:
            ed.wait(lambda: read("observer.json").get("opened"))
        keys = "j8liW\x18" if case.helix else "jf0iW"
        if not case.helix and not case.action.startswith("auto"):
            keys += "\x00"
        ed.send(keys, frame=False)
        ed.sees("╭─")
        ed.sees("Widget")
        frame()
        if not rust:
            assert "command" in read()["support"]["resolveSupport"]["properties"]
        if case.action == "filter":
            ed.send("i", frame=False)
            ed.sees("value = Wi0")
            frame()
        if case.helix:
            ed.send("\t" if case.action == "tab" else ESC + "[B", frame=False)
            ed.sees("value = Widget")
            frame()
        assert not read()["commands"]
        key = {"cancel": "\x03" if case.helix else "\x05", "tab": "\r" if case.helix else "\t",
               "auto-tab": "\t", "auto": ";", "commit": ";", "typed": "!", "escape": ESC}.get(case.action, "\r")
        ed.send(key, frame=False)
        if case.reply.startswith("hold-"):
            ed.wait(lambda: read().get("waiting") == "resolve" and "╭─" not in ed.screen)
            assert not read()["commands"]
            frame()
            if case.reply != "hold-ready":
                ed.send(ESC if case.reply == "hold-escape" else "Q", frame=False)
                ed.wait(lambda: ed.native_cursor is None if case.reply == "hold-escape" else "WQ0" in ed.screen)
            (home / "release").touch()
            ed.wait(lambda: "waiting" not in read())
        ed.wait(lambda: read()["sha256"] == digest(expected) and "╭─" not in ed.screen)
        if commands:
            ed.wait(lambda: bool(read()["commands"]))
        if case.pair:
            ed.wait(lambda: read("observer.json")["sha256"] == digest(expected))
        frame()
        assert src.read_text() == SOURCE
        if case.reply != "hold-escape" and case.action != "escape":
            ed.send(ESC, frame=False)
        ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NOR"))
        frame()
        save()
        assert files[-1] == expected.encode(), (case, files)
        while files[-1] != SOURCE.encode() and len(files) < 5:
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
            frame()
            save()
        assert files[-1] == SOURCE.encode(), (case, files)
        if case.pair:
            ed.wait(lambda: read("observer.json")["sha256"] == digest(SOURCE))
    # Inspect after shutdown, so a late or duplicated request also fails.
    records = read()["commands"]
    assert [(params, text) for params, text, _ in records] == commands, (case, records, commands)
    if case.pair:
        observer = read("observer.json")
        assert not observer["commands"] and not observer["requests"], observer
    return frames, files, records


def compare(red, names, strict):
    screens = saves = calls = separate = controls = differences = 0
    for name in names:
        case = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rk-cmd-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            original, writes, sent = run(red, True, case, home)
            home.rename(home.with_name("reference"))
            expected = original
            if case.reply in CHANGED_ITEM and not strict:
                # A failed resolve keeps the selected name and skips the
                # unrelated edit. Check its UI independently of command use.
                expected, fallback, _ = run(red, True, replace(case, reply="bad"), home)
                assert writes[0] != fallback[0] and writes[-1] == fallback[-1]
                writes = fallback
                home.rename(home.with_name("fallback"))
                controls += len(expected)
            actual, saved, received = run(BINARY, False, case, home)
        calls += len(received)
        if sent != received:
            separate += 1
            if strict or not (len(sent) == 1 and not received):
                print(name, "commands", sent, received)
                differences += 1
        if writes != saved:
            print(name, "saves", writes, saved)
            differences += 1
        saves += len(saved)
        for index, (a, b) in enumerate(zip(expected, actual, strict=True)):
            screens += 1
            if diff := difference(a, b):
                print(name, index, diff)
                differences += 1
    print(f"{len(names)} completion histories, {screens} screens including {controls} fallback screens, "
          f"{saves} saves, {calls} commands, {separate} checked command differences, {differences} failures.")
    if differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
