"""Check Visual Git commands and whole hunks against the exact index and working file in isolated, local repos."""

import argparse
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_sign_colors import SignChecks
from git_dashboard import ESC, git, settle
from lua_host import frame
from welcome import BINARY, first_launch

BASE = "start\none old\ntwo old\nthree old\nend\n"
ALL = BASE.replace("old", "NEW")
MIDDLE = BASE.replace("two old", "two NEW")
ENDS = ALL.replace("two NEW", "two old")
FIRST = BASE.replace("one old", "one NEW")
LAST = BASE.replace("three old", "three NEW")
SHORT = "start\nend\n"
ADDED = "start\nADDED_1\nADDED_2\nADDED_3\nend\n"
ONE = "start\nold\nend\n"
TWO = "start\nONE\nTWO\nend\n"
GAP = "".join(f"stable {i:02}\n" for i in range(10))
APART = "start\none old\n" + GAP + "three old\nend\n"
PAIR = APART.replace("old", "NEW")
OFFSET = "".join(f"extra {i:02}\n" for i in range(11)) + PAIR
UNSAVED = BASE.replace("two old", "two old UNSAVED")
EOF = "start\nold\nother"
EOF_CHANGE = "start\nNew\nnew end"
REJECTED = "Git rejected the selected patch"
NONE = "No Git changes in selected lines"
WHOLE = "Select the entire replacement"


@dataclass(frozen=True)
class Trial:
    base: str
    work: str
    keys: str
    action: str
    expected: str
    original: str
    staged: str | None = None
    warning: str = ""
    reference_warning: str = ""
    mode: bool = False
    replace: str = ""
    unsaved: bool = False
    cancel: str = ""

    def initial_index(self):
        return self.staged or (self.work if self.action == "u" else self.base)

    def added_rows(self, index):
        # Paired rows in a replacement are modifications. Only the excess
        # new rows are additions, even when both share Git's staged glyph.
        diff = SequenceMatcher(None, self.base.splitlines(), index.splitlines(), autojunk=False)
        return {row + 1 for _, a, b, c, d in diff.get_opcodes() for row in range(c + b - a, d)}


CASES = {}


def group(name, base, work, keys, staged, reversed_text, *, warning="", rust_stage=None, rust_reverse=None):
    for action in "sur":
        expected = staged if action == "s" else reversed_text
        reference = (rust_stage or work) if action == "s" else (rust_reverse or base)
        error = REJECTED if action != "s" and rust_reverse == work else ""
        CASES[f"{name}-{action}"] = Trial(base, work, keys, action, expected, reference,
                                           warning=warning, reference_warning=error)


for kind, keys in (("character", "2jv"), ("line", "2jV"), ("block", "2j\x16l")):
    group(kind, BASE, ALL, keys, MIDDLE, ENDS)
group("backward", BASE, ALL, "3jvk", ALL.replace("one NEW", "one old"), FIRST)
group("context", BASE, ENDS, "2jv", BASE, ENDS, warning=NONE)
group("separate", BASE, ENDS, "jv", FIRST, LAST, rust_stage=FIRST, rust_reverse=ENDS)
group("added", SHORT, ADDED, "2jv", "start\nADDED_2\nend\n", ADDED.replace("ADDED_2\n", ""))
group("uneven", ONE, TWO, "jv", ONE, TWO, warning=WHOLE)
group("complete", ONE, TWO, "jvj", TWO, ONE)
group("deleted", ONE, SHORT, "jv", ONE, SHORT, warning=NONE)
group("eof", EOF, EOF_CHANGE, "2jv", "start\nold\nnew end", "start\nNew\nother",
      rust_stage="start\nold\notherNew\nnew end", rust_reverse=EOF_CHANGE)
group("append", SHORT, SHORT + "new\nlast", "3jv", SHORT + "last", SHORT + "new\n")
group("crlf", BASE.replace("\n", "\r\n"), ALL.replace("\n", "\r\n"), "2jv",
      MIDDLE.replace("\n", "\r\n"), ENDS.replace("\n", "\r\n"))
CASES.update({
    "shifted-index": Trial(APART, OFFSET, "12jv", "u", PAIR.replace("one NEW", "one old"),
                           PAIR.replace("three NEW", "three old"), staged=PAIR),
    "overlap": Trial(BASE, ALL.replace("two NEW", "local only"), "2jv", "u", ALL, BASE,
                     staged=ALL, warning="Selection overlaps unstaged changes"),
    "executable-stage": Trial(BASE, FIRST, "jv", "s", FIRST, BASE, mode=True,
                              reference_warning="No Git hunk under cursor"),
    "executable-reset": Trial(BASE, FIRST, "jv", "r", BASE, BASE, mode=True),
    "external": Trial(BASE, FIRST, "jv", "r", "HEADER\n" + FIRST, "HEADER\n" + BASE,
                      replace="HEADER\n" + FIRST, warning="Select the lines again"),
    "dirty-stage": Trial(BASE, BASE, "2jv", "s", UNSAVED, UNSAVED, unsaved=True),
    "escape": Trial(BASE, ALL, "2jv", "r", ALL, ALL, cancel=ESC),
    "default": Trial(BASE, ALL, "2jv", "r", ALL, ALL, cancel="\r"),
})

# A whole-hunk command uses the cursor rather than a Visual range. Git
# reports the staged changes in index rows, before the local edits.
WHOLE = {
    "shift-first": Trial(APART, OFFSET, "12j", "u", PAIR.replace("one NEW", "one old"),
                         PAIR.replace("three NEW", "three old"), staged=PAIR),
    "shift-second": Trial(APART, OFFSET, "23j", "u", PAIR.replace("three NEW", "three old"), PAIR,
                          staged=PAIR, reference_warning="No Git hunk under cursor"),
    "removed-prefix": Trial(OFFSET.replace("NEW", "old"), PAIR, "12j", "u",
                            OFFSET.replace("three NEW", "three old"), OFFSET.replace("one NEW", "one old"),
                            staged=OFFSET),
    "overlap": Trial(BASE, ALL.replace("two NEW", "local only"), "2j", "u", ALL, BASE,
                     staged=ALL, warning="Selection overlaps unstaged changes"),
    "replacement": Trial(BASE, FIRST, "j", "r", "HEADER\n" + FIRST, "HEADER\n" + BASE,
                         replace="HEADER\n" + FIRST, warning="Select the lines again"),
    "mode-stage": Trial(BASE, FIRST, "j", "s", FIRST, BASE, mode=True,
                        reference_warning="No Git hunk under cursor"),
    "mode-reset": Trial(BASE, FIRST, "j", "r", BASE, BASE, mode=True),
    "mode-cancel": Trial(BASE, FIRST, "j", "r", FIRST, FIRST, mode=True, cancel=ESC),
    "context-stage": Trial(BASE, ENDS, "2j", "s", ENDS, ENDS),
    "context-reset": Trial(BASE, ENDS, "2j", "r", BASE, BASE),
    "reset": Trial(BASE, ALL, "2j", "r", BASE, BASE),
    "stage": Trial(BASE, ALL, "2j", "s", ALL, ALL),
    "unstage": Trial(BASE, ALL, "2j", "u", BASE, BASE),
}
CASES.update({"hunk-" + name: case for name, case in WHOLE.items()})
CASES.update({"helix-" + name: case for name, case in WHOLE.items()})


def run(exe, reference, home, case):
    cfg = CASES[case]
    helix = case.startswith("helix-")
    path = home / "range.txt"
    initial = cfg.initial_index()
    expected = cfg.original if reference else cfg.expected
    disk = expected if cfg.action == "r" else cfg.work
    index = initial if cfg.action == "r" else expected
    notice = cfg.reference_warning if reference else cfg.warning
    confirm = cfg.action == "r" and (not notice or notice == REJECTED or cfg.replace)
    mode = 0o755 if cfg.mode and not (reference and cfg.action == "r" and not cfg.cancel) else 0o644

    def setup(root, env):
        stamp = "2020-02-04T11:00:00+0000"
        env.update(GIT_AUTHOR_DATE=stamp, GIT_COMMITTER_DATE=stamp, GIT_CONFIG_NOSYSTEM="1")
        git(root, env, "init", "-qb", "main")
        git(root, env, "config", "core.filemode", "true")
        (root / ".git/info/exclude").write_text("/config/\n/state/\n/cache/\n/data/\n")
        path.write_bytes(cfg.base.encode())
        path.chmod(0o644)
        git(root, env, "add", path.name, "demo.txt")
        git(root, env, "commit", "-qm", "Base")
        path.write_bytes(initial.encode())
        git(root, env, "add", path.name)
        if cfg.mode:
            path.chmod(0o755)
        path.write_bytes(cfg.work.encode())
        assert not git(root, env, "remote")

    def read_index():
        return git(home, ed.env, "show", ":" + path.name)

    flags = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    if helix:
        flags.append("editing_model=helix")
    with first_launch(exe, reference, home=home, options=flags, enable_plugins=("git",), prepare=setup) as (ed, _):
        head = git(home, ed.env, "rev-parse", "HEAD")
        ed.send("q", frame=False)
        ed.sees(" NOR " if helix else "NORMAL")
        ed.send(":e range.txt\r", frame=False)
        ed.wait(lambda: "range.txt" in ed.lines.get(ed.rows - 1, "") and "main" in ed.screen)
        if cfg.unsaved:
            ed.send("2jA UNSAVED" + ESC, frame=False)
            ed.wait(lambda: "UNSAVED" in ed.screen and "NORMAL" in ed.screen)
            ed.send("gg", frame=False)
        if not cfg.unsaved:
            # Opening the document and publishing Git signs are different
            # frames. An unchanged line can sit between the affected ones.
            signs = ("+", "~", "_", "‾", "┃", "▁", "▔")
            ed.wait(lambda: any(ed.lines.get(row, "").startswith(signs)
                                for row in range(1, ed.rows - 1)), timeout=10)
        settle(ed, .12)
        ed.send(cfg.keys, frame=False)
        if helix or case.startswith("hunk-"):
            line = int(cfg.keys.removesuffix("j") or 1) + 1
            ed.wait(lambda: ed.lines.get(ed.rows - 1, "").endswith(f" {line}:1"))
        else:
            ed.sees("V-LINE" if "V" in cfg.keys else "V-BLOCK" if "\x16" in cfg.keys else "VISUAL")
        settle(ed, .14)
        before = frame(ed)
        assert path.read_bytes() == cfg.work.encode() and read_index() == initial.encode()
        ed.send((" z" if helix else " h") + cfg.action, frame=False)
        dialog = None
        if confirm:
            ed.sees("y Reset hunk")
            ed.sees("This cannot be undone by Red.")
            settle(ed, .18)
            dialog = frame(ed)
            assert path.read_bytes() == cfg.work.encode() and read_index() == initial.encode()
            if cfg.replace:
                path.write_bytes(cfg.replace.encode())
            ed.send(cfg.cancel or "y", frame=False)
            ed.wait(lambda: "y Reset hunk" not in ed.screen)
        if notice:
            ed.sees(notice)
        if index != initial:
            ed.wait(lambda: read_index() == index.encode())
        if disk != (cfg.replace or cfg.work):
            # Git can replace the path between a stat and an open. Read
            # once per poll and require the complete result by the deadline.
            def reset_saved():
                try:
                    return path.read_bytes() == disk.encode()
                except FileNotFoundError:
                    return False

            ed.wait(reset_saved)
            # A reset changes the worktree through Git. The editor polls
            # for that write separately. Check all rows after the reload.
            lines = disk.splitlines()
            ed.wait(lambda: all(ed.lines.get(i, "").endswith(f"{i} {line}")
                                for i, line in enumerate(lines, 1)))
        if not reference and cfg.action == "r" and disk == index == cfg.base and disk != cfg.work:
            ed.wait(lambda: not any(ed.lines.get(i, "").startswith(signs)
                                    for i in range(1, ed.rows - 1)), timeout=10)
        if case == "separate-s":
            # The index is ready before both diff jobs have painted.
            ed.wait(lambda: ed.lines.get(2, "").startswith("┃") and ed.lines.get(4, "").startswith("~"),
                    timeout=10)
        settle(ed, .32)
        actual = (path.read_bytes(), read_index(), path.stat().st_mode & 0o777)
        assert actual == (disk.encode(), index.encode(), mode), (case, actual)
        assert git(home, ed.env, "rev-parse", "HEAD") == head
        assert git(home, ed.env, "ls-files", "--stage", "range.txt").startswith(b"100644 ")
        assert "Reset hunk" not in ed.screen
        if cfg.unsaved:
            assert "UNSAVED" in ed.screen
        after = frame(ed)
        if cfg.unsaved:
            ed.send(ESC, frame=False)
            ed.sees("NORMAL")
        return before, dialog, after, actual


def compare(red, cases, strict):
    marks = SignChecks(strict)
    matched = corrected = decisions = 0
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="rk-lines-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "trial"
            before, prompt, after, old = run(red, True, root, case)
            root.rename(root.with_name("reference"))
            start, confirm, finish, new = run(BINARY, False, root, case)
            cfg = CASES[case]
            added = cfg.added_rows(cfg.initial_index())
            shifts = case.removeprefix("helix-").removeprefix("hunk-")
            moves = {}
            if shifts in ("shifted-index", "shift-first", "shift-second"):
                moves = {24: (" ", "┃")}
            elif shifts == "removed-prefix":
                moves = {2: (" ", "┃")}
            assert not (diff := marks.check(before, start, staged_additions=added, moves=moves)), (case, diff)
            matched += 1
            if confirm:
                assert prompt and not marks.check(prompt, confirm, staged_additions=added), case
                decisions += 1
            elif prompt:
                assert CASES[case].warning, case
            if old != new:
                assert not strict, (case, old, new)
                corrected += 1
            else:
                added = cfg.added_rows(new[1].decode())
                cleared = {
                    "complete-r": {2: ("~", " "), 3: ("+", " ")},
                    "context-reset": {2: ("~", " "), 4: ("~", " ")},
                    "reset": {row: ("~", " ") for row in (2, 3, 4)},
                }.get(shifts)
                assert not (diff := marks.check(after, finish, staged_additions=added, moves=cleared)), (case, diff)
                matched += 1
    marks.report()
    print(f"{len(cases)} Git selections, {matched} shared screens, {decisions} reset dialogs, "
          f"{corrected} independently checked results. File, mode, index and HEAD checked in both editors.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
