"""Check the exact Vim edits and undo for 17 bundled syntax IDs."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare


# The two bars bound the body that dif should remove. Keep the final
# newline for body edits. Removing the whole last function with daf also
# consumes the preceding line break.
FUNCTIONS = {
    "rs": "fn greet(name: &str) { |wave(name);| }",
    "blood": "fn greet(name: str) { |wave(name)| }",
    "js": "function greet(name) { |wave(name);| }",
    "jsx": "function Greet(name) { |return <div title={name}/>;| }",
    "ts": "function greet(name: string) { |wave(name);| }",
    "tsx": "function Greet(name: string) { |return <div title={name}/>;| }",
    "py": "def greet(name):\n    |wave(name)|",
    "lua": "function greet(name)\n  |wave(name)|\nend",
    "fish": "function greet\n|    echo hello|\nend",
    "sh": "greet() { |echo hello;| }",
    "ps1": "function Greet { |Write-Host hello| }",
    "html": "<p>|say <b>hello</b> now|</p>",
}
EXAMPLES = {
    "toml": "items = [42, 7, 19]",
    "yaml": "items: [42, 7, 19]",
    "json": '{"items": [42, 7, 19]}',
    "jsonc": '{"items": [42, 7, 19]}',
}
COMMENT = {name: "#" for name in ("toml", "yaml", "py", "sh", "ps1", "fish")}
COMMENT["lua"] = "--"
CASES = {}
for ext, example in {**FUNCTIONS, **EXAMPLES}.items():
    mark = COMMENT.get(ext, "//")
    header = "<!-- café 🌊 -->" if ext == "html" else f"{mark} café 🌊"
    text = example.replace("|", "")
    source = f"{header}\n{text}\n"
    CASES[ext + "-comment"] = source, ["dak"], f"\n{text}\n"
    # HTML only defines the outer comment. Lua captures its leading space.
    remainder = header if ext == "html" else "--" if ext == "lua" else mark + " "
    CASES[ext + "-inside"] = source, ["dik"], f"{remainder}\n{text}\n"
    if ext in FUNCTIONS:
        start, body, end = example.split("|")
        CASES[ext + "-body"] = source, ["j", "dif"], f"{header}\n{start}{end}\n"
        CASES[ext + "-jump"] = source, ["]f", "x"], f"{header}\n{text[1:]}\n"
        CASES[ext + "-function"] = source, ["j", "daf"], header

for ext in ("ts", "tsx"):
    CASES[ext + "-interface"] = ("interface Example { first: string; last: number }\n", ["dic"],
                                 "interface Example {  }\n")
    CASES[ext + "-type"] = "type Example = { first: string; last: number };\n", ["dac"], ""
for ext in ("js", "jsx", "ts", "tsx"):
    CASES[ext + "-call"] = "send(alpha, next(é), beta);\n", ["14l", "dim"], "send(alpha, next(), beta);\n"
    CASES[ext + "-swap"] = "function make(first, next) {}\n", ["14l", " ]a"], "function make(next, first) {}\n"
for ext in ("py", "js", "ts", "lua", "rs"):
    CASES[ext + "-unicode-call"] = "send(alpha, next('é'), beta)\n", ["dam"], "\n"
CASES.update({
    "md-heading": ("# Hello 🌊\n\nworld\n", ["dic"], "# \n\nworld\n"),
    "md-underline": ("Hello 🌊\n--------\n\nworld\n", ["dac"], "\nworld\n"),
    "md-break": ("before\n\n---\n\nafter\n", ["2j", "dac"], "before\n\n\nafter\n"),
    "html-inner": ("<section><p>one</p><p>two</p></section>\n", ["dic"], "<section></section>\n"),
    "ps1-class": ("class Greeter { [void] Hi() { Write-Host hello } }\n", ["dic"], "class Greeter {  }\n"),
    "toml-swap": ("items = [42, 7, 19]\n", ["9l", " ]a"], "items = [7, 42, 19]\n"),
    "py-method": ("class Greeter:\n    def greet(self):\n        wave()\n", ["dic"], "class Greeter:\n    \n"),
    "fish-call": ("echo hello world\n", ["dam"], "\n"),
    "lua-inline": ("--[[ café 🌊 ]]\nprint('hello')\n", ["dik"], "--[[]]\nprint('hello')\n"),
})
UNCHANGED = {"html-inside"}


def launch(name):
    return dict(filename="sample." + name.partition("-")[0], wait_for_edit=name not in UNCHANGED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=launch, unchanged=UNCHANGED)
