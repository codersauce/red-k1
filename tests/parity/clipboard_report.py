"""Compare clipboard selection and capture complete OSC 52 packets inside private PTYs."""

import argparse
import base64
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cli_report import capture
from terminal_test import BINARY

TOKEN = "red clipboard test (Osc52) — café 👻".encode()
PACKET = b"\x1b]52;c;" + base64.b64encode(TOKEN) + b"\x07"
OSC = "clipboard.backend=osc52"

# Auto-detection is report-only. Copies require a forced non-native policy.
CASES = {
    "ssh-tty": ((), {"SSH_TTY": "/dev/fixture"}),
    "ssh-client": ((), {"SSH_CLIENT": "fixture"}),
    "ssh-connection": ((), {"SSH_CONNECTION": "fixture"}),
    "herdr": ((), {"HERDR_ENV": "1"}),
    "herdr-program": ((), {"TERM_PROGRAM": "herdr"}),
    "tmux": ((), {"TMUX": "fixture"}),
    "all": ((), {"TMUX": "fixture", "SSH_TTY": "fixture", "HERDR_ENV": "1"}),
    "dumb": ((), {"SSH_TTY": "fixture", "TERM": "dumb"}),
    "non-markers": ((), {"SSH_TTY": "", "SSH_CONNECTION": "", "SSH_CLIENT": "", "TMUX": "",
                         "HERDR_ENV": "0", "HERDR_SESSION": "1", "TERM": "dumb"}),
    "disabled": (("clipboard.enabled=false",), {}),
    "disabled-osc": (("clipboard.enabled=false", OSC), {}),
    "none": (("clipboard.backend=none",), {}),
    "osc": ((OSC,), {}),
    "osc-dumb": ((OSC,), {"TERM": "dumb"}),
    "no-sync": ((OSC, "clipboard.sync_on_paste=false", "clipboard.sync_on_yank=false"), {}),
    "zero": ((OSC, "clipboard.max_bytes=0"), {}),
    "too-large": ((OSC, "clipboard.max_bytes=262145"), {}),
    "bad-backend": (("clipboard.backend=unknown",), {}),
    "bad-file": ((), {"SSH_TTY": "fixture"}),
}
for n in (1, len(TOKEN) - 1, len(TOKEN), len(TOKEN) + 1, 262144):
    CASES[f"limit-{n}"] = ((OSC, f"clipboard.max_bytes={n}"), {})


def run(exe, home, name, copy, terminals):
    options, markers = CASES[name]
    home.mkdir()
    env = {
        "PATH": str(home / "empty"), "HOME": str(home), "TERM": "xterm-256color", **markers,
        **{f"XDG_{k}_HOME": str(home / k.lower()) for k in ("DATA", "STATE", "CONFIG", "CACHE")},
    }
    if name == "bad-file":
        for dirname in ("red", "red-k1"):
            path = home / "config" / dirname
            path.mkdir(parents=True)
            (path / "config.toml").write_text("clipboard.max_bytes = 0\n")
    args = [exe, *("-c" + option for option in options), "clipboard"]
    if copy:
        assert set(options).intersection({OSC, "clipboard.enabled=false", "clipboard.backend=none"})
        args.append("--test-copy")
    status, out, err = capture(args, home, env, terminals)
    assert b"\x1b]52;" not in err
    if copy:
        accepted = name in ("osc", "osc-dumb", "no-sync") or (
            name.startswith("limit-") and int(name[6:]) >= len(TOKEN)
        )
        assert (status == 0) == (1 in terminals and accepted), (name, terminals)
    packets = int(copy and status == 0)
    assert out.count(b"\x1b]52;") == out.count(PACKET) == packets, (name, copy, terminals)
    if name == "bad-file" and exe == BINARY:
        err = err.replace(b"run red-k1 --check-config", b"run red --check-config")
    return status, out, err


def compare(red, names):
    reports = packets = 0
    for name in names:
        options, _ = CASES[name]
        for copy in (False, True):
            if copy and not (OSC in options or name in ("disabled", "none")):
                continue
            for terminals in ((), (1,), (2,), (1, 2)):
                with tempfile.TemporaryDirectory(prefix="rk-clip-", dir="/tmp") as tmp:
                    home = Path(tmp).resolve() / "work"
                    reference = run(red, home, name, copy, terminals)
                    home.rename(home.with_name("reference"))
                    actual = run(BINARY, home, name, copy, terminals)
                assert reference == actual, (name, terminals, copy, reference, actual)
                packets += actual[1].count(PACKET)
                reports += 1
    print(f"{reports} reports and exits matched across {len(names)} fixtures, including {packets} OSC 52 writes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
