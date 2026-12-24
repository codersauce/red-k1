"""Compare CLI asset listings, ejected bytes and precedence in disposable profiles."""

import argparse
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from cli_report import capture
from terminal_test import BINARY


def run(exe, reference, *, layers, terminals):
    reports = []
    with tempfile.TemporaryDirectory(prefix="runtime-", dir="/tmp") as temp:
        root = Path(temp).resolve()
        user = root / "config" / ("red" if reference else "red-k1")
        runtime = root / "runtime"
        env = dict(HOME=str(root), XDG_CONFIG_HOME=str(user.parent), XDG_STATE_HOME=str(root / "state"),
                   XDG_CACHE_HOME=str(root / "cache"), XDG_DATA_HOME=str(root / "data"),
                   PATH="/usr/bin:/bin", RED_RUNTIME=str(runtime), RED_PLUGIN_CATALOG_URL="file:///invalid-catalog")

        def call(*args, ok=True):
            code, out, err = capture([exe, *args], root, env, terminals)
            assert (code == 0) == ok, (exe, args, code, err)

            def normalize(data):
                return data.replace(bytes(user), b"<config>").replace(bytes(root), b"<home>")

            reports.append((args, code, normalize(out), normalize(err)))
            return out

        listing = call("--runtime-files")
        paths = (HERE.parent / "runtime/assets.txt").read_text().splitlines()
        entries = [name for name in paths if name.count("/") == 1]
        assert len(paths) == len(set(paths)) and listing.count(b"embedded") == len(entries) + 1
        if not layers:
            for name in entries:
                call("--eject", name)
            call("--runtime-files")
        else:
            (runtime / "themes").mkdir(parents=True)
            (runtime / "plugins/local/util").mkdir(parents=True)
            override = runtime / "themes/red.json"
            override.write_bytes(b'{"colors":{"editor.background":"#102030"}}\n')
            local = runtime / "plugins/local.lua"
            local.write_bytes(b"return {}\n")
            module = runtime / "plugins/local/util/color.lua"
            module.write_bytes(b"return 49\n")
            module.with_suffix(".txt").write_bytes(b"ignored")
            call("--runtime-files")
            call("--eject", "red.json")
            target = user / "themes/red.json"
            assert target.read_bytes() == override.read_bytes()
            target.write_bytes(b'{"colors":{}}\n')
            call("--runtime-files")
            call("--eject", "themes/red.json", ok=False)
            assert target.read_bytes() == b'{"colors":{}}\n'
            call("--eject-force", "red.json")
            assert target.read_bytes() == override.read_bytes()
            call("--eject", "plugins/local.lua")
            plugin = user / "plugins/local.lua"
            helper = user / "plugins/local/util/color.lua"
            assert plugin.read_bytes() == local.read_bytes() and helper.read_bytes() == module.read_bytes()
            assert not helper.with_suffix(".txt").exists()
            helper.write_bytes(b"return 7\n")
            plugin.unlink()
            call("--eject", "local.lua", ok=False)
            assert helper.read_bytes() == b"return 7\n" and not plugin.exists()
            call("--eject-force", "local.lua")
            assert helper.read_bytes() == module.read_bytes()
            call("--eject", "plugins/neotree.hk")
            call("--runtime-files")
            for name in (
                "", "..", "plugins/", "themes/", "themes/..", "plugins/../git.lua",
                "plugins//x.lua", "plugins/local/tool.lua", "themes/.json", ".lua",
                "themes/demo.lua", "plugins/red.json", "else/red.json", "./red.json",
                "missing.lua", "missing.hk", "themes/空 格.json", "theme", "BLUE.JSON",
            ):
                for option in ("--eject", "--eject-force"):
                    call(option, name, ok=False)
        files = {str(f.relative_to(user)): f.read_bytes() for f in user.rglob("*") if f.is_file()}
        if not layers:
            assert set(paths) == set(files), set(paths) ^ set(files)
        return reports, files


def compare(red, layers, terminals=()):
    original, expected = run(red, True, layers=layers, terminals=terminals)
    actual, files = run(BINARY, False, layers=layers, terminals=terminals)
    changed = [key for key in sorted(set(expected) | set(files)) if expected.get(key) != files.get(key)]
    differences = 0
    for before, after in zip(original, actual, strict=True):
        if before != after:
            differences += 1
            print(before[0], "statuses", before[1], after[1])
            for a, b in zip(before[2:], after[2:]):
                if a != b:
                    i = next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
                    print("  Red", a[max(0, i-24):i+124], "\n  K1 ", b[max(0, i-24):i+124])
    if changed:
        print("Different files", changed)
    print(f"Terminal streams {terminals}: {len(original) - differences}/{len(original)} runtime reports and "
          f"{len(set(expected) | set(files)) - len(changed)}/{len(set(expected) | set(files))} files match.")
    return not changed and differences == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--layers-only", action="store_true")
    args = parser.parse_args()
    ok = True
    for streams in ((), (1,), (2,), (1, 2)):
        ok &= compare(args.red.resolve(), True, streams)
    if not args.layers_only:
        ok &= compare(args.red.resolve(), False)
    if not ok:
        raise SystemExit(1)
