"""Compare Red's editor state and live v2 snapshots after each recorded key."""

import argparse
import collections
import json
import os
from pathlib import Path
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[2]
CASES = ROOT / "tests/reference.json"
ADDITIONAL = Path(__file__).with_name("editing.json")
WINDOWS = Path(__file__).with_name("windows.json")
REGISTER_COMPAT = Path(__file__).with_name("register-compat.json")


def reference(oracle, cases, temp):
    output = temp / "rust.json"
    inputs = temp / "keys.json"
    inputs.write_text(json.dumps(cases))
    env = dict(
        os.environ,
        HOME=str(temp),
        XDG_CONFIG_HOME=str(temp / "config"),
        XDG_STATE_HOME=str(temp / "state"),
    )
    subprocess.run(
        [oracle, inputs, output, "--observe"],
        cwd=temp,
        env=env,
        check=True,
        timeout=180,
    )
    records = json.loads(output.read_bytes())
    observations = [record.pop("observed") for record in records]
    for case, record, steps in zip(cases, records, observations, strict=True):
        for expected, fields in zip(record["states"], steps, strict=True):
            fields["state"] = expected
        # A fresh run can reproduce the same mistake in both editors.
        # Check independently transcribed results before comparing them.
        for step, checks in case.get("checks", ()):
            if not 1 <= step <= len(steps):
                raise ValueError(f"{case['id']} has no step {step}")
            state = record["states"][step - 1]
            for field, value in checks.items():
                if type(state[field]) is not type(value) or state[field] != value:
                    raise ValueError(
                        f"{case['id']} step {step} expected {field}={value!r}, got {state[field]!r}"
                    )
        if "states" not in case:
            case["states"] = record["states"]
        if case != record:
            raise ValueError(
                f"The Rust observations changed the original checkpoints for {case['id']}"
            )
    output.write_text(json.dumps(records, ensure_ascii=False))
    return observations, output


def port(cases, reference_file):
    env = dict(os.environ, RED_K1_REFERENCE=str(reference_file), RED_K1_TRACE_STATE="compare")
    result = subprocess.run(
        [
            ROOT / "tools/k1",
            "test",
            ".",
            "--show-output",
            "--",
            "production-key-checkpoints",
        ],
        env=env,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        text=True,
        timeout=240,
    )
    if result.returncode:
        print(
            "\n".join(
                line
                for line in result.stdout.splitlines()
                if not line.startswith("CHECKPOINT ")
            )
        )
        result.check_returncode()
    output = {}
    for line in result.stdout.split("\n"):
        if not line.startswith("CHECKPOINT "):
            continue
        row = json.loads(line.removeprefix("CHECKPOINT "))
        index = (row.pop("name"), row.pop("step"))
        if index in output:
            raise ValueError(f"Repeated K1 checkpoint {index}")
        output[index] = row
    count = sum(len(c["keys"]) for c in cases)
    if len(output) != count:
        raise ValueError(f"Expected {count} K1 checkpoints, got {len(output)}")
    return output


def defaults(node):
    if node["kind"] == "window":
        node.setdefault("scroll_height", 0)
        node.setdefault("scroll_lines", None)
        return
    for key in ("left", "right", "top", "bottom"):
        if key in node:
            defaults(node[key])


def normalize(value):
    # Keep every substantive field. Rust omits defaults for several
    # optional attributes. Map key order and transaction UUIDs vary by run.
    s = value["session"]
    del s["cwd"], s["saved_at_ms"]
    s.setdefault("agent_conversation", None)
    s.setdefault("agent_session_resumable", False)
    s.setdefault("agent_transcript", None)
    s.setdefault("inline_history", {"conversations": [], "sources": {}})
    s.setdefault("plugin_extensions", {})
    s.setdefault("panels", {"focused": None, "panels": []})
    defaults(s["window_layout"]["root"])
    for key in ("local_marks", "global_marks", "special_marks"):
        s[key].sort(key=lambda m: (m["buffer_index"], m["name"]))
    ids = set()
    for buf in s["buffers"]:
        buf.setdefault("readonly", False)
        buf.setdefault("existed", False)
        for node in buf["undo_history"]["nodes"]:
            tx = node["transaction"]
            key = uuid.UUID(tx.pop("id"))
            if key in ids:
                raise ValueError(f"Duplicate undo transaction {key}")
            ids.add(key)
            del tx["timestamp_ms"]
    return value


def differences(red, k1, path=()):
    if isinstance(red, dict) and isinstance(k1, dict):
        for key in sorted(red.keys() | k1.keys()):
            if key not in red or key not in k1:
                yield (*path, key), red.get(key, "<missing>"), k1.get(key, "<missing>")
            else:
                yield from differences(red[key], k1[key], (*path, key))
    elif isinstance(red, list) and isinstance(k1, list):
        if len(red) != len(k1):
            yield (*path, "length"), len(red), len(k1)
        for i, (a, b) in enumerate(zip(red, k1)):
            yield from differences(a, b, (*path, i))
    elif type(red) is not type(k1) or red != k1:
        yield path, red, k1


def check_visual_end(gaps, selected, *, reference=None):
    """The inclusive > mark must stay before the following unselected row."""
    reference = reference or selected
    assert selected.endswith("\n") and reference.endswith("\n")
    line = selected.removesuffix("\n").removesuffix("\r")
    mark = ("session", "special_marks", 2)
    expected = {
        (*mark, "char_index"): (len(reference), len(line)),
        (*mark, "fallback", "line"): (reference.count("\n"), line.count("\n")),
        (*mark, "fallback", "character"): (0, len(line.rsplit("\n", 1)[-1])),
    }
    assert {g["path"]: (g["red"], g["k1"]) for g in gaps} == {
        path: pair for path, pair in expected.items() if pair[0] != pair[1]
    }, (expected, gaps)
    return True


def cancelled_count(name, step, key, gaps):
    """Check the entire one-character deletion, including the stored undo and both registers."""
    if name != "cancel-count" or step not in (2, 3):
        return False
    if step == 2:
        assert key == "<Esc>" and gaps == [{"path": ("pending",), "red": True, "k1": False}]
        return True
    assert key == "x"
    source = "one two three\nfour five\nsix seven\n"
    deleted = source[:2], source[:1]
    kept = source[2:], source[1:]
    buffer = ("session", "buffers", 0)
    edit = (*buffer, "undo_history", "nodes", 0, "transaction", "edits", 0)
    assert {g["path"]: (g["red"], g["k1"]) for g in gaps} == {
        ("state", "text"): kept,
        (*buffer, "contents"): kept,
        (*edit, "old_text"): deleted,
        (*edit, "range", "end", "character"): (2, 1),
        ("session", "registers", '"', "text"): deleted,
        ("session", "registers", "-", "text"): deleted,
    }, gaps
    return True


def compare(oracle, report, *, strict=False):
    original = json.loads(CASES.read_bytes())
    if any("states" not in case for case in original):
        raise ValueError("Missing original key checkpoints")
    cases = original + json.loads(ADDITIONAL.read_bytes()) + json.loads(WINDOWS.read_bytes())
    cases.extend(json.loads(REGISTER_COMPAT.read_bytes()))
    compare_cases(oracle, report, cases, correction=None if strict else cancelled_count)


def compare_cases(oracle, report, cases, *, correction=None):
    if len(set(case["id"] for case in cases)) != len(cases):
        raise ValueError("Duplicate editor scenario name")
    with tempfile.TemporaryDirectory(prefix="red-states-") as tmp:
        observations, reference_file = reference(oracle, cases, Path(tmp).resolve())
        found = port(cases, reference_file)
    failures = []
    checked = []
    counts = collections.Counter()
    for case, expected in zip(cases, observations, strict=True):
        name = case["id"]
        for i, (key, wanted) in enumerate(zip(case["keys"], expected, strict=True)):
            got = found[name, i]
            gaps = [
                {"path": path, "red": a, "k1": b}
                for path, a, b in differences(normalize(wanted), normalize(got))
            ]
            if correction and correction(name, i + 1, key, gaps):
                checked.append(dict(case=name, step=i + 1, key=key, differences=gaps, correction=True))
            elif gaps:
                failures.append(dict(case=name, step=i + 1, key=key, differences=gaps))
                counts.update(
                    {
                        ".".join(str(k) for k in d["path"] if isinstance(k, str))
                        for d in gaps
                    }
                )
    if report:
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(json.dumps(failures + checked, ensure_ascii=False, indent=2) + "\n")
    print(f"{len(found)-len(failures)-len(checked)}/{len(found)} complete key states matched")
    if checked:
        print(f"{len(checked)} intentional differences verified separately.")
    for field, count in counts.most_common():
        print(f"{count:4} {field}")
    if failures:
        first = failures[0]
        raise SystemExit(
            f"First difference in {first['case']} at key {first['step']} {first['key']!r}: {first['differences'][0]}"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "oracle",
        type=Path,
        help="Compiled tools/oracle.rs from the pinned Rust checkout",
    )
    parser.add_argument("--report", type=Path)
    parser.add_argument(
        "--strict-defaults", action="store_true",
        help="Retained for existing callers. Every comparison now uses the default key bindings.",
    )
    parser.add_argument("--strict", action="store_true", help="Require the original count to survive Escape")
    args = parser.parse_args()
    compare(args.oracle.resolve(), args.report, strict=args.strict)
