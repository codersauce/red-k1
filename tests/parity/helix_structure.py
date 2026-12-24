"""Check Helix selections against the document language, including Vim overrides."""

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch


@dataclass(frozen=True)
class Case:
    filename: str
    text: str
    keys: tuple
    removed: str
    config: str = ""
    error: str = ""


FIRST = "fn first() { a(); }"
NEXT = "fn next() { b(); }"
RUST = f"// header\n{FIRST}\n{NEXT}\n"
JSON = '{"one":1,"two":2}\n'
OVERRIDE = '[languages.rust.grammar]\nbuiltin="rust"\ntextobjects=["vim.scm"]\n'
ALIAS = '[languages.demo]\nextensions=["demo"]\n[languages.demo.grammar]\nbuiltin="rust"\n'
MISSING = "Syntax-tree is not available in current buffer"
CASES = {
    "rust": Case("sample.rs", RUST, ("]f",), FIRST),
    "custom-motion": Case("sample.rs", RUST, ("]f",), FIRST, OVERRIDE),
    "custom-object": Case("sample.rs", RUST, ("j", "maf"), FIRST, OVERRIDE),
    "custom-inner": Case("sample.rs", RUST, ("j11l", "mif"), "{ a(); }", OVERRIDE),
    "custom-skip": Case("sample.rs", RUST, ("2]f",), NEXT, OVERRIDE),
    "custom-back": Case("sample.rs", RUST, ("2]f", "[f"), FIRST, OVERRIDE),
    "other-name": Case("sample.demo", RUST, ("]f",), "/", ALIAS),
    "other-object": Case("sample.demo", RUST, ("j", "maf"), "f", ALIAS),
    "jsonc": Case("sample.jsonc", JSON, ("]e",), "{"),
    "json": Case("sample.json", JSON, ("]e",), '"one":1'),
    "missing": Case("sample.txt", "abc\ndef\n", ("]f",), "a", error=MISSING),
    "missing-object": Case("sample.txt", "abc\ndef\n", ("maf",), "a"),
}

for language, file, comment, function in (
    ("bash", "file.sh", "#", "demo() { echo ok; }"),
    ("fish", "file.fish", "#", "function demo\n  echo ok\nend"),
    ("lua", "file.lua", "--", "local function demo(n)\n  return n\nend"),
    ("python", "file.py", "#", "def demo(n):\n    return n + 1"),
    ("javascript", "file.js", "//", "function demo(n) { return n; }"),
    ("jsx", "file.jsx", "//", "function Demo() { return <span />; }"),
    ("typescript", "file.ts", "//", "function demo(n: string) { return n; }"),
    ("tsx", "file.tsx", "//", "function Demo() { return <span />; }"),
):
    CASES[language] = Case(file, f"{comment} header\n{function}\n", ("]f",), function)

for ext in ("ts", "tsx"):
    CASES["type-" + ext] = Case("file." + ext, "// header\ninterface A { name: string }\n",
                                 ("]t",), "interface A { name: string }")
CASES["toml"] = Case("file.toml", "# head\none = 1\ntwo = 2\n", ("]e",), "one = 1")
CASES["yaml"] = Case("file.yaml", "# head\none: 1\ntwo: 2\n", ("]e",), "one: 1")

# A language ID can use an unexpected grammar. Exercise query errors
# without a native library. The original caret must stay put on failure.
for lang in ("c", "c-sharp", "c_sharp", "cpp", "go", "java", "kotlin", "php", "swift"):
    config = (f'[languages.{lang}]\nextensions=["demo"]\n'
              f'[languages.{lang}.grammar]\nbuiltin="rust"\n')
    CASES["mismatch-" + lang] = Case("sample.demo", RUST, ("]f", "]f"), "/", config, "Query error at")
CASES["mismatch-rust"] = Case("sample.rs", JSON, ("]f",), "{",
                               '[languages.rust.grammar]\nbuiltin="json"\n', "Query error at")


C_FUNC = "int first(void) { return 1; }"
C_SOURCE = f"// header\n{C_FUNC}\nint next(void) {{ return 2; }}\n"
C_CONFIG = '[languages.c]\nextensions=["c"]\n[languages.c.grammar]\npath="fixture.so"\nsymbol="tree_sitter_c"\n'
NATIVE = {
    "native-c-motion": Case("demo.c", C_SOURCE, ("]f",), C_FUNC, C_CONFIG),
    "native-c-object": Case("demo.c", C_SOURCE, ("j", "maf"), C_FUNC, C_CONFIG),
    "native-c-body": Case("demo.c", C_SOURCE, ("j17l", "mif"), "{ return 1; }", C_CONFIG),
    "native-c-override": Case("demo.c", C_SOURCE, ("]f",), C_FUNC, C_CONFIG + 'textobjects=["vim.scm"]\n'),
}


def trial(exe, reference, home, case, grammar):
    def prepare(root, env):
        cfg = root / "config" / ("red" if reference else "red-k1")
        cfg.mkdir(parents=True)
        (cfg / "config.toml").write_text('editing_model="helix"\n' + case.config)
        if "vim.scm" in case.config:
            kind = "function_definition" if grammar else "function_item"
            (cfg / "vim.scm").write_text(f"({kind}) @function.outer\n")
        if grammar:
            data, digest = grammar
            module = cfg / "fixture.so"
            module.write_bytes(data)
            result = subprocess.run([exe, "language", "trust", module], cwd=root, env=env, check=True,
                                    capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
            assert digest.encode() in result.stdout
            record = json.loads((cfg / "trusted-grammars.json").read_bytes())
            assert record["grammars"] == {str(module): digest}

    path = home / case.filename
    frames, writes = [], []
    flags = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    with first_launch(exe, reference, home=home, name=case.filename, content=case.text,
                      options=flags, prepare=prepare, expect_welcome=False) as (ed, _):
        ed.sees(" NOR ")
        for key in ("", *case.keys, "d", ":w!\r", "u", ":w!\r"):
            if key:
                prior = ed.frames
                ed.send(key, frame=False)
                if key in ("d", "u"):
                    ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
                elif key.startswith(":w"):
                    previous = writes[-1] if writes else case.text.encode()
                    ed.wait_for_write(path, after=prior, previous=previous)
                    ed.saved(path)
                    writes.append(path.read_bytes())
                elif case.error:
                    ed.sees(case.error)
            settle(ed, .13)
            frames.append(saved_grid(ed, path))
    assert case.text.count(case.removed) >= 1
    edited = case.text.replace(case.removed, "", 1).encode()
    assert writes == [edited, case.text.encode()], (case, reference, writes)
    return frames


def compare(red, names, grammar):
    matched = count = 0
    for name in names:
        case = NATIVE[name] if name in NATIVE else CASES[name]
        native = grammar if name in NATIVE else None
        with tempfile.TemporaryDirectory(prefix="rk-helix-query-", dir="/tmp") as temp:
            home = Path(temp).resolve() / "work"
            expected = trial(red, True, home, case, native)
            home.rename(home.with_name("reference"))
            actual = trial(BINARY, False, home, case, native)
            for key, before, after in zip(("start", *case.keys, "d", "save", "u", "saved undo"),
                                          expected, actual, strict=True):
                count += 1
                if issue := difference(before, after):
                    print(name, key, issue)
                else:
                    matched += 1
    print(f"{len(names)} Helix query cases, {matched}/{count} styled screens and {2*len(names)} saves per editor.")
    if matched != count:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--native-c", type=Path, help="An explicitly trusted local C grammar to test in fresh profiles")
    parser.add_argument("--sha256", help="Expected digest of the local grammar")
    args = parser.parse_args()
    grammar = None
    if args.native_c is not None or args.sha256 is not None:
        if not (args.native_c and args.sha256):
            parser.error("Specify both --native-c and --sha256")
        data = args.native_c.read_bytes()
        if hashlib.sha256(data).hexdigest() != args.sha256:
            parser.error("C grammar bytes differ from the expected digest")
        grammar = data, args.sha256
    names = args.cases or [*CASES, *(NATIVE if grammar else ())]
    if any(name in NATIVE for name in names) and not grammar:
        parser.error("Native cases require --native-c and --sha256")
    compare(args.red.resolve(), names, grammar)
