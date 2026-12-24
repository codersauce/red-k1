"""Control Git status completion while two buffers edit, switch and redraw."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import rendered
from welcome import BINARY, Editor, OFFLINE

CASES = {
    "live": 0, "slow": 2.25, "over-five": 5.25, "same": 0,
    "different": 0, "refresh": 0, "error": 0, "off": 0, "exit": 0,
    "nested": 0, "split": 0,
}
FIRST = "+1 ~1 -1"
SECOND = "+2 ~0 -0"
STUB = r"""#!/bin/sh
d="$RED_STATUS_TRIAL"
case " $* " in
  *" status --porcelain=v1 --untracked-files=normal "*)
    if test "$GIT_OPTIONAL_LOCKS" != 0; then
        case " $* " in *" --no-optional-locks "*) ;; *) exit 80 ;; esac
    fi
    n=1
    while ! mkdir "$d/job-$n" 2>/dev/null; do n=$((n+1)); done
    printf '%s\n' "$*" > "$d/job-$n/arguments"
    echo $$ > "$d/job-$n/pid"
    i=0
    while test ! -e "$d/release-$n"; do
        test "$i" -lt 800 || exit 81
        i=$((i+1))
        sleep .025
    done
    if test -e "$d/fail-$n"; then exit 2; fi
    if test "$n" = 1; then
        printf '?? a\n M b\nD  c\n'
    else
        printf '?? b\n?? a\n'
    fi
    ;;
  *) exec /usr/bin/git "$@" ;;
esac
"""


def present(ed, label):
    rendered(ed, lambda: label in ed.lines.get(ed.rows - 1, ""))


def run(exe, reference, case):
    with tempfile.TemporaryDirectory(prefix="rk-count-", dir="/tmp") as folder:
        root = Path(folder).resolve()
        cfg = root / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True)
        (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        (cfg / "config.toml").touch()
        stub = root / "git"
        stub.write_text(STUB)
        stub.chmod(0o700)
        for directory in ("project", "other"):
            project = root / directory
            project.mkdir()
            subprocess.run(["/usr/bin/git", "init", "-q"], cwd=project, check=True,
                           env=dict(HOME=str(root), GIT_CONFIG_NOSYSTEM="1", PATH="/usr/bin:/bin"))
            for name in ("one.txt", "two.txt"):
                (project / name).write_bytes(b"abc\nnext\n")
        work = root / "project"
        (work / "child").mkdir()
        (work / "child/three.txt").write_bytes(b"nested\n")
        env = dict(PATH=f"{root}:/usr/bin:/bin", RED_STATUS_TRIAL=str(root), GIT_CONFIG_NOSYSTEM="1",
                   XDG_CONFIG_HOME=str(cfg.parent), XDG_CACHE_HOME=str(root / "cache"),
                   XDG_STATE_HOME=str(root / "state"))
        section = "git_changes" if case != "off" else "git_branch"
        flags = [*OFFLINE, f'statusline.left=["mode","{section}","filename"]',
                 'statusline.right=["position"]', 'statusline.icons.style=none']
        args = [s for f in flags for s in ("-c", f)]
        ed = Editor(work, [*args, "one.txt"], env=env, fresh=True, binary=exe)

        def jobs():
            return len(list(root.glob("job-*")))

        def request(n, repo):
            log = root / f"job-{n}" / "arguments"
            ed.wait(lambda: log.exists() and (root / f"job-{n}/pid").exists())
            assert f"-C {repo} " in log.read_text(), log.read_text()
            if not reference:
                assert "core.fsmonitor=false" in log.read_text()

        def release(n):
            (root / f"release-{n}").touch()

        def after_completion():
            # Catch an immediate second count, even when it would draw
            # the same text. A completed count stays fresh for two seconds.
            ed.pump_for(.55)
            ed.send("l", frame=False)
            present(ed, FIRST)
            assert jobs() == 1, (case, jobs())

        try:
            ed.sees("one.txt")
            if case != "off":
                request(1, work)
            ed.send("A", frame=False)
            rendered(ed, lambda: " INSERT " in ed.lines.get(ed.rows - 1, ""))
            ed.send("!\x1b", frame=False)
            rendered(ed, lambda: "abc!" in ed.screen and " NORMAL " in ed.screen)
            ed.send("u", frame=False)
            rendered(ed, lambda: "abc!" not in ed.screen and "abc" in ed.screen)
            if case == "off":
                assert jobs() == 0
            elif case == "exit":
                ed.quit()
                assert not (root / "release-1").exists()
                return jobs()
            elif case == "different":
                ed.send(":e ../other/two.txt\r", frame=False)
                present(ed, "two.txt")
                request(2, root / "other")
                release(2)
                present(ed, SECOND)
                release(1)
                ed.pump_for(.25)
                present(ed, SECOND)
                assert jobs() == 2
            else:
                destinations = {"same": "e two.txt", "nested": "e child/three.txt", "split": "split two.txt"}
                if case in destinations:
                    ed.send(":" + destinations[case] + "\r", frame=False)
                    present(ed, "three.txt" if case == "nested" else "two.txt")
                ed.pump_for(CASES[case])
                assert jobs() == 1, (case, jobs())
                release(1)
                present(ed, FIRST)
                after_completion()
                if case in ("refresh", "error"):
                    # Rust checks the expiry on a redraw, K1 also polls while idle.
                    ed.pump_for(1.65)
                    ed.send("h", frame=False)
                    request(2, work)
                    present(ed, FIRST)
                    if case == "error":
                        (root / "fail-2").touch()
                    release(2)
                    if case == "refresh":
                        present(ed, SECOND)
                    else:
                        rendered(ed, lambda: "one.txt" in ed.lines.get(ed.rows - 1, "")
                                 and FIRST not in ed.lines[ed.rows - 1])
                    assert jobs() == 2
            ed.quit()
            assert (work / "child/three.txt").read_bytes() == b"nested\n"
            for path in (work / "one.txt", work / "two.txt", root / "other/two.txt"):
                assert path.read_bytes() == b"abc\nnext\n"
            return jobs()
        finally:
            for n in range(1, jobs() + 1):
                release(n)
            ed.close()


def compare(red, cases):
    for case in cases:
        expected = run(red, True, case)
        actual = run(BINARY, False, case)
        assert expected == actual, (case, expected, actual)
    print(f"{len(cases)} Git count workflows matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
