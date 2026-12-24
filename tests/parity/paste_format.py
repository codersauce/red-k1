"""Compare paste formatting with a private, gateable stdio language server."""

import argparse
import json
from dataclasses import dataclass, replace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from mapped_files import ESC, F6
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch


SERVER = Path(__file__).resolve().parents[1] / "paste_lsp_fixture.py"
SOURCE = "abc\n"


def paste(text):
    return "\x1b[200~" + text + "\x1b[201~"


ADD = paste("xyz")
INSERT = ("i", ADD, ESC)


@dataclass(frozen=True)
class Case:
    steps: tuple = INSERT
    source: str = SOURCE
    behavior: str = "ready"
    flags: tuple = ()
    count: int = 1


CASES = {
    "simple": Case(),
    "one": Case(("i", paste("z"), ESC)),
    "unicode": Case(("2li", ADD, ESC), "a👋💡bc\n"),
    "burst": Case(("i" + ADD + ESC,)),
    "local-first": Case(("ji", paste("let x=1;\n"), ESC), "fn f() {\n    test();\n}\n"),
    "visual": Case(("yiw", "jvlp"), "foo bar\nhello\n"),
    "put": Case(("yiw", "jp"), "foo bar\nhello\n"),
    "bound": Case(("yiw", "v", F6, ESC), flags=("keys.visual.F6=Paste",)),
    "unchanged": Case(("yiw", "wviwp"), "foo foo\n", count=0),
    "space-width": Case(("i", paste("abc"), ESC), flags=("tabstop=7", "shiftwidth=3", "expandtab=false")),
    "external": Case(flags=("formatting.provider=external",), count=0),
    "disabled": Case(flags=("formatting.on_paste=false",), count=0),
    "helix": Case(flags=("editing_model=helix",), count=0),
    "unsupported": Case(behavior="unsupported", count=0),
    "empty": Case(behavior="empty"),
    "null": Case(behavior="null"),
    "error": Case(behavior="reject"),
    "startup": Case(behavior="slow"),
    "incremental": Case(behavior="upper"),
    "full": Case(behavior="full"),
    "second": Case(("i", ADD, paste("123"), ESC), count=2),
    "exit-insert": Case((*INSERT, "release"), behavior="hold"),
    "later-input": Case(("i", ADD, "!", ESC, "release"), behavior="hold"),
    "undo-first": Case((*INSERT, "u", "release"), behavior="hold"),
    "move-first": Case((*INSERT, "ll", "release"), behavior="hold"),
    "split": Case((*INSERT, ":vsplit\r", "release", "\x17o"), behavior="hold"),
    "switch": Case((*INSERT, ":e second.rs\r", "release", ":bprevious\r"), behavior="hold"),
    "pull": Case(("yiw", "jvlp"), "foo bar\nhello\n", "diagnostics"),
    "replace-emoji": Case(("yiw", "jvlp"), "foo bar\n👋😀xx\n", "empty"),
    "multi-buffer": Case(("yiw", "j0", "\x0e\x0e", "p"), "red\nabc\nabc\n", "empty"),
    "typing": Case(("i", ADD, "a", ESC)),
    "save-first": Case((*INSERT, ":w!\r", "release"), behavior="hold"),
}
for label in ("short", "long", "lines"):
    for motion in ("00", "0l", "02l", "04l", "0$"):
        CASES[f"hidden-{label}-{motion}"] = Case(
            (*INSERT, motion, ":e second.rs\r", "release", ":bprevious\r"), "abcfgh\n", f"hold-{label}")


def prepare(root, source):
    (root / "sample.rs").write_text(source)
    (root / "second.rs").write_text("target\n")


def trial(exe, reference, case):
    options = [
        "lsp.enabled=true", f"lsp.servers.rust.command={json.dumps(sys.executable)}",
        f"lsp.servers.rust.args={json.dumps([str(SERVER), case.behavior])}",
        "clipboard.enabled=false", "formatting.on_save=false", "completion.auto_trigger=false",
        "key_hints.enabled=false", *case.flags,
    ]
    with first_launch(exe, reference, name="sentinel", options=options, startup_args=["sample.rs"],
                      prepare=lambda root, _: prepare(root, case.source)) as (ed, cfg):
        root = cfg.parents[1]
        doc = root / "sample.rs"
        ed.send("q")
        delayed = case.behavior == "slow"
        ed.wait((root / ("started" if delayed else "opened")).exists)
        frames = []
        writes = []
        sent = 0
        for key in case.steps:
            if key == "release":
                (root / "release-1").touch()
                ed.wait((root / "sent-1").exists)
            else:
                ed.send(key, frame=False)
                if key == ":w!\r":
                    ed.saved(doc)
                if case.count and ("\x1b[200~" in key or key in ("jvlp", "jp", "p", F6)):
                    sent += 1
                    if delayed:
                        (root / "initialize").touch()
                    ed.wait((root / f"requested-{sent}").exists)
                    if not case.behavior.startswith("hold"):
                        ed.wait((root / f"sent-{sent}").exists)
                    if key == "i" + ADD + ESC:
                        # The server can finish writing before the editor
                        # has applied and painted the reply to the burst.
                        ed.sees("FOOabc")
            settle(ed, 0.18)
            frames.append(saved_grid(ed, doc))
        assert doc.read_text() == ("xyzabc\n" if ":w!\r" in case.steps else case.source)
        for edit in ("", "u", "u"):
            if edit:
                ed.send(edit, frame=False)
                settle(ed, 0.13)
                frames.append(saved_grid(ed, doc))
            ed.send(":w!\r")
            ed.saved(doc)
            writes.append(doc.read_bytes())
        assert (root / "second.rs").read_bytes() == b"target\n"
        events = [json.loads(line) for line in (root / "events.jsonl").read_text().splitlines() if line.endswith("}")]
    return frames, writes, events


def requests(events):
    return [(Path(e["uri"]).name, e["params"]["range"], e["params"]["options"])
            for e in events if e["method"] == "rangeFormatting"]


def compare(red, names, strict):
    grids = saves = count = corrected = errors = 0
    for name in names:
        case = CASES[name]
        raw, old, first = trial(red, True, case)
        actual, written, second = trial(BINARY, False, case)
        expected, result = raw, old
        left, right = requests(first), requests(second)
        assert left == right and len(left) == case.count, (name, left, right)
        count += len(left)
        owners = [e["text"] for e in second if e["method"] == "rangeFormatting"]
        legacy = [e["text"] for e in first if e["method"] == "rangeFormatting"]
        for target, area, options in right:
            assert target == "sample.rs" and options["insertFinalNewline"] is False
        assert all(body is not None and body != case.source for body in owners), (name, owners)
        if strict and owners != legacy:
            print(name, "server input differs", legacy, owners)
            errors += 1
        if name in ("full", "incremental"):
            assert legacy == [SOURCE] and owners == ["xyzabc\n"]
            assert old == [b"ABCabc\n", b"xyzabc\n", b"abc\n"]
            assert written == [b"XYZabc\n", b"xyzabc\n", b"abc\n"]
            if not strict:
                # A fixed reply lets us compare every cell and both undo
                # steps with the result of formatting the actual paste.
                expected, result, control = trial(red, True, replace(case, behavior="literal"))
                assert requests(control) == left
                corrected += 1
        if name == "unicode":
            assert left[0][1] == {"start": {"line": 0, "character": 3}, "end": {"line": 0, "character": 6}}
        if name == "replace-emoji":
            assert left[0][1] == {"start": {"line": 1, "character": 0}, "end": {"line": 1, "character": 3}}
            assert owners == ["foo bar\nfooxx\n"]
        if name == "local-first":
            assert owners == ["fn f() {\n    let x=1;\n    test();\n}\n"]
        if name == "later-input":
            assert written == [b"xyz!abc\n", b"abc\n", b"abc\n"]
        if result != written:
            print(name, "writes", result, written)
            errors += 1
        else:
            saves += len(written)
        for i, (a, b) in enumerate(zip(expected, actual, strict=True)):
            if diff := difference(a, b):
                print(name, i, diff)
                errors += 1
            else:
                grids += 1
    print(f"{len(names)} histories, {count} requests, {grids} grids, {saves} saves, "
          f"{corrected} ordering controls, {errors} differences.")
    return errors == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args()
    if not compare(args.red.resolve(), args.cases or CASES, args.strict):
        raise SystemExit(1)
