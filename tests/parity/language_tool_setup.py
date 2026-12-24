"""Compare local language tool choices, reports and terminal decisions without downloads."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, OFFLINE, first_launch
from language_tool_fixture import demo_pack, enable_profiles


def setup(exe, root, env):
    pack, binary = demo_pack(root)
    subprocess.run(
        [exe, "plugin", "install", "--path", pack],
        cwd=root, env=env, capture_output=True, timeout=12, check=True,
    )
    return pack, binary


def environment(root):
    return dict(
        HOME=str(root),
        XDG_CONFIG_HOME=str(root / "config"),
        XDG_DATA_HOME=str(root / "data"),
        XDG_STATE_HOME=str(root / "state"),
        PATH="/usr/bin:/bin",
        RED_PLUGIN_CATALOG_URL="file:///invalid",
    )


def command(exe, root, env, args, code):
    p = subprocess.run(
        [exe, "language", "tools", *args], env=env, cwd=root, stdin=subprocess.DEVNULL,
        text=True, capture_output=True, timeout=12,
    )
    assert p.returncode == code, (args, p.stdout, p.stderr)
    payload = p.stdout if code or '--json' not in args else json.loads(p.stdout)
    # The parsed value drives subsequent choices. Also check the serialized CLI output.
    return p.returncode, payload, p.stderr, p.stdout


def reports(exe, root, profiles):
    root.mkdir()
    env = environment(root)
    pack, binary = setup(exe, root, env)
    source = root / "file.demo"
    source.write_bytes(b"example\n")
    original = binary.read_bytes()
    if profiles:
        enable_profiles(pack / "red-tools.toml", binary, env)
    results = []

    def query(*args, plain=False, rejected=False):
        flags = [] if plain else ["--json"]
        result = command(exe, root, env, ["demo", *flags, *args], int(rejected))
        results.append(result)
        return None if plain or rejected else result[1][0]

    query(plain=True)
    initial = query()
    if profiles:
        assert initial["active_profile"] == "default"
        query("--profile", "other", rejected=True)
        assert query("--profile", "other", "--yes")["active_profile"] == "other"
        assert query("--profile", "default", "--yes")["active_profile"] == "default"
        assert query("--file", source, "--profile", "other", "--yes")["active_profile"] == "other"
        # An optional component alone is not an authorization to change
        # the current profile. Check the stored result before opting in.
        invalid = command(exe, root, env, ["demo", "--file", source, "--optional", "helper", "--yes"], 2)
        assert "--profile <PROFILE>" in invalid[2]
        unchanged = query("--file", source)
        assert next(p for p in unchanged["profiles"] if p["name"] == "other")["enabled"] == []
        changed = query("--file", source, "--profile", "other", "--optional", "helper", "--yes")
        assert next(p for p in changed["profiles"] if p["name"] == "other")["enabled"] == ["helper"]
        scoped = query("--file", source, "--forget", "--yes")
        assert scoped["active_profile"] == "default" and not scoped["can_rollback"]
        assert query()["can_rollback"]
    else:
        assert initial["status"] == "outside_path"
        query("--file", source)
        query("--locate", binary, rejected=True)
        path = query("--locate", binary, "--yes")
        assert path["installed"] == "v2.1.0" and path["status"] == "up_to_date"
        query("--update", "--yes", rejected=True)
    forgotten = query("--forget", "--yes")
    assert not forgotten["can_forget"] and not forgotten["can_rollback"]
    query("--rollback", "--yes", rejected=True)
    assert binary.read_bytes() == original and source.read_bytes() == b"example\n"
    for marker in ("ran", "alt-lsp", "sdk", "sdk-extra", "helper-lsp"):
        assert not (root / marker).exists(), marker
    return results


ENABLE_LSP = [x for x in OFFLINE if not x.startswith("lsp.enabled=")]


def preferences(home, reference):
    cfg = home / "config" / ("red" if reference else "red-k1")
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "config.toml").write_text("show_whats_new=false\n")


def screens(exe, root, reference, missing):
    def prepare(home, env):
        _, binary = setup(exe, home, env)
        if missing:
            binary.unlink()
        preferences(home, reference)

    frames = {}
    with first_launch(
        exe, reference, home=root, name="file.demo", content="example\n",
        prepare=prepare, defaults=ENABLE_LSP, expect_welcome=False,
        extra_env={"RED_PLUGIN_CATALOG_URL": "file:///invalid"},
    ) as (ed, cfg):
        def capture(label):
            settle(ed, 0.18)
            frames[label] = (*grid(ed), styled_cells(ed))

        button = "[Set up]" if missing else "[Enable]"
        ed.sees("NORMAL")
        ed.sees(button)
        capture("hint")
        for width in (36, 18, 96):
            ed.resize(width, 26)
            capture(f"hint-{width}")
        x = ed.lines[ed.rows].index(button) + 3
        ed.send(f"\x1b[<0;{x};{ed.rows}M", frame=False)
        ed.sees("More options")
        capture("clicked")
        for width, height in ((72, 20), (36, 18), (21, 11), (96, 26)):
            ed.resize(width, height)
            capture(f"prompt-{width}")
        ed.send("\x1b", frame=False)
        capture("dismissed")
        assert button not in ed.screen
        ed.send(":LspSetup\r", frame=False)
        ed.sees("More options")
        ed.send("\t", frame=False)
        ed.sees("Details")
        capture("actions")
        ed.send("\r", frame=False)
        ed.sees("Language tool")
        capture("details")
        ed.send("\x1b", frame=False)
        ed.sees("Details")
        capture("back")
        ed.send("\x1b", frame=False)
        settle(ed, 0.12)
    assert not (root / "ran").exists()
    assert not (cfg / "language-tools.json").exists()
    return frames


def status_checks(exe, root):
    root.mkdir()
    env = environment(root)
    setup(exe, root, env)
    (root / "source.rs").write_text("fn main() {}\n")
    records = []
    for args, code in (
        (("--json",), 0),
        (("rust",), 0),
        (("rust", "--json", "--file", "source.rs"), 0),
        (("rust", "--profile", "off", "--json", "--yes"), 0),
        (("rust", "--forget", "--json", "--yes"), 0),
        (("rust", "--profile", "analyzer", "--json"), 1),
        (("rust", "--profile", "glancer", "--json"), 1),
        (("rust", "--profile", "invalid", "--json"), 1),
        (("missing",), 0),
    ):
        records.append(command(exe, root, env, args, code))
    assert [row["language"] for row in records[0][1]] == ["rust", "demo"]
    assert records[2][1][0]["status"] == "toolchain_missing"
    assert records[3][1][0]["status"] == "disabled"
    assert not (root / "ran").exists()
    return records


def destination(ed, root, reference):
    # Verify the real install directory before aligning that one path.
    # Keep equal widths so that every cell, style and wrap can be compared.
    local = "datadir/red" if reference else "data/red-k1"
    expected = f"{root}/{local}/language-tools"
    rows, cursor, native = grid(ed)
    [(row, col)] = [
        (index, line.index(local))
        for index, line in enumerate(rows)
        if f"Destination: {expected}" in line
    ]
    equivalent = "data/red-k1"
    assert len(local) == len(equivalent)
    rows[row] = rows[row].replace(local, equivalent)
    cells = []
    for y, x, ch, *style in styled_cells(ed):
        if y == row + 1 and col <= x < col + len(local):
            ch = equivalent[x - col]
        cells.append((y, x, ch, *style))
    return rows, cursor, native, cells


def options(exe, root, reference, case):
    def prepare(home, env):
        pack, binary = setup(exe, home, env)
        if case == "several":
            duplicate = home / ".cargo/bin/demo-lsp"
            duplicate.parent.mkdir(parents=True)
            duplicate.write_bytes(binary.read_bytes())
            duplicate.chmod(0o755)
        elif case == "unverified":
            binary.write_bytes(binary.read_bytes() + b"# unrecognized version\n")
        elif case in ("locate", "review", "disabled"):
            binary.unlink()
            if case == "locate":
                (pack / "red-tools.toml").unlink()
        preferences(home, reference)

    frames = {}
    extra = dict(
        RED_PLUGIN_CATALOG_URL="file:///invalid",
        XDG_DATA_HOME=str(root / ("datadir" if reference else "data")),
    )
    with first_launch(
        exe, reference, home=root, name="file.demo", content="example\n",
        prepare=prepare, defaults=OFFLINE if case == "disabled" else ENABLE_LSP,
        expect_welcome=False, extra_env=extra,
    ) as (ed, cfg):
        def capture(name, ready):
            ed.sees(ready)
            settle(ed, 0.15)
            frames[name] = (*grid(ed), styled_cells(ed))

        capture("open", "NORMAL" if case == "disabled" else ":LspSetup")
        if case == "listing":
            ed.send(":LspStatus\r", frame=False)
            capture("status", "toolchain missing")
            ed.send("\r", frame=False)
            capture("no Rust toolchain", "Enable Rust language support?")
        else:
            ed.send(":LspSetup\r", frame=False)
            capture("setup", "No server needs setup" if case == "disabled" else "More options")
            if case in ("several", "locate", "review"):
                # The prompt ignores Enter for the first 350 ms.
                settle(ed, 0.30)
                ed.send("\r", frame=False)
                if case == "several":
                    capture("choose", "Enter to use this server")
                elif case == "locate":
                    capture("path", "Executable path")
                else:
                    ed.sees("y Apply")
                    settle(ed, 0.17)
                    frames["install"] = destination(ed, root, reference)
                    ed.send("\x1b", frame=False)
                    ed.wait(lambda: "y Apply" not in ed.screen)
                    capture("cancel", "NORMAL")
    assert not (root / "ran").exists()
    assert not (cfg / "language-tools.json").exists()
    assert not (Path(extra["XDG_DATA_HOME"]) / ("red" if reference else "red-k1") / "language-tools").exists()
    return frames


def discovery(exe, root, reference, case):
    def prepare(home, env):
        setup(exe, home, env)
        preferences(home, reference)

    mapped = [
        'keys.normal.F6={PluginManagerSelect="tools:"}',
        'keys.normal.F7={PluginManagerSelect="servers:demo"}',
        'keys.normal.F8={PluginManagerSelect="setup:demo"}',
    ]
    unknown = case == "unrecognized"
    frames = {}
    with first_launch(
        exe, reference, home=root, name="plain.zzz" if unknown else "file.demo",
        prepare=prepare, options=mapped, expect_welcome=False,
        defaults=OFFLINE if unknown else ENABLE_LSP, extra_env={"RED_PLUGIN_CATALOG_URL": "file:///invalid"},
    ) as (ed, cfg):
        def check(label, keys, marker):
            ed.send(keys, frame=False)
            ed.sees(marker)
            settle(ed, 0.15)
            frames[label] = (*grid(ed), styled_cells(ed))

        ed.sees("NORMAL")
        if unknown:
            check("empty", ":LspSetup\r", "No server needs setup.")
        else:
            ed.sees("[Enable]")
            check("setup match", " ?:LspSetup", "Set up language server")
            check("setup", "\r", "More options")
            check("cancel", "\x1b", "NORMAL")
            check("tools match", " ?language tools", "Language tools")
            check("all roles", "\r", "demo-lsp")
            for label, key, marker in (
                ("all tools", "\x1b[17~", "demo-lsp"),
                ("just servers", "\x1b[18~", "demo-lsp"),
                ("status command", ":LspStatus demo\r", "demo-lsp"),
                ("install command", ":LspInstall demo\r", "demo-lsp"),
                ("update command", ":LspUpdate demo\r", "demo-lsp"),
                ("explicit setup", "\x1b[19~", "More options"),
            ):
                ed.send("\x1b", frame=False)
                ed.wait(lambda: "╭ Language tools" not in ed.screen)
                check(label, key, marker)
        assert not (root / "ran").exists()
        assert (cfg / "config.toml").read_text() == "show_whats_new=false\n"
        assert not (cfg / "language-tools.json").exists()
    return frames


def compare(red):
    # Reuse the exact absolute path, since it is visible in both CLI and TUI.
    failures = 0
    cli_count = 0
    screen_count = 0
    with tempfile.TemporaryDirectory(prefix="rk-t-", dir="/tmp") as tmp:
        root = Path(tmp).resolve() / "work"

        def replay(tag, run):
            expected = run(red, True)
            root.rename(root.with_name(f"red-{tag}"))
            actual = run(BINARY, False)
            root.rename(root.with_name(f"k1-{tag}"))
            return expected, actual

        for case in ("single", "profiles", "rust"):
            def commands(exe, _):
                if case == "rust":
                    return status_checks(exe, root)
                return reports(exe, root, case == "profiles")

            expected, actual = replay(case, commands)
            for n, (old, new) in enumerate(zip(expected, actual, strict=True)):
                if old != new:
                    print(f"{case}, query {n}: Red {old!r}, K1 {new!r}")
                    failures += 1
                cli_count += 1
        for case in ("available", "missing", "several", "unverified", "locate", "review", "listing",
                     "disabled", "commands", "unrecognized"):
            def views(exe, reference):
                if case in ("commands", "unrecognized"):
                    return discovery(exe, root, reference, case)
                if case in ("available", "missing"):
                    return screens(exe, root, reference, case == "missing")
                return options(exe, root, reference, case)

            expected, actual = replay(case, views)
            assert actual.keys() == expected.keys()
            for label, frame in expected.items():
                error = difference(frame, actual[label])
                if error:
                    print(f"{case}, {label}: {error}")
                    failures += 1
                screen_count += 1
    print(f"Compared {cli_count} CLI responses and {screen_count} styled screens. {failures} differences.")
    return int(failures != 0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    raise SystemExit(compare(parser.parse_args().red.resolve()))
