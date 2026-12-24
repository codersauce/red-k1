"""Compare tmux file detection, source colors, continued lines and picker previews."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, resize_grid, saved_grid, styled_cells
from welcome import BINARY, first_launch

FIXTURE = (Path(__file__).resolve().parents[1] / "fixtures/tmux/tmux.conf").read_text()
CONTINUED = 'set -g status-left "first \\\n' + 'set-option \\\n' * 52 + 'end"\n'
COLORS = "".join(" ".join(f"colour{i}" for i in range(start, start + 16)) + "\n"
                 for start in range(0, 256, 16))
WORDS = (Path(__file__).resolve().parents[2] / "runtime/tmux-keywords.txt").read_text()
EDGE = """\\n \\012 \\u20ac \\U0001f30a \\uZZZZ \\\\ \\t \\e \\f \\$
set -gu @key on # TODO-item FIXME! NOTED XXX todo
name=foo\\ bar;set -g $ok ${bad} ${bad-name} $3 $λ $ $
set-option -a status-left "#S #W #I #F ## #H #(echo foo) #{?foo,#{bar},yes}"
'no $expand' "quote \\" $name ${NAME} #T" # end
  SSH_AUTH_SOCK=/tmp/name set-option -g mouse off
%hidden NAME=1
%if #{pane_title}
%elif x
%else
%endif
set-optionX C- M- ^ λ雪 🌊-M-? M-C-x
colour16 color196 colour255 colour00 color+3 color-1 color256
"""
SAVE = ":w!\r"
OPEN = "\x10"
ESC = "\x1b"
NORMAL = ["", "G", "gg", ":syntax tmux\r", ":syntax off\r", ":syntax auto\r"]
CASES = {
    "dotfile": (".tmux.conf", FIXTURE, NORMAL),
    "default": ("tmux.conf", FIXTURE, NORMAL),
    "pattern": ("tmuxfile.conf", FIXTURE, NORMAL),
    "named": ("sample.txt", FIXTURE, NORMAL),
    "choose": ("sample.txt", FIXTURE, [":syntax\r", "tmux", "\r", ":ft\r", ESC, ":syntax auto\r"]),
    "complete": ("sample.txt", FIXTURE, [":syntax t", "\t", "\t", ESC, ":syntax tmu\t", "\r"]),
    "query": ("tmux.conf", FIXTURE, [":ft\r", "tmux", "\r", ":syntax off\r", ":ft\r", ESC]),
    "movement": ("tmux.conf", FIXTURE, ["3j", "w", "2w", "viw", ESC, "G", "gg"]),
    "crlf": ("tmux.conf", FIXTURE.replace("\n", "\r\n"), NORMAL),
    "edge": ("tmux.conf", EDGE, ["", "j3w", "G", "gg", "3j$"]),
    "palette": ("tmux.conf", COLORS, [(174, 30), "G$", "gg", "jwv15l", ESC]),
    "all-words": ("tmux.conf", WORDS, [(153, 34), "30G", "55G", "G", "gg"]),
    "no-final-lf": ("tmux.conf", "set-option -g @key yes\nset -g mouse on", ["", "G", "gg"]),
    "helix": ("tmux.conf", EDGE, ["", "jwj", "vllll", ESC]),
    "scroll": ("tmux.conf", CONTINUED, ["40G", "G", "gg", "40G", (67, 12), "3j", "gg"]),
    "comment": ("tmux.conf", "# continued \\\n" + CONTINUED.split("\n", 1)[1], ["", "40G", "gg", "G"]),
    "edit": ("tmux.conf", CONTINUED, ["40G", 'I"' + ESC, "42G", SAVE, "u", SAVE, "42G"]),
    "split": ("tmux.conf", CONTINUED, ["40G", "\x17v", "gg", "\x17w", "42G", "\x17o"]),
    "preview": ("demo.txt", "untouched\n", [(150, 30), OPEN, "tmux.conf:40", "\x1b[<65;116;12M", ESC]),
}
for key in ("dotfile", "edge", "palette", "scroll", "edit", "preview"):
    CASES[key + "-light"] = CASES[key]


def run(binary, reference, home, case):
    name, text, steps = CASES[case]
    preview = case.startswith("preview")
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    if case.endswith("-light"):
        options.append("theme=red-light.json")
    if case == "helix":
        options.append("editing_model=helix")

    def prepare(folder, _env):
        if preview:
            (folder / "work/tmux.conf").write_text(CONTINUED)

    frames, writes = [], []
    path = home / "work" / name
    with first_launch(binary, reference, home=home, workspace="work", name="work/" + name,
                      content=text, options=options, prepare=prepare) as (ed, _):
        ed.send("q")
        ed.wait(lambda: "Take the guided tour" not in ed.screen)
        for step in steps:
            before = ed.frames
            if isinstance(step, tuple):
                resize_grid(ed, *step)
            elif step:
                ed.send(step, frame=False)
            if step == SAVE:
                ed.wait_for_write(path, after=before, previous=writes[-1] if writes else text.encode())
                ed.saved(path)
                writes.append(path.read_bytes())
            if step == OPEN:
                ed.sees("tmux.conf")
            if step == "tmux.conf:40":
                ed.sees("set-option")
            settle(ed, 0.2)
            frames.append(saved_grid(ed, path) if step == SAVE else (*grid(ed), styled_cells(ed)))
        if SAVE in steps:
            lines = text.splitlines(keepends=True)
            lines[39] = '"' + lines[39]
            assert writes == ["".join(lines).encode(), text.encode()], (case, writes)
        if preview:
            assert (home / "work/tmux.conf").read_text() == CONTINUED
    return frames, writes


def compare(red, cases):
    total = failed = saves = 0
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-mux-") as tmp:
            home = Path(tmp).resolve() / "editor"
            expected, original = run(red, True, home, name)
            home.rename(home.with_name("reference"))
            actual, files = run(BINARY, False, home, name)
            assert files == original, name
            saves += len(files)
            for step, left, right in zip(CASES[name][2], expected, actual, strict=True):
                total += 1
                if diff := difference(left, right):
                    failed += 1
                    print(name, repr(step), diff, flush=True)
    print(f"{total - failed}/{total} tmux grids, {saves} exact saves across {len(cases)} histories.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
