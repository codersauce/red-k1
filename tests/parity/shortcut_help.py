"""Compare F1, help topics, focus, navigation and invocation in both editors."""

import argparse
import json
from pathlib import Path
import sys
import tempfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

ESC, HELP, PAGE = "\x1b", "\x1bOP", "\x1b[6~"
FILTER = ["/composer", " insert", ESC, "/completions", "\r", "\r", ESC, "/picker", ESC,
          "/text panel", " scrollback", ESC, "/find in files", ESC, "/prompt", ESC]
CASES = {
    "page-keys": ("", 87, 23, ["\x04", "\x15", "\x1b[F", "\x1b[H", "reset", "\x15", ESC, HELP]),
    "wrapped-click": ("", 46, 19, ["\t", PAGE, "\x1b[<0;8;10M\x1b[<0;8;10m", "\x1b[<65;8;11M", HELP]),
    "no-matches": ("", 65, 21, ["/abcdefnonexistent", "\r", ESC, HELP]),
    "normal": ("", 120, 31, ["\t", *([PAGE] * 22), "\t", PAGE, HELP]),
    "search": ("", 108, 34, ["\t", *FILTER, HELP]),
    "insert": ("i", 101, 33, ["\t", "/insert", ESC, "\t", HELP, ESC]),
    "visual": ("v", 81, 25, ["\t", "/visual", ESC, "\t", HELP, ESC]),
    "picker": (":ProjectSearch\r", 124, 34, ["\t", *FILTER, "\t", HELP, ESC]),
    "narrow": ("", 65, 21, ["\t", PAGE, PAGE, "/command", ESC, "\t", HELP]),
    "picker-pages": (":ProjectSearch\r", 129, 35, ["\t", *([PAGE] * 23), HELP, ESC]),
}


F6 = ESC + "[17~"
TOPICS = {
    "bare": [":help\r", ESC, ":h\r", ESC, ":keys\r", ESC, ":keyboard-shortcuts\r", HELP],
    "trimmed": [":h   close window  \r", "q"],
    "window": [":help close window\r", "\t", "\t", ESC, ESC],
    "wide": [":h split\r", "j", "k", PAGE, "q"],
    "miss": [":help zzzz\r", "\x7f", "\x15", "undo", "\r", "q"],
    "miss-q": [":h no-such-key\r", "q", ESC, ESC],
    "case": [":help WiNDoW CloSe\r", ESC, ESC],
    "spaces": [":help close   window\r", "/", "\x7f", ESC, ESC],
    "paste": [":h no-such-key\r", "\x15", ESC + "[200~close\n window" + ESC + "[201~", ESC, ESC],
    "helix": [":h select\r", "\t", "\t", "q"],
    "helix-sample": [HELP + "/sample", "\t", "\t", HELP],
    "helix-explore": [":h dim all\r", "\t", "\t", "q"],
    "narrow": [":help change\r", "j", "j", "q"],
    "blank": [":help    \r", "\t", ESC],
    "run": [":h close window\r", "\r", "\t", "\r"],
    "mapped": [F6, "q"],
    "mapped-empty": [F6, "j", "q"],
    "mapped-miss": [F6, "q", ESC, ESC],
    "mapped-insert": [F6, "q", ESC],
}
TOPIC_BINDINGS = {
    "mapped": ("normal", "close window"),
    "mapped-empty": ("normal", ""),
    "mapped-miss": ("normal", "xyzzy"),
    "mapped-insert": ("insert", "undo"),
}
for name, steps in TOPICS.items():
    launch = {"run": ":vs\r", "mapped-insert": "i"}.get(name, "")
    cols, rows = (47, 18) if name == "narrow" else (100, 24)
    CASES["topic-" + name] = launch, cols, rows, steps


def helix_profile():
    # For the second Rust run, give the shortcut browser the editor's
    # native Helix bindings. Empty action lists mask inherited Vim keys.
    runtime = Path(__file__).resolve().parents[2] / "runtime"
    native = json.loads((runtime / "key-contexts.json").read_bytes())["felix"]
    native["normal"][" "]["w"] = native["normal"]["Ctrl-w"]
    # F1 is reserved by the editor even outside the Helix table.
    native["normal"]["F1"] = "KeyboardShortcuts"
    defaults = tomllib.loads((runtime / "default_config.toml").read_text())["keys"]
    actions = json.loads((runtime / "actions.json").read_bytes())["actions"]

    def group(item):
        return isinstance(item, dict) and not (len(item) == 1 and next(iter(item)) in actions)

    def value(item):
        if isinstance(item, dict):
            return "{" + ",".join(f"{json.dumps(k)}={value(v)}" for k, v in item.items()) + "}"
        return json.dumps(item)

    def bindings(prefix, old, current):
        for key in sorted(set(old) | set(current)):
            path = prefix + "." + json.dumps(key)
            prior = old.get(key, {})
            new = current.get(key, {} if prefix == "keys" else [])
            if group(new):
                yield from bindings(path, prior if group(prior) else {}, new)
            else:
                yield f"{path} = {value(new)}\n"

    return "".join(bindings("keys", defaults, native))


def run(binary, reference, home, case, *, host_profile=False):
    launch, cols, rows, steps = CASES[case]

    def prepare(root, env):
        cfg = root / ("config/red" if reference else "config/red-k1")
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text(helix_profile() if host_profile else "")

    frames = []
    topic = case.removeprefix("topic-")
    options = ["editing_model=helix"] if case.startswith("topic-helix") else []
    if topic in TOPIC_BINDINGS:
        mode, query = TOPIC_BINDINGS[topic]
        options.append(f"keys.{mode}.F6={{SearchKeyboardShortcuts='{query}'}}")
    with first_launch(binary, reference, home=home, expect_welcome=False, prepare=prepare,
                      options=options) as (ed, _):
        ed.sees("untouched")
        ed.resize(cols, rows)
        settle(ed, 0.15)
        if launch:
            ed.send(launch, frame=False)
            if launch == ":ProjectSearch\r":
                ed.sees("Find in Files")
            elif topic == "run":
                ed.wait(lambda: ed.lines.get(1, "").count("untouched") == 2)
            settle(ed, 0.1)
        for i, key in enumerate(steps if case.startswith("topic-") else [HELP, *steps]):
            ed.send(key, frame=False)
            if i == 0:
                ed.sees("Keyboard shortcuts")
            elif topic == "run" and i == 1:
                # The global catalog is for browsing. The same binding can
                # run only after switching back to the current context.
                assert "All Red keys" in ed.screen and "Enter run" not in ed.screen
            elif topic == "run" and i == 2:
                ed.sees("Enter run")
            elif topic == "run":
                ed.wait(lambda: "Keyboard shortcuts" not in ed.screen and
                        ed.lines.get(1, "").count("untouched") == 1)
            settle(ed, 0.085)
            frames.append((*grid(ed), styled_cells(ed)))
    return frames


def compare(red, cases, strict=False):
    total = corrected = failed = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-keys-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "project"
            before = run(red, True, home, case)
            home.rename(home.with_name("reference"))
            after = run(BINARY, False, home, case)
            expected = before
            if case.startswith("topic-helix") and not strict:
                home.rename(home.with_name("port"))
                expected = run(red, True, home, case, host_profile=True)
            for i, (raw, control, actual) in enumerate(zip(before, expected, after, strict=True)):
                total += 1
                if why := difference(control, actual):
                    failed += 1
                    print(f"{case} {i + 1} {why}")
                elif raw != actual:
                    corrected += 1
    print(f"{total-failed-corrected} direct matches, {corrected} Helix keymap controls, "
          f"{failed} differences in {total} styled help screens.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="compare only the unmodified shortcut list")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
