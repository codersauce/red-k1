"""Probe real server requests against disposable file identities, links and size limits."""

import argparse
import hashlib
import os
from pathlib import Path
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workspace_requests import BINARY, ORIGINAL, OTHER, START, document, edit, opened, response, wait_for

MIB = 1024 * 1024
CASES = {
    name: False
    for name in (
        "fifo",
        "directory",
        "symlink",
        "ancestor",
        "invalid-bytes",
        "large",
        "ignored-create",
        "ignored-rename",
        "same-limit",
        "too-much-text",
        "no-source",
        "no-destination",
        "no-target",
        "protected-rename",
        "stale-alias",
    )
}
CASES.update(
    {
        name: True
        for name in (
            "overwrite-create",
            "overwrite-rename",
            "within-limit",
            "encoded",
            "hidden-same",
            "open-same",
            "dirty-alias",
        )
    }
)


def state(directory):
    result = {}
    for path in sorted(directory.rglob("*")):
        info = path.lstat()
        if stat.S_ISREG(info.st_mode):
            with path.open("rb") as stream:
                raw = hashlib.file_digest(stream, "sha256").hexdigest()
        elif stat.S_ISLNK(info.st_mode):
            raw = os.readlink(path)
        else:
            raw = ""
        result[str(path.relative_to(directory))] = (info.st_mode, info.st_ino, info.st_size, raw)
    return result


def trial(exe, rust, name):
    with tempfile.TemporaryDirectory(prefix="rk-files-", dir="/tmp") as tmp:
        base = Path(tmp).resolve()
        project = base / "project"
        other = project / "other.txt"
        source = project / START
        target = project / "new.txt"
        spare = project / "spare.txt"
        alias = (project / "nested/.." / START).as_uri()
        existing = other.as_uri()
        new = target.as_uri()
        overwrite = dict(overwrite=True, ignoreIfExists=True)
        before = {}

        def prepare(root):
            if name == "fifo":
                os.mkfifo(target, 0o600)
            if name == "directory":
                target.mkdir()
            if name == "symlink":
                target.symlink_to(base / "outside.txt")
            if name == "ancestor":
                (root / "nested").mkdir()
                (root / "nested/inside").symlink_to(base, target_is_directory=True)
            if name == "invalid-bytes":
                target.write_bytes(b"not\xffutf8")
            if name == "large":
                with target.open("wb") as stream:
                    stream.truncate(16 * MIB + 1)
            if name.startswith("ignored-") or name in ("same-limit", "within-limit", "too-much-text"):
                for i in range(5):
                    size = 13 * MIB if name != "within-limit" or i != 4 else 12 * MIB
                    with (root / f"file{i}").open("wb") as stream:
                        stream.truncate(size)
            if name.startswith("overwrite-"):
                target.write_bytes(b"competing\n")
                target.chmod(0o751)
            if name in ("dirty-alias", "stale-alias", "open-same", "hidden-same"):
                (root / "nested").mkdir()
            before.update(state(root))

        def rename(a, b, **options):
            return dict(kind="rename", oldUri=a, newUri=b, options=options)

        def create(uri, **options):
            return dict(kind="create", uri=uri, options=options)

        rejected = {
            "fifo": document(new),
            "directory": create(new, **overwrite),
            "symlink": create(new, **overwrite),
            "invalid-bytes": document(new, edit("fix")),
            "ancestor": create((project / "nested/inside/outside.txt").as_uri(), **overwrite),
            "large": create(new, ignoreIfExists=True),
            "no-source": dict(kind="rename", newUri=new),
            "no-destination": dict(kind="rename", oldUri=existing),
            "no-target": dict(kind="delete"),
            "protected-rename": rename(existing, (project / ".env.prod").as_uri()),
            "stale-alias": document(alias, edit("bad"), version=1),
        }
        touched = None
        if name in rejected:
            ops = [create(spare.as_uri()), rejected[name]]
        elif name.startswith("overwrite-"):
            ops = [create(new, **overwrite) if name == "overwrite-create" else rename(existing, new, **overwrite)]
        elif name == "encoded":
            touched = project / "a + ?# 🌊.txt"
            ops = [create(touched.as_uri()), document(touched.as_uri(), edit("edited", 0, 0))]
        elif name == "dirty-alias":
            touched = source
            ops = [document(alias, edit("word", 1, 4), version=2)]
        elif name.endswith("-same"):
            touched = source if name == "open-same" else other
            uri = touched.as_uri()
            renamed = (project / "nested/.." / touched.name).as_uri()
            ops = [
                document(uri, edit("one")),
                rename(uri, renamed, overwrite=True),
                document(renamed, edit("two")),
            ]
        else:
            ops = []
            for i in range(5):
                uri = (project / f"file{i}").as_uri()
                if name == "ignored-rename":
                    ops.append(rename(uri, existing, ignoreIfExists=True))
                elif name == "same-limit":
                    ops.append(rename(uri, uri, overwrite=True))
                elif name == "too-much-text":
                    if i < 3:
                        ops.append(document(uri))
                else:
                    ops.append(create(uri, ignoreIfExists=True))

        typed = name in ("dirty-alias", "stale-alias")
        trigger = "textDocument/didChange" if typed else "textDocument/didOpen"
        request = dict(id=7, params=dict(edit=dict(documentChanges=ops)))
        with opened(exe, rust, base, [request], prepare=prepare, trigger=trigger) as (c, root, log):
            if typed:
                wait_for(c, log, lambda rows: any(m.get("method") == "textDocument/didOpen" for m in rows))
                c.keys("iX")
            rows = wait_for(c, log, lambda rows: bool(response(rows)))
            (reply,) = response(rows)
            assert reply["id"] == request["id"]
            result = reply["result"]
            why = (result.get("failureReason") or "").replace(str(base), "~")
            ok = result["applied"]
            assert ok == CASES[name], (name, result)
            assert (base / "outside.txt").read_bytes() == b"untouched\n"
            assert not any(root.glob(".red-lsp-*.tmp"))
            if not ok or name == "within-limit":
                assert state(root) == before
            if not ok:
                assert why
                assert not spare.exists()
                assert ("Xabc" if typed else "abc") in c.rows[0]
            if name == "overwrite-create":
                assert target.read_bytes() == b"" and target.stat().st_mode & 0o777 == 0o751
            if name == "overwrite-rename":
                assert target.read_bytes() == OTHER.encode() and not other.exists()
                assert target.stat().st_ino == before["other.txt"][1]
            if touched:
                initial = ORIGINAL if touched == source else OTHER if touched == other else ""
                desired = "Xword" + ORIGINAL[3:] if typed else "two" + initial[3:] if initial else "edited"
                assert touched.read_bytes() == initial.encode()
                if typed:
                    c.keys("\x1b")
                c.keys(":wa\r")
                assert touched.read_bytes() == desired.encode(), (name, touched.read_bytes())
                if touched != source:
                    c.keys(":bn\r")
                c.keys("u:wa\r")
                expected = ("X" if typed else "") + initial
                assert touched.read_bytes() == expected.encode(), (name, touched.read_bytes())
                if typed:
                    c.keys("u:wa\r")
                    assert source.read_bytes() == initial.encode()
            return ok, why


def compare(red, cases):
    for name in cases:
        ref = trial(red, True, name)
        k = trial(BINARY, False, name)
        assert ref == k, (name, ref, k)
    print(f"{len(cases)} workspace file checks, {sum(CASES[k] for k in cases)} accepted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or list(CASES))
