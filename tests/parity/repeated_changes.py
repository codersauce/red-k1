"""Verify text order after a local Agent write and an automatic Helix reload."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from agent_tools import BINARY, prepare, replies, request, terminal, wait
from agent_writes_test import NOTES, write
from git_dashboard import settle
from helix_parents import file_options
from terminal_views import difference, saved_grid
from welcome import first_launch


class Case(NamedTuple):
    initial: str
    target: str
    old_reload: str | None = None
    old_write: str | None = None


CASES = {
    "words": Case("alpha\nbeta\n", "beta\nbeta\nalpha\n", "beta\nalpha\nbeta\n", "beta\nalpha\nbeta\n"),
    "distinct": Case("a\nb\n", "b\nb\nc\n", "b\nc\nb\n", "b\nc\nb\n"),
    "chars": Case("ab\n", "bba\n", "bab\n"),
    "unicode": Case("café\n東京\n", "東京\n東京\ncafé\n", "東京\ncafé\n東京\n", "東京\ncafé\n東京\n"),
    "valid": Case("a\nb\n", "b\na\nb\n"),
    "swap": Case("a\nb\nb\na\n", "b\na\na\nb\n"),
}


def agent(exe, rust, case):
    def setup(root, helper, cfg):
        prepare(root, helper, cfg)
        (root / NOTES).write_text(case.initial)

    with terminal(exe, rust, setup=setup) as (root, view, send, _):
        calls = [request("read_file", path=NOTES), {**write(NOTES, case.target), "from_read": 0},
                 request("read_file", path=NOTES)]
        (root / "tool-calls.json").write_text(json.dumps(calls))
        send(" A")
        wait(view, "Agent prompt")
        send("local tools")
        send("Enter")
        wait(view, "Fixture answer 1.", "Worked for", "Ask a follow-up",
             absent=("agent working", "Thinking…", "Working…"))
        data = replies(root)
        assert len(data) == 3 and all(t["result"]["success"] for t in data)
        before, report, after = [t["result"]["contentItems"][0]["text"] for t in data]
        assert before["content"] == case.initial
        assert report["ok"] and report["applied"] and report["saved"]
        # The unopened file has a content fingerprint. The accepted
        # write and following read both refer to a live buffer revision.
        assert after["revision"] == report["revision"] and after["revision"] != before["revision"]
        stored = (root / NOTES).read_bytes()
        assert after["content"].encode() == stored
        if stored != case.target.encode():
            assert rust and case.old_write and stored == case.old_write.encode(), stored
        return stored


WATCH = """
local red = require("red")
local count = 0
red.on("file:reloaded", function(ctx)
    count = count + 1
    ctx.storage.set("reloads", count)
end)
"""


def reload(exe, rust, case, root):
    options = ["editing_model=helix", "key_hints.enabled=false", "formatting.on_save=false"]
    frames, saved = [], []
    script = root / "observe.lua"
    config = "[plugins]\nobserve=" + json.dumps(str(script))

    def prepare_home(home, env):
        file_options("txt", config)["prepare"](home, env)
        script.write_text(WATCH)

    with first_launch(exe, rust, home=root, options=options, name="example.txt", content=case.initial,
                      prepare=prepare_home, expect_welcome=False) as (ed, cfg):
        path = root / "example.txt"

        def visible(text):
            rows = text.splitlines()
            return all(ed.lines.get(i, "").split(maxsplit=1) == [str(i), s]
                       for i, s in enumerate(rows, 1)) and not ed.lines.get(len(rows) + 1, "").strip()

        ed.wait(lambda: "NOR" in ed.screen and visible(case.initial))
        frames.append(saved_grid(ed, path))
        path.write_bytes(case.target.encode())
        ed.wait(lambda: visible(case.target) or (rust and case.old_reload and visible(case.old_reload)))
        settle(ed, .15)
        assert path.read_bytes() == case.target.encode() and "[+]" not in ed.screen
        observed = case.target if visible(case.target) else case.old_reload
        assert observed is not None and (rust or observed == case.target) and visible(observed)
        frames.append(saved_grid(ed, path))
        def save(text):
            before, number = path.read_bytes(), ed.frames
            ed.send(":w!\r", frame=False)
            if before != text.encode():
                ed.wait_for_write(path, after=number, previous=before)
            ed.saved(path)
            assert path.read_bytes() == text.encode()
            saved.append(path.read_bytes())

        save(observed)
        frames.append(saved_grid(ed, path))
        ed.send("u", frame=False)
        # The older host sometimes processed the same external change
        # twice. Only accept the exact misplaced text followed by the
        # real original, and require both reload notifications below.
        may_repeat = rust and observed == case.target and case.old_reload is not None
        ed.wait(lambda: "[+]" in ed.screen and
                (visible(case.initial) or (may_repeat and visible(case.old_reload))))
        twice = not visible(case.initial)
        if twice:
            assert may_repeat and visible(case.old_reload)
            save(case.old_reload)
            ed.send("u", frame=False)
            ed.wait(lambda: visible(case.initial) and "[+]" in ed.screen)
        frames.append(saved_grid(ed, path))
        save(case.initial)
        frames.append(saved_grid(ed, path))
        if case.initial == "ab\n":
            # The old character-level change also moved the undo target.
            shifted = observed != case.target or twice
            for frame in frames[-2:]:
                assert frame[0][-2].endswith(" 1:2" if shifted else " 1:1")
            for key, wanted in (("d", b"a\n" if shifted else b"b\n"), ("u", b"ab\n")):
                ed.send(key, frame=False)
                ed.wait(lambda: "[+]" in ed.screen)
                old, number = path.read_bytes(), ed.frames
                ed.send(":w!\r", frame=False)
                ed.wait_for_write(path, after=number, previous=old)
                ed.saved(path)
                assert path.read_bytes() == wanted
        receipt = cfg / "preferences.json" if rust else root / "state/red-k1/plugin-observe.reloads.json"
        data = json.loads(receipt.read_bytes())
        count = data["plugin_storage"]["observe:reloads"] if rust else data
        assert count == 1 + twice, (case, count, saved)
    return frames, saved


def compare(red, names, strict):
    direct = controls = files = reloads = extra = 0
    for name in names:
        case = CASES[name]
        files += agent(red, True, case) != agent(BINARY, False, case)
        with tempfile.TemporaryDirectory(prefix="rk-order-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "work"
            old, old_bytes = reload(red, True, case, root)
            root.rename(root.with_name("red"))
            new, new_bytes = reload(BINARY, False, case, root)
        if old_bytes != new_bytes:
            reloads += 1
        extra += len(old_bytes) - len(new_bytes)
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            if diff := difference(a, b):
                allowed = (1, 2, 3, 4) if name == "chars" else (1, 2)
                assert old_bytes != new_bytes and i in allowed, (name, i, diff)
                controls += 1
            else:
                direct += 1
    print(f"{len(names)} Agent writes and Helix reloads each, {direct} direct grids and {controls} "
          f"separate checks, {files} different Agent files and {reloads} different reloads, "
          f"{extra} extra reference reloads verified by event and save.")
    if strict and (files or reloads):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.names or CASES, args.strict)
