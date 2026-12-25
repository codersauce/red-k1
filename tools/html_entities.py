"""Export semicolon-terminated HTML5 names for Markdown displayed in panels."""

import argparse
from html.entities import html5
import json
from pathlib import Path


TARGET = Path(__file__).resolve().parents[1] / "services/html-entities.json"


def generate():
    # Keep control and bidirectional characters escaped in the source tree.
    pairs = sorted((key[:-1], text) for key, text in html5.items() if key.endswith(";"))
    assert len(pairs) == 2125 and max(len(name) for name, _ in pairs) == 31
    return json.dumps([key + "=" + text for key, text in pairs], ensure_ascii=True, indent=2) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        if TARGET.read_text() != generate():
            raise SystemExit("Run python3 tools/html_entities.py to update the HTML5 names")
    else:
        TARGET.write_text(generate())
