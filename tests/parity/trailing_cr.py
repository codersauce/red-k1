"""Keep a final bare CR distinct from a linewise register's added LF."""

import argparse
from contextlib import closing
import json
from dataclasses import dataclass
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from directory_restore import snapshot
from replay import CONFIG
from terminal_test import Editor
from vim_clipboard import BINARY, Case, trial


@dataclass(frozen=True)
class Paste:
    source: str
    commands: tuple
    payload: str
    expected: str
    reference: str | None = None
    release: str | None = None
    reference_payload: str | None = None
    binding: str = ""
    replaced: str | None = None
    echo: bool = False


FENCE = "a\n~~~\nlast\r"
CASES = {
    "unterminated": Paste("abc", ("yy", "p"), "abc\n", "abc\nabc"),
    "lf": Paste("abc\n", ("yy", "p"), "abc\n", "abc\nabc\n"),
    "crlf": Paste("abc\r\n", ("yy", "p"), "abc\r\n", "abc\r\nabc\r\n"),
    "before": Paste("abc\r", ("yy", "P"), "abc\r\n", "abc\r\nabc\r"),
    "after": Paste("abc\r", ("yy", "p"), "abc\r\n", "abc\r\nabc\r", "abc\nabc\r\r"),
    "count": Paste("abc\r", ("yy", "2p"), "abc\r\n", "abc\r\nabc\r\nabc\r", "abc\nabc\r\nabc\r\r"),
    "read-back": Paste("abc\r", ("yy", "p"), "abc\r\n", "abc\r\nabc\r", "abc\nabc\r\r", echo=True),
    "bound": Paste("abc\r", ("yy", "<F12>"), "abc\r\n", "abc\r\nabc\r",
                   "abc\r\nabc", "abc\rabc\n", binding="Paste"),
    "bound-before": Paste("abc\r", ("yy", "<F12>"), "abc\r\n", "abc\r\nabc\r",
                          "abc\nabc\r", "abc\nabc\r", binding="PasteBefore"),
    "visual": Paste("abc\r", ("yy", "V", "p"), "abc\r\n", "abc\r", "abc\r\r", replaced="abc\r\n"),
    "visual-before": Paste("abc\r", ("yy", "V", "P"), "abc\r\n", "abc\r", "abc\r\r"),
    "visual-crlf": Paste("abc\r\nend", ("yy", "j", "V", "p"), "abc\r\n", "abc\r\nabc",
                         "abc\r\nabc\r", "abc\r\nabc\r", replaced="end\n"),
    "normal-crlf": Paste("abc\r\nend", ("yy", "G", "p"), "abc\r\n", "abc\r\nend\r\nabc",
                         "abc\r\nend\nabc\r", "abc\r\nend\nabc\r"),
    "normal-crlf-before": Paste("abc\r\nend", ("yy", "G", "P"), "abc\r\n", "abc\r\nabc\r\nend"),
    "normal-crlf-count": Paste("abc\r\nend", ("yy", "G", "2p"), "abc\r\n", "abc\r\nend\r\nabc\r\nabc",
                               "abc\r\nend\nabc\r\nabc\r", "abc\r\nend\nabc\r\nabc\r"),
    "fence-crlf": Paste("a\n~~~\nlast\r\n", ("G", ":ycb\r", "p"), "last\n", "a\n~~~\nlast\r\nlast\n"),
    "fence-middle": Paste("~~~\nold\rnew\n~~~\n", ("j", ":ycb\r", "G", "p"),
                          "old\rnew\n", "~~~\nold\rnew\n~~~\nold\rnew\n"),
}
for name, command in (("short", ":ycb\r"), ("full", ":yank-code-block\r")):
    CASES[name + "-before"] = Paste(
        FENCE, ("G", command, "ggP"), "last\r\n", "last\r\n" + FENCE,
        "last\n" + FENCE, "last\n" + FENCE, "last\n",
    )
    CASES[name + "-after"] = Paste(
        FENCE, ("G", command, "p"), "last\r\n", FENCE + "\nlast\r",
        "a\n~~~\nlast\nlast\r", FENCE + "\nlast", "last\n",
    )


def resume(exe, rust, release):
    """Check K1's own marker and that an older reader can still open the register."""
    with tempfile.TemporaryDirectory(prefix="rk-trailing-", dir="/tmp") as temp:
        home = Path(temp).resolve()
        workspace = home / "project"
        workspace.mkdir()
        for app in ("red", "red-k1"):
            cfg = home / "config" / app
            cfg.mkdir(parents=True)
            (cfg / "config.toml").write_text(CONFIG)
            (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"99.0.0"}')
        env = dict(HOME=str(home), PATH="/usr/bin:/bin", TERM="xterm-256color",
                   **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("CONFIG", "STATE", "CACHE", "DATA")})
        path = workspace / "file.txt"
        path.write_bytes(b"abc\r")
        with closing(Editor(workspace, [path.name], env, fresh=True)) as ed:
            ed.sees("NORMAL")
            ed.send("yy", frame=False)
            ed.quit()
        saved = snapshot(home, False)
        raw = saved.read_bytes()
        registers = json.loads(raw)["registers"]
        for key in ('"', "0"):
            assert registers[key] == dict(text="abc\r\n", kind="Linewise", k1_literal_cr=True)
        if rust:
            target = home / "config/red/sessions/transfer/latest.json"
            target.parent.mkdir(parents=True, mode=0o700)
            target.write_bytes(raw)
            target.chmod(0o600)
        with closing(Editor(workspace, ["--resume"], env, fresh=True, binary=exe)) as ed:
            ed.sees("NORMAL")
            ed.sees("abc")
            ed.send("p:w!\r", frame=False)
            ed.wait(lambda: path.read_bytes() != b"abc\r")
            expected = b"abc\nabc\r\r" if rust and not release else b"abc\r\nabc\r"
            assert path.read_bytes() == expected
            ed.send("u", frame=False)
            ed.quit(":wq!\r")
        assert path.read_bytes() == b"abc\r"
        if rust:
            assert saved.read_bytes() == raw
        return expected


def check(red, names, release, strict):
    saved = corrected = payloads = changes = 0
    for name in names:
        case = CASES[name]
        flags = [] if case.echo else ["clipboard.sync_on_paste=false"]
        if case.binding:
            flags.append(f'keys.normal.F12="{case.binding}"')
        spec = Case(case.commands, case.expected, case.source, filename="demo.md" if "~~~" in case.source else "demo.txt",
                    flags=tuple(flags), clipboard=None, reads=int(case.echo))
        rust = case.release if release else case.reference
        rust_payload = case.reference_payload or case.payload
        for binary, ref in ((red, True), (BINARY, False)):
            frames, events, files = trial(binary, ref, name, spec)
            expected = rust if ref and rust is not None else case.expected
            write = rust_payload if ref else case.payload
            effects = [{"type": "clipboard_write", "text": write, "final_chunk": True}]
            if case.echo:
                effects.append({"type": "clipboard_read"})
            if case.replaced is not None:
                effects.append({"type": "clipboard_write", "text": case.replaced, "final_chunk": True})
            assert [msg for _, msg in events] == effects, (name, ref, events)
            assert files == [expected.encode(), case.source.encode()], (name, ref, files)
            if case.source.endswith("\r") and not ref:
                assert any("·" in line for line, _ in frames[0][0]), name
        payloads += 1 + (case.replaced is not None)
        changes += rust_payload != case.payload
        corrected += rust is not None and rust != case.expected
        saved += 2
    print(f"{len(names)} linewise cases with in-memory clients, {payloads} writes and {saved} saves per editor. "
          f"Independent expectations for {changes} payloads and {corrected} saves.")
    restored = resume(BINARY, False, release) == resume(red, True, release)
    print(f"Both editors opened K1 snapshots and restored the initial file on undo. Same paste bytes: {restored}")
    if strict and (changes or corrected or not restored):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("names", nargs="*")
    parser.add_argument("--release", action="store_true", help="Check Red 0.17.0 instead of the pinned source")
    parser.add_argument("--strict", action="store_true", help="Fail also for independent byte expectations")
    args = parser.parse_args()
    check(args.red.resolve(), args.names or CASES, args.release, args.strict)
