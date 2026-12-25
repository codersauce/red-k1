"""Compare mapped language pack pages without a live catalog or native code."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from language_packs import MANIFEST
from terminal_views import difference, grid, resize_grid, styled_cells
from welcome import BINARY, first_launch

ESC = "\x1b"
F6 = ESC + "[17~"
INERT = b"inert fixture\n"
DIGEST = hashlib.sha256(INERT).hexdigest()
CASES = {
    "source": ("custom-source", "GitHub owner/repo[@ref] or local path"),
    "installed": ("installed:sample-language", "Filter actions"),
    "availability": ("unavailable:sample-language", "changed availability"),
    "retry": ("retry-catalog", "Retry official catalog"),
    "back": ("", "Current SHA-256"),
    "default": ("", "Current SHA-256"),
    "scroll": ("", "Current SHA-256"),
    "light": ("", "Current SHA-256"),
    "ascii": ("", "Current SHA-256"),
    "unicode": ("", "Current SHA-256"),
    "none": ("", "Current SHA-256"),
    "uncolored": ("", "Current SHA-256"),
}


def trial(exe, reference, root, case):
    page, marker = CASES[case]
    pack = root / "sample"
    settings = ""
    if case in ("ascii", "unicode", "none"):
        settings = f'[picker.icons]\nstyle="{case}"\n'
    elif case == "uncolored":
        settings = "[picker.icons]\ncolor=false\n"
    manifest = MANIFEST if page else MANIFEST.replace('builtin="json"', 'path="review.bin"')

    def prepare(home, env):
        directory = home / ("config/red" if reference else "config/red-k1")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "config.toml").write_text(settings)
        # Check the resolved icon settings before adding an intentionally
        # inactive grammar, which can produce its own configuration warning.
        if settings:
            result = subprocess.run([exe, "--print-config"], cwd=root, env=env, capture_output=True,
                                    timeout=10, text=True, check=True)
            expected = tomllib.loads(settings)["picker"]["icons"]
            actual = tomllib.loads(result.stdout)["picker"]["icons"]
            assert all(actual[k] == v for k, v in expected.items()), (case, actual)
        pack.mkdir()
        (pack / "red-plugin.toml").write_text(manifest)
        if not page:
            (pack / "review.bin").write_bytes(INERT)
        subprocess.run([exe, "plugin", "install", "--path", "sample", "--no-trust-native-grammars"],
                       cwd=root, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=12, check=True)

    action = f"PluginManagerSelect={json.dumps(page)}" if page else 'PluginManagerTrustConsent="sample-language"'
    flags = ["key_hints.enabled=false", f"keys.normal.F6={{{action}}}"]
    if case == "light":
        flags.append("theme=red-light.json")
    frames = []
    with first_launch(exe, reference, home=root, prepare=prepare, options=flags, expect_welcome=False,
                      extra_env={"RED_PLUGIN_CATALOG_URL": "file:///invalid-catalog"}) as (ed, cfg):
        def check_files():
            assert not (cfg / "trusted-grammars.json").exists()
            assert (cfg / "config.toml").read_bytes() == settings.encode()
            assert (pack / "red-plugin.toml").read_text() == manifest
            if not page:
                assert (pack / "review.bin").read_bytes() == INERT

        def record():
            ed.pump_for(.12)
            check_files()
            frames.append((*grid(ed), styled_cells(ed)))

        ed.wait(lambda: "NORMAL" in ed.screen and "WELCOME TO RED" not in ed.screen)
        check_files()
        ed.send(F6, frame=False)
        ed.sees(marker)
        if not page:
            ed.sees(DIGEST)
            ed.sees("Approve exact bytes")
        record()
        if case == "source":
            ed.send("./sample", frame=False)
            ed.sees("./sample")
            record()
        elif case == "installed":
            ed.send("disable", frame=False)
            ed.wait(lambda: "Disable language pack" in ed.screen and "Check for updates" not in ed.screen)
            record()
        elif not page:
            if case == "scroll":
                resize_grid(ed, 48, 15)
                ed.sees("Approve exact bytes")
                record()
                for key in (ESC + "[B", ESC + "[A"):
                    ed.send(key, frame=False)
                    record()
            if case == "light":
                ed.pump_for(.4)
                for key in (ESC + "[D", ESC + "[C"):
                    ed.send(key, frame=False)
                    record()
            ed.pump_for(.4)
            ed.send("\r" if case == "default" else ESC, frame=False)
            ed.sees("Check for updates")
            record()
        ed.send(ESC, frame=False)
        ed.wait(lambda: marker not in ed.screen and "Check for updates" not in ed.screen)
        record()
    return frames


def compare(red, names):
    total = differences = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-pack-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "project"
            expected = trial(red, True, root, name)
            root.rename(root.with_name("reference"))
            actual = trial(BINARY, False, root, name)
            for index, (left, right) in enumerate(zip(expected, actual, strict=True)):
                total += 1
                if mismatch := difference(left, right):
                    print(name, index, mismatch)
                    differences += 1
    print(f"{len(names)} pack histories, {total - differences}/{total} styled screens, no changes to trust or settings")
    if differences:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
