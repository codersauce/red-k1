"""Compare deferred imports, typed prefixes and in-flight completion replies."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, saved_grid
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, first_launch, settle
from lsp_server import digest

SERVER = Path(__file__).resolve().parents[1] / "resolve_lsp_fixture.py"
SOURCE = "// header\nvalue = 0\n"
WITH_IMPORT = "use demo::Widget;\n"
REQUEST, RESOLVE = "textDocument/completion", "completionItem/resolve"
CASES = {}
for mode in ("vim", "helix"):
    for name in ("normal", "pair", "pair-refresh", "type", "direct", "imports", "off", "no-data", "decorated",
                 "error", "bad", "echo", "commit", "hold-type", "hold-commit", "hold-escape", "hold-ready"):
        CASES[mode + "-" + name] = mode == "helix", name
for name in ("blank", "always-empty", "recover", "missing", "different", "duplicate", "exact", "exact-preserved", "hold-refresh"):
    CASES["vim-" + name] = False, name


EMPTY = {"blank", "always-empty", "recover"}


def run(exe, reference, name, control=False):
    helix, case = CASES[name]
    empty = case in EMPTY
    retry = empty and not reference and case != "blank"
    erased = empty and reference and not control
    alternatives = {"blank": "echo", "recover": "normal", "always-empty": "echo", "exact": "exact-no-import"}
    variant = alternatives[case] if control else case
    source = SOURCE.replace("0", "Wi0") if empty else SOURCE
    args = [str(SERVER), variant, "server.json"]
    settings = [
        *OPTIONS, "completion.buffer_words=false", "lsp.enabled=true",
        f"lsp.servers.rust.command={json.dumps(sys.executable)}",
        f"lsp.servers.rust.args={json.dumps(args)}",
    ]
    filtering = case in ("pair-refresh", "type", "missing", "different", "duplicate", "exact", "exact-preserved", "hold-refresh")
    commit = case in ("commit", "hold-commit", "hold-refresh")
    held = case.startswith("hold-")
    refreshed = filtering and not helix
    resolved = case not in ("off", "no-data", "direct", "missing", "different", "duplicate", "hold-refresh")
    imported = case in ("pair", "pair-refresh", "normal", "direct", "imports", "exact-preserved", "decorated", "type", "commit", "hold-ready")
    if empty:
        imported = case == "recover" and not erased
    if case == "exact":
        imported = reference and not control
    value = "" if erased else "Widget;" if commit else "Widget"
    if case in ("hold-escape", "hold-type"):
        value = "W"
    if held and case not in ("hold-escape", "hold-ready"):
        value += "Q"
    expected = (WITH_IMPORT if imported else "") + SOURCE.replace("0", value + "0")
    paired = case in ("pair", "pair-refresh")
    filename = "sample.dualtest" if paired else "sample.rs"
    views, files = [], []

    def setup(root, env):
        folder = root / ("config/red" if reference else "config/red-k1")
        folder.mkdir(parents=True)
        entries = []
        for server, scenario, path in (("alfa", "observer", "observer.json"), ("zulu", case, "server.json")):
            argv = ["-B", str(SERVER), scenario, path]
            entries.extend([f"[lsp.servers.{server}]", f"command={json.dumps(sys.executable)}",
                            f"args={json.dumps(argv)}", f'language_id="{server}"', 'file_extensions=["dualtest"]'])
        (folder / "config.toml").write_text("\n".join(entries) + "\n")

    if paired:
        settings = [*OPTIONS, "completion.buffer_words=false", "lsp.enabled=true"]
    if helix:
        settings.append("editing_model=helix")
    with first_launch(exe, reference, name=filename, content=source, options=settings,
                      prepare=setup if paired else None, expect_welcome=not paired) as (ed, cfg):
        root = cfg.parents[1]
        src = root / filename
        state = root / "server.json"

        def read():
            result = json.loads(state.read_text()) if state.exists() else {}
            assert "error" not in result, (name, result.get("error"))
            return result

        def frame():
            settle(ed, .10)
            views.append(saved_grid(ed, src))

        def save():
            old, before = src.read_bytes(), ed.frames
            ed.send(SAVE, frame=False)
            ed.wait_for_write(src, after=before, previous=old)
            ed.saved(src)
            files.append(src.read_bytes())
            ed.wait(lambda: read()["sha256"] == digest(files[-1].decode()))
            frame()

        if paired:
            observer = root / "observer.json"
            ed.wait(lambda: observer.exists() and json.loads(observer.read_text()).get("opened"))
        else:
            ed.send("q", frame=False)
        ed.wait(lambda: "Take the guided tour" not in ed.screen and read().get("opened"))
        initial = "jf0i" if empty else "jf0iW"
        ed.send("j8liW\x18" if helix else initial + "\x00", frame=False)
        ed.sees("Widget")
        ed.sees("╭─")
        frame()
        if filtering:
            ed.send("i", frame=False)
            ed.sees("value = Wi0")
            frame()
        if helix:
            ed.send(ESC + "[B", frame=False)
            ed.sees("value = Widget0")
            frame()
        ed.send(";" if commit else "\r" if helix else "\t", frame=False)
        if held:
            ed.wait(lambda: read().get("waiting") or "Widget" in ed.lines[2] and "╭─" not in ed.screen)
            assert read().get("waiting") == ("refresh" if case == "hold-refresh" else "resolve")
            ed.wait(lambda: "╭─" not in ed.screen)
            frame()
            if case != "hold-ready":
                ed.send(ESC if case == "hold-escape" else "Q", frame=False)
                if case == "hold-escape":
                    ed.wait(lambda: ed.native_cursor is None)
                else:
                    ed.sees(f"value = {value}0")
                frame()
            (root / "release").touch()
            ed.wait(lambda: "waiting" not in read())
        if case in ("hold-escape", "hold-type"):
            ed.sees("completion resolve response is stale")
        ed.sees("value = " + value + "0")
        if imported:
            ed.sees("use demo::Widget;")
        # In Helix the preview can already contain the expected text.
        # Require the committed document and its post-popup frame together.
        ed.wait(lambda: read()["sha256"] == digest(expected) and "╭─" not in ed.screen
                and all(line in ed.lines.get(i, "")
                        for i, line in enumerate(expected.splitlines(), 1)))
        frame()
        if case != "hold-escape":
            ed.send(ESC, frame=False)
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith("NOR"))
            frame()
        save()
        assert files[-1] == expected.encode()
        while files[-1] != source.encode() and len(files) < 5:
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
            frame()
            save()
        assert files[-1] == source.encode(), (name, files)
        trace = read()
        assert "additionalTextEdits" in trace["support"]["resolveSupport"]["properties"]
        reqs = trace["requests"]
        methods = [REQUEST] * (1 + refreshed) + ([RESOLVE] if resolved else [])
        if retry:
            methods.extend((REQUEST, RESOLVE))
        assert [m for m, _, _ in reqs] == methods, (name, reqs)
        for index, (method, params, text) in enumerate(reqs):
            if method == REQUEST:
                assert params["textDocument"]["uri"] == src.as_uri()
                params["textDocument"]["uri"] = "<file>"
            else:
                if case.startswith("exact"):
                    assert params["data"]["id"] == 1
                    assert trace["resolved_data"]["id"] == (2 if variant == "exact" else 1)
                else:
                    assert params["data"]["id"] == (2 if refreshed or (retry and index == 3) else 1)
            assert text.startswith("// header\nvalue = W")
        if paired:
            ed.wait(lambda: json.loads(observer.read_text())["sha256"] == digest(SOURCE))
            other = json.loads(observer.read_text())
            assert other["version"] > 1 and not other["requests"], (name, other)
        return views, files, reqs


def compare(red, names, strict):
    direct = controlled = failed = saves = calls = retries = 0
    for name in names:
        raw, before, messages = run(red, True, name)
        right, after, sent = run(BINARY, False, name)
        left = raw
        case = CASES[name][1]
        if case in EMPTY or case == "exact":
            # Check the original outcome and the independent fallback or import.
            if case == "exact":
                assert messages == sent and before[1:] == after[1:]
            assert messages == sent[:len(messages)] and before[0] != after[0]
            retries += len(sent) - len(messages)
            if strict:
                print(name, "first save", before[0], after[0])
            else:
                left, before, _ = run(red, True, name, control=True)
        else:
            assert messages == sent, (name, messages, sent)
        if not strict or (case not in EMPTY and case != "exact"):
            assert before == after, (name, before, after)
        saves += len(before)
        calls += len(messages)
        for index, (old, expected, actual) in enumerate(zip(raw, left, right, strict=True)):
            if error := difference(expected, actual):
                print(name, index, error)
                failed += 1
            elif old == actual:
                direct += 1
            else:
                controlled += 1
    print(f"{len(names)} deferred completions, {direct} direct grids, {controlled} via controls, "
          f"{saves} saves per editor, {calls} matching requests and {retries} extra K1 requests, "
          f"{failed} differences.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
