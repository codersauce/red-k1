"""Compare optional Blood server routing with a local stdio service."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch

SOURCE = 'fn color() -> str {\n    "red"\n}\n'
CASES = {
    "missing": ("main.blood", None),
    "disabled": ("main.blood", None),
    "available": ("main.blood", "blood"),
    "manifest": ("package.blood", "blood"),
    "workspace": ("workspace.blood", "blood"),
    "server": ("main.blood", "custom"),
    "language": ("main.blood", "custom"),
    "alternate": ("main.blood", "custom"),
    "other": ("main.txt", None),
}


def prepare(root, env, case, reference):
    bin_dir = root / "bin"
    bin_dir.mkdir()
    env["PATH"] = str(bin_dir) + ":/usr/bin:/bin"
    (root / "empty.json").write_text("[]")
    (root / "work/workspace.blood").touch(exist_ok=True)
    (root / "work/package.blood").touch(exist_ok=True)
    service = Path(__file__).resolve().parents[1] / "service_fixture.py"
    body = f'''#!{sys.executable}
import json, runpy, sys
from pathlib import Path
base = Path(__file__).parent.parent
with (base / "launches").open("a") as log:
    print(json.dumps([Path(__file__).name, sys.argv[1:], str(Path.cwd())]), file=log)
sys.argv = [{str(service)!r}, str(base / "messages"), str(base / "empty.json")]
runpy.run_path(sys.argv[0], run_name="__main__")
'''
    for command in ("blood", "custom"):
        if case == "missing" and command == "blood":
            continue
        path = bin_dir / command
        path.write_text(body)
        path.chmod(0o700)

    cfg = root / ("config/red" if reference else "config/red-k1")
    cfg.mkdir(parents=True)
    snippets = {
        "server": "[lsp.servers.blood]\ncommand='custom'\nargs=['server']\n",
        "language": "[languages.blood.lsp]\ncommand='custom'\nargs=['language']\n",
        "alternate": ("[lsp.servers.alt]\ncommand='custom'\nargs=['alternate']\n"
                      "language_id='blood'\nfile_extensions=['blood']\n"),
    }
    (cfg / "config.toml").write_text(snippets.get(case, ""))


def run(exe, reference, root, case):
    filename, server = CASES[case]
    path = root / "work" / filename
    options = ["lsp.enabled=true"] if case != "disabled" else []
    with first_launch(exe, reference, name="work/" + filename, home=root, content=SOURCE,
                      prepare=lambda base, env: prepare(base, env, case, reference),
                      expect_welcome=False, options=options) as (editor, _):
        editor.sees("color")
        messages = root / "messages"
        if server:
            editor.wait(lambda: messages.exists() and "textDocument/didOpen" in messages.read_text(), timeout=8)
        settle(editor, 0.26)
        screen = (*grid(editor), styled_cells(editor))
        assert path.read_bytes() == SOURCE.encode()
        launches = root / "launches"
        if not server:
            assert not launches.exists() and not messages.exists(), (case, exe)
            return screen, None
        starts = [json.loads(line) for line in launches.read_text().splitlines()]
        requests = [json.loads(line) for line in messages.read_text().splitlines()]
        roots = [msg["params"]["rootUri"] for msg in requests if msg.get("method") == "initialize"]
        opened = [msg["params"]["textDocument"] for msg in requests if msg.get("method") == "textDocument/didOpen"]
        assert len(starts) == len(roots) == len(opened) == 1, (case, starts, roots, opened)
        assert starts[0][:2] == [server, ["lsp" if server == "blood" else case]], (exe, case, starts)
        assert starts[0][2] == str(root), (case, starts)
        doc = opened[0]
        assert (doc["languageId"], doc["uri"], doc["text"]) == ("blood", path.as_uri(), SOURCE)
        return screen, (starts, roots, opened)


def compare(red, names):
    connections = errors = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-blood-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "project"
            left, old = run(red, True, root, name)
            root.rename(root.with_name("reference"))
            right, new = run(BINARY, False, root, name)
            if old:
                connections += 1
            if old != new:
                print(name, "launch, root or open", old, new)
                errors += 1
            if diff := difference(left, right):
                print(name, diff)
                errors += 1
    print(f"{len(names)} server cases, {connections} connections, {errors} differences.")
    return not errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES):
        raise SystemExit(1)
