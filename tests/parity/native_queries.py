"""Compare parser replacements, inherited queries and optional object fallbacks.

Only the C case represents the grammar's real language. The other registrations
test compatibility checks by deliberately supplying the same C grammar.
"""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from helix_structure import C_SOURCE
from native_fixture import add_native_c, approve, read_native_c
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch
from cli_report import capture


DEFINITIONS = (
    "rust", "python", "json", "jsonc", "html", "bash", "toml", "cpp",
    "javascript", "lua", "powershell", "blood", "markdown", "go", "c", "demo",
)
QUERIES = {
    "highlights": "(comment) @comment",
    "textobjects": "(comment) @comment.outer",
    "indents": '"{" @indent.begin',
    "injections": "(comment) @injection.content",
}
SOURCE = C_SOURCE.encode()
WITHOUT_COMMENT = SOURCE.removeprefix(b"// header")
OBJECTS = (
    "cpp", "python", "c", "go", "c_sharp", "c-sharp", "java", "swift", "css",
    "svelte", "vue", "kotlin", "html", "json", "powershell", "blood", "php",
)
CASES = {key: (key, "dak", False, WITHOUT_COMMENT if key in ("c", "css") else SOURCE)
         for key in OBJECTS}
CASES.update({
    "explicit": ("cpp", "dak", True, WITHOUT_COMMENT),
    "mismatched-function": ("cpp", "jdaf", False, SOURCE),
    "function": ("c", "jdif", False, SOURCE.replace(b"return 1;", b"")),
})


def definition(cfg, lang, fields):
    text = (f'[languages.{lang}]\nextensions=["unit"]\n[languages.{lang}.grammar]\n'
            'path="fixture.so"\nsymbol="tree_sitter_c"\n')
    for key in fields:
        (cfg / f"{key}.scm").write_text(QUERIES[key] + "\n")
        label = f'"{key}.scm"'
        value = label if key == "injections" else f"[{label}]"
        text += f"{key}={value}\n"
    (cfg / "config.toml").write_text(text)
    return text


def checks(exe, reference, home, grammar):
    folder = home / "config" / ("red" if reference else "red-k1")
    folder.mkdir(parents=True)
    env = dict(HOME=str(home), TERM="xterm-256color", PATH="/usr/bin:/bin",
               **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("CONFIG", "STATE", "CACHE", "DATA")})
    record = approve(exe, home, folder, env, grammar)
    approval = record.read_bytes()
    reports = {}
    for lang in DEFINITIONS:
        # Each step replaces one more inherited query. Markdown also
        # inherits a query for embedded languages.
        for count in range(5 if lang == "markdown" else 4):
            text = definition(folder, lang, list(QUERIES)[:count])
            status, out, err = capture([exe, "--check-config"], home, env)
            assert status in (0, 1) and (status == 1) == (b"CFG401" in out)
            assert record.read_bytes() == approval and (folder / "config.toml").read_text() == text
            reports[lang, count] = status, out.replace(bytes(folder), b"<config>"), err
    return reports


def edit(exe, reference, home, grammar, case):
    lang, key, custom, expected = case

    def prepare(root, env):
        folder = root / "config" / ("red" if reference else "red-k1")
        folder.mkdir(parents=True)
        definition(folder, lang, ("highlights", "textobjects") if custom else ("highlights",))
        approve(exe, root, folder, env, grammar)

    path = home / "file.unit"
    frames, writes = [], []
    with first_launch(exe, reference, home=home, name=path.name, content=C_SOURCE, prepare=prepare,
                      expect_welcome=False, options=["key_hints.enabled=false", "formatting.on_save=false"]) as (ed, cfg):
        store = cfg / "trusted-grammars.json"
        approved = store.read_bytes()
        ed.sees("NORMAL")
        for step in ("", key, ":w!\r", "u", ":w!\r"):
            if step:
                before = ed.frames
                ed.send(step, frame=False)
                if step.startswith(":w"):
                    # The configuration warning can clip the word "written".
                    # The filename and counts still identify this write.
                    content = expected if not writes else SOURCE
                    lines = content.count(b"\n")
                    notice = f'✓ "{path}" {lines}L, {len(content)}B'
                    ed.wait(lambda: ed.frames > before and ed.lines.get(ed.rows, "").startswith(notice))
                    writes.append(path.read_bytes())
                elif expected != SOURCE:
                    ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
                elif step == key:
                    ed.sees("text object not found")
            settle(ed, .14)
            frames.append(saved_grid(ed, path))
        assert writes == [expected, SOURCE], (lang, key, reference, writes)
        assert store.read_bytes() == approved
    return frames


def compare(red, grammar, names):
    with tempfile.TemporaryDirectory(prefix="rk-native-", dir="/tmp") as tmp:
        home = Path(tmp).resolve() / "work"
        before = checks(red, True, home, grammar)
        home.rename(home.with_name("reference"))
        after = checks(BINARY, False, home, grammar)
        different = [key for key in before if before[key] != after[key]]
        if different:
            print(different[0], before[different[0]], after[different[0]])
        assert before == after, different
        print(f"{len(after)} native configuration reports matched, {sum(x[0] for x in after.values())} invalid.")
    total = errors = 0
    for name in names:
        with tempfile.TemporaryDirectory(prefix="rk-native-", dir="/tmp") as tmp:
            home = Path(tmp).resolve() / "work"
            old = edit(red, True, home, grammar, CASES[name])
            home.rename(home.with_name("reference"))
            new = edit(BINARY, False, home, grammar, CASES[name])
            for step, (a, b) in enumerate(zip(old, new, strict=True)):
                total += 1
                if gap := difference(a, b):
                    print(name, step, gap)
                    errors += 1
    print(f"{len(names)} object histories, {total-errors}/{total} styled screens and {len(names)*2} saves per editor.")
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    add_native_c(parser, required=True)
    args = parser.parse_args()
    compare(args.red.resolve(), read_native_c(parser, args), args.cases or CASES)
