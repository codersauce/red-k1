"""Compare Vim text objects and cursor goals with edits, exact files and undo."""

import argparse
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from git_dashboard import settle
from terminal_views import difference, resize_grid, saved_grid, send_step
from welcome import first_launch, BINARY

TEXT = "a🌊écde\n  second line\n\tlast\n"
ESC, END = "\x1b", "\x1b[F"
WORDS = "before\n  second line  \n\n next.name_2(value);\nfinal line\n"
TOKENS = "a🌊écde\nhello,world!  next\n  βeta  雪.終\ntabs\t\there\nlast\n"
GOALS = "ab\nlonger line\n\nx\n\tother\n🌊\nécho\nlast\n"
CASES = {
    "visual-change": ("alpha beta", ["v", "w", "c", "REPLACED", ESC], "REPLACEDeta"),
    "visual-change-lines": ("one\ntwo\nthree", ["V", "j", "c", "X", ESC], "X\nthree"),
    "family-word": ("👨‍👩‍👧‍👦 abc def", ["l", "w", "w", "b", "dw"], "👨‍👩‍👧‍👦 def"),
    "word-delete": ("alpha beta gamma", ["w", "diw"], "alpha  gamma"),
    "word-around": ("alpha beta gamma", ["w", "daw"], "alpha gamma"),
    "word-change": ("alpha beta gamma", ["w", "ciwBETA", ESC], "alpha BETA gamma"),
    "macro-bang": ('println!("hi");', ["diw"], '!("hi");'),
    "macro-visual": ('println!("hi");', ["viw", "x"], '!("hi");'),
    "indent": (TEXT, ["j", "diw"]),
    "indent-change": (TEXT, ["j", "ciwX", ESC]),
    "indent-select": (TEXT, ["j", "viw", "d"]),
    "indent-wide": (TEXT, ["j", "viW", "x"]),
    "indent-around": (TEXT, ["j", "daw"]),
    "indent-count": (WORDS, ["j", "d2iw"]),
    "around": (WORDS, ["j", "w", "daw"]),
    "trailing": (WORDS, ["j", "$", "diw"]),
    "middle": (WORDS, ["j", "w", "d2iw"]),
    "third": (WORDS, ["j", "w", "3diw"]),
    "cross": (WORDS, ["j", "2w", "d2aw"]),
    "punctuation": (TOKENS, ["j", "5l", "diw"]),
    "punctuation-count": (TOKENS, ["j", "d2iw"]),
    "punctuation-big": (TOKENS, ["j", "diW"]),
    "punctuation-around": (TOKENS, ["j", "5l", "daW"]),
    "ideogram": (TOKENS, ["2j", "2w", "diw"]),
    "accent": (TOKENS, ["2l", "viw", "x"]),
    "wave": (TOKENS, ["l", "diw"]),
    "tabs": (TOKENS, ["3j", "4l", "diw"]),
    "nonbreaking": ("left\u00a0right\nkeep\n", ["4l", "diw"]),
    "end": (TEXT, ["$", "j", "x"]),
    "end-key": (TEXT, [END, "j", "x"]),
    "end-visual": (TEXT, ["v", "$", "j", "d"]),
    "end-line": (TEXT, ["V", "$", "j", ESC, "x"]),
    "end-count": (GOALS, ["$", "3j", "j", "x"]),
    "end-empty": (GOALS, ["$", "2j", "j", "k", "k", "x"]),
    "end-wide": (GOALS, ["$", "5j", "j", "x"]),
    "end-wide-direct": (GOALS, ["6G", "$", "x"]),
    "end-wide-vertical": (GOALS, ["$", "5j", "x"]),
    "end-wide-multi": ("abc\nab🌊\nz\n", ["$", "j", "x"]),
    "end-tab-direct": ("a\t\nz\n", ["$", "x"]),
    "end-tab-vertical": ("abc\na\t\nz\n", ["$", "j", "x"]),
    "end-reset": (GOALS, ["$", "h", "j", "x"]),
    "end-top": (TEXT, ["$", "G", "k", "x"]),
    "end-up": (TEXT, ["G", "$", "k", "x"]),
    "end-undo": (GOALS, ["$", "j", "x", "u", "k", "j", "x"]),
    "end-escape": (GOALS, ["$", ESC, "j", "x"]),
    "end-exit-visual": (GOALS, ["v", "$", ESC, "j", "x"]),
    "end-enter-visual": (GOALS, ["$", "v", "j", "d"]),
    "end-up-in-visual": (TEXT, ["j", "v", "$", "k", "d"]),
    "end-down-in-visual": (TEXT, ["j", "v", "$", "j", "d"]),
    "wide-escape": (TEXT, ["j", "v", "2l", "k", ESC, "x"]),
    "wide-escape-next": (TEXT, ["j", "v", "2l", "k", ESC, "j", "x"]),
    "swap": (TEXT, ["l", "v", "2l", "o", "j", "d"]),
    "swap-upper": (TEXT, ["l", "v", "2l", "O", "j", "d"]),
    "swap-back": (TEXT, ["j", "v", "k", "o", "l", "d"]),
    "swap-lines": (TEXT, ["l", "V", "j", "o", "j", "d"]),
}


def check_last_column(name, index, source, column, rust, port):
    # Only the column in the status line may change, including its cell.
    rows, cursor, native, cells = rust
    status = rows[-2]
    assert status.endswith(f":{column + 1}"), (name, status)
    y = int(status.split()[-1].split(":")[0])
    assert rows[y - 1][4 + column - 1] == source.splitlines()[y - 1][-1]
    updated = rows.copy()
    updated[-2] = status[:-1] + str(column)
    updated_cells = [
        (r, x, str(column), *style) if r == len(rows) - 1 and x == len(status) - 1 else (r, x, ch, *style)
        for r, x, ch, *style in cells
    ]
    assert (updated, cursor, native, updated_cells) == port, (name, index, port[0][-2])
    return True


def run(exe, reference, home, name, case, changed=True, helix=False, *, filename="file.txt",
        overrides=(), prepare=None, welcome=True, inspect_reference=None, wait_for_edit=False, status_changes=(),
        reference_notice=None):
    source, steps, *expected = case
    options = ["key_hints.enabled=false", "completion.auto_trigger=false", "formatting.on_save=false"]
    if helix:
        options.append("editing_model=helix")
    options.extend(overrides)
    views, writes = [], []
    with first_launch(
        exe, reference, name=filename, home=home, options=options, content=source, prepare=prepare, expect_welcome=welcome,
    ) as (ed, _):
        path = home / filename
        if welcome:
            ed.send("q", frame=False)
            ed.wait(lambda: "Take the guided tour" not in ed.screen)
        ed.sees("NOR" if helix else "NORMAL")
        for index, key in enumerate([*steps, ":w!\r", "u", ":w!\r"]):
            if isinstance(key, tuple) and isinstance(key[0], int):
                resize_grid(ed, *key)
                settle(ed, .13)
                views.append(saved_grid(ed, path))
                continue
            key, mode = key if isinstance(key, tuple) else (key, None)
            submitting = key == "\r" and ed.lines.get(ed.rows, "").startswith(("/", "?"))
            before = ed.frames
            prior = ed.lines.get(ed.rows - 1, "")
            send_step(ed, key)
            if key in status_changes:
                ed.wait(lambda: ed.lines.get(ed.rows - 1, "") != prior)
            if mode:
                ed.wait(lambda: ed.lines.get(ed.rows - 1, "").strip().startswith(mode))
            if wait_for_edit and index in (len(steps) - 1, len(steps) + 1):
                # Both the edit and the post-save undo must make the file dirty.
                ed.wait(lambda: "[+]" in ed.lines.get(ed.rows - 1, ""))
            if submitting:
                # A queued prompt frame can arrive before the operator
                # finishes. Inspect the file once it has the cursor again.
                ed.wait(lambda: ed.cursor is not None and ed.cursor[1] != ed.rows)
            if key.startswith(":w"):
                if wait_for_edit:
                    previous = writes[-1] if writes else source.encode()
                    ed.wait_for_write(path, after=before, previous=previous)
                if reference and reference_notice:
                    reference_notice(ed, path)
                else:
                    ed.saved(path)
                writes.append(path.read_bytes())
            settle(ed, 0.13)
            views.append(saved_grid(ed, path))
            if reference and inspect_reference:
                inspect_reference(ed, name, path, views)
        if expected and isinstance(expected[0], tuple):
            assert writes == [value.encode() for value in expected[0]], (name, writes)
        else:
            assert writes[1] == source.encode(), (name, writes)
            if expected:
                assert writes[0] == expected[0].encode(), (name, writes)
        assert writes[-1] == source.encode(), (name, writes)
        if reference:
            assert (writes[0] != writes[-1]) == changed, (name, writes)
    return views, writes


def check_write_size(cases, edits, name, step, old, new):
    if name not in edits or step != len(cases[name][1]) or old == new:
        return False
    original, fixed = edits[name]
    rows = old[0].copy()
    size = f"{len(original)}B written"
    assert rows[-1].endswith(size)
    rows[-1] = rows[-1].removesuffix(size) + f"{len(fixed)}B written"
    assert rows == new[0] and old[1:3] == new[1:3]
    for a, b in zip(old[3], new[3], strict=True):
        assert a[:2] == b[:2] and a[3:] == b[3:]
        if a[2] != b[2]:
            assert a[0] == len(rows) and b[2] == rows[-1][a[1]]
    return True


def compare(red, names, cases=CASES, unchanged=(), helix=(), launch=None, correction=None,
            correction_label="Vim cursor corrections (#535)", expected_edits=None, controls=None):
    total = saved = mismatches = different = corrected = separate = 0
    for name in names:
        with tempfile.TemporaryDirectory(dir="/tmp", prefix="rk-word-") as tmp:
            home = Path(tmp).resolve() / "work"
            options = launch(name) if launch else {}
            original, wanted = run(
                red, True, home, name, cases[name], name not in unchanged, name in helix, **options,
            )
            if controls and name in controls:
                # Pin the original defect, then replay an independent control
                # in the same path so even the full write notices can match.
                raw, control = controls[name]
                assert wanted[0] == raw, (name, wanted)
                home.rename(home.with_name("original"))
                original, wanted = run(red, True, home, name, control, **options)
                print(f"Verified the original bytes and the separate {name} control.")
            home.rename(home.with_name("red"))
            actual, results = run(BINARY, False, home, name, cases[name], helix=name in helix, **options)
            for i, (a, b) in enumerate(zip(original, actual, strict=True)):
                if correction and correction(name, i, a, b):
                    corrected += 1
                    continue
                total += 1
                if diff := difference(a, b):
                    mismatches += 1
                    print(name, i, diff)
            saved += len(wanted)
            if expected_edits and name in expected_edits:
                *original_edits, fixed_edit = expected_edits[name]
                assert results[0] == fixed_edit, (name, results[0], fixed_edit)
                if wanted[0] != fixed_edit:
                    assert wanted[0] in original_edits, (name, wanted[0], original_edits)
                    # run() independently checked each undo against the input.
                    assert wanted[1] == results[1]
                    separate += 1
                    saved -= 1
                    continue
            if wanted != results:
                print(name, "saves", wanted, results)
                different += sum(a != b for a, b in zip(wanted, results, strict=True))
    if separate:
        print(f"Verified {separate} intentionally different saves against both byte strings.")
    if corrected:
        print(f"Verified {corrected} separate {correction_label}.")
    print(f"{total-mismatches}/{total} editing grids and {saved-different}/{saved} exact saves matched.")
    if mismatches or different:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("red", type=Path)
    parser.add_argument("cases", nargs="*")
    args = parser.parse_args()
    compare(args.red.resolve(), args.cases or CASES)
