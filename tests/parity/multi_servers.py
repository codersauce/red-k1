"""Compare language service fan-out using local recorders and disposable text."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from git_dashboard import settle
from tool_selection import FIXTURE
from welcome import BINARY, first_launch

FILE = "two.dualtest"
EXT = 'file_extensions=["dualtest"]'
EXACT = 'filenames=["two.dualtest"]'
BEFORE, AFTER = "dummy\n", "dummy!\n"
BOTH = {"alfa": "alpha-doc", "zulu": "zulu-doc"}
CASES = {
    "extensions": BOTH, "filenames": BOTH, "exact-first": {"zulu": "zulu-doc"},
    "other": {"alfa": "alpha-doc"}, "disabled": {}, "inverted": BOTH,
    "duplicate": BOTH, "distinct-ids": BOTH, "local": {"alfa": "alpha-doc", "zulu": "zulu"},
    "shared": {"alfa": "alpha-doc", "zulu": "packdoc"},
    "pack": {"alfa": "alpha-doc", "zulu": "packdoc"},
    "only-zulu": {"zulu": "zulu-doc"},
    "both-local": {"alfa": "alfa", "zulu": "zulu"},
    "format": BOTH, "secondary-format": BOTH,
}


def recorder(root, case, name):
    kind = "unsupported" if case == "secondary-format" and name == "alfa" else "selection"
    args = ["-B", str(FIXTURE), str(root), kind, name]
    return f"command={json.dumps(sys.executable)}\nargs={json.dumps(args)}\n"


def settings(root, case):
    result = []
    order = ("alfa", "zulu") if case == "inverted" else ("zulu", "alfa")
    for server in order:
        if case == "pack" and server == "zulu":
            continue
        if case == "both-local" or (case == "local" and server == "zulu"):
            result.append(f'[languages.{server}]\nextensions=["dualtest"]\n[languages.{server}.lsp]')
            result.append(recorder(root, case, server))
            continue
        result.extend((f"[lsp.servers.{server}]", recorder(root, case, server)))
        language = BOTH[server]
        selector = EXT
        if case == "filenames" or (case == "exact-first" and server == "zulu"):
            selector = EXACT
        if case == "only-zulu" and server == "alfa":
            selector = 'file_extensions=["other"]'
        if case in ("other", "shared") and server == "zulu":
            selector = 'file_extensions=["other"]'
        if case in ("duplicate", "distinct-ids"):
            doc = f'language_id="{language}",{selector}'
            next_id = language if case == "duplicate" else "other"
            result.append('documents=[{' + doc + '},{language_id="' + next_id + '",file_extensions=[".DUALTEST"]}]')
        else:
            result.extend((f'language_id="{language}"', selector))
    if case == "shared":
        result.append('[languages.packdoc]\nextensions=["dualtest"]\n[languages.packdoc.lsp]\nserver="zulu"')
    return "\n".join(result) + "\n"


def install(root, env, exe):
    folder = root / "pack"
    folder.mkdir()
    (folder / "red-plugin.toml").write_text("""[plugin]
id="paired-pack"
name="Paired test"
version="0.1.0"
red_api="^0.23.0"

[languages.packdoc]
extensions=["dualtest"]
[languages.packdoc.lsp]
server="zulu"
""" + recorder(root, "pack", "zulu"))
    subprocess.run([exe, "plugin", "install", "--path", folder], cwd=root, env=env,
                   input=b"", capture_output=True, check=True, timeout=10)


def record(root, name):
    path = root / name
    if not path.is_file():
        return []
    rows = (json.loads(line) for line in path.read_text().splitlines() if line.endswith("}"))
    result = []
    for row in rows:
        kind = row.get("method", "").removeprefix("textDocument/")
        if kind not in ("didOpen", "didChange", "didSave", "didClose", "formatting"):
            continue
        params = row["params"]
        doc = params["textDocument"]
        body = doc.get("text", params.get("text", params.get("contentChanges")))
        result.append((kind, doc["uri"], doc.get("version"), doc.get("languageId"), body))
    return result


RELOAD = {
    "enable": ("other", "extensions"), "disable": ("extensions", "other"),
    "add-first": ("only-zulu", "extensions"), "drop-first": ("extensions", "only-zulu"),
    "reload": ("extensions", "extensions"),
}
SAVE_AS = {"save-first": "format", "save-second": "secondary-format"}
CASES.update({name: BOTH for name in (*RELOAD, *SAVE_AS)})


def trial(exe, rust, case):
    start, finish = RELOAD.get(case, (case, case))
    destination = "new.dualtest" if case in SAVE_AS else FILE
    start = SAVE_AS.get(case, start)
    formatter = {"format": "alfa", "secondary-format": "zulu"}.get(start)
    before, after = CASES[start], CASES[finish]

    def setup(root, env):
        base = root / ("config/red" if rust else "config/red-k1")
        base.mkdir(parents=True)
        (base / "config.toml").write_text(settings(root, start))
        if start == "pack":
            install(root, env, exe)

    opts = ["lsp.enabled=" + str(case != "disabled").lower(), "key_hints.enabled=false",
            "completion.auto_trigger=false", "formatting.provider=lsp",
            "formatting.on_save=" + str(formatter is not None).lower()]
    with first_launch(exe, rust, name=FILE, content=BEFORE, prepare=setup,
                      expect_welcome=False, options=opts) as (ed, cfg):
        root = cfg.parents[1]
        src, dst = root / FILE, root / destination
        expected = {name: [] for name in BOTH}

        def event(names, kind, path, version=None, text=None):
            for name, language in names.items():
                identity = language if kind == "didOpen" else None
                expected[name].append((kind, path.as_uri(), version, identity, text))

        def wait(names):
            ed.wait(lambda: all(len(record(root, name)) >= len(expected[name]) for name in names), timeout=6)
            for name in names:
                actual = record(root, name)
                assert actual == expected[name], (case, name, actual, expected[name])

        ed.sees("dummy")
        event(before, "didOpen", src, 1, BEFORE)
        wait(before)
        ed.send("A!\x1b", frame=False)
        ed.sees("dummy!")
        ed.wait(lambda: "NORMAL" in ed.lines[ed.rows - 1])
        event(before, "didChange", src, 2, [{"text": AFTER}])
        wait(before)
        assert src.read_bytes() == BEFORE.encode()
        if case in RELOAD:
            (cfg / "config.toml").write_text(settings(root, finish))
            ed.send(":languages reload\r", frame=False)
            ed.sees("reloaded")
            for name in after.keys() - before.keys():
                event({name: after[name]}, "didOpen", src, 1, AFTER)
            wait(after)

        for index, (old, text) in enumerate(((BEFORE, AFTER), (AFTER, BEFORE))):
            if index == 1:
                ed.send("u")
                ed.wait(lambda: "dummy!" not in ed.screen)
                for name, language in after.items():
                    version = 3 if name in before and dst == src else 2
                    event({name: language}, "didChange", dst, version, [{"text": BEFORE}])
                wait(after)
            frame = ed.frames
            if index == 0 and dst != src:
                event(before, "didClose", src)
                event(after, "didOpen", dst, 1, AFTER)
                ed.send(f":w {destination}\r", frame=False)
            else:
                ed.send(":w\r" if formatter and dst == src else ":w!\r", frame=False)
            ed.wait_for_write(dst, after=frame, previous=old.encode())
            assert dst.read_bytes() == text.encode()
            if src != dst:
                assert src.read_bytes() == BEFORE.encode()
            if formatter and (index == 0 or dst == src):
                event({formatter: after[formatter]}, "formatting", dst)
            event(after, "didSave", dst, text=text)
            wait(after)
        ed.send(":bd\r", frame=False)
        event(after, "didClose", dst)
        wait(after)
        settle(ed, 0.12)
        wait(BOTH)
        active = {name for name in BOTH if (root/name).exists() or (root/("started-"+name)).exists()}
        assert active == before.keys() | after.keys(), (case, active)
        counts = [row[0] for rows in expected.values() for row in rows]
        calls = counts.count("formatting")
        return counts.count("didOpen"), len(counts) - calls, calls


def compare(red, cases):
    attachments = requests = messages = 0
    for case in cases:
        original = trial(red, True, case)
        actual = trial(BINARY, False, case)
        assert original == actual, (case, original, actual)
        attachments += actual[0]
        messages += actual[1]
        requests += actual[2]
    print(len(cases), "histories,", attachments, "attachments,", messages, "document messages,",
          requests, "format requests and", len(cases) * 2, "checked saves.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
