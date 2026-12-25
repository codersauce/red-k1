"""Verify ordered and overlapping UTF-16 edit requests on long lines."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from workspace_requests import BINARY, START, document, edit, mismatch, run

CASES = {
    "ascii": ("abc", 12000, 256),
    "forward": ("🌊éx", 12000, 256),
    "reverse": ("🌊éx", 12000, 256),
    "interleaved": ("éx🌊", 12000, 256),
    "many": ("🌊éx", 1800, 900),
    "crlf": ("🌊éx", 360, 180),
    "same-position": ("🌊éx", 9, 256),
    "outside": ("🌊éx", 12000, 256),
    "surrogate": ("🌊éx", 12000, 256),
    "line": ("🌊éx", 12000, 256),
    "overlap": ("🌊éx", 12000, 256),
    "late": ("🌊éx", 12000, 256),
}


def trial(exe, rust, case):
    token, size, count = CASES[case]
    width = len(token.encode("utf-16-le")) // 2
    source = token * size + "\n"
    positions = [(i + 1) * size // (count + 1) for i in range(count)]
    changes = [edit("!", p * width, (p + 1) * width) for p in positions]
    spots = set(positions)
    result = "".join("!" if i in spots else token for i in range(size)) + "\n"
    failure = None
    if case == "crlf":
        source = (token * 2 + "\r\n") * count
        changes = [edit("!", width, width * 2, n) for n in range(count)]
        result = (token + "!\r\n") * count
    if case == "same-position":
        changes = [edit(str(n) + ".", width, width) for n in range(count)]
        changes.insert(42, edit("!", width, width * 2))
        result = token + "".join(str(n) + "." for n in range(count)) + "!" + token * (size - 2) + "\n"
    elif case == "interleaved":
        changes = changes[::2] + changes[1::2]
    elif case != "forward":
        changes.reverse()
    if case == "outside":
        changes.append(edit("!", width * size, width * size + 1))
        failure = "outside its line"
    if case in {"surrogate", "late"}:
        changes.append(edit("!", 1, 2))
        failure = "splits a UTF-16 character"
    if case == "line":
        changes.extend([edit("!", 0, 1, 5), edit("!", 1, 2)])
        failure = "line 5 is outside the document"
    if case == "overlap":
        changes.append(changes[0])
        failure = "edits overlap"

    def payload(home):
        uri = (home / "project" / START).as_uri()
        ops = [document(uri, *changes, version="live")]
        if case == "late":
            ops.insert(0, document(uri, edit("🙂", 0, 2), version="live"))
        return [dict(id="many", params=dict(edit=dict(documentChanges=ops)))]

    def prepare(root):
        (root / START).write_bytes(source.encode())

    data = run(exe, rust, case, requests=payload, prepare=prepare)
    (answer,) = data["replies"]
    actual = [s[START] for s in data["files"]]
    if failure:
        assert not answer["applied"] and failure in answer["failureReason"], answer
        assert actual == [source.encode(), source.encode()]
        assert len(data["messages"]) == 1
    else:
        assert answer["applied"], answer
        assert actual == [source.encode(), result.encode(), source.encode()]
        assert data["messages"][1][4] == [{"text": result}]
    return data


def compare(red, cases):
    frames = files = 0
    for name in cases:
        expected = trial(red, True, name)
        actual = trial(BINARY, False, name)
        for key in actual:
            assert expected[key] == actual[key], (name, key, mismatch(expected[key], actual[key]))
        frames += len(actual["frames"])
        files += len(actual["files"])
    print(f"{len(cases)} UTF-16 batches, {frames} styled frames and {files} directory snapshots per editor.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or list(CASES))
