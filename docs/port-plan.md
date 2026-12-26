# Red K1 port plan

**Complete the style review, migrate memory ownership, then match Rust Red and Revide feature by feature.** Keep each milestone in separate commits. [Milestone 1 passed](style-review.md) on macOS ARM64 and Linux x86-64. [Milestone 1.5](arena-review.md) compares the existing port at `91430f8` with the arena migration at `6df672c`.

## Baselines

When a port needs a workaround for a missing language feature, standard library API or package, record a concrete request in the [K1 wishlist](../meta/k1_wishlist.md).

At each milestone, record user-visible changes, differences from Rust Red, test results and remaining gaps in the [port log](port-log.md). Use the [K1 field log](../meta/k1_fieldlog) for language and compiler wins and losses, source size and compile times. Link the code and explain which K1 feature helped or got in the way.

| Purpose | Revision | How to use it |
|---|---|---|
| Style baseline | Red K1 `f99dd493854fd8382b695caa9da582b5e9319bb0` | Compare the cleaned-up editor with this build. |
| Language conventions | [K1 v2026.12.02, Style](https://github.com/kolemannix/k1/blob/v2026.12.02/docs/ai_docs/k1.md#style) | Check ambiguous cases against the bundled tests and libraries. |
| Existing replay fixtures | Rust Red [`9887f406`](https://github.com/codersauce/red/tree/9887f406e619eaad4c4599b5841a01e524690364) | Preserve these expectations through milestone 1. |
| Frozen catalog | [Upstream Red `main` on 2026-12-20](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd) | Build `705bf1bd203f49d99aeedd9468bad19a1ffa54bd` in an isolated checkout with its lockfile. |
| Current editor target | [Rust Red on 2026-12-24 UTC](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0) | Compare new work against `80d78e105c2412f0e28e207764455e62c98f24f0`. Keep historical evidence tied to its measured revision. |

[Two commits separate the Rust revisions](https://github.com/codersauce/red/compare/9887f406e619eaad4c4599b5841a01e524690364...705bf1bd203f49d99aeedd9468bad19a1ffa54bd). Include restored NeoTree folders and both Revide Mac DMGs. Record new upstream commits at each milestone boundary. Before final acceptance, pin the latest upstream commit again, list all changes since the target, and verify the affected features and full regression suite. State the exact accepted revision.

### December 22 update

[Ten commits changed upstream](https://github.com/codersauce/red/compare/705bf1bd203f49d99aeedd9468bad19a1ffa54bd...8d4f5bb0a05c16494cd1f8001247fc011853cbb8). Follow the [comparison instructions](../tests/parity/README.md#compare-the-updated-editor) to list additions and removals without treating an unchanged test name as a pass.

| Change | What to verify |
|---|---|
| `8d4f5bb0` | Agent edit preconditions, diagnostics, unchanged files on rejection and undo after success |
| `8b081672`, `493ceeb9`, `a5b8e0e3`, `684227ae`, `cae2e650` | Dialog frames, status colors, selection, pointer and paging behavior, compact footers and help |
| `63053129`, `37901488` | NeoTree help without losing the worker, Git prompts and confirmations through editor dialogs |
| `b50527b7` | Revide typing, cursor movement, completion limits, redraws and allocations |
| `03f2c266` | Respect the locked Wasmtime update in full Rust builds. Standalone Husk remains excluded. |

[Upstream #554](https://github.com/codersauce/red/pull/554) advanced main to [`5da5f2e1`](https://github.com/codersauce/red/commit/5da5f2e1e198b32cf39fd60a1d605699901e8971) with one test-only change. The editor and dependency inputs are identical to `8d4f5bb0`. The [Helix RPC comparison](../tests/parity/rpc_helix.py) waits for the plugin’s command reply after the document edit appears. It checks the next user edit, both saves, undo and a delayed command after switching documents. Pass `--strict` to include the extra cursor at the old column in the comparison.

[Upstream #537](https://github.com/codersauce/red/pull/537) added language tools, profiles and companion servers at [`9aeaae7e`](https://github.com/codersauce/red/commit/9aeaae7ec56f4afdb9bc85aa72d62e83cf48cf95). Compare tool discovery and approval, cancellation, changes after review, per-project choices and multi-server edits. Recheck dialog layout, actions and the time before an approval is accepted. Check the bundled configuration, installer, Rust tools manifest and version fixtures against this target. The daily tool update check is off by default.

**Native grammar approval.** Keep trust explicit for every new or changed library. In K1 the terminal CLI requires `--trust-native-grammars` or a separate `language trust` action. In the editor, start on **Skip approval** and verify the actual digest again before recording trust. Keep the script, bulk-update, untrust and changed-after-review checks in [the tool suite](../tests/language_tools_test.py). Rust Red at `9aeaae7e` grants trust by default in an interactive terminal. Treat this as an intentional difference.

Keep the package versions and checksums of the full upstream build for acceptance. Record the exact omissions for any smaller comparison build. A terminal run alone cannot verify Revide or complete this update.

### December 23 update

[Four more commits](https://github.com/codersauce/red/compare/9aeaae7ec56f4afdb9bc85aa72d62e83cf48cf95...ec516f8d5b57db916f0bbb2ecfc8f4183009ff87) add seven reference tests. The checks below first targeted `ec516f8d`. The [earlier inventory](https://github.com/fcoury/red-k1/tree/cd7c5257ba8f78fe316b2b9959102e49c051babb/tests/parity) stays at `9aeaae7e`. Run the comparisons again before giving the new target any credit.

| Upstream change | Checks |
|---|---|
| [#555](https://github.com/codersauce/red/pull/555) | Keep a live recovery store exclusive. Resume another dirty draft when available, refuse unrelated clean sessions and protect the original endpoint before it writes its PID. See [ownership](../tests/parity/ownership.py). |
| [#556](https://github.com/codersauce/red/pull/556) | Create a config while the welcome page is open. Check that pressing `c` preserves the existing file, including its identity and modification time. |
| [#559](https://github.com/codersauce/red/pull/559) | Support host API 0.24 and older compatible manifests. Use the theme's error color on an unselected destructive action. Check the callback and waiting forms, Cancel, pointer input and the bundled Git and NeoTree actions. |
| [#558](https://github.com/codersauce/red/pull/558) | Red now asks before trusting new native code from outside the official catalog. It can still grant trust implicitly for official packages. Keep K1's explicit approval requirement for all sources. |

### Red 0.17.0

[Six commits](https://github.com/codersauce/red/compare/ec516f8d5b57db916f0bbb2ecfc8f4183009ff87...a9af0d1feee8557da3e30a3a2dbe9032c2eae77c) add 17 editor entries. The catalog at `a9af0d1f` has 6,259. The [previous catalog and evidence](https://github.com/fcoury/red-k1/tree/7b884376dd1bab6e32e94cd79f3a0908da285147/tests/parity) cover `ec516f8d`. Preserve those results at that revision. Check the new target independently.

| Upstream change | Checks |
|---|---|
| [#560](https://github.com/codersauce/red/pull/560) | Exercise `:help`, `:h`, topic filters and `SearchKeyboardShortcuts`. A match selects the first row. A miss lets the user correct the query. A shortcut can run only in its active context. |
| [#561](https://github.com/codersauce/red/pull/561) | Detect Blood source and manifest files. Compare embedded syntax, Markdown fences, indentation, comments and text objects. Run `blood lsp` only if installed, and honor explicit overrides and language packs. |
| [#562](https://github.com/codersauce/red/pull/562) | Compare the release version in the editor and plugin API. Retain K1's own binary name, CLI version and configuration directory. |
| [#563](https://github.com/codersauce/red/pull/563) | Exercise the editor's file URIs, UTF-16 positions, batch edits and generated-file publication. These helpers moved out of the legacy crates. Keep standalone Husk outside the port. |

Use the [published 0.17.0 terminal](https://github.com/codersauce/red/releases/tag/v0.17.0) as a second reference. Its [tag](https://github.com/codersauce/red/tree/4da31e705ffa49919166cee24d485f17c1e9b531) predates the [16-file change](https://github.com/codersauce/red/compare/4da31e705ffa49919166cee24d485f17c1e9b531...a9af0d1feee8557da3e30a3a2dbe9032c2eae77c) that moves publication, file URI and text position helpers. Keep release results separate from the current catalog.

The early comparison build omitted Revide, standalone Husk commands, the Husk language server and Wasm extensions. The registry initially lacked Wasmtime 48.0.12. Keep those measurements separate from the later complete builds.

### December 24 update

[The next 25 commits](https://github.com/codersauce/red/compare/a9af0d1feee8557da3e30a3a2dbe9032c2eae77c...80d78e105c2412f0e28e207764455e62c98f24f0) touch 72 files. The catalog at `80d78e10` has 6,308 editor entries. Counting repeated test names separately gives 61 additions and 12 removals. Keep the [6,259-entry catalog and results for `a9af0d1f`](https://github.com/fcoury/red-k1/tree/1828ff8c43a67bcb15463b9ebb4ae59cabd30af7/tests/parity) at that revision. Run each comparison again before crediting the new target.

| Area | What to check |
|---|---|
| Documents and Vim | LF rows, embedded controls, CRLF, mapped yanks at EOF, clipboard payloads and the cursor after indentation changes |
| Language servers | Slow readers, reload during save, capability objects, jumps without a server and positions after a lone CR |
| Filetypes and syntax | RPM backups, XHTML without an extension, tmux detection, continued strings, palette colors and scrolled previews |
| Plugins | Lua replacements for earlier host tests, failed persistence, stalled companions, bounded pattern matching, activation and reload |
| Views and preferences | Shortcuts under panel rows, slow Git status, invalid colors, concurrent settings changes, macOS terminal input and disabled Markdown images |
| Files and recovery | Restore around damaged Trash records. Keep the newest 20 ordinary snapshots. Give unclaimed folders a 30-day grace period. Preserve dirty, open, detached, unreadable and unfamiliar stores. Never prune imported Rust data. |

The [runtime source](https://github.com/codersauce/red/commit/b8d11d27f76b15bf9477843f8f9a5b08bd7a41ce) includes the panel copy setting and the fixes for symbol filters and Git message ownership. Four of the 199 shipped assets changed since `80d78e10`. Check [the pinned files and plugin reports](testing.md#compare-plugin-runs) separately from the executable comparisons. The editor inventory remains tied to `80d78e10`. For `clipboard.copy_on_select` and panel confirmations, compare with a build that includes the [upstream clipboard change](https://github.com/codersauce/red/pull/578) and record its provenance separately.

The complete locked `80d78e10` [Mac terminal](port-log.md#building-the-complete-rust-terminal-at-80d78e10), [Linux terminal](port-log.md#building-the-complete-linux-terminal-at-80d78e10) and [Revide](port-log.md#building-revide-at-80d78e10) now build offline with the cached dependencies. Use those binaries for new comparisons. The windowless settings check still leaves real desktop input and drawing to verify.

[The following Vimlet update](https://github.com/codersauce/red/commit/df7fd7f5f231f121f68b1f6078eefc00ed416781) requires version 0.2.2. The configured registry supplied 0.2.1 at review time. Keep results for that update separate from `80d78e10`. Recheck paste placement, operators, Visual blocks and repeat when the new dependency becomes available.

## K1 review at each milestone

Review the changed K1 code against the pinned compiler and its examples.

- **Compile-time values.** Can `#static` compute fixed data once? [Palette conversion](../screen/palette.k1) tabulates every 8-bit sRGB channel and checks the result against the runtime formula.
- **Generated code or types.** If two declarations must change together, could one schema generate both? Prefer a direct layout check for a small external structure, as in [syntax nodes](../services/syntax.k1).
- **Expression macros.** Does an expression need the caller's scope or conditional evaluation? Keep ordinary functions when passing values works.
- **Abilities.** Can different types supply the same operation to one algorithm? [Tab policies](../document/tabs.k1) let fixed and variable stops share cursor motion.

Keep changes that remove repeated work or prevent drift. Compare behavior with the previous build and record the results in the port log.

## Milestone 1 · Style and comments

**Success means every first-party file has been reviewed and the preview still behaves the same.** Keep the same compiler, dependencies, test expectations and nine documented differences throughout.

### 1. Capture the starting point

- Run the checks below against the baseline in a disposable checkout. Save revision, OS, compiler, test results and representative terminal and desktop output. Investigate existing failures before editing the affected code.
- Make a per-file checklist from `git ls-files`. Mark each entry reviewed, changed, or excluded with a reason. Record the review commit. Include new files before closing the milestone.
- Apply the K1 guide to **all 89 tracked K1 files** (11,038 lines). Review supporting C, Objective-C, Lua, Python, Rust, shell, build and CI files for clarity and comments using each language’s conventions. Check examples and docs for stale explanations.
- Leave third-party sources, licenses, generated output, binaries, assets and fixture bytes untouched. Review first-party manifests and generators at their source.

### 2. Set the pattern and work in small batches

Start with [editor.k1](../editor.k1) and [build.k1](../build.k1). Give the long records and module configuration room to breathe. Review this sample before repeating the conventions across the remaining files.

| Batch | K1 files | Comments worth adding where the rule is hard to infer |
|---|---:|---|
| Root entrypoints and build | 4 | Who writes editor state, which views share a document, native link requirements |
| `document/` and `files/` | 8 | Byte, scalar and grapheme offsets, undo ownership, save and rollback order |
| `terminal/`, `screen/` and `desktop/` | 16 | Borrowed input, frame lifetime, display cells, hit testing and native layouts |
| `modal/` | 22 | Key precedence, pending operators, selection direction and repeat behavior |
| `services/` and `sessions/` | 33 | Cancellation, revision checks, trust, protocol versions and reconnection |
| `tests/` | 6 | Reference provenance, unusual sequences and the regression each test protects |

### 3. Apply the same review rules everywhere

- Use kebab-case, uppercase constants with underscores, noun names for types and fields, verb names for operations and `-fn` for callback pointers. Prefer field and parameter shorthand when the type supplies the name.
- Break long records, literals and calls across lines. Align assignments in multiline literals. Keep single-use record types anonymous where clear. Prefer `non-empty()`, direct method receivers, and `ns for` for type operations where equivalent.
- Prefer valid zero defaults, `new` for required fields, `as-x` for a view and `to-x` for an owned copy. Check `span` versus growable `list`, `int` for ordinary integers and `#static` for constant tables. Apply an idiom only if it preserves lifetime, layout and behavior. Record structural changes for milestone 2, including pane variants and typed edit errors.
- Preserve externally visible spelling, enum tags, field order, native symbols, wire keys, config names, plugin APIs and literal strings. Check reflection and serialization before renaming a field. Keep allocator calls explicit for retained values.
- Comment **why** a rule exists, when borrowed data expires, or which external behavior demands an unusual branch. For example, explain why undo owns both byte strings before the input arena resets. Remove stale comments. Skip narration of obvious operations.

### 4. Prove behavior stayed the same

- After each batch, run `git diff --check`, `make check` and the affected tests. Review the diff manually. K1 v2026.12.02 has no source formatter.
- At the milestone boundary, run `make verify` and `make sanitize` on Apple Silicon macOS and Linux x86-64. On macOS run `make desktop` and the [desktop smoke test](testing.md#check-the-desktop-app). Exercise [Rust Red’s session client](../tools/wire-check.rs).
- Compare saved bytes, modes, styled output, caret and desktop behavior against the baseline. Confirm the replay fixtures and exception list are byte-identical. Check for new allocations or slower redraws in touched hot paths with `make bench`.
- Close the checklist with **zero unreviewed files, no new failures and no observable changes**. Label the final style commit so changes after it are easy to review.

## Milestone 1.5 · Arena ownership

**Passed on macOS ARM64 and Linux x86-64.** The [migration report](arena-review.md) records the source audit, memory and latency measurements, and platform coverage. Future work follows [Kole’s guidance](https://gist.github.com/kolemannix/f398c73b6f2cf91ed4e46da74bf130ec) and the [lifetime map](architecture.md#memory-ownership). Keep behavior, wire keys, saved data, settings and dependencies unchanged. The migration kept Windows platform changes in a separate checkpoint.

1. Measure the current tests, memory and latency. Add lifetime tests that force growth, scratch resets and repeated replacement. Prove memory levels off during use and returns to baseline after teardown.
2. Finish the picker first. Review query replacement, cancellation and payloads that outlive a picker.
3. Convert the app, buffer and text owners. Keep the document submodule independent. Move pending edits and committed undo trees in a separate change.
4. Convert modal state, services and plugin workers. Test reload failures and late replies. Keep resource shutdown explicit.
5. Bound retained rows, transport buffers, session state and Husk history. Remove redundant per-field cleanup and document each remaining independent allocation.
6. After each batch run `git diff --check`, `make check` and affected tests. At the boundary repeat `make verify`, `make sanitize`, `make bench`, the session comparisons and desktop smoke checks. Compare to the starting build and record the results before resuming parity.

## Milestone 2 · Full parity with Rust Red

**Make Red K1 indistinguishable from Rust Red and Revide in every in-scope workflow.** Compare the same inputs, settings, files and project state on every supported platform. Keep one K1 editor behind the terminal, desktop and session clients. Use Rust Red for comparison only.

**Scope agreed on 21 December 2026**

- Keep Helix change navigation local. Decline files with checkout filters, preserve the previous selection and stop a macro if its requested change cannot be selected. Running an external filter would let a movement key start a process or a download.
- Accept valid language-server `workspace/applyEdit` requests for in-scope text, including requests that arrive before the first key. Reject stale or out-of-scope edits. Keep text changes in memory until the user saves. Allow valid create, rename and delete requests inside the workspace. File operations affect disk and do not belong to editor undo.
- With the clipboard enabled and `clipboard.sync_on_yank` on, default to copying a mouse selection in Agent or plugin text on release. Honor `clipboard.copy_on_select = false`. Ordinary document selection and keyboard selection still need an explicit copy.
- When standard input is redirected on macOS, the foreground editor may open its standard output terminal for reading, even if the output descriptor is write-only. Check the device and foreground process group. Preserve the input stream. Keep key inspection, scripts, detached owners and attachment clients separate.
- Only an explicit completion acceptance can request a language-server command. In Vim that means Tab or Enter. In Helix, Tab moves through previews and Enter accepts. A commit character can insert the completion text, but the server chose the character, so typing it cannot authorize a second action. Publish the edit first and send at most once to the original server. Keep stale replies, mismatched items, failed lookups and replays from sending commands.
- Attach all enabled servers matching the chosen filename or extension group, including defaults from installed language packs. Share unsaved edits with every member. Preserve each member’s language ID, project root and document version. A syntax choice alone cannot grant access.
- Run user-configured filetype callbacks in fresh, bounded Lua states. Expose only the path, prefix, captures and pure utilities. Keep filesystem, process, module loading, network and editor APIs unavailable.
- Match Rust defaults. Keep K1-specific behavior opt-in. In Vim mode the double quote is unbound unless `vim_register_prefix = true`.
- Stop migrating the Husk toolchain and legacy Husk plugins. Keep earlier implementations and their regression tests, including the import fix that preserves unrelated code. Exclude dedicated Husk work from acceptance. Shared behavior such as opening files, editing Markdown, language packs, Lua and RPC remains in scope.
- Keep the Vim block cursor on the character that a command will edit after following a hover link, choosing a diagnostic, shifting indentation or reloading changed text. [Rust issue #535](https://github.com/codersauce/red/issues/535) tracks the stale display column. Check those frames separately and compare all edits, saved bytes and undo against Rust.
- Preserve Helix selections when the mouse wheel moves the viewport. Keep the cursor and status on the actual edit target, hiding the cursor when the target scrolls out of view. [Rust issue #536](https://github.com/codersauce/red/issues/536) tracks the extra cursor. Before a selection exists, let the wheel move the edit target as Rust does.
- When a theme or buffer picker plugin is disabled or unavailable, leave it disabled. Block filter keystrokes and paste until the user presses Esc. [Rust issue #547](https://github.com/codersauce/red/issues/547) records the edits this prevents.
- Show control bytes as a dot in both editing models. Keep CRLF intact and let Vim `$x` delete the last visible character. Use the same display-cell range for block selection and deletion, including a tab or wide grapheme at either endpoint. See [#548](https://github.com/codersauce/red/issues/548), [#549](https://github.com/codersauce/red/issues/549) and [#550](https://github.com/codersauce/red/issues/550).
- Match `agent.auto_apply_inline_edits` for a foreground inline request. Recheck its request ID, source and revision before changing the active buffer. A hidden request or a wider proposal needs review. Keep that requirement if the user reopens a running request, so the order of a click and the reply cannot determine whether the source changes. See the [reopening comparison](../tests/parity/inline_jobs.py). A replacement cannot choose another file or expand a selection. Keep saving explicit.
- Cancel pending Vim counts on Escape, following the [upstream fix](https://github.com/codersauce/red/commit/0021e85f35f360334fed5e4f713ae0b8260dd7a5). The older behavior can multiply an unrelated deletion. Check the saved text, undo and both registers independently against the pinned version. Keep explicit Ctrl-C and Ctrl-[ bindings and the count belonging to the last recorded change.
- Preserve the selection and document when the client returns an empty clipboard string. Keep all affected rows highlighted after a multiline multi-cursor paste. With `clipboard.sync_on_yank` enabled, synchronize the default register after deletions, changes, lowercase Visual paste and direct repeats. Recorded macros cannot grant clipboard access.
- Repeat the user's typed insertion after automatic wrapping. A mapped linewise yank must preserve all characters and separators, including at an unterminated final line. Compare with retyping or an ordinary `yy` as a separate control.
- Stop a Helix macro if a required delimiter, character, syntax object or search target is missing. Check for a match at each affected selection. A valid target can equal the current selection. Do not discard earlier edits or add a failed command to undo history.
- Close a pending insertion before a mapped Undo or Redo traverses history. Redo must never apply a stale branch through fresh typing. Compare the edit with an explicit Insert exit and verify the next deletion and undo on disk.
- Publish the pasted document before asking a language server to format its changed range. Check what the server saw at request time, its UTF-16 positions, the document revision at reply time and both undo steps.
- Preserve the bytes inside multiline strings during format on paste. Tabs and spaces of equal display width can have different values. Check the saved bytes, undo and the write notice, including a paste into an empty file.
- Keep the full Visual target visible after a bound paste or deletion, including a selected newline. Repeating a binding must use the same range as moving away and back. Use the ordinary block paste as a control when a binding would remove text outside the rectangle. Dismissing an automatic completion must finish a block change on every selected row.
- Join lines at the same character boundary for LF and CRLF. Keep a bare CR visible inside the row. Highlight a line break when a Visual edit will remove it. Keep movement and forward deletion working after a mapped `DeleteWord` in Insert, even when that command closes the undo step.
- Keep Insert active across mapped saves. Split undo at the save point and at a successful reload. Dot repeats typed text only. A write, even one that failed, must never run again as a side effect of dot.
- Keep dot-repeat in Normal mode when a Backspace cannot remove anything. When repeating a single-row Visual edit, include a line break only if the original selection included it. Repeat the entire paste with the active register. For ordinary keys, undo returns to the cursor where the repeat began. A direct action binding instead records the active endpoint of the reconstructed selection. Verify both positions with the next deletion.
- Return success on confirmed session shutdown, purge only the removed plugin’s data, and shrink docks before they obscure the active edit target. See [#551](https://github.com/codersauce/red/issues/551), [#552](https://github.com/codersauce/red/issues/552) and [#553](https://github.com/codersauce/red/issues/553).
- Limit composer read and restore to the owning plugin and preserve newer work. Allow RPC clipboard writes only after a user invokes a command or panel action. With AI enabled, match Rust’s commit-message requests for every enabled plugin, including at startup.
- Queue immediate Document Symbols input for its picker. Escape cancels the request and discards the queued filter. Verify the original bytes and undo history even if the server fails or replies late. [Rust issue #546](https://github.com/codersauce/red/issues/546) tracks the Normal-mode edits this prevents.
- Allow a bounded, read-only [tmux viewer check](../terminal/tmux-viewers.k1) for visible pictures in automatic mode. Use block characters if passthrough or any viewer’s capabilities are uncertain. Keep explicit image modes independent of the check. Verify mixed clients and linked sessions on a private socket.
- Load standalone HTTP and HTTPS Markdown images automatically whenever images are enabled. Keep `markdown_images = "off"` offline, including at startup. Verify both in a private loopback fixture.
- Allow all Lua plugins to search through links outside the workspace when they explicitly request `follow=true`. Keep it off when the option is absent or false. Test both file and directory links.
- Require side-by-side automated comparisons, native platform checks and real workflow trials before sign-off. Record untested hardware or integrations as blocked. A passing Linux run or Windows emulation alone cannot establish native behavior on another platform.
- Integrate tested changes in the primary K1 checkout on `main`. Keep the local issue monitor responsible for issues opened by `kolemannix` and their author’s follow-ups. The fleet delivers patches. Keep Git pushes and pull requests outside this workflow.

**Decisions from December 26, 2026 (UTC)**

- Opening Flare with Alt-G may start the configured provider. Send editor context only when the user submits a question. Limit it to eligible file and terminal names, window layout, shortcuts, plugin descriptions, selected settings and recent Flare questions and results. Omit protected names, document contents, terminal output and credentials. Honor the editor’s AI restrictions.
- Allow Flare to move the cursor, change layout and apply undoable edits in memory. Ask for confirmation before lasting effects, including saves, deletion, quitting, plugin execution and opening external links. Show what will happen and what it affects. Stop the sequence if the target changes, a step fails or the user cancels.
- With Copilot enabled and `completion.inline_mode = "coordinated"`, share only selected words from the active file or simple text completions from its current language server. The active file must pass the normal exclusions. Other buffers may contribute to the local menu only. Keep snippets, commands and additional edits out of the selection sent to Copilot. Preserve `popup_first` as the default.

### 1. Make missing behavior visible

Create a machine-readable checklist in `tests/parity/`. Each row needs a stable feature ID, Rust source or scenario, mode and platform, expected behavior, K1 owner, test or manual procedure, result and tested revisions. Start unverified. Track missing, partial, blocked and verified items separately.

Generate entries from the CLI, action and command registries, default keymaps, config, bundled assets, plugin schema, grammar queries and release matrix. Supplement them with parser-only commands, Rust integration and inline tests, shipped help, [preview limitations](compatibility.md) and workflows that cross subsystems. Review each in-scope reference test for a K1 equivalent or document why it only exercises Rust internals. Fail CI if a catalog entry has no row or a verified row loses its evidence.

**Resolve platform feasibility early.** The [Red release workflow](https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/.github/workflows/release.yml) ships terminal and desktop builds for macOS ARM64 and x86-64, Linux x86-64 and Windows x86-64. The pinned K1 compiler needs [local patches](testing.md#cross-build-for-intel-macs-and-windows) for Windows and Intel Macs. K1 now cross-builds both. GTK passed in an isolated Linux guest. The Windows GNU binaries passed under Wine, and Intel Mac packages passed static checks. Verify launch and input on both native platforms. If compiler, native libraries or desktop support need porting, track that work explicitly and revalidate any new toolchain. A blocked platform keeps the milestone open.

### 2. Strengthen the comparison tests

- Build both editors with pinned inputs. Give each an isolated home, workspace and copy of the same data. Keep the installed editor, settings, credentials and recovery files untouched.
- Regenerate [per-key expectations](../tools/oracle.rs) from the target, review the changes and retain the original corpus. The driver disables several services and the [current comparison](../tests/reference.k1) checks only a subset of editor state.
- Compare every buffer, directed selections, marks, registers, pending input, undo branches, split tree, focus and viewport. Capture visible caret, styled cells, file bytes, exit status and protocol messages. Normalize only incidental values such as temporary paths and timestamps.
- Resolve the nine differing checkpoints from the [style baseline](style-review.md) in four sequences. Replay CRLF with `o` and Enter, Insert Ctrl-W and Escape after a count through actual terminal input. If the driver disagrees with the running reference, fix the driver and preserve both regression cases. Remove the overrides and the code that merges them into expectations.
- Require raw matches for all **734 checkpoints in 138 sequences**, all **18 terminal replays**, and every new case. Add independent checks for data loss, permission boundaries and stale edits. For a known class of Rust bug, fix K1, check both outcomes explicitly and add a draft to the local issue handoff. Keep the raw difference visible. Ask for a decision when a new kind of issue changes the trade-off, including new access to user data.

### 3. Port complete workflows in dependency order

For each slice, reproduce a gap in Rust Red, add a failing K1 test, implement it in the shared owner, then compare both builds. Test failure and cancellation as well as success. Apply milestone 1’s style and comment rules to every new file. Paths in the reference column are relative to the pinned Rust repository.

| Order and scope | Reference sources | Evidence required |
|---|---|---|
| 1. Startup, settings and commands | `src/main.rs`, `src/cli.rs`, `src/config*.rs`, `default_config.toml`, `src/command*.rs`, `src/action*` | Flags, in-scope subcommands, aliases, precedence, defaults, errors, completions, help, onboarding, tutorials and updates. Test existing scripts, configuration and runtime paths in an isolated installation. |
| 2. Documents, windows and editing | `src/editor/file_vim*`, `src/editor/felix*`, `scripts/felix/`, `src/buffer*`, `src/undo.rs` | Both editing models, prompts, motions, operators, macros, repeat, multiple selections, clipboard, splits, undo, file conflicts and saves. Run the 240 additional Felix scenarios through Red’s editor integration, including all 5,556 events. Check limits on large files and long lines. |
| 3. Rendering and input | `src/terminal_*.rs`, `src/text_layout.rs`, `src/ui/`, `src/theme/` | Terminal negotiation, keyboard and mouse, Unicode, wrapping, resizing, themes, icons, panels, notifications, Markdown, links, images and diagrams. Compare real input and rendered output at multiple sizes. |
| 4. Languages and services | `crates/red-filetype/`, `src/queries/`, `src/lsp/`, `src/formatter.rs` | Reuse 2,751 filetype fixtures. Check language packs, syntax, indentation, text objects, diagnostics, completions and snippets, navigation, edits, commands, format-on-save, server restarts and timeouts. Use fixtures and real servers. |
| 5. Plugins and project tools | `src/plugin/host_api.json`, `src/plugin_contract/`, `plugins/`, `tools/fff-parity/` | Cover API 0.23.0’s 149 calls, 50 events and 59 Lua helpers, RPC v1, package trust, overrides and reload failure. Run all 13 bundled plugins. Compare shipped search ranking, Git workflows and NeoTree restoration of expanded folders. |
| 6. Agents and inline assistance | `src/agent_backend/`, `src/codex/`, `src/claude/`, `src/copilot.rs`, `src/inline_*` | Conversations, streaming, tool approvals, cancellation, history, reconnect, inline review and sign-in. Use deterministic providers in CI and authorized live smoke tests before sign-off. |
| 7. Recovery and live sessions | `src/session*`, `src/headless/`, `docs/DETACH.md` | Round-trip copied schema 2 snapshots and older supported data. Test both directions of protocol v5, authentication, crash recovery and reconnect after SSH loss on the same host. Verify background jobs, plugins and providers survive detach. |
| 8. Revide and distribution | `crates/revide/`, `packaging/`, `.github/workflows/release.yml` | Native menus, dialogs, associations, IME, accessibility, clipboard, rendering, effects, settings and updates. Install and launch each required package, including Mac ZIPs and DMGs. Verify signatures and checksums where applicable. |

### 4. Accept the port

- Every in-scope feature on each applicable platform has passing evidence against the final Rust revision. No missing, partial, blocked, untested or waived differences remain. Record the counts in the local verification report.
- Re-run the comparison suite on release builds. Exercise installed packages, old user data, real terminal and desktop sessions, and required live integrations. Record any unavailable environment as blocked.
- Measure startup, visible typing, scrolling, search, large-file editing, memory and shutdown on equivalent workloads. Set budgets from repeated reference runs before optimizing. Investigate regressions outside measured variation.
- Test switching to K1 and back with copies of existing projects and state. Document installation, compatibility and rollback. Confirm the shipped editor runs without Rust Red installed.
- Refresh the [compatibility guide](compatibility.md) and [testing instructions](testing.md) from the results. Record both commit IDs, platforms, package hashes, comparisons and manual checks. Keep any unresolved item visible and retain preview status until it passes.

Passing the existing suite is an early checkpoint. Completion requires the full inventory and end-to-end evidence above. A later upstream change opens a new comparison against the recorded revision.
