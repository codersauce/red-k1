"""Compare terminal text, cursor and all cell colors for small user themes."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, grid, styled_cells
from welcome import BINARY, first_launch


def theme(bg=None, fg=None, *, light=False, tokens=(), **colors):
    if bg is not None:
        colors["editor.background"] = bg
    if fg is not None:
        colors["editor.foreground"] = fg
    return dict(type="light" if light else "dark", colors=colors, tokenColors=tokens)


THEMES = {
    "empty": theme(),
    "light": theme(light=True),
    "description": theme(descriptionForeground="#123456"),
    "fg": theme(fg="#888888"),
    "black": theme("#000000"),
    "black-light": theme("#000000", light=True),
    "white": theme("#ffffff", light=True),
    "pale": theme("#fcf0ec"),
    "alpha": theme("#aabbcc88"),
    "invalid": theme("mauve"),
    "contrast": theme("#101014", "#123456", light=True),
    "transparent": theme("transparent", "#54321066", light=True),
    "cursor": theme(**{"editorCursor.foreground": "#1092ea50", "editor.lineHighlightBackground": "#45637720"}),
    "short": theme("#135", "#fff"),
    "tinted": theme("#88224488", "#f0804080", **{
        "editor.lineHighlightBackground": "#26aa6544", "editorLineNumber.foreground": "#aabbccdd",
        "editorCursor.foreground": "#f00a",
    }),
    "clear-ink": theme("#213547", "#88880044"),
    "alpha-line": theme("#88224488", **{"editor.lineHighlightBackground": "#55556655"}),
    "alpha-sel": theme("#88224488", "#fff", light=True, **{"editor.selectionBackground": "#ddeeff88"}),
    "gutter": theme(**{"editorLineNumber.foreground": "#ffe0ed80", "editorLineNumber.background": "#222f3322",
                       "editorLineNumber.activeForeground": "#88ff1220"}),
    "base-ink": theme("#000", "#54321066"),
    "opaque-alpha": theme("#110033ff", **{"editor.lineHighlightBackground": "#ffabcc7f",
                                         "editorCursor.foreground": "#f791a3bf"}),
    "unscoped": theme(tokens=[{"settings": {"background": "#88caadcc", "foreground": "#fa07"}}]),
    "empty-gutter": theme("#66f5", "#72f2f3bb", **{"editorLineNumber.background": "#041002",
                                               "editorLineNumber.activeForeground": "#4673e7"}),
    "transparent-ink": theme("#fff", "transparent", **{"editor.selectionBackground": "#3bc9",
                                                      "editor.selectionForeground": "#aaaf"}),
    "cursor-paper": theme("#fff", light=True, **{"editorCursor.background": "#3e3c4266",
                                                "terminalCursor.foreground": "#00f"}),
    "terminal-cursor": theme("#60f8", **{"terminalCursor.foreground": "#cde8",
                                        "terminalCursor.background": "#3e3c4266"}),
    "cursor-only": theme("transparent", "transparent", light=True, **{"editorCursor.foreground": "#ab274599"}),
    "fallback": theme("#ecc", "#3ccc", descriptionForeground="#ffc00055"),
    "sel-only": theme(light=True, **{"editor.selectionForeground": "#ab79cb57", "editorCursor.foreground": "#ffd6af25"}),
    "clear-line": theme("#90304583", **{"editor.lineHighlightBackground": "transparent"}),
    "alpha-token": theme("#03323752", "#fc50ee70", tokens=[
        {"scope": "comment", "settings": {"foreground": "#ff888855", "fontStyle": "italic"}},
        {"scope": "keyword", "settings": {"foreground": "#efbc03aa", "fontStyle": "bold"}},
    ], **{"editor.selectionBackground": "#30577395"}),
}

# Rust treats a string as one scope, even if it contains a comma.
for rule, style in {
    "array": {"foreground": "#fa3103ac"},
    "font": {"fontStyle": "bold italic"},
    "empty": {},
    "background": {"background": "#4a6993"},
    "both": {"background": "#44332255", "foreground": "#ff008a59"},
    "clear": {"background": "#fff0", "foreground": "#ffffff44"},
    "solid": {"background": "#222222", "foreground": "#7700aa"},
    "comma": {"foreground": "#fa3103ac"},
}.items():
    scopes = "comment, keyword" if rule == "comma" else ["comment", "keyword"]
    for kind, bg in (("solid", "#123"), ("alpha", "#03323752")):
        for highlight in (False, True):
            suffix = "-line" if highlight else ""
            colors = {"editor.selectionBackground": "#30577395", "editorCursor.foreground": "#0066549f"}
            if highlight:
                colors["editor.lineHighlightBackground"] = "#17788544"
            THEMES[f"token-{kind}-{rule}{suffix}"] = theme(
                bg, "#503acf68", tokens=[dict(scope=scopes, settings=style)], **colors,
            )

CASES = {f"{mode}-{name}": (mode, data) for mode in ("vim", "helix") for name, data in THEMES.items()}


def run(exe, reference, name):
    mode, data = CASES[name]

    def prepare(home, _env):
        cfg = home / "config" / ("red" if reference else "red-k1")
        (cfg / "themes").mkdir(parents=True)
        (cfg / "themes/fixture.json").write_text(json.dumps(data))
        (cfg / "config.toml").write_text('theme="fixture.json"\n')

    frames = []
    source = "fn main() {}\n// text here\nplain\n"
    options = ["key_hints.enabled=false", f"editing_model={mode}"]
    with first_launch(exe, reference, name="alpha.rs", content=source, options=options,
                      prepare=prepare, expect_welcome=False) as (ed, _):
        ed.sees("main()")
        for command in ("", "jll", "viw" if mode == "vim" else "vll", "\x1b"):
            if command:
                ed.send(command, frame=False)
                if command == "\x1b":
                    ed.wait(lambda: " NOR" in ed.lines.get(ed.rows - 1, ""))
            settle(ed, 0.14)
            frames.append((*grid(ed), styled_cells(ed)))
    return frames


def compare(red, cases):
    total = failed = 0
    for name in cases:
        frames = run(red, True, name)
        actual = run(BINARY, False, name)
        for i, (before, after) in enumerate(zip(frames, actual, strict=True)):
            total += 1
            if message := difference(before, after):
                print(name, i, message)
                failed += 1
    print(f"{total - failed}/{total} full theme grids matched in {len(cases)} histories.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
