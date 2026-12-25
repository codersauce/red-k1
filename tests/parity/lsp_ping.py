"""Compare DoPing with isolated language servers. No workspace content is sent by the probe."""

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import multi_servers as servers
from git_dashboard import settle
from terminal_views import difference, saved_grid
from welcome import BINARY, first_launch

PING = "\x1b[17~"
CASES = {key: key for key in ("disabled", "other", "only-zulu", "extensions", "inverted")}
CASES.update(switch="other", count="other")


def requests(root):
    entries = []
    for name in servers.BOTH:
        path = root / name
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            if not line.endswith("}"):
                continue
            msg = json.loads(line)
            if msg.get("method") == "workspace/symbol":
                assert msg["params"] == {"query": ""}, msg
                entries.append((name, msg["id"]))
    return entries


def run(exe, reference, name):
    settings = CASES[name]
    active = servers.CASES[settings]

    def prepare(root, _):
        (root / "other.txt").write_text("plain\n")
        base = root / ("config/red" if reference else "config/red-k1")
        base.mkdir(parents=True)
        (base / "config.toml").write_text(servers.settings(root, settings))

    flags = ['keys.normal.F6="DoPing"', "lsp.enabled=" + str(bool(active)).lower(),
             "completion.auto_trigger=false", "key_hints.enabled=false", "formatting.on_save=false"]
    with first_launch(exe, reference, content=servers.BEFORE, name=servers.FILE, prepare=prepare,
                      expect_welcome=False, options=flags) as (ed, cfg):
        root = cfg.parents[1]
        file = root / servers.FILE
        ed.sees("NORMAL")
        if active:
            ed.wait(lambda: all(servers.record(root, n) for n in active), timeout=8)
        count = 0
        frames = []

        def press(key):
            nonlocal count
            ed.send(key, frame=False)
            if key.endswith(PING) and active:
                count += 2 if key.startswith("2") else 1
                ed.wait(lambda: len(requests(root)) >= count)
            settle(ed, 0.16)
            frames.append(saved_grid(ed, file))
            assert len(requests(root)) == count, (name, requests(root), count)

        press(("2" if name == "count" else "") + PING)
        if name == "switch":
            press(":e other.txt\r")
            ed.sees("other.txt")
            press(PING)
            press(":bprev\r")
            ed.sees(servers.FILE)
        press("A!")
        press("\x1b")
        press(PING)
        assert file.read_bytes() == servers.BEFORE.encode()
        press(":w\r")
        assert file.read_bytes() == servers.AFTER.encode()
        press("u")
        press(":w\r")
        assert file.read_bytes() == servers.BEFORE.encode()
        calls = requests(root)
        assert len(calls) == len(set(calls)) == count
        assert (root / "other.txt").read_text() == "plain\n"
        if active:
            assert len({server for server, _ in calls}) == 1
            assert calls[0][0] in active
            if not reference:
                assert calls[0][0] == sorted(active)[0], (name, calls)
        else:
            assert all(not (root / ("started-" + key)).exists() for key in servers.BOTH)
        return frames, calls


def compare(red, names):
    screens = total = differences = 0
    for name in names:
        old, left = run(red, True, name)
        new, right = run(BINARY, False, name)
        assert len(left) == len(right)
        total += len(left)
        differences += int(bool(left and left[0][0] != right[0][0]))
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            assert not (why := difference(a, b)), (name, i, why)
            screens += 1
    print(f"{len(names)} histories, {screens} styled screens, {total} empty queries per editor, "
          f"{len(names)*2} exact saves per editor, {differences} different recipient choices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
