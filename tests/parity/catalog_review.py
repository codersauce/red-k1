"""Review a static catalog snapshot without installing or contacting the network."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

ESC = "\x1b"
F6, F7, F8 = (ESC + f"[{n}~" for n in (17, 18, 19))
CASES = {name: name for name in ("inspect", "direct", "light", "narrow", "plain", "uncolored")}
DIGESTS = {name: hashlib.sha256(name.encode()).hexdigest() for name in ("demo", "extra")}


def package():
    artifact = dict(url="https://github.com/example/sample/releases/download/test/fixture.tar.gz",
                    size=42, sha256="2" * 64, grammars=DIGESTS)
    return dict(id="test-grammar", name="Fixture", version="1.2.3", red_api="^0.23.0",
                description="test pack", repository="example/sample", source_path="pack",
                resolved_commit="1" * 40, license="MIT", tier="curated", languages=list(DIGESTS),
                artifacts={host: artifact for host in ("aarch64-apple-darwin", "x86_64-unknown-linux-gnu")})


def inline(value):
    if isinstance(value, dict):
        return "{" + ",".join(f"{key}={inline(v)}" for key, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(inline, value)) + "]"
    return json.dumps(value)


def trial(exe, reference, case):
    item = package()
    url = "file:///invalid-catalog" if reference else "https://github.com/example/sample/test-catalog.json"
    bindings = dict(F7=dict(PluginManagerSelect="catalog:test-grammar"),
                    F8=dict(PluginManagerCatalogConsent=dict(catalog_url=url, package=item)))
    if reference:
        # Rust can receive an already-loaded snapshot in a key action.
        bindings["F6"] = dict(PluginManagerCatalogLoaded=dict(catalog_url=url, packages=[item]))
    settings = "[keys.normal]\n" + "".join(f"{k}={inline(v)}\n" for k, v in bindings.items())

    if case == "plain":
        settings += '[picker.icons]\nstyle="ascii"\n'
    if case == "uncolored":
        settings += "[picker.icons]\ncolor=false\n"

    def prepare(root, env):
        config = root / ("config/red" if reference else "config/red-k1")
        config.mkdir(parents=True, exist_ok=True)
        (config / "config.toml").write_text(settings)
        if not reference:
            # K1 takes snapshots only from its worker. Restrict its search
            # path to the local fixture, which rejects any artifact request.
            env["PATH"] = str(root)
            (root / "fixture.json").write_text(json.dumps(dict(schema_version=1, packages=[item])))
            script = root / "curl"
            script.write_text('#!/bin/sh\nprintf "%s\\n" "$@" >> "$HOME/args"\n'
                              'for arg do last=$arg; done\n'
                              f'[ "$last" = "{url}" ] || exit 1\n'
                              'exec /bin/cat "$HOME/fixture.json"\n')
            script.chmod(0o700)

    frames = []
    flags = ["key_hints.enabled=false"]
    if case == "light":
        flags.append("theme=red-light.json")
    with first_launch(exe, reference, options=flags, expect_welcome=False, prepare=prepare,
                      extra_env={"RED_PLUGIN_CATALOG_URL": url}) as (ed, cfg):
        def record():
            ed.pump_for(.13)
            frames.append((*grid(ed), styled_cells(ed)))

        def check_selection():
            picked = next(row for row in ed.screen.splitlines() if "›" in row)
            expected = "with syntax" if reference else "without native"
            assert expected in picked, (case, picked)
            if reference:
                ed.send(ESC + "[B", frame=False)
                ed.wait(lambda: any("›" in line and "without native" in line for line in ed.lines.values()))
            record()

        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        assert "Config:" not in ed.screen, ed.screen
        if reference:
            ed.send(F6)
        else:
            ed.send(":plugins\r", frame=False)
            ed.sees("1 pack")
            ed.send(ESC, frame=False)
            ed.wait(lambda: "Language packs" not in ed.screen)
        if case == "direct":
            ed.send(F8, frame=False)
        else:
            ed.send(F7, frame=False)
            ed.sees("Inspect grammar digests")
            check_selection()
            ed.send("inspect\r", frame=False)
        ed.sees("Approve and install")
        for digest in DIGESTS.values():
            ed.sees(digest)
        record()
        if case == "narrow":
            resize_grid(ed, 53, 17)
            record()
            for _ in range(4):
                ed.send(ESC + "[B", frame=False)
                record()
            resize_grid(ed, 96, 26)
            record()
        ed.pump_for(.4)
        ed.send("\r", frame=False)
        ed.sees("Inspect grammar digests")
        check_selection()
        ed.send(ESC, frame=False)
        ed.wait(lambda: "Inspect grammar digests" not in ed.screen)
        record()
        assert (cfg / "config.toml").read_text() == settings
        assert not (cfg / "trusted-grammars.json").exists()
        assert not (cfg / "plugins/test-grammar").exists()
        if not reference:
            calls = (cfg.parents[1] / "args").read_text().splitlines()
            assert [arg for arg in calls if arg.startswith("https://")] == [url], calls
    return frames


def compare(red, names, strict):
    direct = controls = failed = 0
    for case in names:
        left = trial(red, True, case)
        right = trial(BINARY, False, case)
        controls += 1 if case == "direct" else 2
        for i, (a, b) in enumerate(zip(left, right, strict=True)):
            if diff := difference(a, b):
                print(case, i, diff)
                failed += 1
            direct += 1
    print(f"{len(names)} catalog reviews, {direct-failed}/{direct} styled screens after {controls} default selection checks")
    if strict and controls:
        print("The Rust default selects native highlighting. The K1 default leaves native code disabled.")
    if failed or (strict and controls):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true", help="Require identical initial install choices")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.strict)
