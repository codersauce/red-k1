"""Compare exported runtime bytes and offline plugins against one source commit."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(HERE)]
from runtime import RUNTIME_REVISION, source_files
from runtime_files import BINARY, run


def invoke(exe, home, action, name, fixture):
    env = dict(HOME=str(home), PATH="/usr/bin:/bin", XDG_CONFIG_HOME=str(home / "config"),
               XDG_DATA_HOME=str(home / "data"), XDG_CACHE_HOME=str(home / "cache"),
               XDG_STATE_HOME=str(home / "state"), RED_PLUGIN_CATALOG_URL="file:///invalid-catalog")
    options = ["--fixture", fixture] if action == "try" else []
    p = subprocess.run([exe, "plugin", action, name, *options, "--json"], cwd=home,
                       env=env, text=True, capture_output=True, timeout=30)
    assert p.returncode == 0 and not p.stderr, (exe, action, name, p.returncode, p.stderr, p.stdout[:300])
    return json.loads(p.stdout)


def source_names(data, plugins):
    # A loose plugin has absolute paths. The bundle uses URIs for its
    # declarations and relative names for its test files.
    def uri(path):
        return "red-bundled:///plugins/" + Path(path).relative_to(plugins).as_posix()

    data["entry"] = uri(data["entry"])
    for key in ("commands", "events", "hooks"):
        for item in data[key]:
            if "source" in item:
                item["source"] = uri(item["source"])
    for item in data["test_files"]:
        item["source"] = Path(item["source"]).relative_to(plugins).as_posix()


def compare(red, repo):
    expected = {name: data for name, data in source_files(repo, RUNTIME_REVISION)
                if name.startswith(("plugins/", "themes/")) and name.endswith((".lua", ".json"))}
    _, exported = run(BINARY, False, layers=False, terminals=())
    changed = sorted(key for key in expected.keys() | exported.keys() if exported.get(key) != expected.get(key))
    assert not changed, changed
    print(f"{len(exported)} exported assets match Red {RUNTIME_REVISION[:8]}.")
    scenarios = json.loads((HERE / "plugins.json").read_text())
    count = 0
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-runtime-") as tmp:
        base = Path(tmp).resolve()
        plugins = base / "plugins"
        for name, data in expected.items():
            if name.startswith("plugins/"):
                path = base / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        assert set(scenarios) == {"@" + f.stem for f in plugins.glob("*.lua")}
        for name, case in scenarios.items():
            entry = plugins / (name[1:] + ".lua")
            fixture = base / "fixture.json"
            fixture.write_text(json.dumps(case["fixture"]))
            for action in ("check", "test", "try"):
                with tempfile.TemporaryDirectory(dir=base) as folder:
                    reference = invoke(red, Path(folder), action, entry, fixture)
                with tempfile.TemporaryDirectory(dir=base) as folder:
                    port = invoke(BINARY, Path(folder), action, name, fixture)
                if action == "check":
                    source_names(reference["data"], plugins)
                assert reference == port, (name, action, list(reference["data"]), list(port["data"]))
                if action == "test":
                    assert port["data"]["tests"] == case["tests"]
                    assert port["data"]["passed"] == len(case["tests"])
                    count += len(case["tests"])
                if action == "try":
                    assert port["data"] == case["expected"], name
    print(f"{len(scenarios)} plugin declarations, {count} tests and {len(scenarios)} fixture results matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path, help="Rust host executable")
    parser.add_argument("repo", type=Path, help="Local Red repository containing the runtime commit")
    args = parser.parse_args()
    compare(args.red.resolve(), args.repo.resolve())
