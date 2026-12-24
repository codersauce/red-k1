"""Measure time to the first Git sign and check the real background commands."""

import argparse
from contextlib import contextmanager
import json
import re
from pathlib import Path
import shlex
import shutil
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import BASE, SOURCE, first_sign, git, prepare
from git_sign_colors import SignChecks
from lua_host import frame
from terminal_test import FRAME, POSITION, SGR
from terminal_views import tmux_rows
from welcome import BINARY, Editor, OFFLINE, first_launch

CASES = {"direct": True, "attached": True, "explicit": True, "disabled": False}
OPTIONS = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]


def project(root, env):
    prepare(root, env, "one")
    assert not git(root, env, "remote")
    # Keep writes outside the watched Git directory.
    folder = root / "config"
    folder.mkdir(exist_ok=True)
    original = shlex.quote(shutil.which("git", path=env["PATH"]))
    wrapper = folder / "git"
    wrapper.write_text("""#!/bin/sh
case " $* " in
    *" rev-parse --show-toplevel "*) task=root ;;
    *" rev-parse --git-dir "*) task=directory ;;
    *" status --porcelain="*) task=status ;;
    *" diff --cached "*) task=staged ;;
    *" diff "*) task=worktree ;;
    *) task=other ;;
esac
echo "$task" >> "$HOME/config/git-calls"
exec """ + original + ' "$@"\n')
    wrapper.chmod(0o700)
    env["PATH"] = f"{folder}:{env['PATH']}"


@contextmanager
def direct(exe, reference, root):
    root.mkdir()
    env = {"HOME": str(root), "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
           "RED_PLUGIN_CATALOG_URL": "file:///invalid"}
    for key in ("config", "data", "state", "cache"):
        env[f"XDG_{key.upper()}_HOME"] = str(root / key)
    folder = root / ("config/red" if reference else "config/red-k1")
    folder.mkdir(parents=True)
    (folder / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"0.17.0"}\n')
    project(root, env)
    args = []
    for option in (*OFFLINE, *OPTIONS):
        if option.startswith("disabled_plugins="):
            plugins = json.loads(option.split("=", 1)[1])
            option = "disabled_plugins=" + json.dumps([p for p in plugins if p != "git"])
        args.extend(("-c", option))
    ed = Editor(root, [*args, "sample.rs"], env, fresh=True, binary=exe)
    try:
        yield ed, folder
        ed.quit()
    finally:
        ed.close()


def direct_sign(ed):
    # The native Rust renderer repaints only the changed cell. Reconstruct
    # these three ASCII rows from the positioned writes, including CSI K.
    rows = [[" "] * ed.cols for _ in range(3)]
    assert len(ed.raw) < 131072, "Initial writes fell outside the capture"
    for chunk in ed.raw.split(FRAME)[:-1]:
        positions = list(POSITION.finditer(chunk))
        for i, pos in enumerate(positions):
            y, x = map(int, pos.groups())
            if not 1 <= y <= 3:
                continue
            end = positions[i + 1].start() if i + 1 < len(positions) else len(chunk)
            data = chunk[pos.end():end].removeprefix(b"\x1b[2K")
            body = re.split(rb"\x1b(?!\[[0-9;]*m)", data, maxsplit=1)[0]
            text = SGR.sub(b"", body).decode("ascii")
            row = rows[y - 1]
            row[x - 1:x - 1 + len(text)] = text
            if data[len(body):].startswith(b"\x1b[K"):
                row[x - 1 + len(text):] = " " * (ed.cols - x + 1 - len(text))
    lines = tuple("".join(row).rstrip() for row in rows)
    assert lines == ("  1 fn main() {", "~ 2     fresh();", "  3 }"), lines
    # Decode separate SGR changes as well as a single compound sequence.
    body = ed.ansi_rows[2].removeprefix(b"\x1b[2K").split(b"~", 1)[0]
    glyph, [style] = next(tmux_rows(body.decode() + "~"))
    ink = dict(style)
    assert glyph == "~" and set(ink) == {38, 48}, (glyph, style)
    fg, bg = (b";".join(str(n).encode() for n in ink[k]) for k in (38, 48))
    return lines, ed.cursor, ed.native_cursor, [(2, 0, glyph, b"", fg, bg)]


def trial(exe, reference, root, name, second):
    enabled = CASES[name]
    scope = direct(exe, reference, root) if name == "direct" else first_launch(
        exe, reference, home=root, name="sample.rs", content=SOURCE, options=OPTIONS,
        enable_plugins=("git",) if enabled else (), prepare=project,
    )
    trace = root / "config/git-calls"

    def calls():
        return trace.read_text().splitlines() if trace.exists() else []

    with scope as (ed, _):
        if name != "direct":
            ed.send("q", frame=False)
        ed.wait(lambda: "fresh();" in ed.screen and "NORMAL" in ed.screen, timeout=12)
        visible = time.monotonic()
        delay = None
        if enabled:
            first_sign(ed)
            delay = time.monotonic() - visible
        # Wait past the original idle deadline to catch a duplicate status scan.
        ed.pump_for(max(0, 6.1 - (time.monotonic() - visible)))
        first = calls()
        shot = direct_sign(ed) if name == "direct" else frame(ed)
        if enabled:
            assert sorted(first) == ["directory", "root", "staged", "status", "worktree"], (name, first)
            assert ed.lines[2].startswith("~")
        else:
            assert not first and ed.lines[2].startswith(" "), (name, first)
        follow = None
        if name == "explicit":
            ed.send(":GitRefresh\r", frame=False)
            ed.wait(lambda: calls().count("staged") >= 2 and calls().count("worktree") >= 2)
            assert calls().count("status") == 2
        elif enabled and second:
            ed.wait(lambda: calls().count("status") >= 2, timeout=10)
            follow = time.monotonic() - visible
        assert (root / "sample.rs").read_text() == SOURCE
        assert git(root, ed.env, "show", ":sample.rs") == BASE.encode()
        return shot, first, delay, follow


def compare(red, cases, strict, second):
    marks = SignChecks(strict)
    for name in cases:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-git-init-") as tmp:
            root = Path(tmp).resolve() / "trial"
            a, calls, delay, later = trial(red, True, root, name, second)
            root.rename(root.with_name("old"))
            b, other, actual, follow = trial(BINARY, False, root, name, second)
            assert sorted(calls) == sorted(other)
            assert not (diff := marks.check(a, b)), (name, diff)
            if delay is not None:
                print(f"{name} from visible text to Git sign, Rust {delay:.3f}s, K1 {actual:.3f}s")
            if later is not None:
                print(f"{name} second poll, Rust {later:.3f}s, K1 {follow:.3f}s")
    marks.report()
    print(f"Git startup histories checked: {len(cases)}. Verified calls, displayed cells, files and index.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--second", action="store_true")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict, args.second)
