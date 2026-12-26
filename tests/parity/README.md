# Red comparison inventory

Run from the K1 checkout with Python 3.11+ and an isolated clone of [the reference revision](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd).

```fish
git clone https://github.com/codersauce/red.git .cache/reference
git -C .cache/reference checkout --detach 705bf1bd203f49d99aeedd9468bad19a1ffa54bd
python3 tests/parity/inventory.py .cache/reference --report .cache/parity.csv
```

[The inventory](inventory.py) expands the source catalogs and recorded workflows into one CSV row per item. The compiler and editor do not read this file. The frozen [catalog](catalog.json) records the count and digest for each group. A change requires reviewing the source differences, updating the pin here and in CI and running the inventory with `--write-lock`.

The CSV keeps the entire reference catalog for auditing. Its `scope` column separates `editor` from `legacy-husk` following the [port scope decision](../../docs/port-plan.md#milestone-2--full-parity-with-rust-red). Only editor rows count toward acceptance. The report preserves earlier evidence for excluded work and grants it no parity credit. Shared editor tests remain in scope even when their names mention Husk.

[Evidence](evidence.json) is keyed by the CSV identifier. Unlisted entries stay unverified. Reference test names come from source scanning, so a row can describe a Rust implementation detail. Mark such tests internal only after documenting why they have no public behavior. The count includes overlapping workflows, cases and APIs. It cannot measure the percentage of the product implemented.

For a verified row, record `red`, `k1`, `platforms`, a short `note` and `tests` containing paths with test symbols separated by `#`. Check the cited tests in each release environment. The inventory validates evidence links and revision metadata. It does not run those tests. CI checks for catalog drift and lost evidence. Use `--accept` separately for final acceptance. It fails while any gaps remain.

A shared entry such as `theme/*` can record partial evidence for a check that runs against an entire catalog. A specific entry overrides it. The inventory rejects a shared entry with any status other than `partial`, so group checks can never grant acceptance.

Use `python3 tests/parity/plugins.py path/to/red` for a Rust binary embedding the current plugin sources. Use the same command with `bin/red-k1` for the port. See [testing](../../docs/testing.md#compare-plugin-runs) for the scope of these comparisons.

## Compare the updated editor

Keep the historical catalog and evidence at `705bf1bd`. Compare new editor and language pack work against [`80d78e10`](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0) in a second checkout. The comparison counts repeated test names, ignores line-number changes and leaves the original evidence in place. It does not detect changes inside a test body, so review the [source changes](../../docs/port-plan.md#december-24-update) too.

```fish
git clone https://github.com/codersauce/red.git .cache/editor-update
git -C .cache/editor-update checkout --detach 80d78e105c2412f0e28e207764455e62c98f24f0
python3 tools/runtime.py --check .cache/editor-update
python3 tests/parity/inventory.py .cache/reference --compare .cache/editor-update
python3 tests/parity/inventory.py .cache/editor-update --current --by-area --report .cache/parity-current.csv
cargo build --manifest-path .cache/editor-update/Cargo.toml --locked --release -p red --bin red
```

The runtime has its own [source revision](https://github.com/codersauce/red/commit/b8d11d27f76b15bf9477843f8f9a5b08bd7a41ce).
The importer reads the Git object in that clone, leaving files in the
checkout untouched. Use `--revision` to review a different commit explicitly.
The two Git modules and the Document Symbols script and test changed since
the editor pin. Their source line numbers and the added Lua test account
for three different `plugin check` and `plugin test` reports with the older
binary. Keep those direct comparisons. Use the following checks to verify
the newer data in isolation.

```fish
set red .cache/editor-update/target/release/red
python3 tools/catalog.py $red --check
python3 tests/parity/runtime_source.py $red .cache/editor-update
python3 tests/parity/symbol_input.py $red --runtime-repo .cache/editor-update
```

The [source comparison](runtime_source.py) checks the exported bytes, declarations, test names, counts and 13 editor reports. The last command also runs the updated Symbols script with the Rust host in a temporary profile, comparing the filter during the delayed response and after the results arrive.

Use `--by-area` for a summary of the same editor rows used by `--accept`. The table separates Rust test cases from actions, bindings, workflows and platform builds. Each row counts once, even if several comparisons cover it. A partial result may cover only one platform or one part of a workflow. These counts cannot estimate the percentage of the port implemented.

Use `--current` to read the [editor target catalog](catalog-current.json) and [its evidence](evidence-current.json). The same flag selects the target for `--write-lock` and `--accept`. Each record must name the exact Rust revision, even for partial checks. Re-run the workflows before recording evidence for a new target. The reports keep both baselines separate. For the previous target, use `git show 1828ff8:tests/parity/evidence-current.json` and the `catalog-current.json` file from the same commit.

Blood and topic help need the Red 0.17.0 executable. Use the full locked [terminal](../../docs/port-log.md#building-the-complete-rust-terminal-at-80d78e10) and [Revide](../../docs/port-log.md#building-revide-at-80d78e10) builds for new `80d78e10` comparisons. Keep results from smaller builds dated to their own revision and scope. Native workflows still require separate checks.

Use [the desktop settings comparison](../../docs/testing.md#compare-desktop-settings) with a Revide binary. It runs separately from the terminal `settings.py` suite and uses the configuration and diagnostics of the native application.

For local Markdown pictures, [compare the native scene](../../docs/testing.md#compare-desktop-markdown-images) at each input and verify the K1 window pixels separately.

The [desktop drawing checks](../../docs/testing.md#compare-desktop-drawing) compare geometry directly with Revide and check for gaps in K1 window captures. The two tests cover different stages of drawing.

## Compare every key with recovery state

The original [per-key corpus](../reference.json) checks 734 events in 138 sequences. [The extended check](editor.py) adds [70 editing sequences](editing.json), [13 window sequences](windows.json) and [12 quote-key sequences](register-compat.json). All 1,393 steps run with the default bindings. For `2 Esc x`, the original Rust build retains a count and deletes two characters. The test checks the pending flag, document, undo range and both registers for a single deletion. Add `--strict` to report those two checkpoints as raw differences. The [live editor tests](../workspace_test.py) also check named and clipboard registers with `vim_register_prefix=true`. The pinned Rust binary supplies fresh expectations for the added inputs. It asks both editors for live schema 2 snapshots without closing the current insert or writing a recovery file. It also compares pending input, command prompt, viewport and rendered caret. Both drivers disable plugins, clipboard, AI, LSP and format-on-save.

From the isolated Rust checkout, copy the current `tools/oracle.rs` from K1 to `examples/red_k1_oracle.rs` and build with `cargo build --locked --example red_k1_oracle`. From red-k1 run the following command.

```fish
python3 tests/parity/editor.py .cache/reference/target/debug/examples/red_k1_oracle --report .cache/editor-gaps.json
```

The reference harness draws the initial viewport before the first key. Without this step a motion that only displays a warning can save the temporary gutter width from startup. The check requires the original states to match before comparing extended data. It accounts for temporary paths, capture times, distinct generated transaction IDs, unordered marks and omitted fields with their schema defaults. It verifies UUID uniqueness within each snapshot. Differences in content, order of edits, transaction boundaries, labels, saved revisions, marks, registers, jumps and split state fail the command. Each difference in the report identifies the case, key number and field. A match covers these scenarios only.

[Mixed editor actions](source_actions.json) contains inputs and assertions from 216 test functions in [editing.rs](https://github.com/codersauce/red/blob/80d78e105c2412f0e28e207764455e62c98f24f0/tests/editing.rs) and [movement.rs](https://github.com/codersauce/red/blob/80d78e105c2412f0e28e207764455e62c98f24f0/tests/movement.rs). Each entry names its source function. A missing path (`file: null`) creates a scratch buffer. Strings are key presses and an object with an `action` sends the named editor action directly. Each `checks` entry pairs a one-based step with the fields expected by the original test.

Rebuild [the driver](../../tools/oracle.rs), then run `python3 tests/parity/source_actions.py .cache/editor-update/target/debug/examples/red_k1_oracle --report .cache/action-states.json`. The driver first checks the 1,232 transcribed fields against Rust, then compares complete states across 1,953 steps. These 419 histories cover portable portions of the source tests. They exclude setup that needs a real service or a mocked clipboard. Pass `--strict` to include two Visual marks, two Insert caret positions and two CRLF endpoints where K1 displays the actual edit target.

Run `python3 tests/parity/vim_operator_edges.py .cache/editor-update/target/release/red`
to check 278 Vim histories through the attached editors. The driver reuses
94 of the shared examples. Ten more reproduce the test-specific binding
of `D` to `DeleteToLineEnd`. The others cover missing targets and edits
at file, paragraph and word boundaries. Check the screen after every
key and the file after saving and undoing. Five cases save once more
after a second undo to check both changes.

Run `python3 tests/parity/vim_joins.py path/to/red` to check ordinary joins, Ex and mapped commands, the next edit when a new grapheme forms, and undo. The test keeps clipboard access off. It checks three cases separately.

- After a direct Visual join, the reference uses an explicit `EnterMode` action before the next motion. K1 returns to Normal automatically. Both editors must still produce identical frames and saves.
- A counted Visual join must leave the following rows intact. Compare both original files and the result of one join on the same selection.
- A standalone Hangul vowel has a dim marker in K1. The test checks that cell, both adjacent letters and the exact cursor.

Use `--strict` to include the extra joins and missing marker in the raw results. The explicit mode switch stays in the reference so the comparison can complete.

Run `python3 tests/parity/visual_reflow.py .cache/editor-update/target/release/red` for `gv` after case changes, replacements, paste and reflow. When Rust selects an extra row, check both original files and compare K1 with a new selection of only the affected rows in Rust. Pass `--strict` for the original results alone. The per-key suites for Visual paste, repeats, key dispatch and source actions check the exact end mark separately, including its scalar index and line position. They also accept `--strict`.

[Visual restoration](visual_restore.py) compares forward, reversed and rectangular ranges after commenting and joining. Run `python3 tests/parity/visual_restore.py .cache/editor-update/target/release/red` to check both `J` and `gJ`, with and without an earlier selection. Four additional workflows delete a restored wide block and verify all three saved states, including both undos. The `--strict` option includes the short highlights in [Red #550](https://github.com/codersauce/red/issues/550).

[Additional motion examples](motion_sources.py) exercise Vim word and character motions, changes, escaped quotes and text objects. They cover LF and CRLF, a combining mark, emoji, and long ASCII and multibyte prefixes. The comparison reports horizontal offsets in screen cells, including the skipped part of the first wrapped line.

To isolate [the end-of-line changes from #572](https://github.com/codersauce/red/pull/572), prepare a fresh checkout with the pinned dependencies. The script verifies the exact tree, `f60f61b409367bbb8a00cad1e2dab7253dbdaec8`, before adding the test driver. Only the buffer byte-column change and 36 editor hunks that introduce or use the line-ending helpers are present.

```fish
python3 tests/parity/prepare_cursor_reference.py /path/to/red .cache/line-ref
cp tools/oracle.rs .cache/line-ref/examples/red_k1_oracle.rs
cargo build --locked --offline --release -p red --bin red --example red_k1_oracle --manifest-path .cache/line-ref/Cargo.toml
python3 tests/parity/motion_sources.py .cache/line-ref/target/release/examples/red_k1_oracle --report .cache/motion-cursor.json
```

With the original `80d78e10` driver, the same command exposes the earlier CRLF cursor differences, including the results of `$x` and undo. Keep the two reports separate. [The live operator checks](vim_operator_edges.py) also write and undo counted changes over empty and whitespace-only rows.

Run `python3 tests/parity/movement.py .cache/reference/target/debug/examples/red_k1_oracle --report .cache/movement-gaps.json` to compare 936 more Vim histories. This uses the same per-key state and recovery comparison. Supply group names such as `paragraph`, `sent-jumps`, `combined-find`, `match`, `percentage`, `line-put`, `after-page` or `last-page` before `--report` to narrow a run. Three `crlf-word` checkpoints verify the corrected column in the editor and both session records. The report retains the original values. Use `--strict` to require the exact Rust columns as well.

Rebuild the reference driver from [tools/oracle.rs](../../tools/oracle.rs) before running [Vim search](vim_search.py). Its inputs mix physical keys and named actions. The comparison includes each search preview, the committed target, registers, the jump list, dot and undo. The `--strict` switch includes eight old cursor coordinates that K1 checks separately.

```fish
python3 tests/parity/vim_search.py .cache/editor-update/target/debug/examples/red_k1_oracle --report .cache/search-states.json
python3 tests/parity/search_edits.py .cache/editor-update/target/release/red
python3 tests/parity/search_status.py .cache/editor-update/target/release/red
python3 tests/parity/search_events.py .cache/editor-update/target/release/red
python3 tests/parity/search_large.py .cache/editor-update/target/release/red
```

The live drivers compare typed and remapped searches, saved bytes, regex diagnostics, and the exact callback sequence through a resize. [Search status](search_status.py) checks the two repainted cells after four search-based and six Visual shifts, then deletes a character and verifies each save and undo. Pass `--strict` to compare the original cursor positions directly.

[Large searches](search_large.py) compare previews above 2 MiB, more than 250,000 ASCII or Unicode matches, wrap warnings, saved bytes and undo. The line-size cases include the newline at and just above the 512 KiB highlight limit. On a line over 2 MiB the default status lets a `.` preview stop at the second character. The test deletes that character, checks the whole file and undoes the edit. Add `--time-search 7` to alternate seven fresh pairs on two 10 MiB inputs and a 5.3 MiB query-edit case. The last case adds `s` to `[a-z]+der`, removes it and types it again. The timer ends when the attached client reports the expected mode, match count and active draft. It excludes display time.

Run `python3 tests/parity/vim_bindings.py .cache/editor-update/target/release/red` to check [42 bundled Vim bindings](vim_bindings.py) on actual files. The driver checks each configured action, sends the full key sequence and verifies the edit, first save and undo. For horizontal scrolling, the first visible text and the screen column must both change before the edit.

Use `python3 tests/parity/vim_keys.py .cache/editor-update/target/debug/examples/red_k1_oracle` to replay printable and special keys with and without counts in Normal and all three Visual modes. The state harness has no workspace picker. [Find Files](find_files.py) exercises the two Normal Ctrl-P cases on both live editors. [Visual mappings](visual_keys.py) checks the selected text with a follow-up edit, save and undo, including inherited motions, nested maps, mixed action lists and mode overrides.

Run `python3 tests/parity/multi_cursor.py .cache/reference/target/debug/examples/red_k1_oracle` for Vim occurrence selection, vertical cursors, extend mode, edits, and undo after every key. Rebuild the oracle with the current `tools/oracle.rs` so it recognizes modified arrows. Run `python3 tests/parity/multi_cursor_writes.py .cache/reference/target/release/red` for 86 terminal histories including mouse input, configured mappings, overlapping selections, styled cells and exact saved bytes. Add `--time-navigation 7` to measure seven alternating pairs on a 1 MiB file with 131,072 matches. The sample ends when the attached client reports the new active selection.

Run `python3 tests/parity/multi_repeat.py .cache/reference/target/release/red` to compare 244 Vim histories. Each starts from a fresh file and checks every screen, the first save and the save after undo. The tests cover an earlier change, counts, keys ignored during insertion, mouse selections, line breaks and a register that changes before repeat. Run with `--strict` to see the raw differences. The normal run checks those results against new Rust sessions that omit an unsafe operation or insert the same composed character as one paste.

Use [the Insert reference](prepare_insert_reference.py) with `insert_registers.py` for 28 additional `multi-dot-` cases. They enable the Insert bindings explicitly and compare the undo boundaries for word and line deletion. K1 also enables the named register prefix for those comparisons.

Run `python3 tests/parity/undo_branches.py .cache/editor-update/target/release/red` to check 25 terminal workflows. These cover counts on `g-` and `g+`, choosing a branch at either limit, mapping both actions, filtering `:undotree` and saving before and after undo. The earlier `705bf1bd` reference uses different picker borders and command error colors. Add `--oracle` and pass `.cache/reference/target/debug/examples/red_k1_oracle` as the executable to compare the branch paths, redo targets and session snapshots after each of 150 keys. The optional `k1_undo_commands` aliases are covered in [the inspection tests](../inspection_test.py).

Run `python3 tests/parity/vim_repeat.py .cache/reference/target/debug/examples/red_k1_oracle` to compare 197 Vim histories after each key. These cover forward and backward Visual selections, counted changes, Insert motion, autoindent, repeat and undo. The [#535](https://github.com/codersauce/red/issues/535) checks isolate the painted column after shifting. A blocked Backspace at the start of the file must finish in Normal mode. Compare every other field, including the session and the edit position.

Use [Insert arrows](insert_arrows.py) with `--oracle` for 280 histories and without it for 140 terminal histories. The first comparison checks the complete editor state after each key. The second checks the screen, file and undo. For both, compare with a reference that includes [the Insert arrow fix](https://github.com/codersauce/red/commit/a84185303649cf6cde4c5dec94bf90ee68fa2f4e). The original executable at `80d78e10` split an insertion when a key could not move. Keep its raw `--strict` result separate.

Run `python3 tests/parity/insert_indentation.py path/to/red` with the same fixed terminal. Check the first write and undo for generated indentation, typed or pasted whitespace, an unterminated last line and dot. The independent cases use ordinary typing or omit the blocked arrow. Pass `--strict` to see their raw differences. The older terminals can exit during these trials. Their safe subset uses the case names `typed typed-move typed-enter spaces tab multiline dot dot-append`.

To isolate the fix, use a separate clean checkout of `80d78e10` that also contains the later commit. The two revisions use different names for the existing cursor bookkeeping after an arrow. Translate only that context line. Review the resulting diff and check that the lockfile is unchanged before building the terminal and the [per-key driver](../../tools/oracle.rs).

```fish
git diff a8418530^ a8418530 -- src/editor.rs src/editor/file_vim/apply.rs | sed 's/self\.insertion_cursor_moved();/self.insert_entry_cursor = Some(self.cursor_snapshot());/' | git apply
git diff --check
git diff --stat
git diff --exit-code -- Cargo.toml Cargo.lock
```

Label this as a comparison against `80d78e10` with the two production changes from `a8418530`. The newer Insert bindings and Vimlet release need separate tests.

For the newer Vim Insert actions, prepare a separate Rust comparison from a local clone containing the [register changes](https://github.com/codersauce/red/commit/0479d2da87d19033b1a8225046432ae74315c951), [Insert keys](https://github.com/codersauce/red/commit/e377d27e2185ad91443a099c45ab6e2e5c562bc5) and the arrow fix. The [preparation script](prepare_insert_reference.py) creates a new checkout, applies those source changes and the intervening block-insertion helpers, and verifies the resulting tree. It keeps the lockfile at `80d78e10` with Vimlet 0.2.1. This isolates Insert behavior. It leaves the newer full editor and block completion integration unverified.

```fish
python3 tests/parity/prepare_insert_reference.py /path/to/red .cache/insert-reference
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/insert-reference/Cargo.toml
python3 tests/parity/insert_backwards.py .cache/insert-reference/target/release/red
```

The driver binds Ctrl-W, Ctrl-U and Ctrl-C explicitly for both terminals. It checks every key, two writes and undo. The blocked-arrow checks use a second run without the ineffective key. A one-cell accented prefix checks the column after a keycap. Use `--strict` to see those differences.

For [Insert registers](insert_registers.py), prepare a fresh target with the [repeat fix](https://github.com/codersauce/red/commit/b6baa4b75f53fa90947f4a7a1bdc30d4e329d118). The script verifies tree `6cc004b5`. The earlier tree `08127d7e` still differs on counts and arrow movement around line and block registers.

```fish
python3 tests/parity/prepare_insert_reference.py --after-suggestions /path/to/red .cache/insert-repeat
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/insert-repeat/Cargo.toml
python3 tests/parity/insert_registers.py .cache/insert-repeat/target/release/red
```

Both terminals get explicit Ctrl-R bindings. K1 also enables `vim_register_prefix` so the same Normal keys can fill a named register. The driver compares every styled screen, clipboard event and file before and after undo. The client answers clipboard requests in memory.

For [multiline Insert pastes](insert_line_endings.py), use the five additional
source changes from [Red #606](https://github.com/codersauce/red/commit/014e2811c7591f2aff7329597d815b2707f27fe0).
The preparation script checks tree `01a155d6`. The pin and lockfile stay
at `80d78e10`. It verifies an isolated Insert comparison, leaving the full
newer editor outside this check.

```fish
python3 tests/parity/prepare_insert_reference.py --line-endings /path/to/red .cache/insert-endings
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/insert-endings/Cargo.toml
python3 tests/parity/insert_line_endings.py .cache/insert-endings/target/release/red
python3 tests/parity/insert_line_endings.py .cache/insert-endings/target/release/red --terminal
```

The session cases compare every styled screen, both saves and any clipboard
requests. After undoing a paste beside a completion, the CRLF status column
can point at the carriage return in Rust. A separate trial moves to the last
visible character and checks the next save. Use `--strict` to retain the raw
difference. The standalone tests send bracketed paste packets for CRLF, LF
and two cursors on different line endings.

To check [Vim count cancellation](escape_counts.py), use a clone containing
[0021e85f](https://github.com/codersauce/red/commit/0021e85f35f360334fed5e4f713ae0b8260dd7a5).
The script applies the changes in three source files and copies the register helpers
and three tests into the line-ending comparison. It verifies tree `a36bff8e`
and the original Cargo files.

```fish
python3 tests/parity/prepare_insert_reference.py --escape-counts /path/to/red .cache/escape-counts
cargo build --manifest-path .cache/escape-counts/Cargo.toml --locked --release -p red --bin red
python3 tests/parity/escape_counts.py .cache/escape-counts/target/release/red
```

The runs enable `vim_register_prefix` in K1. They compare every styled
grid and cursor and check saved bytes before and after undo. The three
Ctrl-C cases in [visual_keys.py](visual_keys.py) use Escape as a control
with the older host. Use `--strict` for direct comparisons with this build.

For [block insertion](block_insert.py), add the one-line Backspace fix from
[3d23e0d8](https://github.com/codersauce/red/commit/3d23e0d852a6859823ead110951f084b4c7bf5bf).
The preparation script applies that hunk to the same line-ending reference
and checks the resulting tree. The build keeps Vimlet 0.2.1.

```fish
python3 tests/parity/prepare_insert_reference.py --block-joins /path/to/red .cache/insert-block
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/insert-block/Cargo.toml
python3 tests/parity/block_insert.py .cache/insert-block/target/release/red
```

The 447 histories include 36 clicks and three cases that remove a tab
before Escape. Check the file after each write attempt and after undo.
In one raw run Escape can leave Rust in Insert mode, so a colon becomes
text. The test also checks the mode and uses a fresh single-cursor edit
to verify which bytes K1 should retain. Use `--strict` to compare raw
outcomes. The 327 cases whose names do not start with `crlf-`, `mixed-`
or `inverse-` also run against the pinned terminal and 0.17.0.

Use the [register put comparison](put_line_endings.py) with the [#609 changes](https://github.com/codersauce/red/pull/609). The preparation includes `--block-joins` and retains Vimlet 0.2.1. It checks the exact source tree, including the put application code, before the build.

```fish
python3 tests/parity/prepare_insert_reference.py --puts /path/to/red .cache/put-lines
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/put-lines/Cargo.toml
python3 tests/parity/put_line_endings.py .cache/put-lines/target/release/red
python3 tests/parity/named_puts.py .cache/put-lines/target/release/red
```

Each history uses an in-memory clipboard and checks the file after writing and undoing. The tests keep LF and CRLF, mixed files, empty buffers and unterminated rows separate. With `--strict` every cell and byte must match. The ordinary run checks four differences independently. K1 highlights every selected row, shows a lone CR, repeats the whole Visual replacement and keeps the last CRLF together. A failure of the Rust library test `put_lines_get_the_line_ending_of_the_file` in this configuration concerns the unterminated last row. This comparison does not establish the result with newer Vimlet versions.

[Named puts](named_puts.py) enable `vim_register_prefix` only in K1. The client sends distinct system and primary values. Check the sequence number and target of every read. An absent or empty answer must preserve the Visual selection, both saved files and the undo history. Use `--strict` to expose the raw differences. The [local tests](../vim-clipboard.k1) also check stale replies, clipboard settings and macro storage.

Use [the split comparison](split_views.py) to check both the original window behavior and the change in [#611](https://github.com/codersauce/red/pull/611). In a new clone, apply just the two source changes on the pinned dependencies. The source tree should be `2c02b85f6127dba25af05e8eb125f625e079d5d5`.

```fish
python3 tests/parity/split_views.py path/to/pinned/red --pinned
git clone --local --no-hardlinks --no-checkout /path/to/red .cache/split-ref
git -C .cache/split-ref checkout --detach 80d78e105c2412f0e28e207764455e62c98f24f0
git -C .cache/split-ref diff --no-ext-diff --no-color 3578af636056824ff5521eca7e73c99938f57deb c5a0879daf22e4b3c18f811da40ad7f29aa85f8a -- src | git -C .cache/split-ref apply --index
git -C .cache/split-ref write-tree
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/split-ref/Cargo.toml
python3 tests/parity/split_views.py .cache/split-ref/target/release/red
```

The first run leaves the settings unchanged. The second enables `split_keep_view` in K1. Both compare styled screens, the position of an inserted character on disk and the full file after undo. The second also checks horizontal scrolling, wrapped continuations, and small viewports where two full margins cannot fit.

For lines that fill several screen rows, run [the wrapped split comparison](wrapped_splits.py) against the [combined scrolling build](prepare_cursor_reference.py) prepared with `--wrapped` below.

```fish
python3 tests/parity/wrapped_splits.py .cache/wrap-ref/target/release/red
python3 tests/parity/wrapped_splits.py path/to/pinned/red --default-helix
```

The first run enables `split_keep_view` and checks both editing models. It covers a single long line, a whole file of long lines, horizontal and vertical splits, refocusing and a nested split. If an older continuation hides the first row after Vim undo, the test requires the exact styled row from before insertion and checks the other pane and both cursors. Use `--strict` for the unadjusted frames. The second command measures the remaining differences with the older reference in Helix, leaving the split setting untouched.

Run `python3 tests/parity/vim_routes.py path/to/red` for default Vim buffer, picker, Git and Explore bindings and two exchanged mappings. The language pack picker uses a missing local catalog. The navigation checks preserve all three source files. Git checks use disposable repositories without remotes and assert the commit subject, parent, staged contents and working files.

Use `python3 tests/parity/shifted_shortcuts.py path/to/red` to pair each terminal client with both session owners. This catches input differences hidden by using one client for both owners. For a fixed client the driver compares styled cells and cursors. Across clients it compares text and cursors, since one client can use an implicit terminal background. The driver saves and undoes typed letters, Helix joins and Vim deletions. It checks shifted alternates against the corresponding shortcut in each client and compares two Shift-X forms with literal `x` and `X`. Add `--strict` to require identical destinations and edit targets.

Use the current Rust terminal for [modified Insert keys](vim_insert_keys.py),
[direction keys after a Vim operator](vim_modified_moves.py) and
[typing a single displayed character in parts](vim_grapheme_input.py).
The first two compare the full styled terminal and exact saves. The last
checks each typed component, a following edit, undo and redo. A second Rust
session pastes the same Unicode scalars together to check the intended
insertion point. Pass `--strict` to expose the original typed differences.

Run `python3 tests/parity/vim_repeat_writes.py .cache/editor-update/target/release/red` for 58 terminal histories. Each saves the original edit, the repeat and both undo steps. For wrapped text and Visual replacements, check the actual Rust repeat before replaying the intended operation manually. For Visual edits the manual input supplies only the replacement and its save. Check both undo cursors against the original repeat. Both drivers accept `--strict` to show raw differences.

Run `python3 tests/parity/vim_numbers.py .cache/reference/target/debug/examples/red_k1_oracle` to check each key of 180 Vim number-editing histories. These cover decimal, binary and hexadecimal values, counts, progressive Visual operations, repeat, selection marks and undo. For the two CRLF histories that begin with `$`, the driver compares every changed field with a second Rust run that moves directly to the visible digit. Use `--strict` for the raw [#549](https://github.com/codersauce/red/issues/549) differences. Run `python3 tests/parity/vim_number_writes.py .cache/editor-update/target/release/red` for 23 live histories, including remapped keys, first saves and saves after undo. The older Rust binary uses a different foreground for the oldest-change warning in three cases.

Run `python3 tests/parity/line_endings.py .cache/editor-update/target/release/red` for Vim `$x`, `dd`, `jdd` and Helix `jlrZ`. Only LF and CRLF create a new row. The driver checks a bare CR, vertical tab, form feed, NEL and both Unicode separators inside a row. It compares saved bytes through undo. Separate controls check visible dots for hidden bytes and the intended CRLF target in [#549](https://github.com/codersauce/red/issues/549).

Run `python3 tests/parity/line_sync.py .cache/editor-update/target/release/red` to replay incremental language server changes on a local mirror. Compare the reconstructed bytes after editing and undo with both saves. A standalone CR starts a line in the [protocol](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/types/textDocuments.md) even when the editor keeps it inside a row. Both drivers accept `--strict` to expose the original differences.

Run `python3 tests/parity/definition_positions.py .cache/editor-update/target/release/red` to check definition requests and jumps independently. A local server always returns a fixed UTF-16 target. The driver checks the request, caret, character removed by `x`, both saves, replayed changes and undo. Add `--release-017` for Red 0.17.0’s earlier handling of standalone CR. Use `--strict` to see each raw difference.

Use `python3 tests/parity/vim_navigation.py .cache/reference/target/release/red` for 72 terminal workflows. Check the styled screen and both cursors before an edit, then compare exact saves before and after undo. [Navigation tests](../navigation.k1) also check register shape, the intermediate jump list, grapheme integrity and near-edge viewport positions.

Use `python3 tests/parity/matchit.py .cache/reference/target/release/red` for nested pairs, quoted strings, Rust lifetimes, directives, tags, Bash and custom groups. These cases distinguish a cursor move from the full range consumed by an operator. The mapped select-around cases check four stale cursor positions separately under [#535](https://github.com/codersauce/red/issues/535). Compare every other cell, the status, the exact saved bytes and undo. [The K1 checks](../matchit.k1) include crossing ranges with multibyte characters and scratch use for 65,536 flat pairs.

Use `python3 tests/parity/vim_put.py .cache/reference/target/release/red` to compare linewise paste, operator counts and undo in shared windows. [The scroll tests](../scroll.k1) check the recorded viewport, focus changes and retained half-page counts. Four additional saves check that Visual Line paste preserves CRLF separators and an unterminated final line. Use `--strict` to show the raw differences in bytes and write notices.

Run `python3 tests/parity/vim_visual_put.py .cache/editor-update/target/release/red` for 172 terminal histories replacing character and line selections with text, entire lines and blocks. The checks compare the styled display, both cursors, saved bytes and undo. Run `python3 tests/parity/vim_visual_put.py .cache/reference/target/debug/examples/red_k1_oracle --oracle` to compare registers, undo history and cursor position after each key, including redo.

Run `python3 tests/parity/vim_structure.py .cache/reference/target/release/red` for Vim structural commands. The 103 workflows compare motions, selections, counts, swaps, dot, macros and boundaries, including an explicit query that replaces the defaults. Check history, selections, marks, registers and undo records for the default bindings with `python3 tests/parity/structure_state.py .cache/reference/target/debug/examples/red_k1_oracle`. Rebuild the reference driver after updating it. Both drivers now open the file type named by each case.

Use `python3 tests/parity/query_predicates.py $red` to exercise user-defined text
objects. The driver checks the original saved file and undo on both sides.
For the nine cases where Rust deletes an unrelated function, it also runs a
second Rust query with the intended range. Pass `--strict` to see the original
differences. [Custom highlights](query_highlights.py) compare the same capture
conditions across three themes, including the screen after an edit and undo.

Run `python3 tests/parity/vim_language_objects.py $red` for edits across 17
bundled syntax IDs. The [language cases](vim_language_objects.py) specify
the expected file bytes for each selection, deletion, jump and swap. The same
keys must restore the original bytes on undo. HTML's comment query only
selects the whole comment, so deleting its interior leaves the file unchanged.
The [key-by-key driver](structure_state.py) also runs these histories. Prefix
an individual language case with `bundled-`, as in `bundled-blood-function`,
to distinguish it from the earlier structural tests.

Run `python3 tests/parity/query_injections.py $red` for syntax embedded in
Markdown and HTML. The [tests](query_injections.py) cover fixed and captured
language names, aliases, overrides, predicates and combined regions. Verify
the selection across both script tags before deleting the binding in Helix.
The [K1 tests](../injections.k1) cover recursive queries, edits near the end
of a page and the per-document parser limit.

Run `python3 tests/parity/helix_jumps.py $red` to compare the ranges restored
by Helix Ctrl-O and Tab. The [jump histories](helix_jumps.py) cover the
command palette, links, alternate buffers, syntax motions and multiple
selections. Each case deletes the restored selection, verifies the file,
undoes the edit and checks both files.

Run `python3 tests/parity/helix_parents.py $red` to compare Insert Tab to
Alt-e, expansion and shrinking. The [workflows](helix_parents.py) put a
known edit at the resulting position, save it and undo it. They exercise
a Markdown paragraph with two cursors, Markdown and HTML with embedded code,
an empty final line and a 480,032-byte file. Twelve plain-text cases check
`mm` at 10,000 and 10,001 Unicode scalar values in both directions, including
pair deletion and text object selection across the same distances.
[Local tests](../injections.k1)
force a missing syntax tree, interrupt a query and exhaust the nested parser
limit before the last selection.

Run `python3 tests/parity/helix_macro_targets.py $red` to record a successful
Helix command and delete, then replay it on another line. The
[macro tests](helix_macro_targets.py) check each saved file through undo.
For a missing target, compare K1's selection, cursor and styled document
with the state before playback. `--strict` also fails on each different
edit history. A one-character target that already matches the selection
must still work.

Run `python3 tests/parity/repeated_changes.py $red` to check line order
after an Agent write and character order during automatic Helix reload.
The [six cases](repeated_changes.py) compare the requested contents with
the on-disk bytes, a second Agent read, the editor screen and undo.
A local Lua listener counts reloads. The older terminal can expose an
intermediate ordering either on the first save or after undo. If undo
exposes that state, verify its exact bytes, a second undo back to the
original and two notifications. K1 must reload once and restore the
original with one undo. `--strict` counts either difference as a failure. The
[corrected range calculation](https://github.com/codersauce/red/blob/ee5bda74f80426cba47ed888e749e0e5b62fd7ff/src/diff_ranges.rs)
is a separate source reference for the [K1 boundary tests](../../files/line-diff.k1).

Run `python3 tests/parity/helix_limits.py $red` to check the 2 MiB
structural limit. The [terminal cases](helix_limits.py) check that a refused
pair lookup leaves the selection intact. They also check explicit delimiters
and plain text. Standalone Insert Tab trials cover a clean file and an edit
that crosses the limit. K1 keeps the warning in the editor. The test checks
the next character, the saved bytes and one undo. Use `--strict` to count
differences in exit behavior as failures.

[Structural K1 tests](../structure.k1) check query compilation for 16 bundled language IDs, repeated captures, UTF-8 edits, nested argument lists, a search beyond the initial 32 KiB window and refusal above 2 MiB. The [importer](../../tools/runtime.py) checks the exact source and notices with `python3 tools/runtime.py .cache/editor-update --check`.

Use `python3 tests/parity/key_hints.py .cache/editor-update/target/release/red` for delayed popups, custom and inherited bindings, pointer movement, cancellation and disabled hints. The driver compares text, both cursor representations and every cell of each keymap popup. Check the host bindings and context lists against the pinned source with `python3 tools/actions.py .cache/reference --check`.

Use `python3 tests/parity/config_diagnostics.py .cache/reference/target/release/red` to check startup recovery and `:config-diagnostics`. Both editors read the same temporary configuration path. Compare a partial fallback with an invalid file that opens the picker automatically. Filter the messages, inspect a command-line override and jump to an original line. Check the configuration and source bytes again on exit.

Run `python3 tests/parity/bracket_filter.py $red` to compare matching brackets as a completion filter loses its last match. The [cases](bracket_filter.py) check Backspace, dismissal, save and undo in Markdown, Rust, Lua and plain text. Three control cases turn automatic suggestions off.

Use `python3 tests/parity/bracket_themes.py .cache/reference/target/release/red` to compare matched brackets across the bundled themes. Check the underline, ink and fill both on and off the active line. The [highlight importer](../../tools/highlights.py) verifies the Rust, Bash, Lua, JSON, TOML, Python, HTML and PowerShell grammar sources against the pinned dependency checksums. Run `python3 tools/highlights.py .cache/editor-update --check` with the cached archives. The Python query includes Red’s refinements after the upstream captures.

Use `python3 tests/parity/comments.py .cache/editor-update/target/release/red` to compare Vim counts, motions and Visual ranges with the same input in both editors. The suite also checks Helix line and block commands, matching existing delimiters and keeping the full selection. Check both the first save and the bytes after undo, including tabs, Unicode whitespace, CRLF and an unterminated last row.

Run `python3 tests/parity/mapped_navigation.py .cache/editor-update/target/release/red` to compare mapped word, sentence, paragraph and screen motion, character searches, marks, counts and restored selections. Each history edits at the destination and checks both saves around undo. Six paired histories distinguish entering Insert through a mapped action from pressing `i`. When leaving without typing, only the latter steps left. Insert mode has two independent display checks. Where Rust leaves the previous status and line colors visible, the driver verifies the stale frame and compares K1 with a fresh Rust redraw. For `MoveToLineEnd`, check the painted cursor, terminal caret and bytes after typing, Delete and Backspace. Use `--strict` for the raw frames.

Run `python3 tests/parity/mapped_files.py .cache/editor-update/target/release/red` for file and location mappings in Normal, Insert and all three Visual modes. It checks unsaved targets, current and split windows, jumps, saves and undo. Three [#550](https://github.com/codersauce/red/issues/550) cases check the exact extra cell that K1 highlights before deletion. Use `--strict` to compare the original colors. The [file event comparison](file_events.py) checks nested OpenFile and MoveTo callbacks for mappings and Lua. The [terminal tests](../terminal_test.py) cover invalid byte positions, undo in the original file and Escape after a Visual switch.

Use `python3 tests/parity/mapped_selection.py .cache/editor-update/target/release/red` to compare selection actions on printable and function keys. It checks the next operation, exact file bytes, undo and redo. For hidden ranges it also moves away and back in Rust. Separate controls exercise the ordinary paste key at wide block boundaries and a complete block edit without the automatic suggestion popup. Use `--strict` for the raw comparison. The [K1 tests](../bound-selection.k1) cover delayed replies and repeat targets. [Session cases](vim_clipboard.py) beginning with `bound-` also check clipboard message order and contents without touching the system clipboard.

Run `python3 tests/parity/mapped_input.py .cache/editor-update/target/release/red` for character and word deletion, Backspace, Tab, newline and opening lines. Compare printable keys with function keys in Normal, Insert and Visual modes. Physical Delete is unbound by default in Normal and Visual. An explicit binding can still delete a character. The driver checks styled selections, saved bytes, undo and redo. It uses separate controls for joining CRLF lines, showing standalone CR inside a row, highlighting selected breaks and continuing input after `DeleteWord`. Use `--strict` to see the original differences. The [K1 tests](../mapped-input.k1) also check the exact text repeated by a nested Tab binding.

Run `python3 tests/parity/mapped_registers.py .cache/editor-update/target/release/red` to seed the small-delete, numbered and yank registers, then compare `:registers` and `:undotree` after each bound action. Each history saves the result, undoes it, saves again and checks the redo bytes.

Run `python3 tests/parity/mapped_history.py .cache/editor-update/target/release/red` for Undo and Redo bindings in Normal, Insert and the Visual modes. The driver checks the caret, styled rows and the file at each history node. For live Insert text it also runs a control that closes the current edit before traversing history. The control preserves the untouched lines. Use `--strict` to compare directly with the original replay, including its damaged bytes. The [K1 tests](../mapped-edits.k1) exercise a nested shortcut, the earlier branch and dot-repeat.

Use `python3 tests/parity/mapped_saves.py .cache/editor-update/target/release/red` for Save, Save As, Save All, their forced variants and reloads in Normal, Insert and all three Visual modes. Each step checks the styled grid, caret and files. After a forced reload during Insert, compare the recovered draft with a Normal-mode reload at the same column. Pass `--strict` to expose the missing undo step in the reference. The [terminal tests](../terminal_test.py) also check rejected reads and dot-repeat with an open destination.

Run `python3 tests/parity/mapped_positions.py .cache/editor-update/target/release/red` for explicit coordinates, typed strings, pasted text and register-shaped insertions. Deletions use Unicode scalar positions. Cursor and block placement use graphemes. With format-on-paste disabled, compare the first save, undo, cursor, screen and notices. Three CRLF block cases check the exact file bytes and write notices. Red 0.17.0 splits rows at a bare CR. At `80d78e10` the displayed lines can match while Rust saves an extra CR on each affected row. K1 must keep each original CRLF intact and undo to the same seven bytes. Use `--strict` to compare every screen and file directly.

Run `python3 tests/parity/mapped_lines.py .cache/editor-update/target/release/red` for line counts, explicit comment and formatting ranges, and custom Visual bindings. On a file without comment syntax, a direct action keeps the selection for the next key. The default Visual `gc` also asks to enter Normal mode. The test checks that distinction with a following deletion, two writes and undo.

Run `python3 tests/parity/mapped_edits.py .cache/editor-update/target/release/red` for range actions, joins, indentation and case changes. Explicit ranges count Unicode scalars from zero and exclude the end. The tests check the screen after each action and compare files after saving and undoing. A count before `DeleteCurrentLines` repeats the command, so that case checks the intermediate undo before saving. The current reference preserves every line in five mapped yank cases. For a build before `47b768e6`, use `--legacy-yanks` to check the original bytes and compare with ordinary `yy`. Add `--strict` for literal results.

Run `python3 tests/parity/line_registers.py .cache/editor-update/target/release/red` for mapped linewise deletes, changes and yanks. Check LF, CRLF and missing final breaks, including the exact clipboard write to an in-memory client. The driver verifies the replacement row, saved bytes and undo, and accepts `--strict` to show unadjusted differences.

Run `python3 tests/parity/paste_cursor.py .cache/editor-update/target/release/red` for indentation changes during Visual paste. Check the caret on the pasted text, delete the character under it, then save after each undo.

Run `python3 tests/parity/comment_reflow.py .cache/editor-update/target/release/red` to compare `gq`, the `gc` text object and mapped actions. The tests replay Visual selections, counts, custom markers, Enter, open-line and automatic wrapping. They check the cursor, saved bytes and undo. The [repeat checks](vim_repeat_writes.py) verify that repeating a wrapped comment inserts only what was typed. A width of zero disables automatic wrapping and makes manual formatting use the viewport up to 79 cells.

Compare the syntax picker, editing language and theme rules with the current editor target.

```fish
set red .cache/editor-update/target/release/red
python3 tests/parity/syntax_picker.py $red
python3 tests/parity/helix_indent.py $red
python3 tests/parity/helix_open_lines.py $red
python3 tests/parity/config_highlights.py $red
```

[Syntax selection](syntax_picker.py) checks the automatic label, keyboard help, search,
clicks, resizing, comment markers, indentation and undo. It compares the saved bytes
before and after undo. `change-long-tail` checks the status label in the first complete
frame containing the new modeline, even when a later frame arrives in the same read.
[Helix](helix_indent.py) checks document indentation against
both configured widths and language defaults. [Configuration highlighting](config_highlights.py)
checks quotes, section names, keys, comments and task markers in each bundled theme.
Append one or more case names or theme names to narrow a run.

[Opening lines](helix_open_lines.py) checks Helix `o`, `O`, Enter and comment
joins. Compare indentation in Insert mode as well as the saved bytes.
Otherwise Escape can remove the entire generated prefix and hide a difference.
Use the current comparison build for the full suite. On the published 0.17.0
release the four `cr-` cases follow older rules for a final lone CR.

The `next-crlf-d` and `next-crlf-rQ` cases check the next edit and two undo
steps. A second reference session removes the generated tab with Backspace
before Escape. The four `cr-` cases check the visible marker in the last cell.
Add `--strict` to compare the original screens directly.

Use `python3 tests/parity/syntax_views.py .cache/editor-update/target/release/red` for source colors, font styles, bracket pairs and counted jumps. The Python, HTML, PowerShell, JavaScript, JSX, TypeScript, TSX, YAML and Fish histories exercise an edit, undo and redo on three themes. Bash checks cover commands, flags, substitutions, branches and replay of an incomplete conditional. The `last-` cases verify that a file ending without a newline is highlighted through the last complete line, including after deletion and undo. The JSON and JSONC cases cover keys, escaped strings, comments, numbers, malformed input and undo under three themes. The Lua cases cover function calls, keywords, table literals, broken code and overlapping captures under three themes. The TOML cases check nested captures, dotted keys, comments, numbers, strings, edits and undo in three themes. The large Rust case moves well beyond the first viewport, edits a function name and checks undo. The prefix cases compare typing key by key, a single burst and bracketed paste. In an incomplete declaration those paths can leave different colors even when the final text is identical. After a build, `python3 tools/highlights.py .cache/editor-update --check` checks the bundled queries against the pinned grammar archives, notices, Red’s capture refinements and its theme mapping.

Use `python3 tests/parity/helix_bindings.py .cache/editor-update/target/release/red` to check Helix input when the Vim keymap has overlapping shortcuts. The driver inspects both files after every step to catch early writes. In split and navigation cases it saves the deletion and the following undo separately. [Window tests](../helix-views.k1) check the active mode, each view's range and the inactive pane's first visible row.

Run `python3 tests/parity/helix_windows.py .cache/editor-update/target/release/red` to replay the same Helix pane operations under both `Ctrl-W` and `Space w`. The [driver](helix_windows.py) checks focus and full styled screens through swaps, transposes, edge moves, closes and local file selections. For each workflow ending in a named file, it checks the destination bytes, all sibling files and a second save after undo.

Use `python3 tests/parity/helix_views.py .cache/reference/target/release/red` for Helix split and window commands, selection modes, searches, undo, wrapping and end-of-file carets. The window cases exercise traversal, swaps, transposition, edge placement, separate jump histories and opening selected paths. Five mixed-ending cases check how Helix movements, copies, line selection, joins and insertions use LF even when the renderer shows additional rows. Mouse cases include Alt-click, reversed drags, release at another cell and insertion with three carets. The driver also compares colors on each source row through the first cell after its last glyph. A shared-document workflow compares the file bytes after four saves, including undo and redo from another window. The [Felix suite](../felix.k1) separately checks directed ranges and document contents after individual keys.

Run `python3 tests/parity/helix_completion.py .cache/reference/target/release/red` to compare candidate previews, filtering, cancellation, acceptance and undo. The tests check both split panes during a multiline Markdown preview, overlapping edits at multiple cursors, requests to a local server and saved bytes.

Run `python3 tests/parity/quit.py .cache/editor-update/target/release/red` to compare closing the last pane, keeping a hidden draft and reporting unsaved files. Standalone terminals check exit status, terminal restoration and disk bytes. With two dirty files, K1 checks that `:q!` and `:wq!` leave the other edit available to save. Use `--strict` to count these protections as differences.

Run `python3 tests/parity/sequence_failures.py .cache/editor-update/target/release/red` to compare a macro or mapping that tries to edit after following a link, moving to another pane, switching buffers or quitting. Check both files, save and undo. A rejected command in K1 keeps its notice and stops the remaining keys. Use `--strict` to include the reference’s subsequent edits.

Run `python3 tests/parity/write_all.py .cache/editor-update/target/release/red` to compare two documents served by the same formatter, including `SaveAll` and `ForceSaveAll` mappings. Check both files before releasing the first reply, then check their final contents, each notification and whether the editor stayed open. `:wall!` still formats. `:wqall!` and `:xall!` skip formatting and can overwrite competing disk edits. If the editor refuses a write, copy the retained draft to a new file, undo once, and check the bytes again. The original paths must keep the external change or the last clean contents. [External tools](write_external.py) check the recorded input and destination for each call, and the active file after `:wa`. [A gated process test](../formatter_test.py) types in the second document while the first process waits. The [lifetime tests](../write-all.k1) cover an unrelated edit during quit and retiring an incomplete group.

Run `python3 tests/parity/trim_save.py .cache/editor-update/target/release/red` for
trailing whitespace during format-on-save. Compare exact bytes after each write
and undo, including Markdown hard breaks, symlinks, Save As and mixed line endings.

Run `python3 tests/parity/multi_servers.py .cache/editor-update/target/release/red` with local recording servers and a disposable language pack. Check each recipient, URI, language ID, version, unsaved edit, save, undo and close. The tests reload settings while the draft is dirty and check Save As with a formatter on either server. [Ownership tests](../companions.k1) also move an active server between primary and companion slots while preserving its diagnostics and pending request.

Run `python3 tests/parity/lsp_startup.py .cache/editor-update/target/release/red`
to test startup in direct terminals and attached sessions. The fixture tries
a missing executable, denied execution, immediate exit and a rejected
initialization. Check the status line, message details and language tool
selection. Repair a missing command during an edit and check that the new
server sees the draft. Each run also checks explicit saves, undo and the
original settings file.

Run `python3 tests/parity/lsp_ping.py .cache/editor-update/target/release/red`
to compare a user-defined `DoPing` binding. The local servers record
the exact query and request ID. Check that only one ready server gets
the ping and that repeated presses use the same recipient. The driver
reports differences in which eligible server Rust chooses. It also
compares the screen, edits, saves and undo with both declaration orders
and with language services disabled.

Run `python3 tests/parity/lsp_output.py .cache/editor-update/target/release/red` on macOS or Linux with the pinned reference. A local server checks the exact text at every received version and save. One case holds two saves in the queue. Another asks for workspace symbols between edits, so the first text must reach the server before the request. Incremental edits must arrive without gaps. The large case edits a 3,145,725-byte file, saves twice, undoes both changes and quits with writes in flight. Keep the 0.17.0 release to the `normal pause` cases because a stopped reader can block its save.

To repeat the newer client comparison, use [the isolated preparation script](prepare_lsp_reference.py). It changes only `src/lsp/client.rs` on the pinned dependencies. It includes the handshake change from #576, the client’s `end` method from #580, the test timeout from #599 and [the complete #612 client change](https://github.com/codersauce/red/pull/612). The full manager and stderr watcher stay outside this comparison. The terminal build can warn that `end` is unused.

```fish
python3 tests/parity/prepare_lsp_reference.py /path/to/red .cache/lsp-ref
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/lsp-ref/Cargo.toml
python3 tests/parity/lsp_output.py .cache/lsp-ref/target/release/red --updated
python3 tests/parity/lsp_output.py .cache/lsp-ref/target/release/red incremental blocked blocked-peer --updated --strict
python3 tests/parity/lsp_processes.py .cache/lsp-ref/target/release/red --updated --strict
```

To include the [#623 retries](https://github.com/codersauce/red/pull/623), start from a clone containing `881ac191`. The script first verifies the client-only tree above. It then applies all seven source changes, adjusting one unchanged context line next to the omitted stderr watcher. The expected tree is `b225975a174bc5180afd9dba7a392f72f57df3ab`. Keep the pinned editor for the other comparisons.

```fish
python3 tests/parity/prepare_lsp_reference.py /path/to/red .cache/lsp-retry --retry
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/lsp-retry/Cargo.toml
python3 tests/parity/lsp_retry.py .cache/lsp-retry/target/release/red
```

The [local server](../lsp_retry_fixture.py) interrupts the same read up to five times. Check the original ID and parameters, the pause between attempts, the document and the final display. Two overlapping plugin calls must return to their own callbacks. The dismissal case checks each editor’s request count separately after Escape at column one. Pass `--strict` to require identical counts too. No external server or project is needed.

[The process check](lsp_processes.py) compares the process group and session of each local server and its helper. The helper answers a probe after a normal exit. It must disappear with the server if shutdown or initialization stalls. The fixture uses file locks to observe exit and a stop file to release surviving helpers.

A paused reader can resume with a newer full snapshot. The exact number of intermediate full versions depends on when the pipe fills. The driver reports different sequences and checks the old client's behavior separately when it announces a failure but keeps writing. `--strict` also requires identical intermediate versions and process outcomes. Both client builds must preserve the document bytes, including the first undo and the final restoration.

Run `python3 tests/parity/format_retry.py .cache/editor-update/target/release/red` to hold the second reply to a format-on-save request. Check that the same document, formatting options and original bytes survive the first invalid response. Compare the saved file and the live draft after typing, another write, a competing disk update or a change of focus. The fixture also sends a late reply to the first request and checks that a failed save cancels a deferred quit.

Run `python3 tests/parity/format_reload.py .cache/editor-update/target/release/red` to replace, remove or retain a language server while an ordinary save or Save As waits for formatting. The fixture leaves the request unanswered until reload or an explicit release. Compare both files, undo, late edits, competing writes and both servers’ document messages.

Run `python3 tests/parity/format_save.py .cache/editor-update/target/release/red` to compare Save As, regular saves and undo. For mapped writes during Insert, compare the line, caret and status after the save and again after Escape. The [local fixture](../lsp_save_fixture.py) holds initialization or formatting until the driver has checked both paths. Compare each server's document versions, URIs relative to its private root, formatting options, text changes and saves. Check a competing destination, stale and malformed replies, and a delayed shutdown. [Lifetime tests](../lsp-save.k1) release scratch before the reply and repeat rejection and cancellation.

[Hover initialization](hover_initialize.py) records the client capabilities sent to private servers. The test uses local stand-ins for rust-analyzer, rust-glancer and rustup and runs no installer. [Hover locations](hover_locations.py) follows a link or type definition into a new, open or edited file, checks a UTF-16 target after an emoji and travels back and forward. The next edit and undo verify the return column. Pass `--strict` to include the six Vim cursor comparisons tracked under [#535](https://github.com/codersauce/red/issues/535).

The [hover cases](helix_language.py) check the numbered and selected commands, nested JSON arguments, omitted arguments, malformed lists and cancellation in Vim and Helix. The local server only records requests. [K1 tests](../hover.k1) also check ownership and which rows have been drawn before a command can run.

Run `python3 tests/parity/helix_language.py .cache/editor-update/target/release/red` for Helix document highlights, range and document formatting, rename prompts, code actions, document and workspace diagnostics, error filtering, diagnostic navigation, line details, language-server jumps, signature help and hover cards. The code-action fixture holds a reply until both editors display the same loading frame and records the selected command without running it. The default command checks exercise the Rust spellings with K1-only language commands disabled. After Vim jumps, three hover frames and three diagnostic frames check the approved cursor correction for [Rust #535](https://github.com/codersauce/red/issues/535) separately. The follow-up edits, saves and undo must still match. The local server checks UTF-16 positions, returns multiple destinations and holds replies across edits and window changes. The driver compares request parameters, source and preview styles, cursors, file bytes and undo in both editors. Use the case names as extra arguments to narrow the comparison.

Run `python3 tests/parity/definition_replay.py path/to/red` to withhold a definition during a Vim mapping, macro or nested playback. Check which line is visible while the reply is blocked, then verify the exact file and undo after release. The driver also checks null and empty results, server errors and a cursor move during the delay. Use `--strict` to show the first raw difference. [Process checks](../language_test.py) add cancellation, a cross-file jump, a missing file, an invalid UTF-16 position, a changed document and a location link.

The `unbound` and `limited` cases compare an absent server and one that does not advertise definitions. Check the warning, the absence of requests and both jump directions in Vim and Helix. Use Red `89f75006` or later for these and the disabled [Lua navigation case](lua_language.py). Earlier releases differ.

Run [definition history](definition_history.py) with `python3 tests/parity/definition_history.py path/to/red`. The fixture holds a reply while you use Ctrl-O, Ctrl-I or a mapping. Verify the cursor before and after the response and after one more jump, then check the edit and undo on disk. [Jump failures](jump_failures.py) covers an empty list, a partially completed sequence, nested playback and fresh manual edits. Pass `--strict` to either script to expose the first difference in the protected cases.

Use `python3 tests/parity/definition_messages.py path/to/red` to compare the failure notice, the unread count and the full history. This includes local error data, three matching requests, a second failure after expiry, the language tools picker and silent cancellation. Both editors use the same temporary file path. The driver validates the timestamps before comparing the remaining styled cells.

Use `python3 tests/parity/split_reload.py .cache/reference/target/release/red` for external changes in a tall Vim split. Compare the cursors, first visible rows and saved bytes after an edit and undo. Three focused cases check the visible cursor against the deleted character separately because of the stale-column behavior in [Rust #535](https://github.com/codersauce/red/issues/535). Add `--strict` to report those raw differences.

Use `python3 tests/parity/helix_reload.py .cache/reference/target/release/red` for automatic and explicit reloads, changes around two selected words, line endings and split-specific ranges. The two isolated runs compare source colors, cursors, status and file notices, replacing only the variable temporary path. Both check the file bytes after each write and undo. [K1 tests](../helix-reload.k1) exercise the bounded fallback and reconstruct 500 random replacements.

Run `python3 tests/parity/paste_format.py .cache/editor-update/target/release/red` for the [local stdio formatter](../paste_lsp_fixture.py). Compare range and option payloads, current server text, selection and caret after formatting, saved files and both undo steps. A separate uppercase test distinguishes a formatter reading the previous document from one reading the new paste. Pass `--strict` to see the original request order and saved text. The [K1 tests](../format-paste.k1) cover delayed initialization, stale and duplicate replies, overlapping edits and closing a document.

Run `python3 tests/parity/paste_indent.py .cache/editor-update/target/release/red` for automatic indentation, direct bindings, incoming paste events and the viewport after a multiline edit. The session client uses an in-memory clipboard. It compares every frame, the order and contents of clipboard messages, and the file before and after undo. The default run separately checks the visible Visual target and preserved raw string bytes. Use `--strict` for the raw differences. The [local tests](../paste-indent.k1) exercise the exact byte and line limits.

The [line-ending driver](trailing_cr.py) checks the actual clipboard payload,
the first save and undo using an in-memory client. Run
`python3 tests/parity/trailing_cr.py .cache/editor-update/target/release/red`.
Pass `--release` with the 0.17.0 terminal. The driver checks the two
references separately where they differ. Add `--strict` to fail on any
independently checked byte difference. The restore test opens a copy of a
K1 snapshot in a fresh Rust profile and checks the original remains intact.

Run `python3 tests/parity/vim_clipboard.py .cache/editor-update/target/release/red` to compare an attached Vim client with an in-memory clipboard. Check the order and contents of reads and writes, selection colors, saves and undo. An empty reply must preserve a Visual selection. A missing or refused reply can fall back to a local register. The driver separately verifies the two empty-paste controls and the full extent of multiline selections. Use `--strict` to show the raw differences.

[Helix paste](helix_paste.py) checks counts during Space, window, view, match and bracket prefixes. It compares every styled screen, the following movement and the exact file before and after undo. The client checks that only the explicit clipboard commands send the two selected fragments.

[Helix clipboard text](helix_clipboard_text.py) compares counted replacements, pastes and the next deletion. An empty string has a separate control with no clipboard text. Both runs check the read target and saved bytes before and after undo. Use `--bare` for files ending with a literal carriage return, adding `--release` when testing 0.17.0. Use `--strict` to require the raw results to match.

[Helix register copy](helix_register_copy.py) drives `copy_between_registers` through the palette in a private session. Check the source and destination prompts, selection extension after the dialog, exact clipboard messages and saved bytes before and after undo. For missing or rejected sources, compare the protected result with an explicit cancellation. Add `--strict` to require identical screens throughout. The in-memory client never touches the desktop clipboard.

[Mouse counts](mouse_counts.py) sends a single press and release after a numeric prefix. K1 should perform the next edit once at the new position. Check the mode and both saved files against genuine multiple clicks and an independent single click without digits. Add `--strict` to expose differences from the reference.

[Tree counts](tree_counts.py) waits for each owner to publish the file before sending input to NeoTree. It checks Escape, closing the tree, a row movement and returning with Ctrl-W. The pinned Vim owner can carry a digit into the file. The driver checks both saved versions and undo. Use `--strict` to report those deletes or the lingering indicators in [the panel comparison](neotree.py).

Run `python3 tests/parity/helix_clipboard.py .cache/reference/target/release/red` for multi-selection clipboard commands. For an empty clipboard string, check every step against the same commands with no text available. Pass `--strict` to require the original empty-string behavior too. In-memory clients supply system and primary text, reject writes, simulate external copies and exercise legacy attachments. A private PTY compares both editors with their own clients and the K1 client with the Rust owner. Each OSC 52 check includes the destination, Base64 payload and final byte. The in-memory provider also checks clipboard searches, nested macros, invalid notation and their read and write order. The [Felix harness](../felix.k1) follows Rust’s special register-copy token for F12. A separate session sends an ordinary F12 event. The test checks decoded fragments, ordering, terminal frames, saved bytes and undo without reading or writing a desktop clipboard.

Run `python3 tests/parity/helix_typed.py .cache/editor-update/target/release/red`
for sorting selected fragments, numeric jumps, history navigation, command
errors, edits and undo. The modified-key cases use CSI u to distinguish
Ctrl-i from Tab. They compare punctuation, Unicode and automatic pairs
at one or two carets, then check saved bytes before and after undo.
Use `helix_history_steps.py` with the same binary
to check counted history navigation against separate single steps. The
driver checks both saved results and each undo. Add `--strict` to require
identical results from the counted commands themselves.

Run `python3 tests/parity/helix_reflow.py .cache/editor-update/target/release/red`
to compare ASCII spacing, prefixes, long words, Unicode, selection
direction, CRLF input and atomic undo. The ESC and soft hyphen cases
check visible control markers independently. Use `--strict` to count
their raw screen differences too.

Use `python3 tests/parity/buffer_do.py .cache/editor-update/target/release/red`
to exercise batches with three temporary files. Each step compares the
screen and checks all three files against expected bytes. The suite checks
which buffer is active after an error, whether deletion skips a missing ID,
which writes actually run, and whether the two changed files undo independently.
It also checks that rejected shell and save commands create no output files.

Use `python3 tests/parity/substitute.py .cache/editor-update/target/release/red`
to compare Vim substitutions, choices, cursor positions, marks, escaped
delimiters, exact saves and undo. Run [substitute_language.py](substitute_language.py)
the same way to compare local server messages, including the edits that
should stay pending until the final decision. [substitute_repeat.py](substitute_repeat.py)
checks a fresh confirmation against reissuing the same command and reports
the direct screen count separately. Pass `--strict` for direct comparisons.
The [event checks](search_events.py) also cover the motion from the
command to the first question, later decisions and undo. The fixture supplies
a private terminal for the owner. When both grids start at 96 × 26 there
must be no resize. With an 80 × 24 owner and the same client, check the
initial resize before processing a search. The `loading` and `early-edit`
cases issue 48 and 260 settings writes during startup. They wait for the
last callback after sending the edit and compare the full sequence. In
`early-edit`, send `/` on the first Normal frame. An initial listener
must receive `EnterSearch` before cancellation, even when it finishes
registering after the key. [The worker tests](../plugin-changes.k1) also
cover a replaced worker, a changed document and an undeclared listener.

Use `python3 tests/parity/shell_filters.py .cache/editor-update/target/release/red`
for Ex filter boundaries, range errors, shell history and the actual edit
after closing Jobs. It validates timestamps before masking the clock digits.
Use `--strict` to report the original caret differences. Use `--large` to
filter and undo files above both the former 8 MiB cap and the default
32 MiB child queue. The [language server check](shell_language.py) uses
the same invocation with a gated local command and compares each change,
save and close notification, including background and stale targets.
Use [shell_io.py](shell_io.py) the same way to check streaming, cancellation,
closed stdin, external changes, raw bytes and undo. For paths with spaces
and mixed line endings it compares the corrected behavior with separate
quoted-path and read-only controls. Use `--strict` for the original commands.

Run `python3 tests/parity/helix_shell.py .cache/editor-update/target/release/red` on Unix
to compare shell completions, register and history input, cancellation and the five
typed filter forms. The fixture supplies a private PATH. It checks completed
arguments before submission, the bytes received by a pipe, styled selections,
saved bytes and undo. No user commands or shell startup files are needed.

Run `python3 tests/parity/helix_filter_status.py .cache/editor-update/target/release/red`
for failed commands and mixed output. The driver checks each editor's exact
save independently. K1 uses the exit status for each range and never inserts
diagnostics. One failed replacement cancels the entire edit. A successful
empty result with no diagnostics can still delete the selection. Use
`--strict` to fail on any saved-text difference.

Run `python3 tests/parity/helix_filters.py .cache/reference/target/release/red` on Unix to test late filter results after the cursor moves away and back. Closing the originating split and keeping only a different split both stop the child process. The driver checks that a new filter can run and that undo restores the file.

Use [the Vim pane tests](vim_windows.py) to check which file receives the first edit
after each Ctrl-W binding. They save the change, verify every sibling file and undo.
The `follow` case moves from a Markdown link to its destination before editing.

Use `python3 tests/parity/windows.py .cache/reference/target/release/red` for keyboard and mouse divider changes, nested splits, zoom and balance. The focus cases exercise all four directions, previous panes and edges with `wrap_window_navigation` on and off. Compare the full styled grid and both cursor positions through focus loss, an interrupted drag and terminal resizing. The [callback comparison](file_events.py) also checks the order of individual divider moves within a single input batch.

Use `python3 tests/parity/divider_themes.py .cache/reference/target/release/red` for the split divider at rest, during keyboard resize and after release. Check every cell across all bundled themes and 12 fixtures with transparency, low contrast and accent fallbacks.

Run `python3 tests/parity/panels.py .cache/editor-update/target/release/red` to compare the saved NeoTree size on each axis, the source position after moves, resize mode, zoom and resetting preferences. Both trees show the same project files. The test keeps configuration and session data outside that directory. [Additional tests](../panel_layout_test.py) cover restart, dragging, an external Lua panel and isolated workspace preferences.

Run `python3 tests/parity/markdown_actions.py .cache/editor-update/target/release/red`
for [task and code-block edits](markdown_actions.py). The cases verify the
exact bytes after a toggle or paste, then again after undo. They include
tab markers, literal code, unclosed fences, the two command spellings and
both keymap names.

Use `python3 tests/parity/markdown.py .cache/reference/target/release/red` to compare live headings, tasks, code fences, undo and picker history. Run `python3 tests/parity/links.py .cache/reference/target/release/red` to compare reference links, duplicate anchors, percent-encoded filenames and a reused split containing unsaved edits. Six additional histories check every styled cell and both cursors as the destination pane moves, closes or loses its route. [Local tests](../markdown_test.py) also check failed links, changing focus and clearing a route.

Run `python3 tests/parity/link_routes.py $red` for independent and nested
destinations, closing and reindexing buffers, wrapping, table links and
unsaved headings. The [routing checks](link_routes.py) compare file bytes,
active windows, destinations, cursor positions and styled cells. Run
`python3 tests/parity/markdown_restore.py $red` to exchange split layouts
and cropped blocks between editors. The panes and cursor positions survive
restart. The link route does not.

Run `python3 tests/parity/link_targets.py .cache/reference/target/release/red` for 128 local `gx` histories. They check multiline labels, titles and definitions, bracketed code, Unicode byte columns, source ranges and invalid destinations. Each successful visit deletes the character at the destination, saves, undoes, saves again and jumps back. Each rejection checks the error and original position. For two links inside tables the driver checks the bracket under the cursor with the Rust source view before and after the visit. Use `--strict` to compare the formatted views directly. [Index tests](../markdown.k1) check the lifetime of retained targets and sharing across repeated references.

Run `python3 tests/parity/markup.py .cache/reference/target/release/red --tables` for 22 Markdown states and 13 full table screens. It compares the visible text, caret and feedback for inline markup, source reveal, alignment, Unicode, wrapping and clipping. On six steps the alignment colon remains visible under the caret. The comparison checks the original dash, its exact replacement, the position and all other text.

Run `python3 tests/parity/markdown_tables.py .cache/editor-update/target/release/red` for [styled table workflows](markdown_tables.py). They cover table boundaries, wrapping, nested markup, pane switches, mouse gestures and keyboard navigation. Every saved file and undo must match. When Rust conceals a character that can be edited, compare K1 to a Rust view with source visible. For the alignment rule and Visual wheel cases, check just the specific glyph replacement or endpoint colors and compare every other cell directly.

Use `--strict` on either driver to compare those cases directly. Add `--all-themes` to the table driver to repeat the heading, table and Insert transitions under every bundled theme.

Use `python3 tests/parity/blocks.py .cache/reference/target/release/red` to compare 17 full Markdown screens at multiple widths. This covers block navigation, frontmatter, formulas, flowcharts, sequence messages, state changes, pie charts, class relationships and an unsupported diagram. It samples the reference renderer’s behavior. Arbitrary Mermaid graphs are still an open area.

Use `python3 tests/parity/explore.py .cache/reference/target/release/red` to compare 26 complete grids and cursor positions in isolated sessions. It covers file-local references, explicit types, the review trail, shortcut help, double-click follow, sidebar jumps and Markdown headings.

Use `python3 tests/parity/explore_project.py .cache/reference/target/release/red` for project and review indexing. Each session gets a fresh repository, two commits, an untracked source, ignored files and a directory with another call site. The test follows references in file order and checks the review summary against the parent commit.

Two tests hold an index open while the editor accepts input, following
[Rust’s progress check](https://github.com/codersauce/red/commit/c2b5feb05698905b442523b1010303bcf8f1d73f).
The [terminal test](../explore_test.py) holds the file list until the edit,
undo and redo reach the screen, then checks the disk before and after
an explicit save. The [K1 test](../explore.k1) sends a progress message
through a pipe, edits a definition and completes the index. It checks
that the unsaved definition replaces the copy read from disk.

Run `python3 tests/parity/plugin_json.py .cache/reference/target/release/red` to compare Lua types, complete re-encoded JSON strings and the first diagnostic line for malformed input. The cases check explicit nulls, empty containers, Unicode escapes, object key order, signed zero, large integers and decimal rounding. For sparse or cyclic tables and other invalid values, verify the plugin source path and line as well as the diagnostic.

Run `python3 tests/parity/plugin_helpers.py .cache/reference/target/release/red` to compare Lua text helpers. The driver checks offline return values and helper calls, then compares the same commands on screen. It covers Unicode whitespace, contextual lowercase and UTF-8 offsets inside a scalar.

Run `python3 tests/parity/lua_values.py .cache/reference/target/release/red` for [Lua helper values](lua_values.py). Each command runs offline and in both live editors. Compare the full report, stored output and styled screen. The cases include return counts, Unicode scalar offsets, nested values, color forms and the 1,000-line diff preview limit.

Run `python3 tests/parity/plugin_author.py .cache/editor-update/target/release/red` to compare plugin author commands, both output streams, exit codes and files in temporary homes. The driver requests examples for every Lua symbol and event. It accounts for the temporary roots and executable name in command suggestions, usage and guides. The generated project files must match byte for byte. The `bundled` case checks and tests each bundled entry point. The `launchers` case checks setup and removal twice in a private directory. It verifies the executable named in each launcher and compares the remaining bytes. The API checks cover published descriptions and examples. Live calls and event delivery require separate comparisons.

Run `python3 tests/parity/lua_context.py .cache/reference/target/release/red` with the local language-server fixture to compare Lua's context reply and the full terminal grid. The plugin stores the reply in its temporary home. No provider starts. The driver checks omissions, selections, Unicode truncation, and diagnostics crossing the excerpt boundaries. It checks the visible NUL marker separately. For a block cutting through a two-cell character, it checks the complete context against a second Rust run with two spaces in place of that character. Use `--strict` to see both raw differences.

Run `python3 tests/parity/control_targets.py .cache/editor-update/target/release/red` to check [#548](https://github.com/codersauce/red/issues/548). K1 draws a dot for each control byte and for invisible edit targets such as a soft hyphen or a zero-width space. The driver edits that character and its neighbor in Vim and Helix, checks both saves and both undos, and compares the highlighted cell against a separate Rust run with a literal dot.

Run `python3 tests/parity/lua_command_input.py path/to/red` to send input with a configured Lua command. The test checks the header and settled cursor separately, reads the real prompt callbacks, and compares saves and undo. It checks five protected outcomes separately, including a failed command, a different document and keys buffered past the end of a prompt. Four fresh-key controls wait until the file is visible again. Use `--strict` for the raw comparison. The [process tests](../lua_command_input_test.py) also replay every document version seen by a local language server.

Run `python3 tests/parity/lua_arguments.py .cache/reference/target/release/red` to compare live command input, typed values, error messages and the next valid command after each rejection.

Run `python3 tests/parity/lua_records.py .cache/reference/target/release/red` to compare the four event recorders. The live tests check the styled message for cursor, mode and search events. Offline tests compare the exit status, exact JSON and standard error when a recorder needs a live editor.

Run `python3 tests/parity/cursor_switch.py .cache/editor-update/target/release/red` to compare file switches from Insert mode. It sends a Unicode character and the shortcut separately, then together. Each event must agree with the active buffer, cursor and viewport in its own callback. The [lifetime tests](../plugin-changes.k1) cover both queued and running callbacks, scratch resets, stale revisions and insufficient queue space. The [process test](../plugin_test.py) verifies that a delayed handler cannot move the destination cursor.

Run `python3 tests/parity/plugin_events.py .cache/reference/target/release/red` to compare the movement events a Lua plugin receives. The handler checks three synchronous snapshots for each queued movement and reports the editor’s grapheme position, the UTF-16 column and the byte offset. A second command reads the current cursor, viewport and windows through the request API. The driver compares both styled screens in each scenario.

Run `python3 tests/parity/references.py .cache/editor-update/target/release/red` to compare Find References in a local project. Check Vim `Space k`, the Helix plugin command, both declaration settings, UTF-16 positions, cross-file history and filtering. The server fixture holds two progress tokens open, retries empty or timed-out replies and releases cancelled requests after further input. The driver waits for the same spinner phases, compares styled cells and checks the ordered document messages and progress acknowledgments.

Run `python3 tests/parity/inlay_hints.py .cache/reference/target/release/red` with the local [inlay fixture](inlay_hints.py). It compares requested ranges, callback IDs, nested hint data, malformed replies and the bundled plugin’s rendered labels. Pass `timeout` separately for the real 30-second provider deadline. [Request lifetime tests](../plugin-symbols.k1) reject older answers after an edit and undo or replacement of the Lua worker.

Run `python3 tests/parity/clang_inlay.py .cache/reference/target/release/red` with an installed `clangd`, then repeat with `--sync`. The test changes a C call from two arguments to one and checks the hint, exact file and undo steps. The formatting case expects clangd to fold the short function onto one line, as in Apple clangd 21.0.0.

Run `python3 tests/parity/symbols.py .cache/editor-update/target/release/red` with the local [symbol server](../symbol_lsp_fixture.py) to check the bundled breadcrumb bar. Compare full styled frames, cursor positions, ordered language-server requests and notifications after initialization, and the exact bytes after a UTF-16 jump, replacement and undo. The fixture also delays and reverses replies after editing the document. The same driver exercises the document and workspace symbol pickers, nested branch guides, filtering, previews, command aliases and Helix navigation. Raw request IDs and temporary directory names differ between sessions.

Run `python3 tests/parity/unavailable_picker.py .cache/reference/target/release/red` for [#547](https://github.com/codersauce/red/issues/547). Four isolated reference cases verify the unexpected saves and undo. Twelve K1 workflows cover disabled plugins, malformed settings, remapped commands, Helix and paste, then check the first edit after Escape. The [in-process tests](../buffer-picker.k1) also reject Escape from a macro or a repeated key.

Run `python3 tests/parity/symbol_input.py .cache/editor-update/target/release/red` for the [Document Symbols safety exception](https://github.com/codersauce/red/issues/546). A local fixture holds the reply while the client types `dd`, cancels or opens another picker. The two Rust reproductions save a disposable copy before and after undo. The K1 runs check the displayed query, cancellation ID, document notifications and saved bytes. A separate [lifetime test](../plugin-symbols.k1) covers a reply already running inside Lua.

The malformed-symbol case waits for both startup symbol requests before attaching the terminal. This keeps the first movement separate from the initial bar layout. An immediate attachment can give Rust an extra `window:layout_changed` event on the first movement, triggering a third request. The driver retains the complete protocol log.

Run `python3 tests/parity/overlays.py .cache/reference/target/release/red` to compare plugin overlays. The driver checks width in display cells, both truncation directions, light and dark colors, alignment, resize, spinner phases and replacement. A late update after removal must leave the old overlay closed.

Run `python3 tests/parity/window_bars.py .cache/reference/target/release/red` to check per-window Lua bars, their priorities and how closing a single bar affects another split. The fixture checks both columns of a wide glyph, the ends of clickable segments, truncation markers, and the text a plugin actually receives on each click. Both overlay and window-bar tests cover C0, DEL and C1 controls in plugin text and truncation markers. A nonbreaking space must keep its column. The [grid tests](../grid.k1) also exercise partial wide glyphs, row reuse across redraws, control bytes at every alignment and oversized fills.

Run `python3 tests/parity/mouse_selection.py .cache/reference/target/release/red` for Vim mouse selection. Compare the styled screen, cursor, pasted selection and file after undo. Save-time formatting is disabled here so spaces at the selection boundary survive the write. [Interruptions](../text-mouse.k1) cover changes of focus, window size and document revision.

Run `python3 tests/parity/mouse_clipboard.py .cache/editor-update/target/release/red` for the exact clipboard requests, styled cells, written bytes and undo after pointer gestures. The client keeps the clipboard in memory. Check the next `x` after returning to Insert, and compare a mapped arrow with immediate Escape. Four CRLF cases also replay the press on the last visible letter. Use `--strict` to see the raw differences in the press and position reports.

Run `python3 tests/parity/mouse_scroll.py .cache/reference/target/release/red` to check pointer capture in Vim and Helix. Cross a divider, hold the pointer outside the window, release, reconnect, delete and undo. Compare settled rows and saved bytes because the owners publish intermediate frames on different schedules. The [timer test](../text-mouse.k1) advances 32 times without sleeping and checks that focus loss, resize, release and disconnect stop the selection.

Run `python3 tests/parity/mouse_insert.py .cache/reference/target/release/red` to start a selection while typing. Check Insert-mode return after Escape, yank, delete and change, including a drag to the end of the last line. Save after typing and after each undo. Delete commits before typing resumes. Change and replacement text share a transaction.

Run `python3 tests/parity/directory_buffers.py .cache/reference/target/release/red` for directory arguments, splits, reload and read-only commands. The driver checks the original filenames and file bytes after every step, including an escaped newline and a literal backslash. Add `--large` to check the final row and compare the files before and after navigating a folder with 50,001 entries. Run `python3 tests/parity/directory_restore.py .cache/reference/target/release/red` with tmux to exchange snapshots after changing, removing or replacing a directory. [The memory test](../directory-buffer.k1) checks the retained paths after scratch resets.

Run `python3 tests/parity/long_lines.py .cache/reference/target/release/red` to compare wrapping around 16 KiB, screen motions, splits, mouse input, exact saves and undo. When a Vim jump leaves the edit target off screen in Rust, the driver also approaches the same byte from below. It uses two Ctrl-Y steps to get the preceding rows, aligns the cursor and compares every styled cell, including the fixed status rows. Use `--strict` to compare the unadjusted views. For the [Helix wheel discrepancy](https://github.com/codersauce/red/issues/536) it checks the pre-scroll selection and the exact replacement or insertion byte.

Run `python3 tests/parity/prose.py .cache/editor-update/target/debug/examples/red_k1_oracle` for counted sentences and paragraphs, operators ending at `ge` or `gE`, and their undo and redo states. Run `python3 tests/parity/prose_writes.py .cache/editor-update/target/release/red` to check the live selection, pending keys, caret and saved files. The drivers verify the exact position differences for [#549](https://github.com/codersauce/red/issues/549) separately. Pass `--strict` for the original CR positions. [The K1 tests](../prose.k1) include a long-paragraph scratch allocation check.

Run `python3 tests/parity/vim_objects.py .cache/reference/target/release/red` to compare inner and around words, counted objects, Visual motions, and the column remembered after `$` or End. Each case compares styled screens and cursor positions, saves the result, undoes it and checks both files byte for byte. The default leaves Visual `o` unbound. Set `vim_visual_swap = true` to enable the K1 shortcut.

Run `python3 tests/parity/vim_blocks.py .cache/reference/target/release/red` to compare rectangular edits across unequal line lengths, including rows ending at either edge of the rectangle. Insert and Change skip rows that stop before the left edge. Append pads them. Copy and paste preserve virtual spaces. The suite checks emoji insertion and files without a trailing newline. For [#550](https://github.com/codersauce/red/issues/550), run `python3 tests/parity/vim_block_cells.py .cache/reference/target/release/red`. The [cell checks](vim_block_cells.py) use explicit display columns to verify selection colors on tabs, wide characters and combining accents. They require the same text and caret. Both saves, including undo, must match the reference in each case. The `put-*` histories paste a character or block register into an active block. They include a counted paste, rows shorter than the insertion column and a block that extends past the end of the file.

Run `python3 tests/parity/vim_transform.py .cache/reference/target/release/red` for Vim case operators, character, line and block replacement, and Unicode case changes across Helix selections. Run the `break-` cases to check a counted `r` followed by Enter, Visual replacements, invalid arguments, tabs and mixed line endings. [Block highlights](vim_block_cells.py) checks which cells will change before the edit. [Repeat](vim_repeat_writes.py) checks that the two edits undo independently. The tests compare styled screens, written bytes and undo. They also check the expected output of the matching examples in Rust Red’s `tests/editing.rs`.

Run `python3 tests/parity/vim_block_lines.py .cache/reference/target/release/red` for linewise registers over a block. The driver checks each paste and its undo. When a block cuts through a tab or wide character, both `p` and `P` preserve the cells outside the rectangle with spaces. A paste at the end of a file without a final newline keeps a CRLF pair together. The driver checks the specific corrected cells and both byte strings for those differences. Use `--strict` to require identical results throughout.

The editor uses [K1 case mappings](../../services/case-data.k1) for the scalars where Rust’s Unicode 17 tables differ from the bundled utf8proc. To verify the table and compare upper, lower and toggle output for every Unicode scalar, run these commands in fish. Use a Rust compiler with Unicode 17, such as Rust 1.99.1. The exporter runs separately from the editor.

```fish
make check
set cases (mktemp -d)
rustc -O --edition=2021 -L native=libs tools/case-probe.rs -o "$cases/probe"
"$cases/probe" "$cases/reference" > "$cases/mappings.k1"
cmp services/case-data.k1 "$cases/mappings.k1"
env RED_K1_CASE_DATA="$cases/reference" ./tools/k1 test . --sanitize -- test-casing
```

[Diagnostic escaping](../../document/escaped.k1) uses the same scalar categories as the editor. The [offline probe](../../tools/escape-probe.rs) records where Rust’s Unicode 17 formatter differs. Quoted text escapes combining marks throughout. An unquoted file name keeps combining marks attached to preceding characters. Compare both outputs byte for byte over every valid Unicode scalar.

```fish
make check
set escapes (mktemp -d)
rustc -O --edition=2021 -L native=libs tools/escape-probe.rs -o "$escapes/probe"
"$escapes/probe" "$escapes/reference" > "$escapes/escape-data.k1"
cmp document/escape-data.k1 "$escapes/escape-data.k1"
env RED_K1_ESCAPE_DATA="$escapes/reference" ./tools/k1 test . --sanitize -- test-escaping
```

Short-window cases in [scrolling.py](scrolling.py) compare separate downward and upward motions around overlapping scroll margins. In a 15×6 terminal the top row can lose the word `first`. The test requires the word to remain visible and checks the saved deletion and undo. Add `--strict` to count all missing text as a difference.

Run `python3 tests/parity/mapped_pickers.py .cache/editor-update/target/release/red` for picker bindings, rapid input, empty matches, pointer selection, paste and the mode on return. The checks include the file after a save and after undo. Use `--strict` to expose the control characters hidden in reference labels. [Picker event checks](mapped_picker_events.py) use an isolated Lua subscriber to check the original strings, selection changes, cancellations and recalled queries.

Run `python3 tests/parity/mapped_labels.py .cache/editor-update/target/release/red` to check `BufferText` placement, style, clipping, disappearance and exact saves. The controls draw adjacent shorter spans or submit the labels before a movement. They compare the whole frame and require each raw difference to stay on the intended label row. Run with `--strict` to see those differences.

Run `python3 tests/parity/mapped_waiting.py .cache/editor-update/target/release/red` for explicit key tables. Check the cursor and styled grid after each event, including mouse input, an unbound key and a second prefix. For differing saves, compare macro replay with a printable prefix, Insert movement with an ordinary nested binding and paste with no pending shortcut. Use `--strict` to report raw differences. Run the `waiting` case of [key hints](key_hints.py) to check the delayed popup.

Run `python3 tests/parity/mapped_counts.py .cache/editor-update/target/release/red` for counts on window actions, nested bindings, repeated mappings, settings, messages and saves. Check the styled frame after every key, then compare the saved file and its undo. The next edit must insert exactly one exclamation mark. Inspect the isolated profile to distinguish a saved theme choice from a preview.

The `progress-*` cases bind `ShowProgress` directly. Text tokens appear as
ordinary notices until the next key. Numeric tokens stay silent. The
[server tests](../lsp-progress.k1) separately check how plugin listeners
receive actual progress, including reports that share a token.

Run `python3 tests/parity/mapped_viewport.py .cache/editor-update/target/release/red` for scrolling from bindings. Type one character after a counted key and check the save and undo. When the reference leaves a line in place instead of moving it to the bottom, the test also uses a separate line-scroll binding to reach the expected row. Pass `--strict` to compare the original positions.

Run `python3 tests/parity/wrapped_jumps.py .cache/editor-update/target/release/red` for 160 combinations of terminal size, line length and scroll margin. Two more cases use `$` and `55l` to move onto a continuation. They verify the next deletion and both saves before repeating the motion in a scrolled reference view. Pass `--strict` for the original cursor positions.

For the newer cursor behavior, build an isolated terminal with the pinned dependencies. [The preparation script](prepare_cursor_reference.py) applies the line-ending changes above, the editor part of [#596](https://github.com/codersauce/red/pull/596), the two window changes from [#611](https://github.com/codersauce/red/pull/611) and [#616](https://github.com/codersauce/red/pull/616) with its movement test. It verifies tree `fae77dfc7106fa659121ed80211fe9f8e0a101cd` and both Cargo inputs. The cursor test depends on the earlier change to reveal an off-screen continuation.

```sh
python3 tests/parity/prepare_cursor_reference.py /path/to/red .cache/wrap-ref --wrapped
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/wrap-ref/Cargo.toml
python3 tests/parity/wrapped_targets.py .cache/wrap-ref/target/release/red
python3 tests/parity/wrapped_targets.py .cache/wrap-ref/target/release/red --crlf
python3 tests/parity/wrapped_insert.py .cache/wrap-ref/target/release/red
python3 tests/parity/wrapped_insert.py .cache/wrap-ref/target/release/red --crlf
python3 tests/parity/long_lines.py .cache/wrap-ref/target/release/red jump jump-edit jump-edit-fast --strict
```

[The end-of-line checks](wrapped_targets.py) include 300 through 600 characters in steps of 20, then vary width, scroll margin, line length and character width. At each destination, the cursor must sit on `E`. The driver checks the exact deletion and undo on disk. In six histories the reference restores the first line number alone after undo. K1 must show the five letters previously visible on that line with the same styles, cursor and all other rows. Use `--strict` to see the original differences.

[Insert and undo](wrapped_insert.py) types into ASCII and wide text on line 40. Compare every key through Escape, a write, undo and a second write. Validate the bytes independently for both writes. Each clipped write notice must match the path in its own temporary directory. The comparison still checks its styling and cursor. If undo leaves just a number on the first row in the reference, K1 must restore the complete row that was visible before Insert. Pass `--strict` to report those missing rows.

Run `python3 tests/parity/scrolling.py .cache/reference/target/release/red` to compare Vim paging, line scrolling, jumps and the mouse wheel. Tests include custom scroll distances, zero wheel movement, wrapping, wide characters, scroll margins and split focus. A pending count must survive physical Page keys that have no default Vim binding.

Run `python3 tests/parity/helix_wheel.py .cache/reference/target/release/red` for Helix wheel input before and after a selection exists. Compare the viewport, clicks, multiple ranges, Insert, replacement, saves and undo. For [Rust #536](https://github.com/codersauce/red/issues/536), the test takes the true selection and status from the preceding Rust frame. It checks the corrected cells separately while requiring the same file bytes for every edit.

Run `python3 tests/parity/editor_views.py .cache/reference/target/release/red` to compare full styled screens with the bundled breadcrumb and indent guide plugins running. The checks cover split focus, window resizing, Unicode paths, wrapped lines, Vim and Helix selections, counted half pages and automatic word completion. After shifting indentation, five screens check the actual edit target separately from Rust’s misplaced block cursor. The replacement and two undo steps must produce identical files. On first attach Rust can show either the old or the new last row of guides. Two startup screens require K1 to match the complete Rust grid at the same position after scrolling. Only Rust’s early guide cells may vary.

Run `python3 tests/parity/plugin_dialogs.py .cache/editor-update/target/release/red` for the Lua input and confirmation APIs. Add `--themes` to check the destructive action, selected action and reply for every bundled theme. Check the styled dialog, numeric handle, selected item, submitted text and cancellation, including callbacks that open a second dialog. The [ownership tests](../plugin-dialog.k1) repeat dismissal across scratch resets, replace a plugin with the same name and reject clipboard text arriving after a field changed.

Run `python3 tests/parity/lua_mark_args.py .cache/reference/target/release/red` to compare each fixture’s full response and error status. Run `python3 tests/parity/lua_decorations.py .cache/reference/target/release/red` for [live decorations](lua_decorations.py), including column, end-of-line and right-aligned anchors. The tests cover overlapping layers, buffer changes, selection contrast, wrapping, tabs and horizontal clipping.

Run `python3 tests/parity/markdown_source.py .cache/editor-update/target/release/red` for styled source with concealment off. The [driver](markdown_source.py) checks lists, nested emphasis, code, links, HTML and headings through editing, selection and undo. On the nested code case compare the whole restored row with its original styles. Use `--strict` to include the reference's loss of italics and muted delimiters in the direct comparison.

Run `python3 tests/parity/terminal_graphics.py .cache/editor-update/target/release/red` in a Python environment with Pillow to compare the standalone graphics protocols. The test captures an isolated pseudo-terminal. It never forwards graphics to the user's terminal.

- `--only probe` checks the first layout with default, reported and OS-provided cell sizes. The input tests send Insert alongside a probe reply in both orders and after startup. They check the saved file and undo.
- `--only modes` checks automatic choices, shutdown and invalid files. With an unconfirmed tmux pane, the older reference takes a Sixel reply as sufficient. K1 must match forced block mode. The Kitty comparison checks both terminal histories separately with the same invalid pane. Use `--strict` to include those raw differences.
- `--only kitty` checks chunks, RGBA bytes, placement, deletion and reuse. A split must display a separate copy in each pane. When a row occupies a fraction of a pixel, check that cropping the top preserves the bottom edge. The iTerm2 check compares the cropped PNG against the same rows of the complete image.
- [Kitty coordinates](kitty_cells.py) check each foreground ID and row of the 50 × 12 image inside tmux. The pinned terminal uses an absolute cursor placement and deletes all images on exit. In explicit Kitty mode K1 uses a virtual placement, redraws the visible cells on scroll and deletes its own IDs. Use `--strict` to include the packet differences.
- Run `python3 tests/parity/tmux_images.py path/to/red` with a tmux version supporting passthrough and true color. The test runs a private server on a temporary socket. It checks the right side of a split, matches the decoded RGBA upload, compares the pane and outer stream across five views, verifies a focus round trip and checks both cleanup commands. The pane must contain each cell once. For tmux 3.3a the test also checks the outer terminal’s two backspaces and both partial redraws per cell. You can run it without a graphical terminal.
- The split test gives private clients synthetic terminal names using `tic` or a copy of Debian’s `xterm-256color` entry. It checks single, linked and mixed viewers. It verifies complete redraws by image ID and row coordinates, including a client attaching at the same size. The [process tests](../terminal_viewers_test.py) use a local stand-in to check the exact request arguments, input during a timeout, cancellation, idle behavior and bad reports. They check the stream before it enters tmux. The upload and virtual placement must precede the first cell that uses the image in both forced and automatic modes. The helper has 500 ms and a 256 KiB output limit. These tests leave the user’s tmux server alone.
- `--only raster` compares whole Sixel payloads and decodes iTerm2 PNGs with Pillow. Compare the positions, dimensions and RGBA bytes because lossless compressors can choose different filters.

Sixel sends pixels at their display size. The older `80d78e10` terminal sends a smaller image and advances past its last six-row band. Add `--strict` to require byte equality. The ordinary check compares every placement and verifies both streams against [Rust captures](sixel.json), including resizes, cropping and the local HTTP server. Each SHA-256 covers the cursor positions followed by the Sixel bodies, joined with NUL within a frame and LF between frames. Empty frames count too.

To reproduce the second capture, start with a separate `80d78e10` checkout. In `src/editor/markdown_images.rs`, take [`sixel_pixel_size`](https://github.com/codersauce/red/blob/49ded77d3ea3de160268c300d85e220433a27ab2/src/images/raster.rs#L152) and replace the body of `encode_sixel` with [`sixel_transmit`](https://github.com/codersauce/red/blob/49ded77d3ea3de160268c300d85e220433a27ab2/src/images/encode.rs#L151) from [Red #595](https://github.com/codersauce/red/pull/595). In `seal_fingerprints`, call `sixel_pixel_size(image.cols, image.total_rows, self.cell)` for Sixel only. Build with `cargo build --locked --release -p red --bin red`. Run `--only raster --strict` on that binary and use `--graphics --strict` for the remote-image checks. Keep the original Rust terminal unchanged.

The graphics tests cover resizes, popup coverage, scrolling and tmux wrapping. Use `--strict` to require direct agreement even for lost input and the split placement. These checks stop at the wire. They do not test an emulator's final pixels.

Run `python3 tests/parity/markdown_math.py .cache/editor-update/target/release/red` to compare [inline syntax and formulas](markdown_math.py). Cases include single and double dollar signs, code spanning several lines, link destinations, active brackets, picking local targets with `gx`, splits, editing and undo. Use `--all-themes` to check the active bracket pair on rendered lines in every bundled theme.

In [markdown_math.py](markdown_math.py), `long-10000` checks one 140,000-byte line. Wait for the destination on both clients before comparing the grid. The initial view can show plain text until the document parse finishes.

Run `python3 tests/parity/markdown_wrap.py .cache/editor-update/target/release/red` to compare formula widths, tabs and selections in Vim and Helix. A selection ending inside a formula needs the literal source. The [driver](markdown_wrap.py) checks its full grid against a run with math disabled, including after undo, and checks each save. Use `--strict` to include these screens in the direct comparison.

Run `python3 tests/parity/markdown_blocks.py .cache/editor-update/target/release/red` to compare styled front matter, diagrams and formulas. The [driver](markdown_blocks.py) checks Vim motions over collapsed blocks, direct jumps into source, edits, undo, ASCII rules, horizontal scrolling and resize. Use `--all-themes` for projected and source rows across the bundled palettes. When scrolling leaves a line number without its text, the default check requires the exact visible word, the cursor and every cell style. Use `--strict` to report those differences directly.

Run `python3 tests/parity/markdown_remote.py .cache/editor-update/target/release/red`
with system curl and OpenSSL to compare requests to a temporary loopback
server. The test checks startup, pending downloads, redirects, status
messages, response limits, splits, source reveal and exact file contents.
Add `--graphics` to check standalone Kitty, iTerm2 and Sixel payloads.
The [K1 process suite](../picture_network_test.py) covers a temporary
HTTPS trust root, cancellation, timeouts, scrolling and offline mode.

For [automatic preview paths](preview_paths.py), use the isolated
[picker and Markdown changes](https://github.com/codersauce/red/commit/61a8e0b5108a30ae9fd3c14fa4b2c0a3cb29c937).
The [preparation script](prepare_preview_reference.py) imports the path
helper and those two callers into the pinned editor. It uses the older
`ImageSource::Local` spelling and verifies tree `c7703702`.

```fish
python3 tests/parity/prepare_preview_reference.py /path/to/red .cache/preview-reference
cargo build --manifest-path .cache/preview-reference/Cargo.toml --release --locked -p red --bin red
python3 tests/parity/preview_paths.py .cache/preview-reference/target/release/red
```

On Unix, an extra slash before a temporary file mimics the spelling of
a share while staying on the same computer. The tests compare rendered
images, visible text, focus colors and the cursor. They also verify that
explicitly opening the same temporary file still works. These cases do
not exercise a Windows share.

Run `python3 tests/parity/markdown_images.py .cache/editor-update/target/release/red` for local image labels, missing and invalid files, HTML sizing, source reveal, counts and saved edits. One narrow view checks that `3j` reaches the `t` in `alt` before `x`. The colored-block cases compare the glyph and both colors on every cell. They include a mid-session file replacement, 42 separate thumbnails, a click and two views of one image. Use `--all-themes` to compare the placeholder, revealed source and line selection for each bundled theme.

The tall-picture tests cover wheels, jumps, paging, scrolling with a mapping, selection, resizing and search. After `20j` or undo just below a picture, the reference can paint a line number with no text. The driver checks every other cell, both cursors and all styles. It requires K1 to show the missing text and verifies that the next deletion removes the character under the caret. Use `--strict` to include those cells in the direct comparison. Run `python3 tests/parity/markdown_restore.py .cache/editor-update/target/release/red` to exchange cropped image and diagram views through both standalone editors with tmux. It checks the saved row offset and original file and session bytes in each direction.

Run `python3 tests/parity/markdown_rich.py .cache/editor-update/target/release/red` to compare [inline effects](markdown_rich.py) on complete styled screens. This includes keyboard labels, escaped tags, accents, nested emphasis and links, Markdown examples in a fence, script characters, search and undo. The alert cases check nested quote markers, clipped labels, invalid headers and source edits. Six split-window cases alternate a configured F6 action and a colon command. They count the visible raw fragments in each state and verify that the document stays clean. Add `--all-themes` for four states under each bundled theme, including the fallback to the quote color.

Run `python3 tests/parity/markdown_inline.py .cache/reference/target/release/red` to compare emphasized text, links and code spans while moving the cursor and resizing. Add `--all-themes` to compare the active and inactive row under every bundled palette.

Run `python3 tests/parity/lua_gutter.py .cache/reference/target/release/red` for [Lua gutter signs](lua_gutter.py). The driver compares complete styled rows across splits, wrapped lines and horizontal scrolling. It checks which sign wins when multiple plugins or diagnostics mark the same line. The [lifetime test](../plugin-gutter.k1) replaces 400 indexed positions across two buffers, drops the event arena and checks that clearing a namespace reveals the older sign.

Run `python3 tests/parity/lua_composer.py .cache/reference/target/release/red` for [Lua composers](lua_composer.py). A second plugin listens for the same numeric event. Only the opener should receive text or cancellation. The driver also checks history recall, paste, resize, undo and cleanup of the reserved `picker:802` preference.

Run `python3 tests/parity/neotree_files.py .cache/editor-update/target/release/red` to drive those prompts from the bundled tree. It checks the screen and file contents after every action in a temporary Git repository. The delete tests compare default cancellation with deliberate choices. Only the cancel path opens a trash confirmation.

Run `python3 tests/parity/neotree_restore.py .cache/editor-update/target/release/red` with tmux to compare standalone `--resume` screens, cursor positions and schema 2 panel state. Selected cases open the snapshot from each editor in the other one. The test also checks the file bytes, unrelated extension data, disabled plugins, filtered marks, stale selections and paths that try to escape the workspace.

Run `python3 tests/parity/file_workspace.py .cache/reference/target/release/red` to compare the exact Lua `file_workspace` result and the styled tree. Cases cover nested Git checkouts, a `.git` file, a local language server, missing Pyright, files outside the project and an unnamed draft. Track a file in each test checkout so Git reports the untracked sibling separately.

Run `python3 tests/parity/neotree.py .cache/editor-update/target/release/red` to compare the bundled tree in workspace and document roots. Tests compare the full grid, cursor and styles after navigation, double-clicks, marking, resizing, watching and opening paths. Search cases cover `/` jumps, `D` directory searches, kept `f` filters, reveal, quick input and returning to the saved selection. They verify the Git index and both source files. The `help-repeat` case selects a help entry, reopens and cancels the picker, moves in the tree and opens help a third time. If activation and input race, Rust can act on the root or the revealed row. [The local test](../workspace_test.py) sends **Ctrl-E** with **x** or a complete search query and verifies the saved file bytes.

Run `python3 tests/parity/tree_panel.py .cache/reference/target/release/red` for custom Lua trees. It compares each complete panel event, including row identity, selected index, styles and loading notices, alongside the styled terminal grid. The prompt undo case checks Ctrl-Z through the attached client and compares the event payloads with each standalone editor. [The lifetime checks](../tree-panel.k1) cover the 192-row selection boundary, a reordered double-click, a rejected cycle, duplicate IDs, late pastes and queued input on focus loss.

Run `python3 tests/parity/file_operations.py .cache/reference/target/release/red` to drive the live Lua `workspace.file_operation` API. Each run uses a temporary project with a sibling directory outside the workspace. Compare complete callbacks, synchronous error results, styled screens, file modes and bytes, link targets and a save and undo after moving an edited file. Verify file timestamps against each fixture's own metadata. The removal cases include selecting a parent and its children together, two hard links and deleting an edited file before saving it under another name. The [race tests](../file-operations.k1) create a competing destination after preflight and check that no partial copy remains.

In a disposable Linux guest, run `python3 tests/parity/trash_records.py /path/to/red` to compare restore replies and bytes through the Lua API. The [12 cases](trash_records.py) use private data directories. They include unrelated damage, invalid UTF-8, duplicate paths and dates, extra fields and a newer valid entry. Each restore checks the original file and the remaining payload and record.

[File operation tests](../plugin_files_test.py) isolate the Linux Trash in a temporary `XDG_DATA_HOME` and check that a failed restore leaves both entries intact. The [storage tests](../file-trash.k1) also exercise a replaced record and two removals with the same name. On macOS the process test checks the unsupported restore reply without invoking Finder.

Run `python3 tests/parity/plugin_directory.py .cache/reference/target/release/red` to compare live Lua directory listings, callbacks and changes to watched folders. The fixtures cover local, inherited and global ignores, relative paths through symlinks, sorted entries and twelve requests arriving together. Linux also tests a filename containing invalid UTF-8. The [local process tests](../plugin_directory_test.py) check the alias and original file bytes.

Build `red-fff-parity` with `cargo build --release --locked -p red-fff-parity` in the pinned Rust checkout, then run `python3 tests/parity/workspace_content.py .cache/reference/target/release/red-fff-parity`. Compare the disk worker against Red’s own engine in a plain folder, a Git checkout and a linked worktree. Results can arrive in different file order. Check every matching line, byte range, scalar highlight, error and limit. Following links is off by default. The tests require exact results for links outside the workspace when a caller explicitly sets `follow=true`, as well as when the option is absent or false.

Run `python3 tests/parity/content_requests.py .cache/reference/target/release/red` to exercise the Lua API in both live editors. Check the first preview, final callback, totals, cancellation of active and queued requests, overwriting a matching file, and dense results with and without previews. The [lifetime tests](../content-search.k1) check repeated cancellation, process teardown and the difference between document and search byte boundaries.

Run `python3 tests/parity/project_search.py .cache/reference/target/release/red` for **Space g** in Vim and **:ProjectSearch** in both modes. The first query can arrive in the same terminal read as the command. Tests use disposable sibling folders to check the default link filter, explicit following, display spelling and unchanged target bytes. Compare the complete grid, cursor and styles, including a layout change between 99 and 100 columns. Exercise preview paging, keyboard and pointer controls, search history, filters, export, opening a split, saving and undoing. An additional cancellation case verifies the original file bytes.

Run `python3 tests/parity/blood.py .cache/editor-update/target/release/red` to check the bundled Blood language server with a local stand-in. Compare the launch arguments and working directory separately from the protocol workspace URI, document language and exact text. [Syntax views](syntax_views.py) cover fences and manifest files. [Structural edits](vim_structure.py) check functions, tests, calls and parameter swaps. Use `python3 tools/latency.py --markdown` for a typing test above Rust and Blood code blocks.

Run `python3 tests/parity/shortcut_help.py .cache/editor-update/target/release/red` for keyboard help in Normal, Insert, Visual and Find in Files. Switch between active shortcuts and the read-only catalog, page through the list, filter by context and return to the same draft. The [lifetime test](../content-search.k1) replaces a picker while shortcut help is open.

The [worktree checks](worktree_excludes.py) use the directory, filename
and content APIs twice in each workspace. They compare the ordinary
checkout, linked metadata, relative pointers, a separate Git directory
and doubled-slash paths in Unix temporary folders. The [standalone
workers](../worktree_excludes_test.py) also check explicit inclusion of
ignored files and an unreadable child directory.

Prepare the [workspace walk reference](prepare_walk_reference.py) from
a local clone containing `61a8e0b5`. It includes the earlier handling of
walk errors from `9521de7c` in `workspace_paths.rs` and checks tree
`1ffcdaa7` without changing the lockfile.

```fish
python3 tests/parity/prepare_walk_reference.py /path/to/red .cache/walk-reference
cargo build --manifest-path .cache/walk-reference/Cargo.toml --locked --release -p red --bin red
python3 tests/parity/worktree_excludes.py .cache/walk-reference/target/release/red
```

For relative or separate metadata, verify the file set with Git and
an equivalent absolute worktree. Pass `--strict` to see the direct
differences before those controls.

Run `python3 tests/parity/workspace_paths.py .cache/reference/target/release/red` to compare the path search results a live Lua plugin saves and reads back. Check every ranked match, parent, Unicode highlight and styled screen. Separate cases cover the 48-match limit, hidden paths, symlinks, replacing a failed index, saving files and invalidating the cache. The [lifetime tests](../path-search.k1) also reload a plugin with an outstanding request.

Run `python3 tests/parity/lua_timers.py .cache/reference/target/release/red` to compare timer IDs, simulated time, debounced callbacks and deferred replies before and after reload. The [live version](lua_timer_live.py) checks registration order, cancellation, a burst of 160 callbacks, ID shape and the monotonic clock. It compares the results stored by the plugin and the final screen. The `latest` case in [Git status](git_status.py) holds the first process open and verifies that a newer request stops it.

Run [git_locations.py](git_locations.py) with the reference terminal to
check the displayed branch and the directory of Git status calls. A recorder
stands in for Git. Seven cases use local directories in both editors. Six
K1 checks exercise rejected worktree or shared repository pointers with
disposable files. The paths with doubled slashes name temporary directories
on Unix. The [Windows spelling checks](../local-path.k1) use strings only.
[Process tests](../git_locations_test.py) also check the status worker,
Explore’s local fallback and Helix navigation in a nested directory.

Run `python3 tests/parity/git_status.py .cache/editor-update/target/release/red` to compare `workspace.git_status` and `workspace.cancel_git_status` from a live Lua plugin. The checks cover nested and linked checkouts, a retargeted symlink, ignored paths, directory precedence, 1,200 changed files, Git failures, edits, cancellation and out-of-order replies. Request IDs are local to each run. Each callback checks its own ID. [The process tests](../plugin_git_test.py) also reload the plugin during a blocked scan and check that the old process exits.

Run `python3 tests/parity/changed_files.py .cache/reference/target/release/red` for Helix **Space g**. Both sessions get fresh repositories at the same absolute path because the fuzzy filter can match directory names. Check the styled grid, both cursors, Git index entries and working files after every input. Cases include renames, staged and deleted paths, selection beyond 500 hits, a delayed scan after Escape, a failing Git command, preview paging, invalid UTF-8, an edit followed by save and undo, and the jump back. Only the phase of the busy spinner is normalized.

Run `python3 tests/parity/git_dialogs.py .cache/editor-update/target/release/red` for [Git input and confirmation dialogs](git_dialogs.py). Each trial initializes a private repository with no remotes. Verify the working file, index and HEAD at each step. Discard and Reset Hunk default to Cancel. The driver checks successful changes, rejected patches, and both detached and named worktrees with their files and branch tips.

Run `python3 tests/parity/helix_changes.py $red` for Helix Git navigation.
The [52 workflows](helix_changes.py) compare selection direction, counts,
multiple cursors, repeated lines and built-in end-of-line conversion in
temporary repositories. They check the Git index before and after the
edits. Run with `--bare-cr=current` for the pinned source build or
`--bare-cr=release` for 0.17.0. These six additional cases verify each
editor's saved bytes and undo separately. `--strict` reports the raw
differences as failures.

Run `python3 tests/parity/git_jump.py path/to/red` to delay Git navigation with a wrapper inside each disposable repository. The [driver](git_jump.py) checks the starting position, the buffer while Git is blocked, the destination, saved bytes, undo, the index and HEAD. It exercises direct, mapped, recorded and repeated actions. Pass `--strict` to expose raw screen differences. The [process tests](../plugin_git_test.py) also reject a failed diff and an external file change, then check that an unrelated status job survives cancellation. [Worker tests](../git-navigation.k1) exercise stale, duplicate and misrouted replies, timeout and queue limits.

Use `python3 tests/parity/git_startup.py path/to/red` to time the first gutter mark from the moment the file appears. A local wrapper records each Git call. Check the working file and index, an explicit `:GitRefresh` and a disabled plugin. The direct terminal check reconstructs the three source rows and compares both cursors and the mark's style. Attached sessions compare the entire styled screen. Add `--second` to observe the next quiet poll or `--strict` to expose the raw sign color difference. Dashboard and editing tests wait for the relevant mark before sending the first command.

Run `python3 tests/parity/git_hunks.py .cache/editor-update/target/release/red` to check editor hunk jumps, jump history, background sign refresh, exact saves after a delete and undo, and the index after staging or rejecting a change. Only the generated directory name in write confirmations is normalized.

Use `python3 tests/parity/git_sign_positions.py path/to/red` to check [staged row positions](git_sign_positions.py). Unstaged edits can move index rows down in one file and up in another. Check both panes, overlapping edits, shifts that cancel out and a clean refresh after resetting the last change. Compare the worktree, index and HEAD at each checkpoint.

Run `python3 tests/parity/git_sign_order.py path/to/red` to hold one Git diff until the other finishes. Check both orders under the dark and light Red themes. The [marker checks](git_sign_colors.py) verify the original Rust deletion color when the two jobs share a style, and the exact K1 theme color per mark. A fixture that moves or clears a sign must identify the exact file row and both glyphs. Every other character, attribute, background and cursor must match. Git comparisons report the affected screens separately. Use `--strict` to expose the first raw differences. The [local tests](../plugin_git_test.py) also reject changes outside the gutter and incorrect colors inside it.

Run `python3 tests/parity/git_selected_lines.py path/to/red` to compare Visual selections and whole-hunk commands in disposable repositories. Use `hunk-shift-first` and `helix-removed-prefix` to check both directions of an unstaged line shift. The stage, unstage and reset histories also cover overlapping edits and executable files. The driver checks the selection and each shared confirmation dialog, then checks the working file, its mode, the Git index and HEAD. For known differences it asserts each editor’s result independently. Pass `--strict` to surface the first raw difference. The [local process tests](../plugin_git_test.py) pause a diff and a dry run so the selection or file can change before the reply. They also replace the file while the reset dialog is open. Confirming immediately or after a reload must leave the new file and index intact and warn before Git starts a dry run.

Run `python3 tests/parity/git_range.py .cache/editor-update/target/release/red` to review local revisions, staged files and working-tree changes. Each case compares the two sides, preview targets, selected lines and the result of returning to the dashboard. The driver checks the Git index and working files after each step, then verifies the commit ID. [Row tests](../workspace-pairs.k1) cover missing final newlines, uneven replacements and metadata updates.

The `word-*` cases in that driver toggle Smart Words with `H`. They compare styled cells after navigation, wrapping and horizontal scrolling, including Unicode and tabbed lines. [K1 tests](../workspace-words.k1) check the byte ranges and the fallback to line colors for blocks over 128 lines per side or 32 KiB, pairs over 8 KiB and replacement groups over 262,144 token comparisons.

To verify the checked-in [word properties](../../document/word-data.k1) and run the full Unicode 17 word-boundary corpus, use `python3 tools/word_classes.py /path/to/unicode-segmentation-1.13.3 --verify`. The [offline exporter](../../tools/word_classes.py) checks both source hashes. Omit `--verify` to regenerate the table and its [license](../../licenses/unicode-segmentation.txt). The application build uses only the generated K1 data.

Run `python3 tests/parity/git_commit.py .cache/editor-update/target/release/red` to compare the [manual commit editor](git_commit.py). The driver creates private repositories without remotes. It checks the index and working files at each step, then verifies each new commit's message, parent and tree. The cases include cancellation, undo, an unsaved split, and both ways of amending a commit.

For [Git draft ownership](git_message_owner.py), run
`python3 tests/parity/git_message_owner.py $red --reference-plugins /path/to/red/plugins`
with a trusted local checkout of [Red at ee5bda74](https://github.com/codersauce/red/commit/ee5bda74f80426cba47ed888e749e0e5b62fd7ff).
This loads the fixed Git plugin in a temporary Rust profile. It compares
Submit and Cancel in the active draft, a split, a different buffer and a
file reusing a closed draft's number. Check the current text, focus, index,
working files and commit history. All repositories are temporary and have
no remote. Record this as a plugin override when using the older host.
Omit the flag to test the Rust executable’s own bundled plugin.

Run `python3 tests/parity/git_generation.py .cache/editor-update/target/release/red` to drive **Generate message** against a [local Codex process](../git_generation_fixture.py). Compare screen cells, prompt bytes, tool refusals and commit IDs. The driver verifies each client version against its own executable and ignores connection-local request IDs. A temporary Git wrapper fixes author and committer timestamps. It also runs the staged and unstaged gutter diffs in both completion orders because the Git plugin shares their color state. Pass `timeout` separately to observe both 45-second deadlines and late replies. The `plugin-ready`, `plugin-command` and `plugin-disabled` cases run a separate Lua script outside a Git repository. They compare callback values, prove that startup works without a keystroke and check that `disable_ai` prevents provider launch. [Ownership tests](../agent-commit.k1) interleave drafts with an active conversation, reuse callback numbers across workers and replace the worker during startup.

Run `python3 tests/parity/git_dashboard.py .cache/editor-update/target/release/red` to compare Git dashboard frames, cursors, exact index entries and working files in temporary repositories. The setup creates only local commits. No remotes are configured. The trials cover navigation, filtering, metadata, line and hunk staging, unstaging and deleted paths. Add case names to run a subset.

Run `python3 tests/parity/rpc_activation.py .cache/reference/target/release/red` for command and event startup. Compare complete command arguments, ordered event payloads, activation checkpoints and failure notices. Hold the handshake open to test repeated commands and file events. The `methods` case compares the complete ordered host method list, including `red/ClipboardWrite`. [Host tests](../rpc-activation.k1) check that queued payloads outlive input frames, the 65th stops only the overloaded worker, and an undeclared subscription receives nothing.

Run `python3 tests/parity/rpc_lifecycle.py .cache/reference/target/release/red` to compare the shutdown exchange. Local workers record method order and IDs in isolated sessions. Two deliberately unresponsive plugins test concurrent deadlines. The [K1 tests](../rpc-exit.k1) also exercise replacement while an old command is pending and repeated launches of one plugin.

Run `python3 tests/parity/rpc_protocol.py .cache/reference/target/release/red` for live RPC framing. [Red’s 16 v1 cases](rpc_v1_envelopes.jsonl) are unchanged from [the pinned corpus](https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/tests/fixtures/rpc_v1_envelopes.jsonl). The driver compares replies, command IDs, subsequent requests and stop reasons with two isolated installations. It checks the 8 MiB frame limit including the newline. [Host tests](../rpc-wire.k1) check all classifications, errors and 64 rounds of stale responses.

Run `python3 tests/parity/rpc_picker.py .cache/editor-update/target/release/red` for two temporary plugins using the same local picker ID. Compare the request replies, styled screens and per-owner event streams. Include object and array inputs, the 4,096-item limit, validation before replacement, cancellation, connection loss and filtering. [Host tests](../rpc-ui.k1) cover retained data, replacement with shortcut help open, and reloading the same plugin.

Run `python3 tests/parity/rpc_clipboard.py .cache/reference/target/release/red` to compare [clipboard writes](rpc_clipboard.py) without using an OS clipboard. An in-memory session client checks the original RPC IDs, JSON errors, empty text, embedded NUL, UTF-8 chunk boundaries and the 1 MiB limit. It also verifies K1 rejects unsolicited or repeated writes and drops permission on disconnect. An attached owner confirms that it queued the text. Only the client can observe local delivery. The [private terminal test](../rpc_clipboard_test.py) decodes OSC 52 and checks macro rejection and the terminal limit.

Run `python3 tests/parity/rpc_panels.py .cache/editor-update/target/release/red` to compare docked text panels. The `hit-` cases click the visible rows before and after the shortcut bar appears. They cover the last line, blank separators, a wide character and subsequent motion after resizing. Two local RPC packages reuse a panel ID. Compare method replies, painted cells, cursor positions and per-owner event streams through key bindings, clicks, content replacement and disconnect. [Host tests](../rpc-panels.k1) replace models across scratch resets and reject stale F1 actions. The `overwide`, `overhigh`, `oversize`, `opposite` and `limit` cases exercise layouts large enough to cover the document. Keep the original replies and events. Check the corrected screens against a second Rust run that reserves ten editor columns or five rows. Use `--strict` for the original frames. [The resize comparison](panels.py) checks the 35×11 case in [#553](https://github.com/codersauce/red/issues/553) against a Rust view of the file, a docked view, both saves and undo. The [process regression](../panel_layout_test.py) also checks the saved dimensions on restart.

Run `python3 tests/parity/rpc_edits.py .cache/reference/target/release/red` for Apply and Undo. The [package fixture](../rpc_status_fixture.py) waits while the driver types, switches buffers or closes the target. It sends actual transaction IDs back to the editor. Only the independent comparison replaces opaque IDs with their producing step and checks uniqueness. The [host checks](../rpc-documents.k1) assert that a rejected batch leaves undo and the revision untouched.

Run `python3 tests/parity/rpc_documents.py .cache/reference/target/release/red` for two locally installed RPC packages. Follow actual document IDs across creation, splits, selection, rename, reindexing and close. Compare snapshots, exact saves, styled screens and each owner's event stream. [Host tests](../rpc-documents.k1) check document lifetime after disconnect, coalescing and the 8 MiB response limit including the request ID.

Run `python3 tests/parity/rpc_storage.py .cache/reference/target/release/red` for configuration and storage replies across two locally installed RPC packages, normal removal, reinstall and purge. The `purge` and `purge-count` cases check both plugins’ data directories and replies after reinstall. K1 must clear only the removed plugin’s values. The pinned Rust build retains both removed values as described in [#552](https://github.com/codersauce/red/issues/552). Use `--strict` to expose the two raw differences. For builds with [the fix](https://github.com/codersauce/red/pull/574), add `--expect-purged` to require the removed values to be absent and all replies to match. The driver uses disposable homes and keys.

Run `python3 tests/parity/storage_scope.py .cache/reference/target/release/red` to check the same keys across independent launches. Separate Agent history by provider and workspace, sessions by workspace and content filters by checkout. The Agent test uses a local script and disables both provider executables. Include an unrelated plugin, malformed filters and a symlink whose target must remain untouched.

Run `python3 tests/parity/storage_order.py .cache/reference/target/release/red` to compare every stored slot after successful and failed commands, nested callbacks, delayed replies and canceled searches. Each case seeds an existing value so a discarded write is distinguishable from deletion. The [lifetime tests](../plugin-storage.k1) reset scratch between staging and reading, exercise a second owner and check the batch limits.

Run `python3 tests/parity/lua_storage.py .cache/reference/target/release/red` for Lua storage keys across restarts. Check case differences, Unicode normalization, path separators, empty strings and embedded NULs. Four invalid calls are checked live and offline. The [K1 storage tests](../plugin-storage.k1) also exercise case-preserving legacy filenames and RPC limits.

Run `python3 tests/parity/rpc_messages.py .cache/editor-update/target/release/red` for native plugin notices. Two isolated packages use the same issue key. The driver checks that only the publisher can resolve an issue, an invalid update leaves the old remedy intact, and transient messages never enter history. Compare the advertised notification methods, exact responses, severity markers and the styled message browser.

Run `python3 tests/parity/rpc_status.py .cache/reference/target/release/red` to install two RPC fixtures in temporary homes and compare exact replies and styled status lines. The driver checks ordering, placement, narrow terminals, rejected updates, repeated clears and disconnects. It also checks that invalid request framing removes only the offending plugin's text.

Run `python3 tests/parity/macro_plugins.py .cache/reference/target/release/red` for gated plugin commands during Vim macros and key bindings. The [worker](../rpc_gate.py) returns success, denial, an invalid result or a process exit after a snapshot of a Unicode file with CRLF. The driver also verifies undo after plugin edits and checks a known [unsafe reference behavior](../../docs/compatibility.md#decisions-that-matter-when-switching). K1 preserves the original bytes on denial. [Local tests](../macro_plugin_test.py) cover counted and nested playback, interruption, Lua, lazy activation, busy workers, resize and reconnect.

Run `python3 tests/parity/inline_prompt.py .cache/reference/target/release/red` for source targets, Unicode drafts, split and resize behavior, keyboard help, mouse hits and draft recovery. An isolated provider stub checks that opening, saving and discarding a draft send nothing. The light and dark runs compare foregrounds, backgrounds, bold keys and italic cards. [Process tests](../assist_test.py) check actual submissions, late replies, other splits and changed targets. The opt-in context preview has a separate Ctrl-S send path.

Run `python3 tests/parity/inline_parallel.py /path/to/red` to deliver two local replies in either order, cancel a single request and inspect saved copies after independent edits. Use `--draft` for switching between an unsent draft and another file’s completion notice. Use `--windows` for two edits to the same source and two requests in a vertical split. Check the distinct pane targets independently or add `--strict` to require identical layout.

Run `python3 tests/parity/inline_jobs.py /path/to/red` to pause the provider, hide or cancel a request, and open the result from the activity card, notice or history. The driver normalizes the spinner phase and checks styled cells, the exact source bytes and an explicit copy of the result. Add `--timing` to release the reply just before and just after reopening it. This checks both editors independently for the documented review policy.

Run `python3 tests/parity/inline_handoff.py /path/to/red` for the built-in Agent composer. The local recorder checks pending, applied and wider proposals, cancellation, keyboard and pointer choices, queued input and undo. Each scenario checks the absence of an early turn, then submits explicitly and compares the exact recorded prompt apart from its generated request ID. Run again with `--dialogs` to compare the prompt, button styles and caret in two private tmux windows.

Run `python3 tests/parity/inline_pending.py /path/to/red` for manual review of one-line and wider edits. A local fixture provides the same text through each editor's own protocol. The driver compares styled frames and cursors, checks the original file after every input, then writes a copy to verify the result or its undo. It checks that each route sends exactly one request. Add `--paths` for three directory names, `_src_`, `tail_` and `xsrcx`. Compare both path labels and their underlining independently when Rust parses underscores as Markdown. Check the sibling file, copied output and all surrounding screens.

Use `python3 tests/parity/inline_applied.py .cache/editor-update/target/release/red` to drive the applied-edit popup with a local provider. The driver compares the text, cell styles, keyboard and pointer actions, checks the unchanged file on disk and counts submitted turns. The [process tests](../assist_test.py) also cover the manual opt-out, stale targets, invalid wider requests and one-step undo after approval.

Run `python3 tests/parity/inline.py .cache/reference/target/release/red` for 25 offline history screens across three terminal sizes. The two exports must have identical bytes, private permissions and no overwrite on a second attempt. With tmux installed, `python3 tests/parity/inline_recovery.py .cache/reference/target/release/red` compares 156 restored screens across 13 workflows. Two use an equal-width control path after confirming that Rust displays a shortened filename. Pass `--strict` to compare that text literally. It checks each row through the last visible character, including Markdown answers, links, diff backgrounds and selected comments. The `pin` and `comment` histories check both restore keys, resolution and exported identities. The review trials reopen and undo a K1 transaction without another provider call, visit two changes around a Unicode line, and check the notification link and `Space N`. On this terminal, typing shifted `H` keeps the review open in both editors. Selecting History from F1 opens the browser. The `newer` case confirms a later edit suppresses the review’s undo action. [Lifetime tests](../inline-history.k1) cover scratch resets, repeated dismissal and separation from Agent tool state. The [fresh review check](inline_review.py) uses a local provider stand-in to verify `_src_/sample.txt` before and after undo. It also checks that `src/sample.txt` stays untouched.

Run `python3 tests/parity/tmux_syntax.py .cache/editor-update/target/release/red` for tmux filenames, explicit syntax, palette colors, edits, scrolling and splits. [K1 scanner tests](../tmux.k1) also compare byte ranges with the [Neovim fixture](../fixtures/tmux/expected.txt) and check that indexed colors leave plugin colors intact.

Run `python3 tests/parity/filetype_callbacks.py .cache/editor-update/target/release/red` for local files, named stdin and editing. Check path captures, prefix bounds, priority, invalid input, isolation, the Syntax picker, saves and undo. [Callback tests](../filetype-callbacks.k1) check stale replies, and [reload tests](../languages_reload_test.py) keep the working draft when a new rule fails to compile.

Run `python3 tests/parity/filetype_reports.py .cache/editor-update/target/release/red --fixtures` to compare per-file JSON for configured rules, line endings, Vim modelines and interpreter hints. The default run includes replacement lists for extensions, filenames and interpreters. It checks shared grammars, competing definitions, numeric versions and backup suffixes. It installs one temporary, declarative language pack to check priority and exercises invalid definitions beside valid ones. The two extra fixture sets pass names as labels for standard input. [Tool selection](../../docs/testing.md#check-language-tool-selection) checks process launches separately.

Use `python3 tests/parity/languages.py .cache/editor-update/target/release/red` to reload a language over a dirty file. It verifies an invalid replacement leaves the active definition usable and checks comment toggling and undo. It also removes and restores the `.sh` association on an open buffer whose unsaved first line names Lua. A separate case verifies saved comments and undo for a stock filetype, a local pack, a user override and a manual syntax choice. [The local LSP fixture](../language_test.py) also records which changed servers receive the current contents of open documents.

Run `python3 tests/parity/set_options.py .cache/reference/target/release/red` to compare default `:set` parsing in Vim and Helix. Rejected options must leave line numbers, wrapping, indentation and the ability to edit unchanged. The driver checks the styled messages, saved bytes and undo. The [workspace tests](../workspace_test.py) also enable the extended K1 options explicitly.

Run `python3 tests/parity/ex_commands.py .cache/reference/target/release/red` for 87 buffer, range, join and split screens, including messages and cursor positions. [Twelve command replays](../ex-pty.json) also check saved bytes for new and existing files, multi-buffer writes, forced joins, CRLF and undo.

Run `python3 tests/parity/lua_surfaces.py .cache/reference/target/release/red` to compare Lua’s log and language-pack actions, direct shortcuts, compact layouts, both themes and returning to unsaved work. The log is a temporary UTF-8 file. The package list uses an invalid catalog URL and the local test manifest. Compare the styled screen, both cursor positions, active text, window layout and saved log copy.

Run `python3 tests/parity/language_packs.py .cache/editor-update/target/release/red` to compare installing, disabling, enabling and removing a local language pack with the catalog unavailable. [Package tests](../package_test.py) simulate transfers and verify that a changed release or grammar cannot reuse a previous selection.

Run `python3 tests/parity/catalog_review.py .cache/editor-update/target/release/red`
for a catalog with two inert grammar digests. Rust gets a snapshot from
its catalog action. K1 reads the same data through a local transfer stub.
Check the initial selection in each editor, move Rust to the option that
leaves native code disabled, then compare styled screens. Use `--strict`
to report the different defaults. The [process tests](../package_test.py)
also check a local archive, changed metadata and a wrong digest.

Run `python3 tests/parity/package_pages.py .cache/editor-update/target/release/red`
to compare shortcuts for installed actions, catalog retry, a custom source
and native grammar review. Each trial uses an isolated home with an invalid
catalog URL. The grammar fixture contains inert text. Compare the actual
footer choices and warning icon across sizes and icon styles. Check that
Back, Escape and default Enter leave trust and configuration unchanged.
The [K1 process tests](../package_test.py) also cover a deliberate click,
a stale catalog entry and changes to the manifest or grammar during review.

Run `python3 tests/parity/language_tool_setup.py .cache/editor-update/target/release/red` with the current editor target. The [setup comparison](language_tool_setup.py) uses isolated, offline homes. It compares 27 CLI responses and 43 styled screens for available, missing and multiple servers, profile selection, explicit configuration and confirmation. It checks the actual installer destination in each editor before aligning only the application-specific prefix. No server or installer should run during inspection or cancellation.

For K1 regression coverage, run `PYTHONPATH=tests python3 -m unittest language_tools_test companion_servers_test package_test` after building. The [profile tests](../language_tools_test.py) use temporary installations, a simulated installer and fake rustup toolchains. The [two-server test](../companion_servers_test.py) exercises real stdio, independent diagnostics, hover priority, definition fallback, code actions and undo. To check the shared installer, built-in Rust definitions and version cases against the corresponding Rust Red checkout, set `RED_SOURCE` to its root and run these comparisons.

```sh
cmp runtime/tool_installer.py "$RED_SOURCE/src/language_tools/tool_installer.py"
cmp runtime/rust-tools.toml "$RED_SOURCE/src/language_tools/rust.toml"
cmp tests/parity/language_tools/versions.json "$RED_SOURCE/tests/fixtures/language_tools/versions.json"
```

With Cargo installed, run `python3 tests/parity/crates.py .cache/reference/target/release/red`. The comparison uses disposable local crates, an empty Cargo home and offline resolution. It checks exact reports, generated WebAssembly Interface Types (WIT) declarations, rejection of invalid selections and that inspection leaves no build or lockfile in the crate.

## Check interactive approval

Run `python3 tests/parity/package_terminal.py .cache/editor-update/target/release/red` to replay a local plugin lifecycle and tool selection from a private terminal. The comparison checks the raw output, exit codes, file paths and stored approval hashes. It uses plain text as the grammar fixture. The local setup command must never run the candidate program.

For the two Rust prompts about new or changed native code, the test declines with Enter. K1 reports the inactive grammar and requires an explicit trust command. The script compares the resulting records separately from the prompt text.

## Compare command-line startup

Run `python3 tests/parity/key_reports.py .cache/editor-update/target/release/red`
to compare the two `keys` diagnostics in private PTYs. The checks cover the
banner, automatic negotiation, early keys, press, repeat, release, shortcuts,
hidden ordinary text and restoring terminal settings.

Run `python3 tests/parity/cli_reports.py .cache/editor-update/target/release/red`
to compare terminal help pages, `keys` options, error streams, exit status and
color policy. The [help importer](../../tools/cli_help.py) accounts for the
executable name and explicit grammar trust. Keep redirected output separate
from terminal output.

Use the same reference executable for the language commands.

```fish
set red .cache/editor-update/target/release/red
python3 tests/parity/language_commands.py $red
python3 tests/parity/grammar_definitions.py $red
python3 tests/parity/indent_commands.py $red
python3 tests/parity/tool_choices.py $red
python3 tests/parity/language_tool_setup.py $red
```

The [grammar tests](grammar_definitions.py) compare both streams from
`--check-config` and every JSON report from `language detect`. They put a valid
language beside each test definition and check that no grammar approval or
cache entry appears. Only the configuration root and the executable in the
trust hint differ between installations.

The [native query tests](native_queries.py) require a trusted local C parser
exporting `tree_sitter_c` and its independently verified SHA-256 digest. Set
`trusted_c` and `expected_sha256` to those values before running them. Both
drivers verify the bytes before copying the parser into a disposable profile.
They approve that copy through the editor's trust command.

```fish
python3 tests/parity/native_queries.py $red --native-c $trusted_c --sha256 $expected_sha256
python3 tests/parity/helix_structure.py $red --native-c $trusted_c --sha256 $expected_sha256
```

The C cases check edits and undo with the actual parser. Registering the same
parser under other IDs tests inherited queries and fallback behavior. Only the
Helix driver can run without a supplied parser. It then skips the native cases.

The [argument comparison](language_commands.py) checks exit status, the two output
streams, and the grammar approval file in temporary homes. Help and usage keep
the standalone binary name. The [indentation cases](indent_commands.py) also
check error locations, input bytes and indentation controlled by query predicates.
They replay the bundled fixtures, JSONC variants and 19 Rust examples with LF,
CRLF and bare CR. Each trial also requests an incorrect column to check the
diagnostic. A [separate test](../indentation.k1) edits the same Rust document
through twelve revisions, checks each decision and undoes all twelve edits. The [command tests](../filetype_test.py)
also check K1’s rejection of oversized fixtures. A [forced parse interruption](../indentation.k1)
checks that a timeout cannot certify the existing leading whitespace. An explicitly empty rule
file disables the inherited patterns in the indentation, [highlight](query_highlights.py)
and [text object](query_predicates.py) comparisons.
The [selection tests](tool_choices.py)
exercise invalid paths, workspace markers and same-size replacements using
inert data. The [setup workflows](language_tool_setup.py) use local fixtures for
profile changes, cancellation and persisted choices.

Run `python3 tests/parity/clipboard_report.py .cache/editor-update/target/release/red`
to compare clipboard routing, exact OSC 52 output, byte limits and exit status.
It captures stdout and stderr in separate private terminals or pipes. Automatic
routing only prints a report. Copy trials explicitly select OSC 52 or turn
copying off. Only the executable name in the invalid-file hint is normalized.
A captured write cannot confirm delivery to a desktop clipboard.

Run `python3 tests/parity/agent_check.py .cache/editor-update/target/release/red`
for the offline Agent checks. The command compares stdout, stderr, status
and every invocation of a local stand-in. It exercises normal and strict
reports with the two streams attached to independent terminals or pipes.
The fixture PATH excludes installed providers. No login is attempted.

```fish
python3 tools/cli_help.py .cache/editor-update/target/release/red --k1 bin/red-k1
python3 tests/parity/launch.py .cache/editor-update/target/release/red --editor-only
```

The first command checks 125 editor help invocations across 44 topics. It accounts for the executable name and the explicit native grammar trust policy. Historical standalone Husk pages stay outside this comparison. The second compares 86 editor launches, including exit status, both streams, ejected assets and process-editor output. Each launch uses a disposable home and workspace. It parses effective TOML as data, and accounts for the different executable names, versions, paths and shell function names. It does not contact providers or run an updater.

Use `--strict` to see the original shell scripts after executable name normalization. The ordinary run checks the exact approval wording and the Zsh fix that lets commands and filenames share the first argument. The [catalog tests](../catalog_test.py) inspect actual Bash, Fish and Zsh completions when the shells are installed. The Zsh test reads the input buffer in a temporary terminal and clears it without executing any suggestion.

## Check settings and recovery

```fish
python3 tools/actions.py .cache/editor-update --check
python3 tools/settings.py .cache/editor-update/target/release/red --check
python3 tests/parity/settings.py .cache/editor-update/target/release/red
python3 tests/parity/settings.py .cache/editor-update/target/release/red --group catalog
python3 tests/parity/settings.py .cache/editor-update/target/release/red --group themes
```

- The parser accepts 237 unit actions and one alias from the 396 public actions in the pinned enum. The other 51 enum variants are internal. This checks spelling and deserialization. Dispatch needs separate coverage.
- The main comparison exercises 390 launches with strict overrides, user-file recovery, disabled plugins, missing tools, invalid themes and language definitions. It checks both output streams and exit status.
- The catalog compares all 158 shipped settings from a user file and from `-c`, with both `--check-config` and `--print-config`. The theme comparison reads the resolved JSON of all 134 bundled themes.
- Red serializes hash-map keys in a different order between invocations. Compare the actual TOML and JSON values and the stable precedence comments. A theme error still leaves the effective TOML on stdout.

## Compare Agent prompts and conversations

Run these tests with tmux installed. The commands start the regular terminal editors with separate homes, private sockets and a disposable project. A local executable stands in for Codex. Consent applies only to that temporary directory.

```fish
python3 tests/parity/agent_prompt.py .cache/editor-update/target/release/red
python3 tests/parity/conversation.py .cache/editor-update/target/release/red
python3 tests/parity/agent_policy.py .cache/editor-update/target/release/red
python3 tests/parity/agent_native.py .cache/editor-update/target/release/red
python3 tests/parity/agent_activity.py .cache/editor-update/target/release/red
python3 tests/parity/agent_tool_activity.py .cache/editor-update/target/release/red
python3 tests/parity/agent_follow.py .cache/editor-update/target/release/red
python3 tests/parity/agent_changes.py .cache/editor-update/target/release/red
python3 tests/parity/agent_history.py .cache/editor-update/target/release/red
python3 tests/parity/agent_models.py .cache/editor-update/target/release/red
python3 tests/parity/agent_lifecycle.py .cache/editor-update/target/release/red
python3 tests/parity/agent_sessions.py .cache/editor-update/target/release/red
python3 tests/parity/vim_agent_keys.py .cache/editor-update/target/release/red
python3 tests/parity/session_themes.py .cache/editor-update/target/release/red
python3 tools/agent_tools.py .cache/editor-update --check
python3 tests/parity/agent_tools.py .cache/editor-update/target/release/red
python3 tests/parity/annotations.py .cache/editor-update/target/release/red
python3 tests/parity/agent_writes.py .cache/editor-update/target/release/red
python3 tests/parity/agent_language.py .cache/editor-update/target/release/red
python3 tests/parity/agent_providers.py .cache/editor-update/target/release/red
env PYTHONPATH=tests python3 -m unittest agent_prompt_test conversation_test agent_activity_test agent_tool_activity_test agent_follow_test agent_native_test agent_tools_test agent_writes_test agent_plugins_test agent_language_test
```

[Draft comparisons](agent_prompt.py) check modal editing, soft wraps, Unicode, help and the cursor. [Conversation comparisons](conversation.py) check the visible grid, caret and both `turn/start` payloads, including the context received by the fixture. They normalize the project path and spinner time. The decline case checks that no turn started. [Model selection](agent_models.py) uses a two-page catalog with hidden and duplicate entries. It compares the settings requests before and during a conversation and verifies that changing models never interrupts the running response. [Additional process tests](../conversation_test.py) exercise stale events, queued input, retry, cancellation, plugin ownership and files excluded after submission. These checks cover neither a live account nor the full tool protocol.

[Startup comparisons](agent_policy.py) compare the executable arguments, a test environment variable, the entire `thread/start` request and the final screen. They cover both execution modes, exact MCP server grants, current and legacy hook requirements, and a required extension with no grant. No real provider or server runs. The blocked case must start neither a thread nor a turn.

[Native approvals](agent_native.py) compare request IDs, decisions, full text grids, cursors and the colors of the approval dialog, including after scrolling and changing the selection. Only spinner frames and elapsed time are normalized. The fixture impersonates the provider without executing the command or applying the patch. [Process tests](../agent_native_test.py) also cover pasted keys, queued decisions and trust revoked before acceptance. [Lifetime tests](../agent-native.k1) release packet scratch before checking the question and command output.

[Activity comparisons](agent_activity.py) expand and collapse a turn by keyboard, click and command. They check the visible grid and cursor, compare prompt colors and highlighting in both themes, and follow command output into the inspector across selection and layout changes. The style check covers the conversation pane and skips its running time. [K1 lifetime tests](../agent-activity.k1) replace models, remove action targets and release the inspector without losing the draft.

[Tool activity](agent_tool_activity.py) compares the 20 advertised tools in both modes at two terminal sizes. It inspects compact paths and full titles, successful reads, refusals, failures, durations, rename outcomes, undo boundaries and saved or unsaved labels. The fixture emits notifications without making editor calls. It checks the files stayed unchanged and excludes successful read contents from the transcript.

[Follow trials](agent_follow.py) write disposable files, jump between changed ranges and inspect the preview while the original document remains active. They compare the grid, cursor, nonblank preview colors, saved bytes, tool replies and the submitted prompts, including the file and cursor in the context. The trials use reduced motion. [Lifetime tests](../agent-follow.k1) advance the animation clock directly, replace the latest file, reject stale targets and check the original viewport and jump list.

[Change navigation](agent_changes.py) opens the review picker by click and by command. It filters a path and a line number, opens different edits, and checks the viewport, cursor and editor after undo and redo. The disk and tool checks use the Follow fixture.

[History trials](agent_history.py) compare visible cells and the caret through filtering, detail navigation, layout changes, conflict detection, and undo. After a resize, tmux can include cells beyond the current width. The test uses the reported width on each side and checks the expanded grid again. Two checkpoints separately validate the corrected preview after an empty filter. [Process tests](../plugin_test.py) check that filter text cannot trigger Revert and that the highlighted edit, its preview, the buffer after reverting and the result of undo agree.

[Workspace shortcuts](../workspace-rows.k1) verify that an action chosen in an old menu cannot act on a replaced model. The history trials also open **?** and **F1**, search by action, run Revert, resize the file pane, change wrapping, and exercise pointer selection and dragging.

Run `python3 tests/parity/agent_selection.py path/to/red` with the local provider fixture. Each trial checks that opening the prompt sends no turn. After Enter it checks the submitted excerpt and the `get_editor_state` reply, then the selection, saved edit and undo. The block fixtures also check the displayed cells at tab and wide character boundaries. Use `--strict` to compare the raw excerpts. [Sample comments](sample_comments.py) test all four Visual clear operations by saving the next single-character edit and undoing it.

[Agent shortcuts](vim_agent_keys.py) send a Vim shortcut and `dd` in one terminal
write. Check the draft or filter, the stand-in's recorded turns and the first edit
after closing the panel. The disabled cases test the warning and its dismissal
separately. Pass `--strict` to show those differences. The [session theme
test](session_themes.py) uses a local history. It checks the complete styled
grid when opening the list, changing the selection, previewing the last exchange
and returning to panel navigation.

[Pane lifecycle tests](agent_lifecycle.py) compare Clear, Close, New, queued messages and mouse edits. [Session browser tests](agent_sessions.py) compare query and preview requests, scope changes, keyboard and mouse selection, resizing and text carried over to a fresh thread. [K1 lifetime tests](../agent-sessions.k1) cover scratch resets, separate draft ownership and omission of tool calls from history transfers.

Run `python3 tests/parity/agent_tools.py .cache/editor-update/target/release/red plugin_commands --timings` for the 17-call plugin workflow. The local provider clocks the interval from receiving `turn/start` until sending `turn/completed`. The timer excludes startup and rendering. Each run still checks the reply data and the final screen.

[Editor tool comparisons](agent_tools.py) verify the advertised schemas, reply envelopes, source bytes, selection ranges, window identities and final screens. They check each generated annotation link and reference before substituting comparable names for fresh UUIDs. [Comment workflows](annotations.py) replay keys through the same terminal and fixture, compare the screen and cursor after each step and verify that the file on disk stayed unchanged. The filtered workspace case distinguishes recursive discovery from explicitly named reads. A child whitelist can allow a direct read even when the search walk prunes its directory. The [lifetime checks](../annotations.k1) exercise repeated dismissal, overlap order, private context, undo and redo.

[Write comparisons](agent_writes.py) use the local fixture to change temporary files. The `wrong-page`, `same-page` and `checked` cases exercise the `old_text` precondition, single-transaction undo, zero-based UTF-16 positions in a one-based page, non-LF display breaks and a quoted 400-scalar mismatch report. They compare saved bytes and permissions, rejection reasons, edit receipts, the approval dialog and the buffers after undo and redo. The comparison normalizes the temporary root, spinner and elapsed time. It waits for the file watcher in the external-change case. [Process tests](../agent_writes_test.py) also change the file immediately before accepting, to exercise the save-time check. [K1 tests](../agent-writes.k1) inspect the transaction’s origin, hidden buffers, scalar boundaries and the lifetime of answers.

[Lua tool fixtures](../agent_plugins_test.py) check API lookups, examples and an isolated package with real tests. The comparison preserves source names, revisions, line numbers and Lua traceback frames. It accounts for each worker’s temporary directory and the executable name in bundled guides (`red` or `red-k1`). The unsaved overlay check compares disk bytes before and after the request. The granted-command case changes the plugin on disk after loading and verifies that the existing commands retain their original behavior. It tests argument checks, denied effects, symbol ancestry and exact generation IDs.

[Multiple server checks](agent_providers.py) use two local recorders and the local Agent fixture. Compare the chosen server for each operation, diagnostic order and duplicates, both document streams and per-file undo. The cases include an unavailable first server, split capabilities and two servers that both decline a rename. Wait for both automatic diagnostic pulls after a two-file edit. Rust can send those two requests in either order. Use `--strict` to require their exact order.

[Language-server checks](agent_language.py) start separate Agent and language-server fixtures. They require an observed `didOpen`, check pull counts, compare full replies and final grids, and bound each receipt timestamp by the time of the trial. Cases include paging a changed generation, private related locations, hidden buffers, combined push and pull, edits, undo, redo and a server that never publishes. The offline case verifies that a status request does not start a server. Rename trials compare the ordered document notifications, preview diffs, affected files and unsaved results. Generated plan IDs must be distinct version 4 UUIDs and the fixture must send back the correct one. The test tracks each ID within its trial and normalizes the elapsed-time label. The [process checks](../agent_language_test.py) undo both files independently. [Sanitizer coverage](../agent-language.k1) encodes the reply after releasing the preview.

Use the [schema extractor](../../tools/agent_tools.py) with `--check` to verify the bundled catalog and the provider instructions for both conversation modes and Git drafts against the pinned checkout. It runs a local fixture with a disposable home. Only tools with a registered K1 handler appear in a conversation.

## Compare Flare with a local provider

Use a separate local clone containing `f55a71a0`. The
[Flare comparison script](prepare_flare_reference.py) keeps the guide,
its UI and editor integration byte-identical to that revision. It builds
a **text-only comparison** for use outside tmux. It disables terminal
graphics detection and fails on an attempt to draw a Mermaid diagram.
It uses the packages locked at `80d78e10`, including Vimlet 0.2.1. The
manifest enables the termios API in nix and names shlex and libm as direct
dependencies. Their versions and checksums stay unchanged.

```fish
python3 tests/parity/prepare_flare_reference.py /path/to/red .cache/flare-ref
cargo build --locked --offline --release -p red --bin red --manifest-path .cache/flare-ref/Cargo.toml
```

Check the tree ID `bd98d1b5eaf9c8395e8f1b21072d5ac7605effe1`. Do not
distribute the binary, use it to check unrelated features or substitute
it for the complete pinned host. Keep all provider calls inside temporary
profiles with local test programs. The upstream tests that require
embedded terminal windows are outside this build.

## Exercise the offline Copilot server

Run `python3 tests/parity/copilot.py .cache/reference/target/release/red`. The [local fixture](../copilot_fixture.py) is the only provider in both sessions. The script compares saved settings, cancelled sign-in, device authorization and sign-out. It checks the actual source bytes, UTF-16 position, telemetry settings, displayed completion and acceptance message. The [local tests](../copilot_test.py) exercise malformed suggestions, blocked files, remapped keys and late responses. Live service behavior requires a separate authorized check.

Give each sign-in step time to accept a new press. The terminal tests also
hold back the first screen and resize the dialog. They check the settings
file and the server’s recorded requests before and after a deliberate choice.

Run [copilot_account.py](copilot_account.py) with the same reference to
compare device-code retry, manual copy and dismissal. Each private terminal
receives fake credentials from a local process. Check all three requests,
the moving progress indicator, the unchanged file and each clipboard packet.
The `off` and `small` cases expect zero packets. The `terminal` case expects
four. These checks cover the terminal byte stream. A real clipboard and a
GitHub account are outside their scope.

Run [copilot_commands.py](copilot_commands.py) with the same reference to
check which keys and commands can open a document at the local provider.
[The preview comparison](copilot_preview.py) checks the source before,
during and after a suggestion. It deletes the character under the cursor,
saves and undoes, then compares the file bytes. Add `--themes` to exercise
one preview under each bundled theme.

Run [copilot_menu.py](copilot_menu.py) with the reference terminal to check
the default interaction with local word completions. The `held` case lets
the provider reply behind a visible menu. It waits for a second protocol
exchange before checking that the provider has received no display notice.
Closing the menu must reveal the same proposal and send one notice.

With the same local provider, run [copilot_selection.py](copilot_selection.py)
and [copilot_server.py](copilot_server.py) against the reference terminal.
These opt into coordinated completion. Check each selection and its UTF-16
range, provider display and acceptance notifications, every saved edit and
each undo through restoration. The Helix comparison checks the extra
visible suffix independently. The server comparison keeps a choice that
may need imports local. Add `--strict` to expose either difference. The
[process tests](../copilot_test.py) also check a late reply after cancellation
and ensure browsing words from two other files sends neither candidate.

## Compare a fresh installation

Run `python3 tests/parity/welcome_panel.py .cache/editor-update/target/release/red` against the 0.17.0 editor or the current comparison build. The [Welcome checks](welcome_panel.py) replay key and mouse choices, help, small windows and paging through the installed notes. They verify both version strings and account for the extra digit in the Rust title before comparing styled cells. Add `select --themes` to check both selected cards and the return to editing under every bundled theme.

The [local resize check](../first_run_test.py) keeps Welcome in charge of input when its choices no longer fit. It tests three sizes, restores the selection, and checks the first actual file edit, undo and saved bytes.

Run `python3 tests/parity/welcome.py .cache/reference/target/release/red` to open both session owners with fresh homes. The same v5 client exercises each owner, checks that the starter file is byte-identical, protects an existing config and compares all nine snapshots of quick-tour progress. It also checks that the source file remains unchanged.

Add `--guided` to compare 22 checkpoints in the seven-lesson track. On Red `705bf1bd`, `u` restores the practice text at lesson 1, phase 3. Esc closes the theme browser at lesson 7, phase 1. The script checks the saved state at both points, then issues `:tutorial next` in both editors and checks the resulting state. The [first-run tests](../first_run_test.py) also exercise a direct `Undo` binding and K1’s opt-in `tutorial_auto_advance` setting.

Run `python3 tests/parity/learn.py .cache/reference/target/release/red` to compare the four Essentials lessons. All 31 checkpoints include the set of completed lesson IDs and the bytes of any disposable practice note. Both editors must remove the temporary workspace when leaving the last lesson. [Local tests](../learn_test.py) also cover external changes, symlinks, restart, resize and restoration of unsaved split windows.

## Check command-line editing

Run `python3 tests/parity/startup_commands.py /path/to/red` to submit a Lua command at the first visible editor frame and after registration. The [comparison](startup_commands.py) checks command history, typed arguments, consecutive calls, invalid input, the stored result and file bytes in Vim and Helix. The [worker tests](../plugin-requests.k1) hold the registration response while the user cancels or changes the prompt. They also change the target and replace the worker before the response arrives.

Run `python3 tests/parity/window_preferences.py .cache/editor-update/target/release/red` with the December 24 editor to compare [two windows sharing preferences](window_preferences.py). Each window runs in its own temporary workspace. The checks cover commands, searches, Find Files, window-local recall, the 100-entry limit, a delayed writer, an intervening update and quitting with a pending write. With two simultaneous writers, either new entry can reach disk first. The earlier entries must stay in order. The damaged-file case checks the original truncated bytes in K1. `--strict` also fails for a different write order or a different damaged file outcome. [K1 process tests](../preferences_test.py) also hold the lock across mixed commands, check the picker during contention and reject unsafe locks and symlinks.

`python3 tests/parity/prompts.py .cache/reference/target/release/red` compares 101 live drafts and the saved command and search history through the v5 client. It includes caret movement, prefix recall, forward and reverse Tab, file paths, nested `bufdo` commands and multiline paste. [Prompt tests](../prompt_test.py) also exercise Unicode suffixes, a fresh process and quoted Helix split arguments.

Run `python3 tests/parity/release_notes.py .cache/reference/target/release/red` to compare panel sizing, tabs, scrolling, F1, keyboard and mouse navigation. Each editor uses its own version and release text. The test checks the panel height and every displayed range against the length of that editor’s notes. Page Down and Ctrl-D advance one visible page or stop at the end. [The local fixtures](../release_notes_test.py) intercept both network and browser commands and check timeout, cancellation and published metadata.

Run `python3 tests/parity/positions.py .cache/reference/target/release/red` to compare status positions, physical cursor cells and mouse targets across variable tabs, wide glyphs, combining marks and emoji. It covers wrapped indentation, counted horizontal motions and the Normal-mode `z` commands.

Run `python3 tests/parity/clang_completion.py .cache/reference/target/release/red` with an installed clangd to compare C field completion and calls with two arguments. The trial checks the active parameter, diagnostics, undo, redo and exact bytes written to a second file. Add `--sync` to exercise clangd in single-threaded mode.

Run `python3 tests/parity/diagnostics.py .cache/reference/target/release/red` to compare the signs, inline text, colors, italic styling, truncation and status counts for controlled server messages. The [live clangd workflow](../../docs/testing.md#check-live-language-servers) exercises diagnostic updates while completing a C field.

The redraw case sends `ClearDiagnostics` for the current file and a different URI.
It checks that the reports stay visible. At 46 columns a diagnostic starts
outside the pane. That step compares K1 with an ordinary Rust refresh because
clearing the clipped row can end the reference process.

## Compare Insert-mode completion

```fish
python3 tests/parity/completion.py .cache/reference/target/release/red
python3 tests/parity/completion_server.py .cache/reference/target/release/red
python3 tests/parity/vim_multi_completion.py .cache/editor-update/target/release/red
python3 tests/parity/vim_snippets.py .cache/editor-update/target/release/red
python3 tests/parity/snippet_menu.py .cache/editor-update/target/release/red
python3 tests/parity/completion_resolve.py .cache/editor-update/target/release/red
```

The [word cases](completion.py) compare each terminal grid, menu colors, bold matches, selection, caret, undo and redo. The [local server](completion_server.py) waits for an explicit release before it answers. The test compares the visible choices before and after the reply, UTF-16 request positions, trigger characters, saved bytes and undo. Cases cover typing during a request, retaining a manually selected word and dismissing a pending update.

Run [completion_motion.py](completion_motion.py) against the reference terminal
to move inside Insert with a word menu open. The driver compares menu placement
and selection, saves after acceptance and saves each step back to the original
file. For eight unsafe range extensions it also cancels in a separate reference
session and checks that K1 keeps the same text and cursor. It checks one blocked
arrow by replaying the edit without that key. Use `--strict` for the raw results.

[Multi-cursor completion](vim_multi_completion.py) checks the list as two insertions move the primary cursor. It verifies where the next key lands after dismissal, a fresh completion or a stale result. It saves after each undo and redo.

[Snippet tests](vim_snippets.py) check the active field, cursor, file and local server copy through three undo steps, redo and a second undo. The driver records both editors' original results. For linked fields it also runs Rust with each expected mirror value written literally. For replaced nested fields it uses the same initial text without a child stop. After a modified Tab it checks the replacement against a run without the indentation. For a field next to the final stop, a control puts the typed separator literally in the snippet, outside the argument. Use `--strict` for direct comparisons only.

[Completion inside a snippet](snippet_menu.py) checks Tab and Shift-Tab while filling a call. A visible choice should win on Tab. Once a filter has no matches, the field owns navigation again. A local server also returns a second completion with an import above the call. The driver checks the shifted arguments and every undo step in the buffer, the server copy and the saved file.

Run `python3 tests/parity/completion_commands.py $red` to check the
[command and edit sequence](completion_commands.py) at acceptance, save
and undo. The [local recorder](../completion_command_fixture.py) records
the request, arguments, document and version. It never runs the command.
Two-server cases check that both receive the edit and only the provider
of the selected item can receive a command. For an inconsistent reply,
verify the original result separately and compare K1 with a session
that retained the selected text. Run with `--strict` for the raw command,
screen and file differences. The [LSP completion rules](https://github.com/microsoft/language-server-protocol/blob/gh-pages/_specifications/lsp/3.17/language/completion.md)
describe which fields a server may supply when resolving an item. K1
requests deferred imports and commands and keeps the original primary edit.

[Deferred completion](completion_resolve.py) holds replies from a [local language server](../resolve_lsp_fixture.py) while Vim or Helix accepts a candidate, filters it or continues typing. The driver compares the editor grids, writes, undo, open document and requests. In the two-server cases it checks that the server without completion support receives document updates and no completion requests. Use `--strict` to include the original empty-label and mismatched item ID outcomes. The default also checks a separate response with the expected text or import and counts any extra K1 requests. With two equally named candidates, verify that the request keeps the selected ID. Check both the matching reply and an import returned for the other ID.

For an installed Rust toolchain with rust-analyzer and the Rust sources, run the following from the checkout. The [driver](rust_import.py) creates a temporary crate with no dependencies and keeps Cargo offline. It waits for the original missing-name diagnostic, then compares the popup, imported symbol and undo history before saving. Two further redo and undo cycles check exact file contents.

```fish
python3 tests/parity/rust_import.py .cache/editor-update/target/release/red --rust-analyzer (rustup which rust-analyzer)
python3 tests/parity/rust_import.py .cache/editor-update/target/release/red --rust-analyzer (rustup which rust-analyzer) --hover
```

## Compare themes and appearance

```fish
python3 tests/parity/lua_theme.py .cache/reference/target/release/red
python3 tests/parity/lua_theme.py .cache/reference/target/release/red --themes
python3 tests/parity/theme_picker.py .cache/editor-update/target/release/red
python3 tests/parity/theme_picker.py .cache/editor-update/target/release/red --themes
python3 tests/parity/theme_canvas.py .cache/editor-update/target/release/red
python3 tests/parity/settings.py .cache/editor-update/target/release/red --group themes
```

[Custom themes](theme_canvas.py) compare every cell and cursor as Vim and
Helix move into a comment, select text and leave the selection. Cases cover
missing workbench colors, translucent layers and scope rules. The picker
also cancels and accepts live previews and checks the saved choice at
each step.

[The Lua comparison](lua_theme.py) checks style fallbacks, inherited scopes, transparency, previews, persistent changes and the order of user, runtime and embedded assets. [The picker comparison](theme_picker.py) checks the grid and saved preferences after each input, including keyboard help, resizing, mouse actions, invalid themes and restored preferences. The `--themes` sweeps run separately with each bundled theme active. Compare the [printed settings](settings.py) too, since printed layers and runtime lookup have different precedence requirements.

## Compare plugin navigation and language actions

Run `python3 tests/parity/plugin_status.py .cache/reference/target/release/red` to check `:plugin-status`, including file and command-line settings, filters, history, selected messages, icons and resizing in both editing models. An active bundled command is registered with the editor and can start its worker when invoked. The disabled rows are the paths removed by the last configuration layer. Earlier removals still prevent activation.

Run `python3 tests/parity/file_events.py .cache/reference/target/release/red` for edit, external change, reload, save, split, focus and resize callbacks. Compare both the named action and its enclosing command, including the window list, directory headers and viewport size. The driver captures both the screen before requesting the events and the screen after reading them. It compares the ordered payloads, exact saves, and the cursor after an external rewrite, undo and redo. The [busy-worker test](../plugin-changes.k1) holds the worker busy across 512 edits and checks the position at each revision after scratch resets.

Run `python3 tests/parity/plugin_watches.py .cache/reference/target/release/red` for shared picker, confirmation, input and watch IDs. The two editors use private directories and matching modification times for recursive listings. Closing and reusing an ID must never revive the old handler. A separate check confirms offline subscription rejection.

Run `python3 tests/parity/plugin_streams.py .cache/reference/target/release/red` to compare explicitly granted local helpers. The plugin validates each process ID against its own stream before replacing that random UUID in the recorded event. The driver checks line and raw output, nonzero and cancelled exits, two stop requests, and a 300-line burst. The offline fixture uses a mock process.

Use a reference containing the configuration changes from [#589](https://github.com/codersauce/red/pull/589)
for partial plugin settings. The [settings driver](settings.py) checks valid
siblings, custom fields, type errors, nested tables and CLI overrides.
It verifies four inline diagnostic positions separately. K1 points to
the invalid key even when the same text appears in a value or comment.
Use `--strict` to compare every location directly. A full configuration
dump also needs the `copy_on_select` setting from [#578](https://github.com/codersauce/red/pull/578).

Run `python3 tests/parity/plugin_config.py path/to/red` to compare named reads, full settings and `red.configure` callbacks with synthetic permissions. The driver checks each executable and log path before comparing the remaining fields and styled grids. It checks the launch file count after opening files, tests both ways to resume a workspace and exercises the offline fixture. The bundled symbol picker runs its config callback at startup, including when the plugin settings omit its entry.

Run `python3 tests/parity/plugin_requests.py .cache/reference/target/release/red` for public request IDs across plugins. The driver compares immediate calls, callback handles, cancellation, activation hooks, delayed directory reads and reloads. A local language server holds a reference request until the test replaces the plugin, submits a broken replacement or keeps the original worker. The test checks the next request and the stored results after both server replies.

Run `python3 tests/parity/plugin_exit.py .cache/reference/target/release/red` to compare final Lua storage in isolated terminal editors and stopped sessions. The driver checks each snapshot timestamp against that run’s wall clock and compares the remaining fields. The `attached-wq` case uses each editor’s own client and owner. It checks the saved bytes, clean buffer state and shutdown hook, and requires K1 to return success after confirmed shutdown. [Rust #551](https://github.com/codersauce/red/issues/551) tracks the client’s broken pipe. The [session test](../session_test.py) also closes a connection after a save notice without a final acknowledgment. That must fail. [The protocol test](../plugin-exit.k1) records shutdown calls and checks the stored result after a failing hook.

Run `python3 tests/parity/plugin_reload.py .cache/reference/target/release/red` to change configured Lua scripts and their imports in two private workspaces. Check activation, export, import, teardown, command state, timers, file creation and picker callbacks after success and rejection. The [lifetime tests](../plugin-reload.k1) check saves and cursor changes that arrive during activation.

Run `python3 tests/parity/plugin_manifests.py .cache/reference/target/release/red` for TOML ownership, adjacent JSON, rejected reloads, recovery and activation on the first command or event. Compare the palette and Tab completion before and after activation. [Metadata ownership](../plugin-metadata.k1) also covers replacing the declaration list and retaining strings across a scratch reset.

Run `python3 tests/parity/plugin_dependencies.py .cache/reference/target/release/red` to check a three-plugin chain in reverse registration order. The status panel and command results show which generations survived a failed edit, which dependents restarted, and whether an unrelated plugin still works. The driver also checks the exact scripts and package files after every step.

[Dependency version checks](../plugin-versions.k1) accept the output of the [offline SemVer probe](../../tools/semver-probe.rs). Use the `semver` 1.0.28 library from the locked Rust Red build with the same Rust toolchain. Check the corresponding `.d` file for the version when multiple builds are present.

```fish
set deps .cache/reference/target/release/deps
set matched (grep -l '/semver-1.0.28/src/lib.rs' $deps/semver-*.d | head -n 1)
set ref $deps/lib(path change-extension rlib (path basename $matched))
rustc --edition 2021 -L dependency=$deps --extern semver=$ref tools/semver-probe.rs -o .cache/semver-probe
.cache/semver-probe > .cache/semver.tsv
env RED_K1_SEMVER_CASES=$PWD/.cache/semver.tsv ./tools/k1 test . --sanitize -- test-plugin-versions
```

Run `python3 tests/parity/plugin_failures.py .cache/reference/target/release/red` to follow diagnostics from the status picker to the source. The wide preview exposes the host's Lua stack frames. The comparison reports these differences separately and checks the source frames and surrounding styled cells. Add `--strict` to fail on any difference, including host frames.

Run `python3 tests/parity/plugin_commands.py .cache/editor-update/target/release/red` to check default command names, Lua overrides, warnings, redraw and Escape. Red 0.17.0 reserves `:help` and `:h` for shortcut search. The optional short guide still uses `k1_help_commands = true`. The K1-only plugin loader and summary commands are enabled in their own tests with `k1_plugin_commands = true`. The lowercase `:plugins` catalog and `:plugin-status` remain available by default.

```fish
python3 tests/parity/lua_navigation.py .cache/editor-update/target/release/red
python3 tests/parity/lua_state.py .cache/reference/target/release/red
python3 tests/parity/lua_panels.py .cache/reference/target/release/red
python3 tests/parity/lua_buffers.py .cache/reference/target/release/red
python3 tests/parity/lua_picker.py .cache/editor-update/target/release/red
python3 tests/parity/lua_language.py .cache/reference/target/release/red
./tools/k1 test . --sanitize -- language-tool-tests
```

[Navigation](lua_navigation.py) loads a local Lua plugin in each session. It checks file and buffer selection, aliases, jumps, missing targets, the command-line names, picker history and the reported buffer records. [Language actions](lua_language.py) run a local server and compare method names, parameters, timing relative to input, and terminal cells. They cover push and pull reports, unchanged reports, cancelled requests, explicit refreshes, repeated requests, server-initiated refresh, saving and undo. [The runtime checks](../diagnostic-refresh.k1) hold requests across edits, a change of server and document closure.

[Session snapshots](lua_state.py) compare the live Lua response and the styled terminal grid. Each run checks the capture time against its own clock. The two editors use the same absolute paths. The cases include multiple views of a document, an unnamed draft between two files, a hidden viewport and a visible tree. Restore cases compare both the report and the subsequent `editor:state_restored` window identities. Edits made before and after capture must survive restoration, save and undo. They also cover earlier formats, missing or linked files, repeated restores, pane-only sessions and drafts without a path.

[The ownership tests](../plugin-state.k1) check that snapshots omit file contents and undo history, keep registry allocations bounded and reject invalid layouts before changing a window. [Process tests](../plugin_test.py) cover later input in the same document and an external link. As with other plugin locations, K1 limits unopened files to the workspace. A snapshot does not grant new file access.

[Panel snapshots](lua_panels.py) compare live visibility, stacking order, both sizes, selected IDs and transcript positions. The tests close, replace and repopulate panels, then inspect the pending restore event and terminal cells. The [package example](../panel.lua) also checks focus on a Markdown heading. [Lifetime tests](../plugin-panels.k1) reset scratch between receiving the snapshot and publishing the missing row. Unsent composer text stays with the worker that owns it.

Run `python3 tests/parity/lua_transcript.py .cache/reference/target/release/red` to compare streamed blocks, replacing and disabling buttons, pointer and key actions, hiding and restoring a panel, and copying answers into a local buffer. The 85 workflows check full terminal cells, owner events, text submitted after prompt undo or redo and panel snapshots. Clipboard integration stays disabled.

Run `python3 tests/parity/panel_selection.py .cache/editor-update/target/release/red` to select rendered panel text with the keyboard or mouse. Compare styled frames, paste into the file, verify the saved bytes and undo. The cases include a space at a wrap, a long token, a resize during selection, combining characters, streamed output and moving focus. Add `part --themes` for the single-selection theme sweep. [Lifetime tests](../transcript-selection.k1) replace the panel between mouse events and discard scratch memory before the next key.

Run `python3 tests/parity/command_entry.py path/to/red` for [command entry](command_entry.py) from source buffers, row and text panels, workspaces and drafts. Check the cursor and styled grid while opening and cancelling the command line. In each Visual mode, substitute across the selected rows, save, undo and save again.

Run `python3 tests/parity/composer_history.py path/to/red` to check [prompt history](composer_history.py) in a local plugin panel. Inspect the draft, caret and footer while browsing, editing a query and accepting or cancelling a result. The driver tests the final cursor by typing a marker and checking the actual callback. It checks a mouse click inside the query against a separate keyboard session. Add `--strict` to see the original click differences. Compare the `insert-alt`, `insert-shift` and `insert-j` cases with `joined-insert` to check the newline and the scope of undo. Use `click-wrap` for a cursor on a continuation row. [Agent search](agent_search.py) also checks recall and undo after two local turns, including the absence of further requests.

Run `python3 tests/parity/composer_search.py path/to/red` to compare searches in [docked and floating drafts](composer_search.py). The local Lua callback records the text only after an explicit submission. Mark the destination in Insert mode and check that the original file stays untouched. Compare all unrelated cells when K1 shows a pending search in the footer. For pasted terms and dot after a search delete, check the original callback text before repeating the test with a typed reference command. Use `--strict` for raw differences. [Agent search](agent_search.py) also checks each request to a local fixture and verifies that Enter during search makes no request.

Run `python3 tests/parity/panel_tables.py path/to/red` to check [tables in Markdown replies](panel_tables.py). Verify both sides of the width threshold, cell alignment, word wrapping, keyboard and pointer positions, search, selection, links, exact paste and undo. Where the reference loses empty cells or splits a field across rows, the driver checks two explicit byte strings. Only the paste and first save may differ, and the table itself must still match.

Run `python3 tests/parity/panel_literals.py path/to/red` for [code spaces and header-only tables](panel_literals.py). Each test first checks Red’s original paste. A separate reference run uses one visible marker per code space or two hard lines for the column names. Check every unrelated cell and cursor. Both scripts support `--strict` to include the original differences.

The `entity-` cases in [panel Markdown](panel_markdown.py) exercise named references, Unicode scalars, combining marks, wrapped text, links, literal code and escape sequences. Run `python3 tools/html_entities.py --check` to compare the embedded, sorted names with Python’s HTML5 table. Regenerate with `python3 tools/html_entities.py`. The installed editor does not need Python or a separate entity file.

Run `python3 tests/parity/panel_markdown.py path/to/red` for [Markdown selections in replies](panel_markdown.py). Compare fence labels, blank lines, quoting, indentation, tabs, clipped widths and unfinished blocks. Select the displayed text, paste into a disposable buffer, save, undo and save again. The test checks each editor against explicit bytes and compares the styled terminal frames. The `list-` cases cover numbering, nested items, tasks and quotation. For `tag-` cases compare the original next-link positions and a separate session with the same visible closing tag written using character references. Use `--strict` to include the original cursor and highlight differences.

Run `python3 tests/parity/panel_search.py path/to/red` to search sent prompts and answers in a local plugin. Compare counts, forward and backward repeats, cancellation, hard breaks, ordinary Markdown paragraphs, graphemes, styles, cursor, paste, save and undo. Search uses the displayed text. Plain log blocks, queued prompts and tool activity stay outside the results. For typed digits, check the original Rust outcome and use a second Rust session with bracketed paste to verify the intended text. Check a standalone combining mark against one visible dot in K1. Add `--strict` to see these differences. [Theme comparisons](panel_search_themes.py) cover the active query, first match and next match in every bundled theme.

Run `python3 tests/parity/panel_search_clicks.py path/to/red` to compare header and footer clicks during and after search. The test checks visible actions and records whether a covered action fired. Use `--strict` for the unadjusted outcomes. [Agent search](agent_search.py) uses a local provider, compares the visible terminal cells and cursor, preserves the draft and checks that only the two explicit prompts reached the provider.

Run `python3 tests/parity/panel_motion.py .cache/editor-update/target/release/red` for forward and backward character searches, repeats, counts, cancellation, paragraphs and Unicode. For the six digit cases, also run a second reference session with horizontal motions to select the intended range. Compare the cells from the target keystroke onward against this session. Keep the first reference's count and saved bytes under test. Use `number --strict` to see the raw differences.

Run `python3 tests/parity/annotation_focus.py .cache/editor-update/target/release/red` to check the [source cursor after a tool removes an annotation](annotation_focus.py). Use a local provider, read the editor state before and after dismissal, then delete, save, undo and save again. Run `above --strict` to require the same edited character on both sides.

Run `python3 tests/parity/panel_jumps.py .cache/editor-update/target/release/red` for [prompt navigation](panel_jumps.py). Compare each destination, its heading, the copied text and undo in short and long transcripts. Check queued prompts, counts beyond the available history, an unknown continuation and Escape.

Run `python3 tests/parity/panel_links.py .cache/editor-update/target/release/red` for [link navigation](panel_links.py). Check a wrapped label, source paths, counts, clicks, actual edits and undo. The two unavailable targets have explicit K1 warnings. Use `--strict` to expose that difference and `web --themes` to compare every bundled palette. The suite never activates a web link. [File checks](../panel_links_test.py) cover ambiguous suffixes and invalid UTF-8 byte columns in new and unsaved buffers.

Run `python3 tests/parity/panel_link_dispatch.py .cache/editor-update/target/release/red` on macOS or Linux for the [URL dispatch check](panel_link_dispatch.py). It gives the child a private executable path containing a local recorder and, when available, `tput`. Compare the exact arguments after Enter, Ctrl-click and double-click. This checks dispatch only. No browser starts.

Run `python3 tests/parity/panel_annotations.py .cache/editor-update/target/release/red` to follow [annotation links](panel_annotations.py) from a local provider. Validate the ID, URL and turn against the editor replies. Check the active file, a different file, resizing and expired links. One case independently restores the intended source position after dismissal. Use `expired --strict` to see its raw difference. The `jump` and `jump-light` cases in [Agent activity](agent_activity.py) check the styling and activation of action rows.

Use a reference containing [the panel copy change](https://github.com/codersauce/red/pull/578) for these checks. The older `80d78e10` build lacks `clipboard.copy_on_select` and the panel confirmation, so its default configuration and post-copy frames differ.

- Run `python3 tests/parity/panel_clipboard.py path/to/red` to compare explicit copies, clicks, repeated releases and clipboard settings. Add `--before-copy-on-select` with an older reference to exercise manual copying with automatic release disabled in K1.
- Run `python3 tests/parity/drag_copy.py path/to/red` for the [Agent and text panel checks](drag_copy.py). These use a local provider and an in-memory clipboard. Confirm the text sent on release, opt-out, timeout, visible failure and untouched draft. Add `--themes` to check the confirmation and error colors in all 134 bundled themes. Use `--refresh` with the separate copy-on-select reference to finish a local Agent turn before, during and after a drag. The check holds the turn at the last message, inserts its real summary, and compares automatic and explicit copies. Add `--strict` to report every differing write.

All 32 owner snapshots compare the unsent text and grapheme cursor along with the rest of the report. The [restore test](../panel_draft_test.py) checks that reopening an empty panel restores its saved prompt and that a newer edit wins. [Draft lifetime tests](../panel-drafts.k1) cover ownership, stale instances, malformed data and repeated restores. [Panel lifetime checks](../plugin-panels.k1) exercise repeated replacement and a rejected action update.

[Lua menus](lua_picker.py) compare styled cells and the sequence of queries, changed selections, actions and final callbacks. The `full-filter` case checks every prefix in a 4,096-key burst. The `last-row` and `rows-replaced` cases check the ID delivered to Lua after opening 52,000 choices or replacing a live list. Run the [worker lifetime tests](../plugin-dialog.k1) and [JSON tests](../plugin-json.k1) with `./tools/k1 test . --sanitize -- test-plugin-dialog test-plugin-json`.

[Temporary buffers](lua_buffers.py) compare the local submit and cancel commands, exact draft bytes, active document, window identities and syntax. The return from a Vim scratch buffer checks the two cursor cells separately for the [stale goal-column issue](https://github.com/codersauce/red/issues/535). The file must change from `second` to `seond` on `x`, then return to `second` after undo. Check staged diff lines, Git commit comments and ordinary files with [syntax comparisons](syntax_views.py).

The same driver opens read-only splits with either source or target focus. It compares replies, the active text, both windows, cursor positions and styled grids before and after edits, refresh and close. The [lifetime tests](../plugin-previews.k1) check reuse by two workers, the last visible split and 48 replacement cycles without growth in retained metadata.

## Compare plugin coordinates

```fish
./tools/k1 test . --sanitize -- test-plugin-coordinates
python3 tests/parity/lua_coordinates.py .cache/reference/target/release/red
python3 tools/widths.py /path/to/unicode-width-0.2.1 --check
```

Run `python3 tests/parity/lua_reads.py .cache/reference/target/release/red` for `ctx.buffers.text` and `ctx.editor.selection`. The driver compares saved plugin results, live callback values, and styled screens. It repeats the line ranges through `plugin try`. The line-range checks include standalone CR, VT, FF, NEL and Unicode line and paragraph separators. Ten Visual Block screens check corrected highlights against explicit display columns, both before and after the Lua callback. For hidden controls in the pinned Rust terminal, a second run with visible markers establishes the expected positions. The actual buffer data and live and offline replies still use the original input. Use `--strict` for a direct comparison.

[The Lua checks](lua_coordinates.py) compare callback and direct replies, the live cursor and every terminal cell. Character indices count Unicode scalars. The two conversion calls give control characters zero width. The active cursor counts graphemes and its display column uses the editing model and configured tab stops. Text width combines ligatures and joined emoji. The checks include CRLF, trailing and missing lines, variable tab stops, narrow and wide characters, and zero-width marks.

[The exporter](../../tools/widths.py) uses Rust only when regenerating or checking the [Unicode tables](../../document/width-data.k1). Point it at `unicode-width-0.2.1` alongside `unicode-width-0.1.12` in Cargo’s source cache. The latter supplies the scalar widths for `textwrap`. The exporter checks both table digests, enumerates each scalar across all reachable right-hand contexts, and merges identical transitions. The normal build reads K1 constants. The [width calculation](../../document/display-width.k1) walks the input without allocating a character array.

## Compare open buffers

```fish
./tools/k1 test . --sanitize -- test-buffer-picker
python3 tests/parity/buffer_picker.py .cache/editor-update/target/release/red
```

[The comparison](buffer_picker.py) checks Vim and Helix, recent visits and file order, alternate selection, unvisited files, live split cursors, dirty drafts, previews, shortcuts, plugin errors, startup with 502 files and the 500-result cap. It compares styled terminal cells, cursors, search history and exact saves around undo. The rapid-input cases deliver the shortcut and follow-up keys in one write. The [runtime checks](../buffer-picker.k1) also cover buffer identity when filtering Agent metadata and rejecting a late error from a retired picker.

## Detach and reconnect

Run `python3 tests/parity/detach.py .cache/editor-update/target/release/red`
to compare each editor with its own client. Start a default or named session,
reject a second client, edit without saving, disconnect and reconnect to the
same owner. Check the styled rows, cursor positions, undo, redo, saved bytes
and final endpoint removal. The error checks include pipes, separate terminals
and empty names. Only the executable in the reconnect hint is normalized.
The [session process tests](../session_test.py) check a resize during startup
and ensure an interactive launch requires both terminal streams.

Run `python3 tests/parity/session_updates.py .cache/editor-update/target/release/red`
to check session revisions, changed rows, styles, cursor state, paste assembly,
undo and saved bytes. The in-memory client also reassembles clipboard writes
at UTF-8 boundaries and verifies the 1 MiB limit. `--strict` shows the raw
notice difference when a copy is refused. The [wire test](../../docs/testing.md#check-both-session-clients)
uses a Rust client to check both fresh and stale revisions on reconnect.

## Exchange large sessions

Run `python3 tests/parity/ownership.py .cache/editor-update/target/release/red` against Red `ec516f8d` or later. A second editor can recover an older unsaved draft while the newest one is open. It must refuse an unrelated clean session. Check that the original editor can save, that each claim ends at shutdown and that a second detached owner cannot replace the token before PID publication.

Run `python3 tests/parity/detached_restart.py` for the [detached restart test](detached_restart.py). A private session checkpoints a dirty edit before the test interrupts its own child. Another process starts with the same name and writes two new generations. Check the first screen, open the old text with `--resume`, undo, redo and save under a different name. The initial file and the replacement owner's latest edit must survive.

Pass a Rust executable to repeat the check with both editors. Add `--expect-rotation` only for a Rust build predating [#577](https://github.com/codersauce/red/pull/577). In that case, verify the two recorded generations that replaced the earlier draft on the reference side. K1 still has to recover it.

Run `python3 tests/parity/session_cleanup.py .cache/editor-update/target/release/red` with Red `80d78e10` or later. It creates 32 folders per editor in disposable homes. It checks modification-time ordering, the 20-folder cutoff, unclaimed folders either side of 30 days, a held lock and its release, an incomplete write, broken data, a directory link and a detached session. [K1 tests](../session_cleanup_test.py) also check imported stores, inconsistent dirty flags, newer generations and file links.

When K1 imports from Rust, it holds an existing `editor.lock` without changing the Rust store. For snapshots without this file, K1 coordinates its own readers in the K1 state directory. Older Rust builds that do not take a lock cannot participate.

```fish
python3 tests/parity/large_session.py .cache/editor-update/target/release/red --buffers 502
python3 tests/parity/large_session.py .cache/editor-update/target/release/red --buffers 1024
```

[The session comparison](large_session.py) starts with a different editor in each direction. It edits the last of many files in a vertical split, resumes the other editor from the generated snapshot and tries undo, redo and undo again. It checks every buffer index, path, dirty flag, text and original file, the active split and cursor, and the standalone terminal text. The [K1 process test](../session_test.py) also covers named workspaces and removing a middle file before an ordinary reopen.

## Compare Find Files

```fish
./tools/k1 test . --sanitize -- test-file-picker
python3 tests/parity/find_files.py .cache/editor-update/target/release/red
python3 tests/parity/file_picker_filters.py .cache/editor-update/target/release/red
python3 tests/parity/file_picker_race.py .cache/editor-update/target/release/red
python3 tests/parity/file_picker_large.py .cache/editor-update/target/release/red --files 50001
python3 tests/parity/file_picker_refresh.py .cache/editor-update/target/release/red
```

At 119×28, the footer leaves room for 16 results per page. From the first result, 31 and 32 page advances must open `piece496.txt` and `piece512.txt`. The taller last-result case reaches `piece559.txt`.

[Find Files](find_files.py) compares styled screens, cursor placement, filter settings and search history. The two sessions use the same project path with their configuration outside the search root. Cases include Vim and Helix split keys, line suffixes, aliases, paging, saved names, ignore rules, help and preview toggles. [Checkout filters](file_picker_filters.py) checks both pickers across directories and a linked worktree. It compares exact grids when the search has at most one result. For multi-file content searches, Rust's parallel walk can deliver several different orders. Check every matching path and detail, then verify that the first selected row, preview, saved file and undo agree within each run. Report row order differences separately.

[Fast Enter](file_picker_race.py) sends the final filter characters and Enter together. Either editor can still be waiting for the current results. The driver records any second Enter separately and requires the same final file, grid and history. [Large projects](file_picker_large.py) creates the requested number of temporary files plus an initial file and a target, then adds a new file for refresh. It checks the completed list, query, jump to line 3, cached reopening, refresh and new match. Its times measure one pass to terminal output and include polling. They exclude display latency.

[Refresh cancellation](file_picker_refresh.py) moves a prepared tree into the project in one operation. It filters the previous list while the new scan runs, sends Escape, reopens and jumps to a newly discovered file. It reports whether the second open was still refreshing or had already caught up. The in-flight check needs a tree large enough to overlap input and discovery. The [runtime tests](../file-picker.k1) also stage a late reply, a partial replacement and cancellation in a fixed order.

## Compare command discovery

**Check the active icon setting first.** The pinned Rust terminal rejects
`[picker.icons]` at the parent table even though it ships both fields.
Use a comparator with the configuration fix from [#589](https://github.com/codersauce/red/pull/589)
for icon overrides. Run `--check-config` and check the effective values in
`--print-config`. The [CLI tests](../cli_test.py) check both settings.
The [command palette](command_views.py) covers each style with color on and off.
The [package pages](package_pages.py) verify settings before installing their
inert grammar fixture, which can generate an unrelated diagnostic.

Commands, code actions and Lua menus use the same [glyph table](../../screen/picker-glyphs.k1). Run `python3 tools/picker_icons.py .cache/editor-update --check` to compare all three icon styles with the Rust source. Run the same command without `--check` to regenerate the table after reviewing an upstream change. The `git-icons`, `git-icons-light` and `status-icons` cases in [lua_picker.py](lua_picker.py) check selected and unselected colors, labels and callbacks.

```fish
python3 tools/palette.py .cache/editor-update --check
./tools/k1 test . -- palette-tests
python3 tests/parity/discovery.py .cache/editor-update/target/release/red
python3 tests/parity/command_views.py .cache/editor-update/target/release/red
python3 tests/parity/command_views.py .cache/editor-update/target/release/red --themes
python3 tests/parity/search_views.py .cache/reference/target/release/red
```

The export uses a temporary archive of the pinned Red commit. It appends a test-only module in that copy to call the private registry and filter. Build the reference with its lockfile first so Cargo can run the test offline. The normal K1 build only reads the generated metadata. The expected scores and shortcut rows belong to the tests.

[Registry checks](../palette.k1) compare the ordered Vim palette with all bundled plugins, effective bindings, and 44 queries against all 147 rows. This covers 262 default shortcuts and 6,468 match or no-match decisions. The Helix-only command brings the built-in catalog to 112. [The session test](discovery.py) compares 17 visible search results, picker history and keyboard shortcut search. [Full grid comparisons](command_views.py) check styled cells and cursors for both input positions, filtered and empty lists, paging, splits, small terminals, search and keyboard help. [Language tool checks](language_tool_setup.py) open both language commands, compare their setup prompts and lists with mapped actions, and check that cancellation leaves the server disabled. Vim uses the configured bindings and Helix lists its native commands. The theme run checks the entire screen with the filtered command palette open and after Escape, including line numbers and the restored block cursor. Catalog coverage does not prove every action's behavior.

Run `python3 tests/parity/search_history.py path/to/red` to compare recall, prefix edits, paste, Ctrl-G, Ctrl-T, commit, cancellation and the exact file after an edit and undo. When Red leaves a manually selected match on Enter, compare every earlier frame directly, then check the accepted target and files with a separate Red session using ordinary repeats or a counted operator. The [event driver](search_events.py) checks the matching cursor notification. Pass `--strict` to either driver for the raw differences.

Run `python3 tests/parity/search_frames.py path/to/red` to compare the first frame with the sequence number of each key. The fixture runs with the bundled listener, a disabled listener and a user replacement. It checks the original search after selecting multiple occurrences, both saved files and the next edit. For a counted repeat after attaching, check the final highlight against individual presses of `n` or `N`. For command feedback that disappears during a clear, compare only the message row against the same command with the listener disabled. Use `--strict` to require all original frames. [The listener tests](search_events.py) also check the order of notifications when replacing a character, waiting for a target, changing modes and typing `:noh` twice.

[Search comparisons](search_views.py) read the actual background color of each matching character in the terminal, including the block caret. They exercise both Red themes, wrapped lines, multiline matches, Markdown, both clear commands, repeated searches and the bundled `cool_search` plugin with and without activation. The rapid typing case disables ordinary completion so that the next line stays visible.

Run `python3 tests/parity/inspection.py .cache/reference/target/release/red` to compare macro parsing and rejection, the resulting undo record, unified diff and safe default. [The editor tests](../inspection_test.py) also exercise branch and register restoration, file replacement, deletion, recreation, overwrite, truncation and cancellation.

Run `python3 tests/parity/debug_reports.py .cache/editor-update/target/release/red` to compare five commands and their F6 mappings against private logs. Check the existing log prefix, screen, cursor, jump coordinates, edit, undo and file bytes. A local recorder compares each client’s capabilities to its actual initialization request. The [report tests](debug_reports.py) also exercise UTF-16 positions before an edit, after adding an emoji and after undo. Compare the recorded timer counts with the Lua callback and explicit cancellation. Use `--strict` to require identical counts.

Run `python3 tests/parity/messages.py .cache/editor-update/target/release/red` for `:messages`, `:jobs`, dismissal, details, shortcuts and mouse input. The local plugin publishes repeatable issues. The driver checks each displayed timestamp against the run interval and masks its digits. It also normalizes the first spinner cell on a running job. Three copy and paste cases verify the bytes saved to fresh files with system clipboard access disabled.

Run `python3 tests/parity/jobs.py .cache/editor-update/target/release/red` to start two concurrent shell commands in each editor, cancel the second, search output from the first, apply a filter and undo it. The test also drops the v5 client during a second filter. It waits for output without a client, reattaches to the same owner, checks undo and redo, and leaves the saved file untouched. The [local shell tests](../jobs_test.py) cover split control sequences, truncation, CRLF preservation, warnings and dismissal. See [the transport trial](../../docs/testing.md#reconnect-after-losing-a-terminal) for the same disconnect during an inline request and a filter over loopback OpenSSH.

Run `python3 tests/parity/statusline.py .cache/reference/target/release/red` to compare each character, foreground, background and attribute across the complete status line. Hidden sections retain their configured color slot. The cases include custom layouts, narrow terminals, diagnostics, filetype aliases, Vim, Helix and theme changes between runs. Add case names to select individual comparisons. Run the same command with `--themes` for a diagnostic status line in every bundled theme.

Use `python3 tests/parity/settings_ui.py .cache/editor-update/target/release/red` to preview and reorder status-line fields in each editor. The check compares entire styled frames and exact TOML after every step, including cancellation, resizing and shortcut choices through F1 or a click. Scroll a full column and verify the shortcut bar stays on its own row. [The local settings tests](../settings_ui_test.py) exercise CRLF, comments, symlinks, file permissions, concurrent writers, malformed TOML, size changes, Git refresh and restarting the editor.

Run `python3 tests/parity/themes.py .cache/reference/target/release/red` to compare terminal appearance and theme selection. Both v5 sessions receive light and dark reports while typing. The check compares actual background colors, preview rollback, the two catalog sizes and exact configuration bytes after enabling automatic switching, changing one preference and returning to a fixed theme.
