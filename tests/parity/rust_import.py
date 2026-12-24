"""Apply and undo an import supplied by an installed rust-analyzer."""

import argparse
import errno
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_views import difference, saved_grid
from vim_insert_keys import BINARY, ESC, OPTIONS, SAVE, first_launch, settle


SOURCE = "mod symbols;\n\nfn main() {\n    let _ = Gala;\n}\n"
IMPORTED = "use crate::symbols::GalacticWidget;\n\n" + SOURCE.replace("Gala", "GalacticWidget")
SYMBOLS = b"pub struct GalacticWidget;\n"


def run(exe, ref, analyzer):
    tmp = tempfile.TemporaryDirectory(prefix="rk-import-", dir="/tmp")
    try:
        return trial(exe, ref, analyzer, Path(tmp.name).resolve() / "work")
    finally:
        # A checker leaving the workspace can create its last output
        # while the owner exits. Only retry for our own temporary tree.
        deadline = time.monotonic() + 5
        while True:
            try:
                tmp.cleanup()
                break
            except OSError as exc:
                if exc.errno != errno.ENOTEMPTY or time.monotonic() > deadline:
                    raise
                time.sleep(.1)


def trial(exe, ref, analyzer, home):
    def setup(root, env):
        (root / "Cargo.toml").write_text(
            '[package]\nname = "completion-trial"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        (root / "src/symbols.rs").write_bytes(SYMBOLS)
        env.update(
            PATH=str(analyzer.parent) + os.pathsep + env["PATH"],
            CARGO_HOME=str(root / ".cargo"), CARGO_NET_OFFLINE="true",
            RUSTUP_AUTO_INSTALL="0", RAYON_NUM_THREADS="2", CARGO_BUILD_JOBS="2",
        )

    opts = [
        *OPTIONS, "lsp.enabled=true", "completion.buffer_words=false", "show_diagnostics=true",
        "lsp.servers.rust.command=" + json.dumps(str(analyzer)), "lsp.servers.rust.args=[]",
    ]
    frames = []
    with first_launch(exe, ref, home=home, content=SOURCE, name="src/main.rs", options=opts, prepare=setup) as (ed, cfg):
        source = cfg.parents[1] / "src/main.rs"

        def capture():
            settle(ed, .15)
            frames.append(saved_grid(ed, source))

        ed.send("q", frame=False)
        ed.wait(lambda: "Take the guided tour" not in ed.screen)
        ed.wait(lambda: "cannot find value" in ed.lines.get(4, ""), timeout=32)
        ed.send("3j$i", frame=False)
        ed.sees("INSERT")
        # Wait for this request. Reissuing it while the analyzer is busy
        # cancels the outstanding completion and can starve the reply.
        ed.send("\x00", frame=False)
        ed.wait(lambda: any("│" in row and "GalacticWidget" in row
                            for row in ed.lines.values()), timeout=20)
        capture()
        ed.send("\t", frame=False)
        ed.sees("use crate::symbols::GalacticWidget;")
        ed.sees("let _ = GalacticWidget;")
        assert source.read_text() == SOURCE
        capture()
        def change(key, expected):
            ed.send(key, frame=False)
            ed.sees("NORMAL")
            ed.wait(lambda: all(line in ed.lines.get(i, "") for i, line in
                                enumerate(expected.splitlines(), 1) if line))

        # Compare the full history before transient write notices appear.
        for key, expected in ((ESC, IMPORTED), ("u", SOURCE), ("\x12", IMPORTED), ("u", SOURCE)):
            change(key, expected)
            capture()
            assert source.read_text() == SOURCE

        for key, expected in (("\x12", IMPORTED), ("u", SOURCE)) * 2:
            change(key, expected)
            before, prior = ed.frames, source.read_bytes()
            ed.send(SAVE, frame=False)
            # Diagnostics can clear the transient notice. Check the
            # actual write and editor state independently of its lifetime.
            assert prior != expected.encode()
            ed.wait(lambda: ed.frames > before and source.read_bytes() == expected.encode()
                    and "NORMAL" in ed.lines.get(ed.rows - 1, "")
                    and "[+]" not in ed.lines[ed.rows - 1])
            assert source.with_name("symbols.rs").read_bytes() == SYMBOLS
    return frames


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("--rust-analyzer", type=Path, required=True, help="installed binary next to rustc and cargo")
    args = parser.parse_args()
    tool = args.rust_analyzer.absolute()
    for program in (tool, tool.with_name("rustc"), tool.with_name("cargo")):
        if not os.access(program, os.X_OK):
            parser.error(f"missing local executable {program}")
    expected = run(args.red.resolve(), True, tool)
    actual = run(BINARY, False, tool)
    errors = 0
    for index, (old, new) in enumerate(zip(expected, actual, strict=True)):
        if message := difference(old, new):
            print(index, message)
            errors += 1
    print(f"{len(actual)-errors}/{len(actual)} rust-analyzer grids matched, four saves per editor.")
    if errors:
        raise SystemExit(1)
