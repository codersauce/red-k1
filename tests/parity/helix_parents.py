"""Compare Helix Insert Tab and explicit syntax commands through edit and undo."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vim_objects import compare


CASES = {}
SETTINGS = {}
EXPAND = "\x1b[111;3u"
SHRINK = "\x1b[105;3u"
END = "\x1b[101;3u"
TAB = ["i", "\t"]
ALT_END = [END, "i"]


def edit(name, ext, motion, edited, keys=TAB, config=""):
    # X marks the expected insertion site. A shared syntax boundary
    # combines coincident cursors into a single insertion.
    assert "X" in edited
    CASES[name] = edited.replace("X", ""), [motion, *keys, "X", "\x1b"], edited
    SETTINGS[name] = ext, config


BOLD = "header\n\nA **hello world** word.X\n"
RUST = "fn main() { let messageX = test(1, 2); }\n"
FENCE = "start\n\n~~~js\nconst abc = true;\nX~~~\n\nend\n"
SCRIPT = "<script>\nconst abc = true;\nX</script>\n"

edit("bold", "md", "3G5l", BOLD)
edit("unicode", "md", "3G6l", "note\n\nA *🌊 café* example.X\n")
edit("link", "md", "3G9l", "note\n\nVisit [this](other.md) right here.X\n")
edit("code", "md", "3G6l", "note\n\nSee `let x` here.X\n")
edit("wrapped", "md", "136l", "A " + "word " * 26 + "**bold** word.X\n")
edit("paragraph", "md", "4l", "A **bold** word\nand *italic* words.X\n")
edit("list", "md", "7l", "- a **bold** wordX\n- z\n")
edit("ordered", "md", "11l", "  1. x [item](a.md)X\n  2. foo\n")
edit("fence", "md", "4G7l", FENCE)
edit("selected", "md", "4G7l", FENCE, ["v2l", *TAB])
edit("unknown", "md", "4G7l", FENCE.replace("~~~js", "~~~unknown"))
edit("html", "html", "2G7l", SCRIPT)
edit("html-body", "html", "4l", "<b>boldX</b> text\n")
edit("html-accent", "html", "4l", "<b>éclairX</b>\n")
edit("rust", "rs", "16l", RUST)
edit("string", "rs", "24l", 'fn main() { let msg = "hi thereX"; }\n')
edit("plain", "txt", "2l", "alXpha beta\n")
edit("json", "json", "4l", '{"answerX":1234}\n')
edit("jsonc", "jsonc", "4l", '{"answerX":1234}\n')
edit("python", "py", "9l", "x = 2 + fooX(1)\n")
edit("yaml", "yaml", "2l", "objectsX: [one, two]\n")
edit("toml", "toml", "1l", "nameX = 'one'\n")
edit("javascript", "js", "12l", "function greetingX(name) { return name; }\n")
edit("lua", "lua", "17l", "local function greetX(x) print(x) end\n")
edit("combined", "md", "5l", "A **bold** word.\nB **bold** line.X\n", ["C", *TAB])
edit("separate", "md", "5l", "A **bold** word.X\n\nB *x*.X\n", ["C", *TAB])
edit("crlf", "md", "3G5l", BOLD.replace("\n", "\r\n"))
edit("eof", "md", "3G5l", BOLD.rstrip("\n"))
edit("twice", "md", "3G5l", BOLD.replace("X", "") + "X", [*TAB, "\t"])
edit("after-expand", "md", "3G5l", BOLD, [EXPAND, *TAB])
edit("alt-bold", "md", "3G5l", "header\n\nA **hello world**X word.\n", ALT_END)
edit("alt-fence", "md", "4G7l", FENCE.replace("X~~~", "~~~").replace("abc", "abcX"), ALT_END)
edit("alt-html", "html", "2G7l", SCRIPT, ALT_END)
edit("alt-rust", "rs", "16l", RUST, ALT_END)
edit("alt-plain", "txt", "2l", "alXpha beta\n", ALT_END)
for lang, ext, motion, expected in (
    ("rust", "rs", "16l", RUST),
    ("markdown", "md", "3G5l", BOLD),
    ("html", "html", "2G7l", SCRIPT),
):
    edit(f"empty-list-{lang}", ext, motion, expected, config=f"[languages.{lang}.grammar]\ntextobjects=[]\n")

# Hold the edit position fixed while putting pressure on the initial
# highlight parse. The local test also injects a cached parse miss.
for tag, tail in (("short", ""), ("long", "\nA paragraph with *a* [label](file.md).\n" * 12000)):
    source = BOLD.replace("X", "") + tail
    for name, keys, replacement in (
        ("expand", [EXPAND], ""),
        ("shrink", [EXPAND, SHRINK], "**hllo world**"),
    ):
        label = f"{name}-{tag}"
        edited = source.replace("**hello world**", replacement, 1)
        CASES[label] = source, ["3G5l", *keys, "d"], edited
        SETTINGS[label] = "md", ""
    if tail:
        edit("long-tab", "md", "3G5l", BOLD + tail)


# Use short rows to keep the jump distance independent of line clipping.
# These Japanese brackets are three bytes. Each accented letter is two.
for distance in (10000, 10001):
    lines, extra = divmod(distance - 3, 48)
    body = "\n" + ("é" * 47 + "\n") * lines + "é" * extra + "\n"
    source = "「" + body + "」\n"
    assert source.index("」") == distance
    first = source[1:]
    last = source[:-2] + "\n"
    for name, keys, expected in (
        ("open", ["mm", "d"], last if distance == 10000 else first),
        ("close", [f"{lines + 3}G", "mm", "d"], first if distance == 10000 else last),
        ("explicit", ["2G", "md「"], body + "\n"),
        ("implicit", ["2G", "mdm"], body + "\n"),
        ("inside", ["2G", "mim", "d"], "「」\n"),
        ("around", ["2G", "mam", "d"], "\n"),
    ):
        label = f"bracket-{name}-{distance}"
        CASES[label] = source, keys, expected
        SETTINGS[label] = "txt", ""


def launch(name):
    return file_options(*SETTINGS[name])


def file_options(ext, config=""):
    def prepare(root, env):
        for host in ("red", "red-k1"):
            folder = root / "config" / host
            folder.mkdir(parents=True)
            (folder / "config.toml").write_text(config)

    return dict(filename="sample." + ext, prepare=prepare, welcome=False,
                overrides=["markdown_conceal=false"], wait_for_edit=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES, CASES, launch=launch, helix=CASES)
