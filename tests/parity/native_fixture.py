"""Verify and approve a supplied native test grammar in a disposable home."""

import hashlib
import json
from pathlib import Path
import subprocess


def add_native_c(parser, *, required=False):
    parser.add_argument("--native-c", type=Path, required=required, help="An explicitly trusted local C grammar")
    parser.add_argument("--sha256", required=required, help="Expected digest of the C grammar")


def read_native_c(parser, args):
    if args.native_c is None and args.sha256 is None:
        return None
    if not (args.native_c and args.sha256):
        parser.error("Specify both --native-c and --sha256")
    data = args.native_c.read_bytes()
    if hashlib.sha256(data).hexdigest() != args.sha256:
        parser.error("C grammar bytes differ from the expected digest")
    return data, args.sha256


def approve(exe, root, cfg, env, grammar):
    data, digest = grammar
    module = cfg / "fixture.so"
    module.write_bytes(data)
    result = subprocess.run([exe, "language", "trust", module], cwd=root, env=env, check=True,
                            capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
    assert digest.encode() in result.stdout
    record = cfg / "trusted-grammars.json"
    assert json.loads(record.read_bytes())["grammars"] == {str(module): digest}
    return record
