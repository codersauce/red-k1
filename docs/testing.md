# Testing red-k1

Run `make verify` to build the optimized terminal binary and run both K1 test configurations, the Red replay corpus and Python process tests. `make sanitize` also exercises K1's sanitizer mode. Linux also runs the offline install check with a 128 MiB address space limit. A real model, account or clipboard is unnecessary for the test suite.

## What each check establishes

| Check | Evidence |
|---|---|
| [Settings and startup](../tests/parity/README.md#check-settings-and-recovery) | 89 startup comparisons, 125 editor help invocations, 390 settings and recovery cases, 632 checks across the 158 shipped settings with the panel copy update and 134 resolved themes |
| [Offline self-check](../services/self-check.k1) | Editing, text, regex, TOML, 15 grammars, 134 embedded themes and the activation hooks of all 13 bundled plugins. Tests place broken overrides in both user and runtime paths. |
| [Keyboard protocols](../tests/key_protocol.py) | 22 Red cases for legacy input, Kitty and xterm negotiation, fragmented CSI and OSC, repeats and releases |
| [18 editor replays](../tests/red-k1-pty.json), [21 indentation replays](../tests/indent-pty.json), [12 tab replays](../tests/tabs-pty.json) and [12 command replays](../tests/ex-pty.json) | Real key bytes, exit, saved content and restored terminal modes. For `2 Esc x`, Red 0.16.3 deletes two characters and K1 deletes one. |
| [Indentation queries](../tests/indent.json) | 25 fixture decisions using the same Tree-sitter and Python rules as interactive editing |
| [Joins and combined characters](../tests/parity/vim_joins.py) | Inspect whether the next edit stays on the correct character after a join, change or deletion. Include counted joins, direct bindings, whitespace and undo. |
| [Immediate search frames](../tests/parity/search_frames.py) | Verify the reply for each key, before any idle redraw. Compare the bundled listener, a custom override and a disabled plugin. Include occurrence selection, counted searches and failed commands. |
| [Restored Visual selections](../tests/parity/visual_reflow.py) | Compare the next deletion and its undo with a fresh selection of the edited rows. Test whole-line case changes, replacements, reflow, paste and CRLF. |
| [Vim operator boundaries](../tests/parity/vim_operator_edges.py) | Test moves at the first and last lines, counts beyond either boundary, backward words and sentence or paragraph edits at EOF. Check the next mode, notice, cursor, file and undo. Include a final newline as a separate case. |
| [Vim display columns](../tests/parity/vim_columns.py) | Cursor positions, styled rows, vertical edits, exact saves and undo across composed characters. For keycaps, a one-cell accented prefix provides an independent check. Use `--strict` for the original ASCII-prefix differences. |
| [Per-key reference states](../tests/reference.json) | 138 sequences and 734 checkpoints for text, dirty flag, mode, grapheme cursor, windows and selection. The fixture retains the original Rust trace. For `2 Esc x`, [the test](../tests/reference.k1) expects a single deletion after Escape. All other fields match the trace. |
| [Helix conformance](../tests/felix.k1) | 240 Red scenarios and 5,556 keys across eight [unchanged fixture suites](../tests/felix/). Checks directed selections, content, registers, prompts, shell results and undo after each event. |
| [Helix reference](../tests/select-change.json) | Red's 17-step change of two matches, buffer switch, undo and redo, including directed selection ranges |
| [Randomized edits](../tests/text.k1) and [input](../tests/invariants.k1) | 4,000 replacements against flat text and two deterministic runs of mixed keys, Unicode, splits and resizes |
| [Process tests](../tests/) | Crash recovery, storage permissions, stale edits, LSP, providers, plugins, project navigation, Git and live sessions |
| [Filetype detection](../tests/filetypes.k1) | 2,751 cases and 601 supplemental probes from Red. The CLI and interactive editor share one detector. |
| [Husk](../tests/parity/husk.py) | 31 complete language-server messages and Rust Red’s unmodified HuskBuffers example with live buffer selection |
| [Lua scenarios](../tests/parity/plugins.json) | 40 tests in the 13 shipped plugins and 13 scripted 80×24 editor sessions, including every returned row |
| [Two-way session check](../tests/parity/wire.py) | Both version 5 clients attach, edit, paste, resize, detach, reconnect and stop the other editor’s owner. The Rust client also sends an Alt-click and checks both edited positions after reconnecting. |
| [Desktop test](../desktop/bridge.k1) | Native keyboard handling, committed text, Alt-click, two-caret insertion, undo, project tree and a frame capture |

Both native test fixtures and terminal inputs reach the production mutation path. A passing subset does not cover every mapping or every provider response.

## Compare command help

Run `python3 tools/cli_help.py /path/to/red --k1 bin/red-k1` with the pinned Rust release build. It checks the embedded command tree, nested help routes, long and short forms, exit codes and output streams. `--write` refreshes the manual from the reference. Only the executable name on the usage line changes. Use `red-k1 --help-k1` to see the additional preview switches.

## Reproduce the terminal checks

```fish
make build
python3 tests/replay.py --k1 bin/red-k1
python3 tests/replay.py --red red
python3 -m unittest discover -s tests -p '*_test.py' -v
```

To compare two K1 builds, run `python3 tests/replay.py --k1 bin/red-k1 --compare-k1 /path/to/previous-red-k1`. Each case runs in a new temporary directory at both 80×24 and 160×50. The runner checks saved files, exit status and terminal restoration, then compares the raw streams including styled text and cursor controls. On failure it shows the first differing byte.

Use an isolated copy of [Red's pinned source](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd) to regenerate the per-key fixture. Copy [tools/oracle.rs](../tools/oracle.rs) to that copy's `examples/red_k1_oracle.rs`. From that directory, pass the current fixture as input and write to a new path.

```fish
cargo run --locked --example red_k1_oracle -- /path/to/red-k1/tests/reference.json /tmp/red-reference.json
```

The driver uses Red's production test harness and bundled key config with services disabled. It overwrites only its designated test output. Review any changes before updating the reference. The K1 test compares every state and prints the first difference per scenario.

Run the [expanded live comparison](../tests/parity/README.md#compare-every-key-with-recovery-state) to check every buffer, split, viewport, register, mark and undo branch exposed by the session model. The original fixture still runs as part of `make verify` without a Rust build.

On macOS, run `python3 tests/parity/foreground_input.py /path/to/red` to
compare five [foreground launches](../tests/parity/foreground_input.py)
in private terminal sessions. Use the pinned source build.
[Red changed how macOS finds the keyboard after 0.17.0](https://github.com/codersauce/red/commit/8ac6bdf6f752da78bf048d29fee1ae1d974c2cc6).
The [local tests](../tests/terminal_input_test.py) also check suspend and
resume, the original input bytes, foreground ownership, an unrelated terminal,
redirected output, key inspection, scripts and detached launch.

Run `python3 tests/parity/terminal_startup.py /path/to/red` in a Unix checkout for the [private terminal comparison](../tests/parity/terminal_startup.py). It sends input at the first terminal query and checks all three stop signals while starting, after the first frame and after an edit. The pinned Rust build predates the [shutdown](https://github.com/codersauce/red/pull/588) and [startup](https://github.com/codersauce/red/pull/590) fixes. Use `--strict` to report every difference. The [K1 process tests](../tests/terminal_startup_test.py) also split a bracketed paste across the first frame and check both undo steps. To check [shutdown with a stalled reader](https://github.com/codersauce/red/pull/593), the [terminal tests](../tests/terminal_test.py) fill a private terminal before launch, interrupt a large redraw and resume a slow reader. The [attachment test](../tests/session_test.py) reconnects to the same owner and checks the draft before saving.

## Check both session clients

Use `python3 tests/parity/headless_size.py /path/to/red` on macOS or Linux to check [session owner startup](../tests/parity/headless_size.py). Each run starts the internal owner in a new session with a temporary home. The controls supply dimensions through either a test `tput` or a pseudoterminal. The third case has neither. K1 must start and stop cleanly in all three cases and leave the file unchanged. Add `--strict` to require identical startup outcomes.

On macOS and Linux an owner uses the controlling terminal’s size when available, then standard output. A missing or invalid size leaves the 80 × 24 default. It does not read keystrokes, change terminal settings or start `tput`. Run the [search callback comparison](../tests/parity/search_events.py) to compare an unchanged attach with a real resize.

Copy [tools/wire-check.rs](../tools/wire-check.rs) to `examples/red_k1_wire.rs` in the isolated Red checkout. Build the example with `cargo build --locked --example red_k1_wire` there. From this repository run the following check with the two Rust executables. It creates a temporary home, waits for each owner to publish a private endpoint and checks file contents after disconnect and explicit save.

```fish
python3 tests/parity/wire.py .cache/reference/target/release/red .cache/reference/target/debug/examples/red_k1_wire
```

The Rust client checks that an incomplete paste and a heartbeat leave the revision unchanged. A current client reconnects without receiving rows. A stale client receives the complete screen. The mouse checks locate the first source row with and without the breadcrumb bar. Both runs check the two-caret edit after reconnect and verify the file on disk is unchanged.

## Reconnect after losing a terminal

Run `python3 tests/parity/ssh_loss.py` to drop two local clients without sending the detach key. The same [test](../tests/parity/ssh_loss.py) runs under `make verify`. It starts an offline provider fixture and a shell filter, then waits for each to finish without a client. On reconnect it checks the owner PID, inline and undo IDs, selective revert, subsequent edits and a final explicit write. Shutdown must remove the session socket, PID and token.

For a transport trial, run the test and a loopback OpenSSH server inside the same disposable VM. Use an empty private directory shared by the driver and the test account. Supply `run(home, command)` with a Python function returning an argument list for each action. Each invocation must allocate a PTY, use the same test home and working directory, and run one of these commands.

| Action | Command on the guest |
|---|---|
| `start` | `red-k1 --detach=ssh-check notes.txt` |
| `attach` | `red-k1 --attach ssh-check` |
| `stop` | `red-k1 --stop ssh-check` |

Set `HOME` to the test directory and `XDG_CONFIG_HOME` and `XDG_STATE_HOME` to its `config` and `state` subdirectories. The Debian trial used a guest without a network adapter, an unprivileged account, temporary keys and a pinned host key. The driver terminated only the OpenSSH clients it started. No external provider account is needed.

## Check snapshot compatibility

`python3 tests/parity/roundtrip.py .cache/reference/target/release/red` creates a Rust owner in a temporary project, types a Unicode draft, then imports the dirty snapshot into K1. K1 undoes and redoes the draft, adds another edit and saves a new named workspace. The test copies the new file into the isolated Red home, runs the Rust terminal with `--resume`, traverses the history and checks the written file bytes.

## Compare Husk programs and editor integration

Use the pinned Rust Red source and release binary in an isolated directory. The script creates separate test homes and compares the complete JSON-RPC replies. It also loads the reference plugin from its original source path into the K1 terminal UI.

```fish
set red .cache/reference/target/release/red
env RED_K1_BINARY="$red" PYTHONPATH=tests python3 -m unittest husk_test
env PYTHONPATH=tests python3 -m unittest husk_test husk_lsp_test husk_plugin_test
python3 tests/parity/husk.py "$red" --source .cache/reference
```

The import regression tests apply the server’s actual edits across function and comment boundaries, blank lines, duplicates, CRLF and files with no final newline. Rust Red `705bf1bd` proposed deleting the intervening function. K1 sorts each contiguous group independently, as requested.

The CLI tests cover exit status, arguments, UTF-8, modules, lockfiles, test attributes, REPL state and recovery from failed input. They exercise a subset of the language and do not require a provider account or a Rust adapter build.

## Compare plugin runs

The runtime files are pinned at [b8d11d27](https://github.com/codersauce/red/commit/b8d11d27f76b15bf9477843f8f9a5b08bd7a41ce).
Use a local Red clone containing that commit. It can stay checked out at
the older editor revision. The [runtime check](../tests/parity/runtime_source.py)
uses the Rust host to check and run the pinned Lua files as loose plugins,
then compares them with the K1 bundle. Only declaration and test paths
change between the two forms. It compares all 199 exported files to Git.

```fish
set red .cache/editor-update/target/release/red
python3 tools/runtime.py .cache/editor-update --check
python3 tests/parity/runtime_source.py $red .cache/editor-update
python3 tests/parity/plugins.py bin/red-k1
```

Each check runs the plugins' own Lua assertions and compares the scripted editor reports, including request IDs, revisions, open dialogs and screen text. The reports do not contain terminal colors. The seven generated packages add nine more tests.

The 0.17.0 and `80d78e10` binaries embed 39 tests. The current bundle
includes a fortieth for Document Symbols. Run `tests/parity/plugins.py`
against a Rust binary for an exact check of its own embedded tests.

Use `--update` only with a reviewed reference build after changing a scenario or the pinned Red revision. Inspect the JSON diff before committing it. The authoring worker uses simulated time, process events and service replies. A passing fixture does not establish that a real process or server works.

## Check language definitions

Run `red-k1 --check-config` to see the source location and reason for each problem.
The diagnostics go to standard output. If a check fails, the summary goes to
standard error. Startup skips a rejected definition and keeps valid languages.
An interactive `:languages reload` keeps the previous rules if validation fails.
Fix the reported setting and repeat the command to clear the warning.

The [grammar checks](../tests/grammar_test.py) cover changed files, cached
copies, aliases and revoked approvals. A language referring to another
definition cannot grant trust to its native code.

## Check language tool selection

A language server receives documents selected by filename or extension. A modeline, a content rule or a syntax change can affect highlighting without starting a server. For example, this configuration routes Rust files to a trusted local server.

```toml
[lsp.servers.rust]
language_id = "rust"
file_extensions = ["rs"]
command = "rust-analyzer"
```

When you replace a server table, include its document selectors. A CLI override of a single field, such as `-c lsp.servers.rust.command=rust-analyzer`, preserves the other fields. Python and Blood have bundled defaults for command-only overrides. The repository’s `tools/edit` helper opts into the K1 server for `.k1` files.

External formatting prefers an explicitly registered filename or extension. If neither matches, the editor checks the user's manual syntax choice and then a registered interpreter on the first line. The interpreter check accepts up to 512 Unicode scalars including the line ending. Unrecognized syntax, modelines and guesses based on file contents alone cannot select a formatter.

Run `python3 tests/parity/tool_selection.py .cache/editor-update/target/release/red` to check the process launches, opened documents, saved bytes and undo. The test uses an isolated configuration, a local language server fixture and an echo formatter.

When format-on-save trims trailing whitespace, the destination name determines
which language exclusions apply. For a symlink the name is the one you opened.
If no registered language matches the name, Red uses the buffer's editing language.
Use the [save comparison](../tests/parity/trim_save.py) to check that changing
highlighting leaves Markdown hard breaks intact and that undo restores spaces
on a trimmed line.

## Check requests from a language server

Run the [local server fixture](../tests/workspace_edit_server.py) through the editor's session protocol. Each case uses a disposable project, fresh settings and an in-memory client.

```fish
python3 tests/parity/workspace_requests.py .cache/editor-update/target/release/red
python3 tests/parity/workspace_requests.py .cache/editor-update/target/release/red open-edit-rename many-fold same-repeated --strict
```

The first command checks replies, document versions, the first three styled rows, cursor and status line. It compares file bytes at the reply, after saving and after applicable undo steps. The second command reports raw differences, including a rename between two edits, a range after a lone CR and a stale cursor highlight. The ordinary run checks these cases separately against the expected bytes and equivalent input sequences. A strict difference exits with a failure status.

Run `python3 tests/parity/workspace_ranges.py .cache/editor-update/target/release/red` to check dense UTF-16 edits, including reverse order, many insertions at one position, CRLF, split surrogates and a failure after a valid batch. This test verifies the notification contents, saved bytes and undo separately.

Run `python3 tests/parity/workspace_files.py .cache/editor-update/target/release/red` on macOS or Linux to compare file identity, permissions, symlinks, a named pipe, invalid text and the aggregate edit budget. The [file checks](../tests/parity/workspace_files.py) use temporary projects and also verify the rejection reason.

Use [the K1 tests](../tests/workspace-requests.k1) for directory replacement, hard links and rollback under a competing writer. The [process tests](../tests/workspace_requests_test.py) exercise real server messages, including typing between updates. No live account or external service is needed.

## Check live language servers

Run `python3 tests/parity/servers.py` with Taplo and clangd on PATH. The script opens temporary TOML and C documents in a real terminal, checks the visible edits and undo steps, and verifies that only the explicit write changes the file. Use `--taplo PATH` and `--clangd PATH` to select specific installations.

Run `python3 tests/parity/clang_completion.py .cache/reference/target/release/red` to drive a real C member completion with both editors. Use `--sync` for clangd's single-threaded test mode or `--clangd PATH` to select a binary. The test verifies eight settled screens, including diagnostics, the styled menu and undo, and checks that the original file stays untouched while a second file receives the expected bytes.

## Measure interactive work

```fish
./bin/red-k1 --bench
python3 tools/latency.py --red red
python3 tools/latency.py --red red --completion
python3 tools/latency.py --red red --rust-source
```

The first command runs 100,000 movement and redraw events and samples scratch and retained frame bytes. The second launches both programs with background services disabled. At two terminal sizes and three file sizes it times each unique glyph until its UTF-8 bytes appear on the terminal stream. It verifies all text after saving. It excludes actual display time. Red's startup time includes terminal negotiation with a synthetic terminal. The last command turns on automatic completion from open buffers so that typing also exercises candidate scanning and filtering.

## Check the desktop app

### Compare desktop settings

Run `make desktop`, then pass the Revide executable to [the settings comparison](../tests/parity/desktop_settings.py). On macOS use the executable inside the app bundle.

```fish
python3 tests/parity/desktop_settings.py "/Applications/Revide.app/Contents/MacOS/revide"
```

The driver creates a separate home for each invocation. It compares exit codes, printed TOML and diagnostics, including the source position of malformed headers. It replaces the two temporary configuration paths and the program name in usage messages. It checks the files after each run. Printing must leave no log, and validation must preserve the settings files.

K1 reads `revide.toml` alongside its own `config.toml`. Desktop settings in `[revide]` override matching fields in `revide.toml`. Command-line `-c revide.…` overrides apply in order. Dedicated font and cursor arguments take precedence. The older K1 `[desktop]` font size remains a fallback. Use the native checks below for keyboard, pointer and rendering behavior.

### Compare desktop drawing

Use `python3 tests/parity/box_drawing.py .cache/editor-update --optimize` after populating Cargo's local cache. The [comparison](../tests/parity/box_drawing.py) builds Revide's unmodified drawing module with its locked egui types. It also builds the same [K1 geometry](../desktop/box-drawing.k1) used by each native window. It checks 164 box, block and Powerline symbols plus ordinary text and combined graphemes at 16 sizes and positions. The test compares color over a known background, triangle counts and vertices within 0.0001 point, allowing reversed winding. Run without `--optimize` for the development build.

With Pillow installed, run the [native pixel test](../tests/desktop_pixels.py) on the built app. It opens hidden windows in a disposable workspace and checks the entire rectangle of 23 by five full blocks at ordinary and fractional settings. A geometry match alone can miss a seam caused by the window's background fill.

```fish
python3 tests/desktop_pixels.py "./bin/Red K1.app/Contents/MacOS/red-k1-desktop"
```

### Compare desktop Markdown images

Use the pinned editor source in a disposable checkout. The [Rust driver](../tools/native_images.rs) runs the embedded editor used by Revide with local PNGs and no plugins, clipboard provider, language servers or AI. Build it as an example in that checkout.

```fish
mkdir -p .cache/editor-update/examples
cp tools/native_images.rs .cache/editor-update/examples/red_k1_images.rs
cargo build --manifest-path .cache/editor-update/Cargo.toml --locked --release -p red --example red_k1_images
python3 tests/parity/desktop_images.py .cache/editor-update/target/release/examples/red_k1_images
```

The [scene comparison](../tests/parity/desktop_images.py) checks each image’s source dimensions, RGBA digest, cell rectangle and normalized texture coordinates after each key and resize. It checks split panes separately when the reference combines both placements. It also checks both crop edges on older builds that round the pixel height of each row before adding them up. Use `--strict` to require identical placements and crops. To isolate the newer formula, replace only the body of `kitty_source_rect` in `src/editor/markdown_images.rs` with [the crop calculation](https://github.com/codersauce/red/blob/49ded77d3ea3de160268c300d85e220433a27ab2/src/images/encode.rs#L21-L51) before building the example.

Add `--http` to the pixel test command below to serve the same PNG on a
temporary loopback port. It checks one request in each enabled profile
and none in the disabled profile. The measurements use the captured
window pixels and compare the original Markdown bytes after each run.

With Pillow and its color management module installed, run the [pixel test](../tests/desktop_picture_pixels.py) against a local K1 desktop build. Use a disposable Xvfb display on Linux. The hidden-window captures check corner colors, orientation, row seams, transparent pixels, fractional sizing, a forced terminal protocol and disabled images. The source file must remain unchanged.

```fish
python3 tests/desktop_picture_pixels.py "./bin/Red K1.app/Contents/MacOS/red-k1-desktop"
```

### Compare desktop scrolling

The [wheel fixture](../tools/revide_wheel.rs) feeds point and line events to Revide’s input handler in a disposable source export. No OS window or network service is needed. Use the pinned checkout with the locked crates already cached.

```fish
set probe (mktemp -d)
git -C .cache/editor-update archive 80d78e105c2412f0e28e207764455e62c98f24f0 | tar -xf - -C "$probe"
cp tools/revide_wheel.rs "$probe/crates/revide/src/wheel_probe.rs"
printf '\n#[cfg(test)] mod wheel_probe;\n' >> "$probe/crates/revide/src/main.rs"
cargo test --manifest-path "$probe/Cargo.toml" --release --offline --locked -p revide --bin revide wheel_probe::wheel_reports -- --exact --nocapture > "$probe/reports.log"
sed -n '/^WHEEL_REPORTS$/,/^END_WHEEL_REPORTS$/p' "$probe/reports.log" | sed '1d;$d' | diff -u tests/revide-wheel.json -
./tools/k1 test . --sanitize -- wheel-check
```

Each [sequence](../tests/revide-wheel.json) starts with zero carry. Divide each signed step by its scale. Positive means up. A positive height measures point input against the text row height. Zero height means wheel ticks. Compare all 79 emitted counts, including partial ticks, direction changes and the limit of 64 ticks per event.

The hidden window test also checks that the platform adapter ignores a Command or Ctrl gesture and delivers the next two synthetic reports. It checks that sub-tick movement leaves a pending paste alone, then verifies viewport movement at three and four lines per tick. Physical device behavior still needs a manual check.

### Exercise the native window

From an interactive macOS login session, run `make desktop`. Select a new output path for each capture. The test uses a hidden window.

```fish
"./bin/Red K1.app/Contents/MacOS/red-k1-desktop" --desktop-test /tmp/red-k1-view.png document/history.k1
```

The [window test](../desktop/window-check.k1) replaces both settings files in a separate temporary directory. It checks that increasing font size or padding reduces the grid, an invalid size preserves it, and a valid edit clears the diagnostic. An insertion remains undoable and changes to editor key bindings stay inactive. On macOS it sends native Option+A events and checks for a single Alt shortcut or a single `å`, then checks F6. This uses synthetic events in a real window.

The [desktop check](../desktop/bridge.k1) also commits an ASCII `i`, Japanese text and a combined emoji on a separate buffer. It verifies one literal insertion and undo per commit. AppKit exercises the marked text callbacks, cancellation and candidate rectangle. GTK emits composition signals. Windows tests the UTF-16 conversion and queue directly. These checks do not switch the user's keyboard input source or test a live candidate menu.

On macOS the hidden test also queries AppKit's text area for a selection containing a combining mark and a wide glyph. It checks the visible text, selected range, screen rectangle, hit test and focus label. After leaving that selection, the test selects a block across two other lines. AppKit should report VisualBlock mode and the caret on the second column of the final line. One continuous text range would include unselected text and a line number.

For a live check, use VoiceOver to read a file in Normal mode, select a line, open a split and run a search. Verify the spoken selection and focus follow the visible editor, then compose and cancel text with your usual input method.

## Cross-build for Intel Macs and Windows

On Apple Silicon, run `make bootstrap` first. The [cross compiler](../tools/cross.py) needs Git, Cargo, the Xcode command line tools, CMake and Python. Each target uses a separate copy of K1 at the pinned release. The first build downloads the matching LLVM archive and verifies its SHA-256 digest. The [Windows build](../tools/windows.py) also extracts [checksum-pinned MinGW headers and libraries](../tools/windows_sdk.py) into its own cache.

```fish
make intel-mac
make windows
```

- `bin/intel-macos/` contains a terminal binary and an app bundle. The build checks the x86-64 architecture, system library links and local signatures. Test both on an Intel-compatible Mac before claiming runtime support.
- `bin/windows/` contains two x86-64 programs and two test executables. The build checks the console and GUI subsystems, imported DLLs, manifest, icon and version metadata. It uses the GNU Windows ABI. The programs do not require an installed MinGW toolchain.
- To reuse a verified local LLVM installation, run `python3 tools/windows.py --llvm-root .cache/intel-macos/k1-source` after `make intel-mac`. The driver still checks the pinned archive digest.

### How Red targets Windows

Red carries a [Windows patch](../packaging/k1-windows.patch) for K1 v2026.12.02. Stock K1 at that revision has no Windows target. The [build driver](../tools/windows.py) keeps a separate compiler checkout for each patch digest. It runs the compiler and module setup on macOS. Use `--llvm-root .cache/windows/k1` to reuse the verified LLVM archive from a build made before compiler checkouts were versioned.

- **Compiler.** `--target intel64-windows` selects LLVM’s `x86_64-w64-windows-gnu` target. Clang and LLD link the application against MinGW-w64 libraries and a separate `libk1rt-windows.a`. [Win32 runtime hooks](../native/windows/runtime.c) supply arena memory, heap allocation and console I/O.
- **Editor.** [`-Dwindows`](../build.k1) selects the Win32 adapters. Adding `-Ddesktop` builds the [native window](../desktop/window-win.c) with the same K1 editor. The patch covers only part of the standard library. For example, `std/watch` is unavailable. [Plugin watches](../services/plugin-watch.k1) poll [Win32 file metadata](../native/windows/files.c) directly.

### Check the Windows programs

The [recorded checks](compatibility.md#decisions-that-matter-when-switching) cover the GNU binaries and installer under Wine. Native Windows execution and the MSVC target remain unverified.

Run `python tests/windows_smoke.py bin/windows` in a Windows desktop login. The [smoke test](../tests/windows_smoke.py) copies all four executables into a fresh temporary directory, checks file operations and worker startup, sends Unicode input to a private console, starts and stops a session, and captures a hidden desktop frame. Use `--capture test.png` to keep the image. With a font covering U+1F4A1, check that each lightbulb occupies one two-cell slot in both the text and the tree. If running the test executables directly, use an empty directory because they create files in their working directory.

The test seeds 24 private recovery folders with the [split layout](../tests/schema2.json). Its decimal ratio exercises the [Windows x64 structure return convention](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170#return-values) in the JSON parser. The cleanup worker must remove two old clean folders, protect an unsaved buffer and a recent unclaimed session, and preserve every retained snapshot byte for byte.

The session owner loads a test Lua plugin to create, copy, rename, inspect and remove entries inside the temporary directory. Check the typed replies, original and copied bytes and the missing directory. This test does not use the system Recycle Bin.

For an additional compatibility check, pass `--wine wine64` in an isolated Wine environment with an X display and the standard Z drive mapping. Keep native Windows results separate from Wine results.

### Package for Windows

- After `make windows`, run `make stage-windows` to generate the terminal ZIP and a separate desktop setup source ZIP under `bin/packages`. Each comes with a SHA-256 checksum. Unpack the source ZIP on a build host and run `ISCC.exe windows.iss` with [Inno Setup 7](https://jrsoftware.org/isdl.php).
- With both executables in `bin/windows` and ISCC on PATH, `make package-windows` produces the terminal ZIP and the compiled installer. You can pass a compiler path with `python3 tools/package.py --windows --iscc /path/to/ISCC.exe`.
- The [installer](../packaging/windows.iss) registers **Red K1** under **Open with** for text files in the current user's profile. It leaves the default editor up to the user. The optional desktop shortcut starts unchecked. These local builds are unsigned.
- Test in a disposable profile. Record the existing text association, install to a path with a space, open a document with a space in its name and check the saved bytes. Reinstall before removing the app. Verify the text association and unrelated user files survived, and that the Red K1 shortcuts and registrations are gone.

## Verify an update offline

Run `PYTHONPATH=tests python3 tests/parity/update_action.py /path/to/red` to check the editor command and an F6 binding. The test copies both executables to temporary directories without installation receipts. It checks the refusal message, the unsaved edit and its undo, the original file and the executable digest. Neither editor needs an update server for this check.

Use `python3 tests/parity/update.py --minisign /path/to/minisign` on a Mac or Linux build host. The test uses [Minisign 2](https://jedisct1.github.io/minisign/), tar, the local compiler and the native libraries built by `make build`. It builds two versions in a temporary directory and signs a local archive with a disposable test key. A local stand-in for curl records every request. This leaves the installed editor and normal build keys alone.

The test checks the release tag, checksum, archive member type and count, version, self-check, detached session lock and final binary bytes. It builds two more candidates with a broken theme and a failing plugin activation. It checks that failures preserve the old executable and remove the staging directory.

A standalone release needs a public key compiled from [release-keys.txt](../packaging/release-keys.txt) and an installer-created `.red-k1-install.toml` beside the CLI. The receipt identifies schema version 1, the standalone source and the exact build target. The CLI uses curl to fetch the stable release and Minisign to verify `SHA256SUMS.txt.minisig`. The trusted comment binds `SHA256SUMS.txt` to the release tag. Tar extracts only the expected executable from the matching archive. Neither a receipt nor release metadata can add a signing key. The desktop updater only checks availability.

The fixture also runs a real editor with an unsaved document under both `notify` and `auto`. It verifies that notifications leave the binary untouched until `:update`, a background replacement leaves the original process running, and the pending document only changes on disk at `:wq`. Builds with embedded release keys claim one automatic check per executable path per 24 hours. Use `[updates]` with `mode = "off"` to opt out. The ordinary development build skips scheduled checks.
