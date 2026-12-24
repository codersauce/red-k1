"""Drive the configured Vim keys through buffer switches, pickers and Explore."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_sign_colors import SignChecks
from explore import SOURCE
from git_dashboard import settle
from helix_routes import ESC, git_route, keys
from lua_host import frame
from terminal_views import difference, send_step
from vim_bindings import DEFAULTS
from welcome import BINARY, first_launch

CASES = {
    "submit": (" cc", {"PluginCommand": "GitSubmitMessage"}, None),
    "cancel": (" cq", {"PluginCommand": "GitCancelMessage"}, None),
    "reset": (" hr", {"PluginCommand": "GitHunkReset"}, None),
    "visual-reset": (" hr", {"PluginCommand": "GitHunkReset"}, None),
    "visual-stage": (" hs", {"PluginCommand": "GitHunkStage"}, None),
    "visual-unstage": (" hu", {"PluginCommand": "GitHunkUnstage"}, None),
    "alternate": ("  ", "AlternateBuffer", "struct Entry"),
    "next": (" n", "NextBuffer", "fn second"),
    "previous": (" p", "PreviousBuffer", "fn third"),
    "messages": (" m", "OpenMessages", "Messages · all"),
    "statusline": (" s", "OpenStatuslineManager", "Statusline Layout"),
    "packs": (" P", "ListPlugins", "Language packs"),
    "files": (("Ctrl-p",), "FilePicker", "Find Files"),
    "palette": (("Alt-x",), "CommandPalette", "╭ Commands"),
    "shifted": (("Ctrl-Shift-p",), "CommandPalette", "╭ Commands"),
    "toggle": (" E", {"ExploreCommand": "toggle"}, "Code explore on."),
    "follow": (" e*", {"ExploreCommand": "follow"}, "Following helper (2)"),
    "refresh": (" er", {"ExploreCommand": "refresh"}, "Re-read this file."),
    "swap-m": (" m", "OpenStatuslineManager", "Statusline Layout"),
    "swap-s": (" s", "OpenMessages", "Messages · all"),
}
FILES = {"main.rs": SOURCE, "second.rs": "fn second() {}\n", "third.rs": "fn third() {}\n"}


def run(exe, reference, root, case):
    def prepare(home, env):
        for name, contents in FILES.items():
            if name != "main.rs":
                (home / "project" / name).write_text(contents)

    parts, action, marker = CASES[case]
    visual = case.startswith("visual-")
    buffers = case in ("alternate", "next", "previous")
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    if case.startswith("swap-"):
        options.append(f'keys.normal." ".{parts[-1]}="{action}"')
    else:
        configured = DEFAULTS["visual" if visual else "normal"]
        for key in parts:
            configured = configured[key]
        assert configured == action, (case, configured)
    if marker is None:
        return git_route(exe, reference, root, parts, model="vim", visual=visual)
    views = []
    with first_launch(exe, reference, home=root, name="project/main.rs", workspace="project",
                      content=SOURCE, prepare=prepare, startup_args=list(FILES) if buffers else None,
                      options=options, extra_env={"RED_PLUGIN_CATALOG_URL": "file:///invalid-catalog"}) as (ed, _):
        send_step(ed, "q")
        ed.sees("NORMAL")
        if case in ("follow", "refresh"):
            send_step(ed, " E")
            ed.sees("Code explore on.")
            send_step(ed, "7j15l")
            ed.sees("8:16")
        if case == "alternate":
            send_step(ed, " n")
            ed.sees("fn second")
        settle(ed, .16)
        views.append(frame(ed))

        send_step(ed, "".join(map(keys, parts)))
        ed.sees(marker)
        if case == "files":
            ed.sees("│struct Entry")
        if case == "packs":
            ed.sees("Retry official catalog")
        settle(ed, .20)
        views.append(frame(ed))
        assert views[0] != views[1], case
        if not buffers and not isinstance(action, dict):
            send_step(ed, ESC)
            ed.wait(lambda: marker not in ed.screen and "NORMAL" in ed.screen)
            settle(ed, .14)
            views.append(frame(ed))
    assert {p.name: p.read_bytes() for p in (root / "project").iterdir()} == {k: v.encode() for k, v in FILES.items()}
    return views


def compare(red, cases, strict=False):
    marks = SignChecks(strict)
    screens = 0
    for case in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-vim-route-") as temp:
            root = Path(temp).resolve() / "home"
            expected = run(red, True, root, case)
            root.rename(root.with_name("reference"))
            actual = run(BINARY, False, root, case)
            for index, (left, right) in enumerate(zip(expected, actual, strict=True)):
                if CASES[case][2] is None:
                    cleared = {2: ("┃", " ")} if (case, index) == ("submit", 1) else None
                    diff = marks.check(left, right, moves=cleared)
                else:
                    diff = difference(left, right)
                assert not diff, (case, index, diff)
                screens += 1
    marks.report()
    print(f"{len(cases)} Vim routes, {screens} styled screens, working files preserved.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="fail on all raw differences")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
