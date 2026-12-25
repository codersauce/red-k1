"""Copy rendered Markdown from a plugin response and verify the paste and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_selection import Case, compare

CASES = {}


def add(name, source, copied, width=42, *, steps=("v", "G", "y"), kind="agent", lines=False):
    CASES[name] = Case(source, steps, copied, lines, "markdown", kind=kind, width=width)


def code(name, source, copied, **kw):
    add("code-" + name, source, copied, **kw)


BASH = "```bash\n/game\n\npwd\n```"
BODY = "/game\n\npwd"
code("empty-row", BASH, BODY)
code("line", BASH, BODY, steps=("V", "G", "y"), lines=True)
code("first", BASH, "/game", steps=("v", "$", "y"))
code("last", BASH, "pwd", steps=("G", "0", "v", "$", "y"))
code("search", BASH, "pwd", steps=("/pwd", "\r", "v", "$", "y"))
code("plain", BASH, BODY, kind="text")
code("rust", "```rust,ignore\nfn main() {\n    let x = 32;\n}\n```", "fn main() {\n    let x = 32;\n}")
code("literal", "```\n[[url]](file.txt) ⭐\t*em*\n```", "[[url]](file.txt) ⭐    *em*")
code("indent", "Para\n\n    no indent\n    ya\n\nAfter", "Para\n\nno indent\nya\n\nAfter")
code("tildes", "~~~bat\n" + "abcdefghij" * 5 + "\n~~~", "abcdefghij" * 5, width=25)
code("wrapped", "```\n" + "abcdefghij" * 5 + "\n```", "abcdefghij" * 5, width=25,
     steps=("V", "y"), lines=True)
code("after", "Intro\n```\nabc\n```\nafter", "Intro\n\nabc\n\nafter")
code("blank", "before\n\n```\n\n```\n\nafter", "before\n\n\n\nafter")
code("many", "```foo\n    one\n\n\nend\n\n```", "    one\n\n\nend")
code("empty", "```\n```\nnext", "next")
code("open", "```sql\nSELECT 1", "SELECT 1")
code("close-long", "~~~python x\na\n~~~~", "a")
code("close-short", "````plain\n```\na\n````", "```\na")
code("close-tail", "~~~\n  a\n~~~ extra\nb\n~~~", "  a\n~~~ extra\nb")
code("two", "```\na\n```\n~~~\nb\n~~~", "a\n\nb")
code("crlf", BASH.replace("\n", "\r\n"), BODY)
code("quote", "> foo\n> ```txt\n> q\n> ```", "foo\n\nq")
code("spaces", "  ```lua\n  indented\n one\n   tail\n  ```", "indented\none\n tail")
code("tabs", "~~~\n\tindented\n\t\tmore\n~~~", "    indented\n        more")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--themes", nargs="+")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, args.themes or [None], CASES)
