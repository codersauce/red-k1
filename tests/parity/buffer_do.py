"""Run Ex batches against a private three-file workspace in both editors."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from lua_host import BINARY, difference, frame
from welcome import first_launch

FILES = {
    "alpha.txt": b"foo foo\nfirst\n",
    "beta.txt": b"second\nmiddle\n",
    "gamma.txt": b"foo\nthird foo\n",
}
ESC = "\x1b"
END = [":ls", ":wa", ":ls"]
DIRTY = [":b 2", "iZ", ESC]
SUB = "bufdo %s/foo/bar/g"
CASES = {
    "stop": [":" + SUB, *END],
    "all": [":" + SUB + "e", *END],
    "undo": [":" + SUB + "e", ":wa", "u", ":b 1", "u", ":wa", ":ls"],
    "range": [":2,3" + SUB + "e", *END],
    "hole": [":bd 2", ":2,3" + SUB + "e", *END],
    "stable": [":b 2", ":bd", ":2,3" + SUB, *END],
    "alias": [":bufd %s/foo/X/ge", *END],
    "reverse": [":3,1bufdo %s/f/X/g", *END],
    "empty-range": [":8,10" + SUB, *END],
    "zero": [":0bufdo %s/f/X/g", *END],
    "numeric": [":2bufdo %s/e/X/g", *END],
    "overflow": [":9999999999999999999999999bufdo bd", ":ls"],
    "percent": [":%" + SUB + "e", *END],
    "visual": ["v", ":bufdo %s/f/r/g", ESC, ":ls"],
    "missing": [":bufdo", ":ls"],
    "enew": [":b 3", ":bufdo enew", ":ls"],
    "shell": [":b 2", ":bufdo !touch marker", ":ls"],
    "filter": [":b 2", ":bufdo %!cat", ":ls"],
    "alternate": [":b 3", ":" + SUB + "e", ":b#", ":b#", *END],
    "confirm": [":b 3", ":" + SUB + "c", ESC, ":ls"],
    "missing-first": [":b 3", ":bufdo %s/zz/q/g", *END],
    "invalid-regex": [":b 2", ":bufdo %s/[/X/g", *END],
    "unterminated": [":b 2", ":bufdo %s/foo/X", *END],
    "bad-language": [":b 3", ":bufdo syntax definitely-missing", ":ls"],
    "unknown": [":b 2", ":bufdo Nonexistent", ":ls"],
    "next": [":b 2", ":bufdo bnext", ":ls"],
    "clean": [":bufdo bd", ":ls"],
    "dirty": [*DIRTY, ":bufdo bd", ":ls", ":bufdo bd!", ":ls"],
    "dirty-skip": [*DIRTY, ":1bufdo bd", ":ls", ":3bufdo bd", ":ls", ":bufdo bd!", ":ls"],
    "reload": [*DIRTY, ":bufdo e", ":ls", ":bufdo e!", ":ls"],
    "join": [":bufdo join", *END],
    "join-raw": [":bufdo 1,2join!", *END],
    "go": [":bufdo 2", ":ls", ":b 1", ":b 2", ":b 3"],
    "bottom": [":bufdo $", ":ls", ":b 1", ":b 2", ":b 3"],
    "set": [":bufdo set rnu", ":b 2", ":b 1", ":bufdo nowrap", ":ls"],
    "write": [":%s/foo/X/g", ":b 3", ":1bufdo w", ":ls"],
    "write-all": [":" + SUB + "e", ":bufdo w", ":ls"],
    "past": [":bufdo 8s/x/a/e", ":ls"],
    "missing-arg": [":b 3", ":bufdo", ":ls"],
    "prefix-zero": [":b 3", ":0bufdo bd", ":ls"],
    "reversed": [":b 3", ":3,2bufdo bd", ":ls"],
    "unsigned-max": [":b 3", ":18446744073709551615bufdo bd", ":ls"],
    "through-max": [":b 3", ":1,18446744073709551615bufdo set rnu", ":ls"],
    "blank-start": [":b 3", ":,2bufdo bd", ":ls"],
    "overflow-order": [":b 3", ":0,18446744073709551616bufdo bd", ":ls"],
    "force-delete": [*DIRTY, ":bd", ":ls", ":bd!", ":ls"],
    "rename-existing": [":file gamma.txt", ":ls"],
    "name": [":b 3", ":bufdo xyzabc", ":ls", ":b 3", ":bufdo q", ":ls"],
    "relative-start": [":b 3", ":.bufdo bd", ":ls"],
    "space": [":b 3", ":2,3  bufdo %s/foo/t/ge", ":wa", ":ls"],
    "force-all": [":b 3", ":bufdo! %s/foo/Z/g", ":ls"],
    "confirm-bad": [":b 3", ":bufdo 19,22s/foo/Y/c", ":ls"],
    "direct-bad": [":syntax zzz", ":ls"],
    "write-as": [":b 3", ":bufdo saveas out.txt", ":ls"],
    "reload-dirty": [*DIRTY, ":bufdo edit", ":ls", ":bufdo edit!", ":ls"],
}

# Start on the last buffer so that an error also checks where iteration stopped.
for command in (
    "bdelete", "quit", "b#", "e temp.txt", "enew", "edit", "b 2", "0", "!", "!echo #",
    "!echo OK", "2,1!cat", "bufdo set rnu", "0,1!cat", "ls", "buffers", "w output.txt",
    "set", "set wrap", "set relativenumber", "set nowrap", "syntax zzz", "syntax rust",
    "syntax", "Unknown!", "Huh hi", "1,2NonEx", "wzzz", "1,3join 3", "join 0", "1join",
    "1,99join!", "set syntax=rust", "set notarealoption", "argdo", "pwd", "noh",
    "nohlsearch", "3", "$", "-3", "..", "s", "s/foo", "s/foo/X/h", "s/foo/X/e",
    "wa", "w!", "file", "se", "echo value",
):
    CASES["nested-" + command.replace(" ", "-")] = [":b 3", ":bufdo " + command, ":ls"]


# Check the same range syntax on direct commands and on nested requests.
for command in (
    "1,2", "%", "'<,'>", ",1w", "", "2", "999999999999999999999999999999", "2NonEx",
    "2w", "2q", "1sp", "2b 1", "2,3write", "3bd!", "1ene", "2w!",
    "syntax rust extra", "ft bogus and more", "file", "0join", "8join", "2,1join",
    "1,18446744073709551615j", "j 1", "join 65536", "j +2", "2join 3", ".j",
    "$join", "'<,'>j", "join -1", "%join", "2j", "1,1j", "1,9999join",
    ":w", "set something", "set rnu second", "0,1set wrap", "0,1!cat", "2set rnu",
    "%ls", "2syn nonexistent", "file alpha.txt", "file beta.txt", "bufdo 1w", "bufdo 1,2",
    "bufdo %", "bufdo bufdo", "bufdo file tmp-name.txt", "bufdo commands",
    "bufdo syntax rust extra", "b 99999999999999999999999", "bufdo panel-layout-reset",
):
    CASES["direct-" + command.replace(" ", "-")] = [":" + command, ESC, ":ls"]
CASES.update({
    "join-marked": ["Vj", ":join", ":wa", "u", ":wa"],
    "join-reversed": ["j", "Vk", ":j", ":wa", "u", ":wa"],
    "silent": ["G", ":bufdo %s/fooy/X/ge", ":ls"],
    "file-names": [":bufdo file", ":ls"],
    "ambiguous": [":b a", ":ls"],
})


def expected(name, saves):
    a, b, c = FILES.values()
    if not saves or (name == "undo" and saves == 2):
        return a, b, c
    if name in ("join-marked", "join-reversed"):
        return (a.replace(b"\n", b" ", 1) if saves == 1 else a), b, c
    if name in ("join", "join-raw"):
        sep = b" " if name == "join" else b""
        return tuple(line.replace(b"\n", sep, 1) for line in (a, b, c))
    if name == "numeric":
        return a, b.replace(b"e", b"X"), c
    if name in ("all", "write-all", "undo", "alias", "alternate", "percent", "stop", "write"):
        a = a.replace(b"foo", b"X" if name in ("alias", "write") else b"bar")
    if name in ("all", "write-all", "undo", "alias", "alternate", "percent", "range", "stable", "hole", "space"):
        c = c.replace(b"foo", {"alias": b"X", "space": b"t"}.get(name, b"bar"))
    return a, b, c


def command(ed, key):
    # Preserve the batched input, including Enter. The first reply can
    # still show the old buffer or a partially typed command.
    entered = finished = False

    def observe():
        nonlocal entered, finished
        if ed.native_cursor and ed.native_cursor[1] == ed.rows and ed.lines.get(ed.rows, "").startswith(":"):
            entered = True
        elif entered:
            finished = True

    ed.send(key + "\r", frame=False)
    ed.wait(lambda: finished, observe=observe)


def run(exe, reference, home, name):
    def setup(root, env):
        env["SHELL"] = "/bin/sh"
        for key, data in FILES.items():
            (root / key).write_bytes(data)

    def contents():
        return tuple((home / key).read_bytes() for key in FILES)

    options = ["key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, home=home, name="idle", prepare=setup,
                      startup_args=list(FILES), options=options) as (ed, _):
        ed.send("q")
        ed.sees("NORMAL")
        captured = []
        saves = 0
        for key in ["", *CASES[name]]:
            if key.startswith(":"):
                command(ed, key)
            elif key:
                ed.send(key, frame=False)
            if key in (":wa", ":1bufdo w", ":bufdo w"):
                saves += 1
                ed.wait(lambda: contents() == expected(name, saves))
            settle(ed, 0.14)
            assert contents() == expected(name, saves), (name, key, contents())
            for absent in ("marker", "output.txt", "out.txt", "temp.txt", "tmp-name.txt"):
                assert not (home / absent).exists(), (name, key, absent)
            captured.append(frame(ed))
        return captured


def compare(red, names):
    count = failures = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-batch-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            before = run(red, True, home, name)
            home.rename(home.with_name("previous"))
            after = run(BINARY, False, home, name)
        for i, (a, b) in enumerate(zip(before, after, strict=True)):
            count += 1
            if a != b:
                failures += 1
                print(name, i, difference(a, b))
    print(f"{len(names)} buffer batches, {count - failures}/{count} styled screens, {3*count} file checks per editor.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
