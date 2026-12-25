"""Deliver the same input through each editor's terminal attachment."""

import re
import time


def rendered(ed, condition, *, width=96):
    """Wait for a fresh full frame even if an update started mid-row."""
    refresh = 0
    start = ed.rows

    def ready():
        nonlocal refresh
        if ed.rows > start and ed.rows in ed.lines and condition():
            return True
        if time.monotonic() >= refresh:
            ed.resize(width if ed.cols == width + 1 else width + 1, ed.rows + 1 if not refresh else ed.rows)
            refresh = time.monotonic() + .12
        return False

    ed.wait(ready)


def grid(editor):
    return editor.screen.split("\n"), editor.cursor, editor.native_cursor


# Compare the painted cells, including the selected row and bold matches.
# The session client serializes true-color foreground and background per run.
MENU_ROW = re.compile(r"╭[^╮]*╮|│[^│]*│|╰[^╯]*╯")
STYLE = re.compile(rb"\x1b\[0;((?:[134];)*)38;2;(\d+;\d+;\d+);48;2;(\d+;\d+;\d+)m([^\x1b]+)")


def send_step(ed, keys):
    """Send one batch and read the minimum replies before sampling the screen."""
    if not keys:
        return
    # Each plain key on this attachment gets a render, including keys
    # without a visible effect. An escape sequence can be a single event.
    # Background renders can also arrive, so keep the command-specific
    # checks for movement, writes, edits and the final settled screen.
    minimum = 1 if "\x1b" in keys else len(keys)
    prior = ed.frames
    ed.send(keys, frame=False)
    ed.wait(lambda: ed.frames >= prior + minimum)


def resize_grid(ed, cols, rows):
    """Read the resized frame before indexing its rows or sending more input."""
    if (ed.cols, ed.rows) == (cols, rows):
        return
    from terminal_test import visible_columns

    frame = ed.frames
    ed.resize(cols, rows)

    def ready():
        if ed.frames == frame or not all(y in ed.ansi_rows for y in range(1, rows + 1)):
            return False
        # On a shrink, all target row numbers may still exist in the old frame.
        bottom = "".join(run.decode() for _, _, _, run in STYLE.findall(ed.ansi_rows[rows]))
        return visible_columns(bottom) == cols

    ed.wait(ready)


def styled_cells(ed):
    cells = []
    for row in range(1, ed.rows + 1):
        x = 0
        for flags, fg, bg, run in STYLE.findall(ed.ansi_rows[row]):
            for ch in run.decode():
                cells.append((row, x, ch, flags, fg, bg))
                x += 1
        assert x, (row, ed.ansi_rows[row])
    return cells


# A stale continuation can leave just the line number at the top.
# Require the exact source text and preserve every style and cursor.
def visible_first_row(original, actual, line, point, *, offset=5):
    rows, cursor, native, cells = original
    assert rows[0] == line[:offset - 1] and cursor == point, (rows[:2], cursor, point)
    restored = []
    for y, x, char, *style in cells:
        if y == 1 and offset <= x < len(line):
            assert char == " "
            char = line[x]
        restored.append((y, x, char, *style))
    assert ([line, *rows[1:]], cursor, native, restored) == actual


def saved_grid(ed, source):
    root = source.parent
    # Normalize only the generated session directory in the save message.
    rows, cursor, native = grid(ed)
    cells = styled_cells(ed)
    # A temporary directory called "work" can occur in "works" or in
    # the file's own name. Only the directory in a save notice can vary.
    if rows[-1].startswith(f'✓ "{source}"'):
        masked = root.with_name("#" * len(root.name))
        rows[-1] = rows[-1].replace(str(root), str(masked), 1)
        cells = [
            (y, x, rows[-1][x], *style) if y == ed.rows and x < len(rows[-1]) else (y, x, ch, *style)
            for y, x, ch, *style in cells
        ]
    return rows, cursor, native, cells


def menu_grid(ed, pattern=MENU_ROW):
    colors = []
    for row, text in enumerate(ed.screen.split("\n"), 1):
        border = pattern.search(text)
        if not border:
            continue
        cells = []
        for flags, fg, bg, run in STYLE.findall(ed.ansi_rows[row]):
            cells.extend([(flags, fg, bg)] * len(run.decode()))
        assert len(cells) >= border.end(), (text, cells)
        colors.extend((row, col, cells[col]) for col in range(*border.span()))
    return (*grid(ed), colors)


def capture(editor, steps, snapshot=grid, *, after_key=None):
    editor.send("q")
    editor.wait(lambda: "Take the guided tour" not in editor.screen)
    frames = []
    for step in steps:
        if isinstance(step, tuple):
            editor.resize(*step)
        else:
            editor.send(step, frame=False)
            if after_key is not None:
                after_key(editor, step, frames[-1] if frames else None)
        # A key can produce zero or several frames, including plugin replies.
        stop = time.monotonic() + 0.15
        while time.monotonic() < stop:
            editor.pump()
        assert editor.proc.poll() is None, (step, editor.screen)
        frames.append(snapshot(editor))
    return frames


def difference(old, new):
    if old == new:
        return None
    for i, (a, b) in enumerate(zip(old[0], new[0]), 1):
        if a != b:
            return f"row {i}\n  Red {a!r}\n  K1  {b!r}"
    if len(old[0]) != len(new[0]):
        return f"row counts differ, Red {len(old[0])}, K1 {len(new[0])}"
    if old[1:3] != new[1:3]:
        return f"cursors differ, Red {old[1:3]}, K1 {new[1:3]}"
    for a, b in zip(old[3], new[3]):
        if a != b:
            return f"styles differ, Red {a!r}, K1 {b!r}"
    return f"styled cell counts differ, Red {len(old[3])}, K1 {len(new[3])}"


SGR = re.compile(r"\x1b\[([0-9;]*)m")


def tmux_rows(raw):
    """Decode tmux capture-pane -ep into text and attributes by code point."""
    state = {}
    for line in raw.splitlines():
        cells = []
        previous = 0
        for match in SGR.finditer(line):
            cells.extend([tuple(sorted(state.items()))] * (match.start() - previous))
            previous = match.end()
            values = [int(p or 0) for p in match[1].split(";")]
            while values:
                code = values.pop(0)
                if code == 0:
                    state.clear()
                elif code in (38, 48):
                    assert values[:1] == [2]
                    state[code] = tuple(values[1:4])
                    del values[:4]
                elif code in (39, 49):
                    state.pop(code - 1, None)
                elif code == 22:
                    state.pop(1, None)
                elif code in (23, 24, 27):
                    state.pop(code - 20, None)
                else:
                    state[code] = True
        cells.extend([tuple(sorted(state.items()))] * (len(line) - previous))
        yield SGR.sub("", line), cells
