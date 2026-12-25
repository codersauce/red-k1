"""Exercise automatic Git discovery using only temporary directories and a recorder."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from welcome import BINARY, Editor, OFFLINE

LOCAL = ("checkout", "linked", "relative", "relative-common", "local-common", "inside-bare", "bare")
BLOCKED = ("share", "share-common", "parent", "malformed", "invalid-common", "oversize")
CASES = LOCAL + BLOCKED
BRANCH = "fixture-branch"

# The only executable on PATH logs calls without starting Git or reading its arguments as paths.
RECORDER = r"""#!/bin/sh
printf '%s\n' "$*" >> "$0.calls"
case " $* " in
    *" status "*) printf '?? demo.txt\n' ;;
    *" ls-files "*) printf 'demo.txt\000' ;;
esac
"""


def project(root, case):
    work = root / "project"
    work.mkdir()
    source = work / "demo.txt"
    source.write_bytes(b"abc\n")
    (root / "git").write_text(RECORDER)
    (root / "git").chmod(0o700)
    marker = work / ".git"
    repo = marker if case == "checkout" else root / "local"
    repo.mkdir()
    common = root / "store"
    common.mkdir()
    if case != "checkout":
        target = "../local" if case.startswith("relative") else str(repo)
        if case == "share":
            # A share spelling on Windows, still our own temporary folder on Unix.
            target = "/" + target
        marker.write_text("gitdir: " + target + "\n")
    (repo / "HEAD").write_text(f"ref: refs/heads/{BRANCH}\n")
    if case == "parent":
        (root / ".git").write_text(f"gitdir: /{common}\n")
    if case == "inside-bare":
        (root / "HEAD").write_text("ref: refs/heads/main\n")
        (root / "objects").mkdir()
    if case == "bare":
        work = work / "child"
        work.mkdir()
        (work / "HEAD").write_text("ref: refs/heads/nested\n")
        (work / "objects").mkdir()
        (work / source.name).write_bytes(source.read_bytes())
    if case.endswith("-common"):
        target = {"relative-common": b"../store", "invalid-common": b"\xff",
                  "share-common": f"/{common}".encode(), "local-common": str(common).encode()}
        (repo / "commondir").write_bytes(target[case] + b"\n")
    if case == "malformed":
        marker.write_bytes(b"gitdir: ../local\x00ignored\n")
    if case == "oversize":
        marker.write_bytes(b"gitdir: ../local\n" + b" " * 8192)
    return work


def run(exe, reference, case):
    with tempfile.TemporaryDirectory(prefix="rk-local-", dir="/tmp") as tmp:
        root = Path(tmp).resolve()
        work = project(root, case)
        trace = root / "git.calls"
        cfg = root / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        (cfg / "config.toml").touch()
        flags = [*OFFLINE, 'statusline.left=["mode","git_branch","git_changes","filename"]',
                 'statusline.right=["position"]', "statusline.icons.style=none"]
        env = dict(PATH=str(root), XDG_CONFIG_HOME=str(cfg.parent), XDG_CACHE_HOME=str(root / "cache"),
                   XDG_STATE_HOME=str(root / "state"), GIT_CONFIG_NOSYSTEM="1")
        args = [*[s for flag in flags for s in ("-c", flag)], "demo.txt"]
        ed = Editor(work, args, env, fresh=True, binary=exe)
        try:
            ed.wait(lambda: "NORMAL" in ed.screen and "demo.txt" in ed.screen and "WELCOME TO RED" not in ed.screen)
            if case in LOCAL:
                ed.wait(trace.exists)
            ed.pump_for(.3)
            row = ed.lines.get(ed.rows - 1, "")
            ed.quit()
        finally:
            ed.close()
        assert (work / "demo.txt").read_bytes() == b"abc\n"
        calls = trace.read_text().splitlines() if trace.exists() else []
        # The status line starts at the checkout, even for a file below
        # a bare-looking child. Direct launches in that child differ.
        for line in calls:
            assert f"-C {root / 'project'} " in line and " status --porcelain=v1" in line, (case, line)
        return BRANCH in row, bool(calls)


def compare(red, names):
    shared = guarded = 0
    for name in names:
        if name in LOCAL:
            assert run(red, True, name) == (True, True), name
            shared += 1
        else:
            guarded += 1
        observed = run(BINARY, False, name)
        expected = (name not in ("share", "malformed", "oversize"), name in LOCAL)
        assert observed == expected, (name, observed, expected)
    print(f"{shared} local branch and status checks, {guarded} separate Git access checks passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
