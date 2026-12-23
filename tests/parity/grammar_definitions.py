"""Compare grammar diagnostics and the definitions left available after an error."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from language_commands import BINARY, environment
from filetype_reports import language


QUERIES = {
    "bad-type": "(doesnotexist) @function\n",
    "field": "(pair nope: (string)) @function",
    "structure": "(number (object)) @number\n",
    "syntax": "(pair) @test\n)",
    "end": "(object",
    "capture": '((object) @a (#eq? @missing "test"))',
    "empty": "",
    "number": "(34)",
    "indent": "(object) @indent.begin\n",
    "second": "(object) @function\n  (other_kind) @variable\n",
    "unsupported": "(object) @indent.typo\n",
    "property": '((object) @indent.begin (#set! wrong "value"))\n',
    "predicate": "((object) @function.around (#not-supported!))",
    "offset": "((object) @function.around (#offset! @function.around 1 0 1 0))",
    "valid": "(object) @function.around\n",
}
PREDICATES = {
    "no-regex": '((number) @a (#match? @a))',
    "empty-equality": '((number) @a (#eq?))',
    "first-literal": '((number) @a (#eq? "no" "no"))',
    "pair": '((number) @a (number) @b (#eq? @a @b))',
    "invalid-regex": '((number) @a (#match? @a "["))',
    "regex": '((number) @a (#match? @a "^42$"))',
    "wrong-count": '((number) @a (#eq? @a "42" @a))',
    "no-property": '((number) @a (#is?))',
    "second-capture": '((number) @a (#match? @a @a))',
    "no-capture": '((number) @a (#any-of? "no"))',
    "capture-in-set": '((number) @a (#any-of? @a "yes" @a))',
    "no-items": '((number) @a (#any-of?))',
    "missing-key": '((number) @a (#set! @a))',
    "two-captures": '((number) @a (#set! @a "x" @a))',
    "three-literals": '((number) @a (#set! x y z))',
    "next-line": '(number) @b\n((number) @a (#eq?))',
    "unicode": '; hé 🌊\n  (bad_name) @a\n',
    "anonymous": '("unknown") @a\n',
    "quote": '("strange\\" x") @a\n',
    "unfinished": "(object\n",
    "begin": "(",
}
INDENT_RULES = {
    "missing-value": '((object) @indent.begin (#set! indent.match))',
    "two-properties": '((object) @indent.begin (#set! indent.match "p") (#set! indent.match "q"))',
    "text-test": '((object) @indent.begin (#match? @indent.begin "a"))',
}
QUERIES.update(PREDICATES)
QUERIES.update(INDENT_RULES)
DATA = {"bad.own": "{}", "good.sibling": "key = 1\n", "src.rs": "fn x() {}\n",
        "Cargo.toml": "[package]\n"}
VALID = language("sibling", extensions=["sibling"]) + '[languages.sibling.grammar]\nbuiltin="toml"\n'


def definition(name="test", provider="json", **settings):
    text = language(name, extensions=["own"])
    text += f"[languages.{name}.grammar]\n"
    if provider is not None:
        text += f"builtin={json.dumps(provider)}\n"
    return text + "".join(f"{key}={json.dumps(value)}\n" for key, value in settings.items())


def cases():
    for i, name in enumerate(("test", "Invalid", "py.abc", "X1", "123", "bad+id", "bad-name",
                              "_id", "bad name", "äöℹ", "x" * 130, "foo.2")):
        yield f"id-{i}", language(json.dumps(name, ensure_ascii=False), extensions=["own"])
    for provider in ("toml", "not-a-built-in", "python3", "cfg", "jsonc", "javascript", "plain", "gitcommit",
                     "markdown_inline", "dosini", "gitconfig", "confini", "diff", "jsx", ""):
        yield "builtin-" + provider, definition(provider=provider)
    for source in ("id_a", "id_z"):
        yield "chain-" + source, definition("id_m", source) + f'[languages.{source}.grammar]\nbuiltin="python"\n'
    yield "no-grammar", language("a", extensions=["first"]) + definition(provider="a")
    yield "bad-interpreter", language("test", extensions=["own"], shebangs=["bad cmd"])
    yield "empty-command", language("test", extensions=["own"]) + '[languages.test.lsp]\ncommand="  "\n'
    yield "bad-comment", language("test", extensions=["own"], comment="missing slot")
    yield "zero", language("test", extensions=["own"], indent_width=0)
    yield "several", '[languages.Legacy]\nextensions=["rs"]\n[languages.yy]\nshebangs=["bad cmd"]\n'
    yield "missing-library", definition(provider=None, path="absent.dylib")
    yield "inert", definition(provider=None, path="not-code.dylib")
    yield "missing-query", definition(provider=None, highlights=["missing.scm"])
    yield "no-parser", definition(provider=None, highlights=["valid.scm"])
    yield "indent-no-parser", definition(provider=None, indents=["indent.scm"])
    for kind in ("highlights", "indents", "textobjects", "injections"):
        for query in ("bad-type", "field", "structure", "syntax", "end", "capture", "empty",
                      "number", "second", "absent", "indent"):
            name = query + ".scm"
            yield kind + "-" + query, definition(**{kind: name if kind == "injections" else [name]})
    for key in PREDICATES:
        yield "predicate-" + key, definition(highlights=[key + ".scm"])
    for key in ("unsupported", "property", "predicate", *INDENT_RULES):
        yield "indent-" + key, definition(indents=[key + ".scm"])
    for key in ("valid", "offset", "predicate"):
        yield "textobject-" + key, definition(textobjects=[key + ".scm"])


CASES = dict(cases())


def run(exe, base, config, source):
    (config / "config.toml").write_text(source + VALID)

    def call(*arguments):
        result = subprocess.run([exe, *arguments], input=b"", capture_output=True, env=environment(base),
                                cwd=base, timeout=12)
        return result.returncode, result.stdout, result.stderr

    check = call("--check-config")
    assert check[0] in (0, 1)
    detect = call("language", "detect", "--json", *DATA)
    assert detect[0] == 0 and not detect[2], detect
    docs = list(map(json.loads, detect[1].splitlines()))
    assert [x["path"] for x in docs] == list(DATA)
    assert docs[1]["filetype"] == docs[1]["highlighter"] == "sibling"
    assert docs[2]["filetype"] == "rust"
    assert not (config / "trusted-grammars.json").exists()
    assert not (config / "grammar-cache").exists()
    return check, detect


def compare(red, names):
    with tempfile.TemporaryDirectory(prefix="rk-grammar-") as tmp:
        root = Path(tmp).resolve()
        files = {root / name: content.encode() for name, content in DATA.items()}
        old, new = root / "config/red", root / "config/red-k1"
        for config in (old, new):
            config.mkdir(parents=True)
            for name, content in QUERIES.items():
                files[config / (name + ".scm")] = content.encode()
            files[config / "not-code.dylib"] = b"inert text\n"
        for path, content in files.items():
            path.write_bytes(content)
        for name in names:
            before, expected = run(red, root, old, CASES[name])
            after, actual = run(BINARY, root, new, CASES[name])
            # Only the config root and executable named in the trust hint differ.
            message = before[1].replace(bytes(old) + b"/", bytes(new) + b"/")
            if name == "inert":
                assert b"not approved" in message and b"`red language trust " in message
                message = message.replace(b"`red language trust ", b"`red-k1 language trust ")
            assert after == (before[0], message, before[2]), (name, before, after)
            assert actual == expected, (name, expected, actual)
        for path, content in files.items():
            assert path.read_bytes() == content
    print(f"{len(names)} config checks and {len(names) * len(DATA)} exact filetype reports matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
