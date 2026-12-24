"""Compare each bundled Helix host binding in an isolated offline workspace."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_sign_colors import SignChecks
from git_commit import DRAFT, stage_commit
from git_dashboard import BASE, SOURCE, first_sign, git, prepare as prepare_git, settle, working_files
from helix_language import SERVER, requests
from inventory import bindings
from lua_host import frame
from sample_comments import notice, sample
from shortcut_help import helix_profile
from terminal_views import difference
from welcome import BINARY, first_launch

RUNTIME = Path(__file__).resolve().parents[2] / "runtime"
KEYS = json.loads((RUNTIME / "key-contexts.json").read_bytes())["felix"]
ACTIONS = json.loads((RUNTIME / "actions.json").read_bytes())["actions"]
CASES = {}
for mode, table in KEYS.items():
    for trail in bindings(table, ACTIONS):
        parts = json.loads(trail)
        label = "-".join("Space" if s == " " else s for s in parts)
        CASES[f"{mode}-{label}"] = mode, parts
assert len(CASES) == 109

ESC = "\x1b"
SPECIAL = {"Up": ESC + "[A", "Down": ESC + "[B", "Right": ESC + "[C", "Left": ESC + "[D",
           "Ctrl-h": ESC + "[104;5u", "Ctrl-Space": "\0", "Ctrl-Shift-p": ESC + "[112;6u"}
TEXT = "fn alpha() {\n    let item = 42;\n    beta();\n}\n" + "// note\n" * 30
SECOND = "fn beta() {}\n"


def keys(name):
    if name in SPECIAL:
        return SPECIAL[name]
    if name.startswith("Ctrl-"):
        return chr(ord(name[-1]) & 31)
    if name.startswith("Alt-"):
        return ESC + name[-1]
    assert len(name) == 1
    return name


def git_route(exe, reference, home, parts, *, model="helix", visual=False):
    # Only disposable repositories without a remote. Both editors get
    # the same base tree, author, timestamps and staged file.
    key = parts[-1]
    message = key in ("c", "q")

    def setup(folder, env):
        if message:
            stage_commit(folder, env)
        else:
            prepare_git(folder, env, "one")
            if key == "u":
                git(folder, env, "add", "sample.rs")
        assert not git(folder, env, "remote")

    opts = [f"editing_model={model}", "key_hints.enabled=false", "completion.auto_trigger=false"]
    with first_launch(exe, reference, home=home, prepare=setup, name="sample.rs", content=SOURCE,
                      options=opts, enable_plugins=("git",)) as (ed, _):
        ed.send("q", frame=False)
        ed.sees("NOR")
        ed.resize(126, 27)
        ed.wait(lambda: "topic/demo" in ed.lines.get(ed.rows - 1, "") and ed.rows == 27)
        old = git(home, ed.env, "rev-parse", "HEAD").strip()
        files = working_files(home)
        if message:
            for command, marker in zip(DRAFT, ("Staged", "Write message", "[Git Commit].gitcommit"), strict=True):
                ed.send(command, frame=False)
                ed.sees(marker)
            ed.send("iFixture subject" + ESC, frame=False)
            ed.wait(lambda: "Fixture subject" in ed.screen and " NOR" in ed.lines.get(ed.rows - 1, ""))
        else:
            first_sign(ed, "┃" if key == "u" else "~")
            ed.send("j", frame=False)
            ed.sees("2:1")
            if visual:
                ed.send("v2l", frame=False)
                ed.wait(lambda: "VISUAL" in ed.screen and "2:3" in ed.screen)
        settle(ed, .18)
        before = frame(ed)
        ed.send("".join(map(keys, parts)), frame=False)
        if message:
            ed.wait(lambda: "sample.rs" in ed.lines.get(ed.rows - 1, ""))
            if key == "c":
                ed.sees("Commit created successfully")
            if key == "q" or not reference:
                prefix = "┃ 2" if key == "q" else "  2"
                ed.wait(lambda: ed.lines.get(2, "").startswith(prefix + "     fresh();"))
        elif key == "r":
            ed.sees("Reset hunk")
        else:
            ed.wait(lambda: ed.lines.get(2, "").startswith("┃" if key == "s" else "~"))
        settle(ed, .27)
        after = frame(ed)
        if key == "r":
            ed.send(ESC, frame=False)
            ed.wait(lambda: "Reset hunk" not in ed.screen)
        head = git(home, ed.env, "rev-parse", "HEAD").strip()
        index = git(home, ed.env, "show", ":sample.rs")
        assert (head != old) == (key == "c")
        assert index == (SOURCE if message or key == "s" else BASE).encode()
        if key == "c":
            assert git(home, ed.env, "rev-parse", "HEAD~1").strip() == old
            assert git(home, ed.env, "log", "-1", "--format=%s") == b"Fixture subject\n"
        assert working_files(home) == files
        return before, after


def split(ed, parts):
    """Give directional motion and swaps a pane in the requested direction."""
    key = parts[-1]
    vertical = key in ("j", "k", "J", "K", "Ctrl-j", "Ctrl-k", "Up", "Down")
    ed.send((":split" if vertical else ":vsplit") + " second.rs\r", frame=False)
    ed.wait(lambda: "second.rs" in ed.lines.get(ed.rows - 1, "") and "beta()" in ed.screen)
    if key in ("j", "J", "Ctrl-j", "Down", "l", "L", "Ctrl-l", "Right"):
        ed.send("\x17" + ("k" if vertical else "h"), frame=False)
        ed.wait(lambda: "main.rs" in ed.lines.get(ed.rows - 1, ""))


LANGUAGE = {
    (" ", "k"): "textDocument/hover",
    ("Alt-k",): "textDocument/signatureHelp",
    ("Ctrl-x",): "textDocument/completion",
    ("Ctrl-Space",): "textDocument/completion",
}


def run(exe, reference, home, mode, parts, *, help_keys=False):
    if parts[:2] == [" ", "z"]:
        return git_route(exe, reference, home, parts)

    def prepare(root, env):
        (root / "project/second.rs").write_text(SECOND)
        if help_keys:
            assert reference
            cfg = root / "config/red"
            cfg.mkdir(parents=True)
            (cfg / "config.toml").write_text(helix_profile())

    folder = home / "project"
    opts = ["editing_model=helix", "key_hints.enabled=false", "formatting.provider=lsp",
            "formatting.on_save=false", "completion.auto_trigger=false"]
    path_key = parts in (["Ctrl-w", "f"], ["Ctrl-w", "F"])
    source = "second.rs\n" if path_key else TEXT
    method = LANGUAGE.get(tuple(parts))
    if method:
        opts.extend([
            "lsp.enabled=true", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
            f"lsp.servers.rust.args={json.dumps([str(SERVER), 'combined'])}", "completion.buffer_words=false",
        ])
    env = {"RED_PLUGIN_CATALOG_URL": "file:///invalid-catalog"}
    with first_launch(exe, reference, home=home, prepare=prepare, workspace="project", extra_env=env,
                      name="project/main.rs", content=source, options=opts, enable_plugins=("git",),
                      expect_welcome=not help_keys) as (ed, _):
        if not help_keys:
            ed.send("q", frame=False)
        ed.sees("NOR")
        if method:
            ed.wait((folder / "opened").exists)
            settle(ed, .12)
        if mode == "insert":
            ed.send("i", frame=False)
            ed.sees("INS")
        if parts == [" ", "X"]:
            ed.send(" V", frame=False)
            ed.sees("sample comment")
        if parts[0] == "Ctrl-w" and not path_key:
            split(ed, parts)
        if parts in (["Alt-y"], ["Ctrl-y"]):
            ed.send("26j", frame=False)
            ed.sees("27:1")
            ed.send("6k", frame=False)
            ed.sees("21:1")
        settle(ed, .15)
        before = frame(ed)
        ed.send("".join(map(keys, parts)), frame=False)
        if method:
            ed.wait(lambda: requests(folder))
        settle(ed, .32)
        after = frame(ed)
        for filename, text in (("main.rs", source), ("second.rs", SECOND)):
            assert (folder / filename).read_bytes() == text.encode()
        if method:
            actual = requests(folder)
            assert [m for m, _ in actual] == [method], actual
            params = actual[0][1]
            assert params["textDocument"]["uri"] == (folder / "main.rs").as_uri()
            assert params["position"] == {"line": 0, "character": 0}
            if method.endswith("completion"):
                assert params["context"] == {"triggerKind": 1}
            if method.endswith("signatureHelp"):
                assert params["context"] == {"triggerKind": 1, "isRetrigger": False}
        return before, after


GUARDED = {
    "normal-Alt-m": "AgentModel", "normal-Space-A": "Agent",
    "normal-Space-B-t": "AgentToggle", "normal-Space-B-n": "AgentNew",
    "normal-Space-B-s": "AgentSessions",
}


def check_notice(screen, expected):
    rows, _, _, cells = screen
    assert rows[-1] == expected, rows[-1]
    ink = [cell[3:] for cell in cells if cell[0] == len(rows)][:len(expected)]
    assert ink == [(b"", b"216;216;222", b"16;16;20")] * len(expected), ink[:2]


def check_guard(command, original, protected):
    # Each warning must leave the same source cells, focus and caret.
    message = f"! unknown plugin command `{command}`"
    assert original[0][-1] == message
    check_notice(protected, "Esc to resume · Agent unavailable")
    assert original[0][:-1] == protected[0][:-1] and original[1:3] == protected[1:3]
    assert [c for c in original[3] if c[0] < len(original[0])] == [
        c for c in protected[3] if c[0] < len(protected[0])
    ]


def check_sample(screen, reference):
    # The editors independently choose one of five comments. Check the
    # sample, its anchor and its controls instead of comparing random text.
    sample(screen[0])
    check_notice(screen, notice("line 1", "Space C" if reference else "Space V", "Space X"))
    source, = (line for line in screen[0] if "╰─› fn alpha()" in line)
    assert source.strip().startswith("1 ╰─›")
    assert screen[0][-2].startswith(" NOR 1/1 ") and screen[0][-2].endswith("1:1")


def check_explore_hint(original, current):
    hint = "Code explore on. Space e ? opens keyboard shortcuts. Double-click a name to follow it."
    check_notice(original, hint)
    check_notice(current, hint.replace("Space e ?", "Space o ?"))
    assert original[0][:-1] == current[0][:-1] and original[1:3] == current[1:3]
    row = len(original[0])
    column = hint.index("e ?")
    assert current[3] == [(y, x, "o" if (y, x) == (row, column) else ch, *style)
                          for y, x, ch, *style in original[3]]


def compare(red, names, strict):
    marks = SignChecks(strict)
    exact = guarded = samples = help_checks = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="hx-route-", dir="/tmp") as folder:
            home = Path(folder).resolve() / "trial"
            left = run(red, True, home, *CASES[name])
            home.rename(home.with_name("old"))
            right = run(BINARY, False, home, *CASES[name])
            # Sending a binding to an inert fixture is not a positive test.
            assert left[0] != left[1] and right[0] != right[1], (name, "no visible response")
            for i, (a, b) in enumerate(zip(left, right, strict=True)):
                if name in GUARDED and i == 1:
                    check_guard(GUARDED[name], a, b)
                    guarded += 1
                elif (name, i) in (("normal-Space-V", 1), ("normal-Space-X", 0)):
                    check_sample(a, True)
                    check_sample(b, False)
                    samples += 1
                elif (name, i) == ("normal-Space-o-e", 1):
                    check_explore_hint(a, b)
                    help_checks += 1
                elif (name, i) == ("normal-Space-o-?", 1):
                    home.rename(home.with_name("port"))
                    _, control = run(red, True, home, *CASES[name], help_keys=True)
                    assert b == control, difference(control, b)
                    help_checks += 1
                elif a != b and CASES[name][1][:2] == [" ", "z"]:
                    cleared = {2: ("┃", " ")} if (name, i) == ("normal-Space-z-c", 1) else None
                    if problem := marks.check(a, b, moves=cleared):
                        print(name, i, problem, flush=True)
                        failures += 1
                    continue
                elif a == b:
                    exact += 1
                    continue
                elif not strict:
                    print(name, i, difference(a, b), flush=True)
                    failures += 1
                if strict and a != b:
                    print(name, i, difference(a, b), flush=True)
                    failures += 1
    marks.report()
    print(f"{len(names)} Helix bindings, {exact} direct screens, {guarded} protected warnings, "
          f"{samples} sample cards, {help_checks} help controls, {failures} differences.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="fail on all raw differences")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
