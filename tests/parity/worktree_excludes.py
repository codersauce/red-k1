"""Compare checkout discovery through Lua. All repository data is temporary and local."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_host import BINARY, with_plugin

LAYOUTS = ("checkout", "linked", "absolute", "relative", "separate", "share", "share-common")
FOLDERS = ("one", "a/b/one", ".")
CASES = {f"{layout}-{index}": (layout, path)
         for layout in LAYOUTS for index, path in enumerate(FOLDERS)}
PLUGIN = """
local red = require("red")
red.command {name="Discover", run=function()
    local folder, dir_error = red.workspace.list_directory(FOLDER)
    local paths, path_error = red.workspace.search_paths(".", "e", false)
    local content, search_error = red.workspace.search_content({pattern="needle", regex=false})
    assert(folder and paths and content and not (dir_error or path_error or search_error))
    red.storage.set("result", {folder=folder, paths=paths, content=content})
    red.ui.message("Discovery complete")
end}
"""


def setup(work, folder, layout):
    child = work / folder
    child.mkdir(parents=True, exist_ok=True)
    for name in ("kept", "listed"):
        (child / name).write_text("needle\n")
    env = dict(HOME=str(work.parent), PATH="/usr/bin:/bin", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=child, env=env, timeout=10)

    repo = work.parent / "repository"
    if layout == "checkout":
        git("init", "-q")
        repo = child / ".git"
    else:
        git("init", "-q", "--separate-git-dir", str(repo))
    (repo / "info/exclude").write_text("listed\n")
    if layout not in ("checkout", "separate"):
        # A worktree has a private HEAD and a pointer to its shared directory.
        metadata = work.parent / "metadata"
        metadata.mkdir()
        (metadata / "HEAD").write_bytes((repo / "HEAD").read_bytes())
        (metadata / "gitdir").write_text(str(child / ".git") + "\n")
        target = os.path.relpath(metadata, child) if layout == "relative" else str(metadata)
        common = str(repo) if layout == "absolute" else "../repository"
        if layout == "share":
            target = "/" + str(metadata)
        if layout == "share-common":
            common = "/" + str(repo)
        (metadata / "commondir").write_text(common + "\n")
        (child / ".git").write_text("gitdir: " + target + "\n")
    if not layout.startswith("share"):
        assert git("check-ignore", "--", "kept", "listed") == b"listed\n"
        assert git("ls-files", "-o", "--exclude-standard", "--", "kept", "listed") == b"kept\n"


def run(exe, ref, home, folder, layout):
    plugin = PLUGIN.replace("FOLDER", json.dumps(folder))
    with with_plugin(exe, ref, home, plugin, setup=lambda work, cfg: setup(work, folder, layout)) as (ed, read):
        results = []
        for i in range(2):
            ed.send(":Discover\r", frame=False)
            ed.sees("Discovery complete")
            data = read("result")
            directory, paths, content = (data[k] for k in ("folder", "paths", "content"))
            for result in (directory, paths, content):
                assert not result.get("error") and not result.get("truncated"), result
            listed = {row["name"] for row in directory["entries"]}
            found = {str(Path(row["path"])) for row in paths["matches"]}
            matched = {str(Path(row["data"]["location"]["path"]).relative_to(home / "work"))
                       for row in content["items"]}
            if folder != ".":
                assert folder in found
            results.append((listed - {"sample.txt"}, found - {folder, "sample.txt"}, matched))
            if i == 0:
                ed.send("l")
                ed.wait(lambda: "Discovery complete" not in ed.screen)
        assert results[0] == results[1], (layout, results)
        for name in ("listed", "kept"):
            assert (home / "work" / folder / name).read_bytes() == b"needle\n"
        return results[0]


def outcome(folder, names, *, pruned=False):
    paths = set() if pruned else {str(Path(folder) / name) for name in names}
    return names, paths, paths


def compare(red, names, strict):
    if sys.platform == "win32":
        raise SystemExit("The doubled slashes in this test must refer to a local Unix directory")
    differences = []
    for name in names:
        layout, folder = CASES[name]
        with tempfile.TemporaryDirectory(prefix="rw-", dir="/tmp") as tmp:
            root = Path(tmp).resolve()
            old = run(red, True, root / "old", folder, layout)
            port = run(BINARY, False, root / "port", folder, layout)
            blocked = layout.startswith("share")
            expected = outcome(folder, {"listed", "kept"} if blocked else {"kept"},
                               pruned=blocked and folder != ".")
            assert port == expected, (name, port, expected)
            if old == port:
                continue
            assert layout in ("relative", "separate"), (name, old, port)
            assert old == outcome(folder, {"kept", "listed"}), (name, old)
            assert run(red, True, root / "control", folder, "linked") == port
            differences.append(name)
    print(f"{len(names)} checkouts, two reads of three APIs per editor, {len(differences)} separate controls.")
    if strict and differences:
        raise SystemExit(f"Different results: {differences}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require direct matches on every checkout layout")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
