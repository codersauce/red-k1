"""Compare portable indentation fixtures and byte-accurate validation failures."""

import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli_report import capture
from terminal_test import BINARY


def documents():
    row = dict(name="nested", language="python", source="if ok:\n\n", line=1, expected=4)
    yield [row]
    yield [dict(row, expected=1)]
    # A missing query must be found before running even the first decision.
    yield [dict(row, expected=1), dict(row, language="unknown")]
    yield [dict(row, line=7)]
    yield []
    yield [dict(row, width=0)]
    yield [dict(row, width=1200)]
    yield [dict(row, extra=4)]
    yield [row, dict(row, more=0)]
    yield [dict(row, expected="4")]
    for value in ([], None, 3, list(row.values())):
        yield [value]
    yield {}
    yield True
    yield [dict(row, name="🌊", new_column=2)]
    yield [dict(row, line=0, expected=0)]
    yield [dict(row, source="if ok:\n\tif ready:\n\n", line=2, expected=8)]
    yield [dict(row, width="4")]
    yield [dict(row, source="if ok:\r\n\r\n")]
    for field in row:
        yield [{k: value for k, value in row.items() if k != field}]
        for value in (None, 3.5, True, -1, {}, []):
            yield [dict(row, **{field: value})]
    for value in (0, 2**31 - 1, 2**31, 2**32, 2**63 - 1, 2**63, 2**64 - 1):
        for field in ("line", "expected"):
            yield [dict(row, **{field: value})]


def fixtures():
    for doc in documents():
        yield json.dumps(doc, indent=2, ensure_ascii=False)
    yield from (
        "", "[]!", "[oops", "[{},]", "[{nope}]", '["xx]', '[{"name":',
        '[{"name":"x","name":"abc"}]', '[{"source":"unnamed"}]', "[null, false]",
        "[", "[[", "[{", '[{"na', '[{"name"', '[{"name"]', '[{"name":"hi"', '[{"name":"hi",',
        '[{"name":"hi",}', '[{"name":o}', r'[{"name":"\x"}]', '[{"name":"hi", "language":true}',
        '[{"name":"水", "line":1.4}]', "[tru", "[fa", "[nul", "[truee]", "[0-1]", "[1e+]",
        "[null,]", '["x"', '[["x"', '[["x",]', "[[],]", "[] []", "argh", "     ",
        r'["x\uD800"]', '[{"name":"\n"}]', r'[{"name":"\u123z"}]', '[{"line":-0}]', '[{"line":01}]',
        '[{"line":1e50}]', '[{"line":18446744073709551616}]',
    )


CUSTOM = {
    "empty-file": ("", 0),
    "blank-line": ("\n", 0),
    "simple": ('"{" @indent.begin', 4),
    "hit": ('("{" @indent.begin (#eq? @indent.begin "{"))', 4),
    "miss": ('("{" @indent.begin (#eq? @indent.begin "["))', 0),
    "inverse": ('("{" @indent.begin (#not-eq? @indent.begin "{"))', 0),
    "regex": ('("{" @indent.begin (#match? @indent.begin "^.$"))', 4),
    "regex-false": ('("{" @indent.begin (#match? @indent.begin "a"))', 0),
    "not-regex": ('("{" @indent.begin (#not-match? @indent.begin "a"))', 4),
    "one": ('("{" @indent.begin (#any-of? @indent.begin "[" "{"))', 4),
    "two": ('("{" @indent.begin (#not-any-of? @indent.begin "[" "{"))', 0),
    "group": ('("{" @indent.begin (#set! indent.match "a") (#eq? @indent.begin "{"))', 4),
    "groups": ('("{" @indent.begin (#set! indent.match "a") (#set! indent.match "b"))', 4),
    "join": ('("{" @indent.begin (#set! indent.match "a") (#eq? @indent.begin "["))', 0),
    "multi": ('("{" @indent.begin (#match? @indent.begin ".") (#not-eq? @indent.begin "{"))', 0),
    "reg-decl": ('("{" @indent.begin (#eq? @indent.begin @indent.begin))', 4),
    "inverse-decl": ('("{" @indent.begin (#not-eq? @indent.begin @indent.begin))', 0),
}


def conditional_indents(red):
    with tempfile.TemporaryDirectory(prefix="rk-query-indent-") as tmp:
        root = Path(tmp).resolve()
        env = dict(HOME=str(root), PATH="/usr/bin:/bin", TERM="xterm-256color",
                   XDG_CONFIG_HOME=str(root / "config"), XDG_STATE_HOME=str(root / "state"))
        for host in ("red", "red-k1"):
            path = root / "config" / host
            path.mkdir(parents=True)
            (path / "config.toml").write_text(
                '[languages.demo.grammar]\nbuiltin="json"\nindents=["demo.scm"]\n'
            )
        for name, (query, width) in CUSTOM.items():
            item = dict(name=name, language="demo", source="{\n\n}", line=1, expected=width, width=4)
            (root / "fixture.json").write_text(json.dumps([item]))
            for host in ("red", "red-k1"):
                (root / "config" / host / "demo.scm").write_text(query)
            args = ["language", "check-indent", "fixture.json"]
            old = capture([red, *args], root, env)
            new = capture([BINARY, *args], root, env)
            assert old[0] == 0 and old == new, (name, query, old, new)
    print(f"{len(CUSTOM)} conditional indentation cases matched.")


def rust_sources():
    # Cover the editor's Rust syntax cases independently of bundled.json.
    # A Keep decision in the raw string below preserves the two typed spaces.
    cases = (
        ("nested", "fn wrap() {\n    if pos.x > 0 {\n\n}", 2, 8),
        ("body", "fn wrap() {\n    if ready {\n        work();\n\n}", 3, 8),
        ("close", "fn wrap() {\n    if ready {\n        work();\n        }\n}", 3, 4),
        ("after", "fn wrap() {\n    if ready {\n        work();\n    }\n\n}", 4, 4),
        ("argument", "fn wrap() {\n    call(\n\n    );\n}", 2, 8),
        ("blank", "fn wrap() {\n\n\n}", 2, 4),
        ("string", 'fn wrap() {\n    let s = r###"{[("###;\n\n}', 2, 4),
        ("comment", "fn wrap() {\n    // {[(\n\n}", 2, 4),
        ("closed", "fn wrap() {\n    if ready {}\n\n}", 2, 4),
        ("field", "        let isolated_client = Self {\n            state: Arc::new(ModelClientState {\n"
                  "            }),\n            \n        };", 3, 12),
        ("call", "fn f() {\n    let value = wrap(Inner {\n    });\n    \n}", 3, 4),
        ("calls", "fn f() {\n    let value = outer(inner(Inner {\n    }));\n    \n}", 3, 4),
        ("spaced", "fn f() {\n    let value = wrap(Inner {\n    } );\n    \n}", 3, 4),
        ("grouped", "fn f() {\n    outer(\n        inner(Inner {\n        }));\n    \n}", 4, 4),
        ("stacked", "fn f() {\n    outer(\n        inner(\n            value,\n        ));\n    \n}", 5, 4),
        ("literal", 'fn f() {\n    let s = r#"hello\n  world\n"#;\n}', 2, 2),
        ("accent", "fn f() {\n    // café\n\n}", 2, 4),
        ("identifier", "fn f() {\n    if café {\n\n}", 2, 8),
        ("emoji", "fn f() {\n    // 🦀\n\n}", 2, 4),
    )
    for name, source, line, expected in cases:
        yield dict(name=name, language="rust", source=source, line=line, expected=expected)


def bundled_indents(red):
    rows = json.loads((Path(__file__).resolve().parents[1] / "indent.json").read_text())
    rows += [dict(row, language="jsonc") for row in rows if row["language"] == "json"]
    rows.extend(rust_sources())
    with tempfile.TemporaryDirectory(prefix="rk-query-bundled-") as tmp:
        root = Path(tmp)
        env = dict(HOME=tmp, PATH="/usr/bin:/bin", TERM="xterm-256color",
                   XDG_CONFIG_HOME=tmp + "/config", XDG_STATE_HOME=tmp + "/state")
        path = root / "fixture.json"
        for row in rows:
            for ending in ("\n", "\r\n", "\r"):
                # The fixture runner indexes LF rows. A lone CR does not
                # create the requested second or later line.
                source = row["source"].replace("\n", ending)
                for delta in (0, 1):
                    item = dict(row, source=source, expected=row["expected"] + delta)
                    data = json.dumps([item]).encode()
                    path.write_bytes(data)
                    args = ["language", "check-indent", path.name]
                    old = capture([red, *args], root, env)
                    new = capture([BINARY, *args], root, env)
                    assert old == new, (item, old, new)
                    assert path.read_bytes() == data
                    if ending == "\r":
                        assert old[0] == 1 and b"target line is out of range" in old[2], (item, old)
                    elif delta:
                        assert old[0] == 1 and f"Columns({row['expected']})".encode() in old[2], (item, old)
                    else:
                        assert old[0] == 0, (item, old)
    print(f"{6 * len(rows)} indentation decisions and expected errors matched for "
          f"{len({r['language'] for r in rows})} language IDs.")


def compare(red):
    with tempfile.TemporaryDirectory(prefix="rk-indent-") as tmp:
        root = Path(tmp)
        env = dict(HOME=tmp, PATH="/usr/bin:/bin", TERM="xterm-256color",
                   XDG_CONFIG_HOME=tmp + "/config", XDG_STATE_HOME=tmp + "/state")
        path = root / "fixture.json"
        for count, text in enumerate(fixtures(), 1):
            path.write_bytes(text.encode())
            args = ["language", "check-indent", path.name]
            old = capture([red, *args], root, env)
            new = capture([BINARY, *args], root, env)
            assert old[0] in (0, 1) and old == new, (text, old, new)
            assert path.read_bytes() == text.encode()
    print(f"{count} indentation reports, error locations and statuses matched.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    reference = parser.parse_args().red.resolve()
    compare(reference)
    bundled_indents(reference)
    conditional_indents(reference)
