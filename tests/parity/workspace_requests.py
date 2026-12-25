"""Send workspace/applyEdit through a real, isolated language server and v5 owner."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from rpc_clipboard import Client
from wire import owner
from welcome import BINARY, OFFLINE

SERVER = HERE.parent / "workspace_edit_server.py"
START = "demo.wsreq"
ORIGINAL = "abc 🌊 xyz\nsecond\n"
OTHER = "uno 東京\n"


def edit(text, start=0, end=3, line=0, stop=None):
    return {
        "range": {
            "start": {"line": line, "character": start},
            "end": {"line": line if stop is None else stop, "character": end},
        },
        "newText": text,
    }


def document(uri, *edits, version=None):
    return {"textDocument": {"uri": uri, "version": version}, "edits": list(edits)}


def events(p):
    if not p.is_file():
        return []
    return [json.loads(x) for x in p.read_text().splitlines(keepends=True) if x.endswith("\n")]


def response(rows):
    return [r for r in rows if "id" in r and "method" not in r]


def wait_for(c, p, need):
    until = time.monotonic() + 10
    while time.monotonic() < until:
        c.exchange({"type": "heartbeat"})
        rows = events(p)
        if need(rows):
            return rows
        time.sleep(0.015)
    raise AssertionError((rows[-3:], list(c.rows.values())[-2:]))


@contextmanager
def opened(exe, reference, home, requests, *, trigger="textDocument/didOpen", extra=(), sync=1, prepare=None):
    root = home / "project"
    root.mkdir(parents=True)
    cfg = home / ("cfg/red" if reference else "cfg/red-k1")
    cfg.mkdir(parents=True)
    state = home / "state"
    env = dict(
        HOME=str(home),
        XDG_CONFIG_HOME=str(home / "cfg"),
        XDG_STATE_HOME=str(state),
        XDG_DATA_HOME=str(home / "data"),
        XDG_CACHE_HOME=str(home / "cache"),
        PATH="/usr/bin:/bin",
        TERM="xterm-256color",
        RED_PLUGIN_CATALOG_URL="file:///no-catalog",
    )
    (root / START).write_text(ORIGINAL)
    (root / "other.txt").write_text(OTHER)
    (root / "marker").touch()
    (home / "outside.txt").write_text("untouched\n")
    (cfg / "preferences.json").write_text('{"welcome_completed":true,"last_seen_version":"0.17.0"}\n')
    if prepare:
        prepare(root)
    args = json.dumps(["-B", str(SERVER), str(home)])
    (cfg / "config.toml").write_text(
        '[lsp.servers.wsreq]\nfile_extensions=["wsreq"]\nlanguage_id="wsreq"\nroot_markers=["marker"]\ncommand='
        + json.dumps(sys.executable)
        + '\nargs='
        + args
        + '\n'
    )
    flags = [x for x in OFFLINE if not x.startswith("lsp.enabled")] + [
        "lsp.enabled=true",
        "completion.auto_trigger=false",
        "formatting.on_save=false",
        "key_hints.enabled=false",
        *extra,
    ]
    (home / "requests.json").write_text(json.dumps(dict(requests=requests, on=trigger, sync=sync)))
    endpoint = cfg / "run" if reference else state / "red-k1/run"
    with owner(exe, root, env, "clip", endpoint, *[v for x in flags for v in ("-c", x)], filename=START):
        c = Client(endpoint)
        try:
            yield c, root, home / "observed.jsonl"
        finally:
            c.close("stop")


def request_cases(home):
    root = home / "project"
    m, s, n, t = ((root / f).as_uri() for f in (START, "other.txt", "new.txt", "last.txt"))
    outside = (home / "outside.txt").as_uri()
    front = edit("edit")
    wave = edit("wave", 4, 6)
    num = edit("2", 0, 6, 1)
    word = edit("dual")

    def ordered(*ops):
        return dict(documentChanges=list(ops))

    def change(uri=m, *edits):
        return {"changes": {uri: list(edits)}}

    def create(uri=n, **opts):
        return dict(kind="create", uri=uri, options=opts)

    def rename(src=s, dst=n, **opts):
        return dict(kind="rename", oldUri=src, newUri=dst, options=opts)

    def delete(uri=s, **opts):
        return dict(kind="delete", uri=uri, options=opts)

    return {
        "open-move-text": ordered(rename(m, n), document(n, front)),
        "rename-both": ordered(rename(m, n), document(n, front, version=1)),
        "edit-then-move": ordered(document(m, front), rename(m, n)),
        "only-existing-move": ordered(rename(m, s, overwrite=True)),
        "switch": ordered(rename(m, n), rename(n, t), create(m), document(m, edit("start", 0, 0))),
        "roundtrip": ordered(rename(m, n), rename(n, m)),
        "roundtripedit": ordered(rename(m, n), document(n, front), rename(n, m)),
        "overwrite-ignore": ordered(create(n), rename(s, n, overwrite=True, ignoreIfExists=True)),
        "remove-missing": ordered(delete(n)),
        "move-unborn": ordered(rename(n, t, ignoreIfExists=True)),
        "delete-after-rename": ordered(rename(m, n), delete(n)),
        "create-on-source": ordered(rename(m, n), create(m)),
        "hidden-both": ordered(rename(s, n), document(n, word), document(m, front)),
        "bad-mixed": ordered(create(n), document(m, front, version="stale")),
        "blank-method": ordered({"kind": "create", "uri": n, "options": None}),
        "non-file": ordered({"kind": "create", "uri": "http://example.invalid/file"}),
        "uri-scheme": change("file:" + m.removeprefix("file://"), front),
        "invalid-percent": change(m + "%ZZ", front),
        "secret": ordered(create((root / ".git/configured").as_uri())),
        "non-bmp": change(m, edit("朋友", 0, 3)),
        "open-rename-again": ordered(rename(m, n), rename(n, t)),
        "renamed-ext": ordered(rename(m, m + "-new.wsreq"), document(m + "-new.wsreq", front)),
        "renamed-only": ordered(rename(m, m + "-new.wsreq")),
        "two-files-ext": ordered(create(m + "-new.wsreq"), document(m + "-new.wsreq", edit("other", 0, 0))),
        "inc-new": ordered(create(m + "-new.wsreq"), document(m + "-new.wsreq", edit("other", 0, 0))),
        "inc-open": ordered(document(m, wave, version="live")),
        "inc-rename": ordered(rename(m, m + "-new.wsreq"), document(m + "-new.wsreq", front)),
        "typed-inc": ordered(document(m, edit("end", 7, 7), version="live")),
        "typed-resume": ordered(document(m, edit("tail", 7, 7), version="live")),
        "typed-control": ordered(document(m, edit("Xabc", 0, 4), version="live")),
        "many-eol": change(m, edit("A\r\nB\rC", 0, 3), num),
        "many-fold": ordered(document(m, edit("A\r\nB\rC", 0, 3)), document(m, edit("Q", 0, 1, 2))),
        "check-revision": ordered(document(m, front, version="live"), document(m, wave, version="stale")),
        "edit-across": ordered(document(m, edit("!", 4, 4, 0, 1))),
        "stale-hidden": ordered(document(m, front), document(s, word, version=2)),
        "confirm-file": dict(
            ordered(create(n)), changeAnnotations={"f": {"label": "accept", "needsConfirmation": True}}
        ),
        "reject-create-before-change": ordered(create(n), document(m, wave), document(s, edit("!", 0, 40))),
        "reject-delete-before-change": ordered(delete(s), document(m, edit("!", 0, 40))),
        "reject-rename-before-change": ordered(rename(m, n), document(n, edit("!", 0, 40))),
        "dirty-create": ordered(create(n), document(n, edit("a🌊b", 0, 0)), document(n, edit("and", 1, 3))),
        "repeated-files": ordered(create(), rename(n, t), create(n), delete(t), delete(n)),
        "guard-both": ordered(document(m, wave), document(m, front), rename(m, n)),
        "guard-chain": ordered(rename(m, t)),
        "reuse": ordered(rename(m, t), create(m), document(m, edit("start", 0, 0))),
        "guard-source": ordered(rename(m, t), create(n), document(n, edit("start", 0, 0)), rename(n, m)),
        "lf-top": change(m, edit("A\nB-C", 0, 3), num),
        "crlf-top": change(m, edit("A\r\nB-C", 0, 3), num),
        "lf-prefix": change(m, edit("A\n", 0, 0)),
        "lf-two": change(m, edit("A\nB\nC", 0, 3), num),
        "lf-three": change(m, edit("A\nB\nC\nD", 0, 3), num),
        "lf-many": change(m, edit("X\n" * 11, 0, 3), num),
        "lf-change": change(m, edit("A\nB", 0, 3)),
        "multiple": ordered(document(m, edit("P\n", 0, 0)), document(m, edit("Q\n", 0, 0))),
        "guard-eol": change(m, edit("A\r\nB·C", 0, 3), num),
        "guard-fold": change(m, edit("A\r\nB·Q", 0, 3)),
        "guard-rotate": ordered(document(s, word), document(m, front), rename(s, t), rename(m, s), rename(t, m)),
        "guard-return": ordered(document(m, front)),
        "guard-none": ordered(),
        "order-across": ordered(create(t), create(n), document(t, edit("t", 0, 0)), document(n, edit("n", 0, 0))),
        "zeroed": ordered(create(s, overwrite=True), document(s, edit("start", 0, 0))),
        "stale-rename": ordered(rename(m, n), document(n, front, version=888)),
        "rename-transposed": ordered(
            rename(m, t), rename(s, m), rename(t, s), document(m, word), document(s, front)
        ),
        "unknown": ordered(dict(kind="nope", uri=s)),
        "bad-options": ordered(create(s, overwrite=1)),
        "no-version": ordered({'textDocument': {'uri': m}, 'edits': [front]}),
        "empty-filetype": ordered(document(m, edit("", 0, 6))),
        "empty-import": ordered(create(n), document(n)),
        "escape-protected": ordered(create((root / ".gIt").as_uri() + "/config")),
        "uri-plus": ordered(create(n + "+plus")),
        "uri-emoji": ordered(create(n + "%F0%9F%8C%8A")),
        "encoded-parent": ordered(create(m + "/%2e%2e/%2e%2e/outside.txt", overwrite=True)),
        "outside-sequence": ordered(create(n), rename(n, outside, overwrite=True)),
        "typed-tail": ordered(document(m, edit("end", 7, 7), version="live")),
        "typed-head": ordered(document(m, edit("start", 1, 4), version="live")),
        "typed-stale": ordered(document(m, edit("start", 1, 4), version="stale")),
        "typed-delete": ordered(delete(m)),
        "typed-move": ordered(rename(m, t)),
        "typed-moved-edit": ordered(rename(m, t), document(t, edit("T", 7, 7))),
        "typed-auto": change(m, edit("abc", 1, 4)),
        "plain": change(m, front),
        "ordered": ordered(document(m, wave, version="live")),
        "hidden": change(s, word),
        "both": {"changes": {m: [front], s: [word]}},
        "two-in-one": ordered(
            document(m, edit("first"), version="live"), document(m, edit("1", 0, 5), version="live")
        ),
        "order": ordered(document(m, num, wave, front)),
        "newline": ordered(document(m, edit("abc\nQ", 0, 3)), document(m, edit("b", 0, 1, 1))),
        "same-start": change(m, edit("1", 0, 0), edit("2", 0, 0)),
        "repeated": change(m, front, front),
        "overlap": change(m, front, edit("o", 1, 2)),
        "shorter": change(m, edit("x", 0, 6)),
        "newline-last": change(m, edit("last", 0, 0, 2)),
        "base-eol": change(m, edit("X", 6, 6, 1)),
        "version-unopened": ordered(document(s, word, version=0)),
        "stale": ordered(document(m, wave, version="stale")),
        "uri-authority": change(m.replace("file:///", "file://localhost/"), front),
        "other-authority": change(m.replace("file:///", "file://other.invalid/"), front),
        "wrong-uri": change("https://example.invalid/host", front),
        "outside": change(outside, front),
        "hidden-missing": change(n, front),
        "hidden-empty": change(n),
        "split-surrogate": change(m, edit("-", 5, 6)),
        "end-oob": change(m, edit("!", 3, 14)),
        "reversed": change(m, edit("-", 6, 4)),
        "bad-batch": ordered(document(m, front), document(s, edit("bad", 25, 26))),
        "version-early": ordered(document(m, wave, version=0)),
        "noop": change(m, edit("abc")),
        "annotated": dict(change(m, dict(front, annotationId="a")), changeAnnotations={"a": {"label": "fix"}}),
        "confirm": dict(
            change(m, dict(front, annotationId="a")),
            changeAnnotations={"a": {"label": "fix", "needsConfirmation": True}},
        ),
        "dangling-note": change(m, dict(front, annotationId="a")),
        "annotated-flag": dict(change(m, front), changeAnnotations={"a": {"needsConfirmation": True}}),
        "empty": {},
        "empty-ordered": ordered(),
        "mixed": dict(change(m, front), **ordered(document(m, front))),
        "create": ordered(create()),
        "rename": ordered(rename()),
        "delete": ordered(delete()),
        "create-insert": ordered(create(), document(n, edit("hello", 0, 0))),
        "rename-insert": ordered(rename(), document(n, word)),
        "insert-rename": ordered(document(s, word), rename()),
        "insert-delete": ordered(document(s, word), delete()),
        "create-move": ordered(create(), document(n, edit("hello", 0, 0)), rename(n, t)),
        "move-create": ordered(rename(), create(s), document(s, edit("world", 0, 0))),
        "open-rename": ordered(rename(m, n)),
        "open-delete": ordered(delete(m)),
        "open-overwrite": ordered(create(m, overwrite=True)),
        "open-edit-rename": ordered(document(m, wave), rename(m, n), document(n, front)),
        "self-rename": ordered(rename(s, s)),
        "no-rename": ordered(rename(n, n)),
        "recursive": ordered(delete(s, recursive=True)),
        "rename-outside": ordered(rename(s, outside)),
        "exists": ordered(create(s)),
        "overwrite": ordered(create(s, overwrite=True)),
        "ignore-create": ordered(create(s, ignoreIfExists=True)),
        "ignore-delete": ordered(delete(n, ignoreIfNotExists=True)),
        "both-options": ordered(create(s, ignoreIfExists=True, overwrite=True)),
        "mixed-failure": ordered(create(), rename(s, t), document(m, wave), delete(outside)),
        "conflict": ordered(create(), rename(s, n)),
        "self-after-delete": ordered(delete(), rename(s, s)),
        "double-delete": ordered(delete(), delete()),
        "rename-old": ordered(rename(), document(s, front)),
        "skip-open": ordered(create(m, ignoreIfExists=True)),
        "close-all": ordered(create(), delete(n)),
        "rename-ignore": ordered(rename(s, m, ignoreIfExists=True)),
        "rename-open-overwrite": ordered(rename(s, m, overwrite=True)),
        "chain": ordered(
            delete(),
            create(s),
            rename(s, n),
            create(s),
            document(s, edit("new", 0, 0)),
            document(n, edit("older", 0, 0)),
        ),
        "too-many": ordered(*(delete(n, ignoreIfNotExists=True) for _ in range(1025))),
        "wrong-data": dict(changes={m: [dict(front, newText=2)]}),
        "multi-insert": change(m, edit("x", 1, 1), edit("y", 1, 1), edit("z", 1, 1)),
        "insert-replace": change(m, edit("XY", 0, 0), front),
        "insert-after": change(m, front, edit("XY", 0, 0)),
        "duplicate-end": change(m, front, edit("z", 3, 3)),
        "same-repeated": ordered(document(m, edit("A")), document(m, edit("abc", 0, 1))),
        "missing-dir": ordered(create((root / "child/nope").as_uri())),
        "bad-protected": ordered(create((root / ".env.sample").as_uri())),
    }


# These sequences have the same end state but avoid reusing an open buffer's
# intermediate name in Rust. Keep the failing original requests in the suite.
CONTROLS = {
    "open-rename-again": "guard-chain",
    "switch": "guard-source",
    "reuse": "guard-source",
    "roundtrip": "guard-none",
    "roundtripedit": "guard-return",
    "open-edit-rename": "guard-both",
    "rename-transposed": "guard-rotate",
}
CASES = {k: None for k in request_cases(Path("/example")) if not k.startswith("guard-")}
HIDDEN = {
    "hidden",
    "hidden-both",
    "both",
    "create-insert",
    "create-move",
    "rename-insert",
    "insert-rename",
    "dirty-create",
    "two-files-ext",
    "inc-new",
    "move-create",
    "order-across",
    "chain",
    "switch",
    "guard-source",
    "reuse",
}
UNCHANGED = {"noop", "typed-auto", "typed-control", "same-repeated"}


def snapshot(root):
    return {p.name: p.read_bytes() for p in sorted(root.iterdir()) if p.name != "marker"}


def frame(c):
    return ([(c.rows[i], c.spans[i]) for i in range(3)], c.cursor, c.rows[18].rstrip())


def summary(rows, home):
    messages = []
    for msg in rows:
        method = msg.get("method", "")
        if not method.startswith("textDocument/"):
            continue
        params = msg["params"]
        document = params["textDocument"]
        messages.append(
            (
                method.split("/")[1],
                document["uri"].replace(str(home), "~"),
                document.get("version"),
                document.get("text"),
                params.get("contentChanges"),
            )
        )
    return messages


def cleaned(obj, home):
    return json.loads(json.dumps(obj).replace(str(home), "~"))


def run(exe, rust, case, *, requests=None, prepare=None, extra=(), repaint=False):
    with tempfile.TemporaryDirectory(dir="/tmp") as temp:
        home = Path(temp).resolve()
        if requests is None:
            payload = request_cases(home)[case]
            number = "issue:🌊" if case in {"plain", "typed-tail", "hidden", "ordered"} else 42
            requests = [dict(id=number, params={"edit": payload, "label": "Server fix"})]
        else:
            requests = requests(home)
        typed = case.startswith("typed-")
        trigger = "textDocument/didChange" if typed else "textDocument/didOpen"
        sync = 2 if case.startswith("inc-") or case == "typed-inc" else 1
        with opened(exe, rust, home, requests, trigger=trigger, extra=extra, sync=sync, prepare=prepare) as (
            c,
            root,
            path,
        ):
            if typed:
                wait_for(c, path, lambda rows: any(m.get("method") == "textDocument/didOpen" for m in rows))
                c.keys("iX")
            rows = wait_for(c, path, lambda rows: len(response(rows)) >= len(requests))
            answers = response(rows)
            assert [r["id"] for r in answers] == [r["id"] for r in requests], answers
            assert rows[0]["root"] == root.as_uri()
            caps = rows[0]["workspace"]
            assert caps["applyEdit"] is True and caps["workspaceEdit"]["documentChanges"] is True
            assert caps["workspaceEdit"]["resourceOperations"] == ["create", "rename", "delete"]
            assert caps["workspaceEdit"]["failureHandling"] == "transactional"
            replies = cleaned([a["result"] for a in answers], home)
            disk = [snapshot(root)]
            if repaint:
                c.keys("hl")
            frames = [frame(c)]
            if typed:
                if case == "typed-resume":
                    c.keys("Y")
                c.keys("\x1b")
            if case == "same-repeated":
                c.keys("x")
            c.keys(":wa\r")
            disk.append(snapshot(root))
            frames.append(frame(c))
            if case in HIDDEN and replies[-1]["applied"]:
                c.keys(":bn\r")
                frames.append(frame(c))
            if typed or (replies[-1]["applied"] and disk[0] != disk[1]):
                count = 1
                if typed and replies[-1]["applied"] and case not in UNCHANGED | {"typed-move"}:
                    count += 1
                if case == "typed-resume":
                    count += 1
                for i in range(count):
                    c.keys("u")
                    frames.append(frame(c))
                    c.keys(":wa\r")
                    disk.append(snapshot(root))
            assert (home / "outside.txt").read_bytes() == b"untouched\n"
            assert not any(p.name.startswith(".red-lsp-") for p in root.iterdir())
            return dict(replies=replies, messages=summary(rows, home), frames=frames, files=disk)


def control(exe, name, original, actual):
    # Always inspect the raw result first. Do not treat an earlier
    # refusal, wrong text or stale painted cursor as an equivalent edit.
    if name in CONTROLS:
        reply = original["replies"][0]
        reason = reply["failureReason"]
        assert not reply["applied"] and any(
            s in reason for s in ("missing a revision", "rename source does not exist", "is stale for")
        ), reply
        assert original["files"][0] == original["files"][1]
        expected = run(exe, True, CONTROLS[name])
        assert expected["replies"][0]["applied"], expected["replies"]
        return expected
    if name == "same-repeated":
        # The original cursor report is current, but the first row still
        # highlights the old byte. Force a separate Rust repaint.
        first = original["frames"][0]
        assert first[1][0] == [7, 0] and first[0][0][1][2]["text"] == "a"
        return run(exe, True, name, repaint=True)
    # Rust's editor counts LF for display, while the protocol also
    # counts a bare CR. Use a literal marker for the visual comparison.
    old = ORIGINAL.encode()
    second = "2" if name == "many-eol" else "second"
    char = "C" if name == "many-eol" else "Q"
    text = f"A\r\nB\r{char} 🌊 xyz\n{second}\n"
    raw = text if name == "many-eol" else "A\r\nB\rC 🌊 xyz\nQecond\n"
    expected = run(exe, True, "guard-eol" if name == "many-eol" else "guard-fold")
    marker = text.replace(f"\r{char}", f"·{char}")
    for trial, value in [(original, raw), (actual, text), (expected, marker)]:
        assert trial["replies"] == [dict(applied=True, failureReason=None)]
        assert [snapshot[START] for snapshot in trial["files"]] == [old, value.encode(), old], trial["files"]
        assert trial["messages"][1][4] == [dict(text=value)]
    # The Rust control uses a printable middle dot. A literal CR uses
    # the default theme's muted foreground, keeping it distinguishable.
    for rows, _, _ in expected["frames"]:
        for text_row, spans in rows:
            if "·" not in text_row:
                continue
            part = next(i for i, segment in enumerate(spans) if "·" in segment["text"])
            body = spans[part]
            left, right = body["text"].split("·")
            muted = dict(body["style"], fg={"Rgb": dict(r=142, g=142, b=157)})
            spans[part : part + 1] = [dict(body, text=left), dict(text="·", style=muted), dict(body, text=right)]
    assert expected["frames"] == actual["frames"], mismatch(expected["frames"], actual["frames"])
    # The three byte sequences were checked independently above.
    return None


def mismatch(a, b):
    if type(a) is type(b) and isinstance(a, (list, tuple)):
        if len(a) != len(b):
            return f"length {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return f"item {i} {mismatch(x,y)}"
    return f"{str(a)[:170]} != {str(b)[:170]}"


def compare(exe, cases, strict=False):
    direct = controls = frames = files = messages = 0
    failures = []
    for name in cases:
        try:
            expected = run(exe, True, name)
            actual = run(BINARY, False, name)
            if not strict and (name in CONTROLS or name in ("same-repeated", "many-eol", "many-fold")):
                expected = control(exe, name, expected, actual)
                controls += 1
            else:
                direct += 1
            if expected is not None:
                for key in actual:
                    assert expected[key] == actual[key], (key, mismatch(expected[key], actual[key]))
            frames += len(actual["frames"])
            files += len(actual["files"])
            messages += len(actual["messages"])
        except Exception as e:
            failures.append(name)
            print("FAIL", name, str(e)[:560], flush=True)
    print(
        f"{direct} direct requests, {controls} independent controls, {frames} frames, {files} file snapshots per editor, {messages} document notifications, {len(failures)} differences"
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    parser.add_argument("--strict", action="store_true")
    opts = parser.parse_args()
    compare(opts.red.resolve(), opts.cases or list(CASES), opts.strict)
