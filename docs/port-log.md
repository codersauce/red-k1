# Red K1 port log

**Red K1 0.1 is a preview.** The terminal and desktop apps share one K1 editor. The [current inventory](#current-editor-inventory) tracks Rust Red at `80d78e10`. Earlier results remain separate for [`a9af0d1f`](#editor-inventory-at-a9af0d1f), [`ec516f8d`](#editor-inventory-at-ec516f8d), [`9aeaae7e`](#editor-inventory-at-9aeaae7e) and [`705bf1bd`](#what-the-comparison-inventory-counts).

[Port plan](port-plan.md) · [Current limits](compatibility.md) · [Comparison inventory](#current-editor-inventory) · [Typing latency](#typing-in-a-10-mib-text-file) · [Build times](#checking-and-rebuilding-after-an-edit) · [How to run the comparisons](../tests/parity/README.md)

## Rust Red bugs

| Upstream issue | What happens in Rust Red at `705bf1bd` | Verified K1 behavior |
| --- | --- | --- |
| [#533](https://github.com/codersauce/red/issues/533) · Request | Vim leaves `"` unbound in Normal mode. Typing `"ap` appends a literal `p`. | K1 matches the default. Set [`vim_register_prefix = true`](#matching-rust-reds-default-keys) to use named registers. |
| [#535](https://github.com/codersauce/red/issues/535) | Following a type link from hover can put Vim’s cursor on the wrong character. | The cursor marks [the character that `x` deletes](#hover-help-and-the-vim-edit-position). |
| [#536](https://github.com/codersauce/red/issues/536) | After wheel scrolling in Helix, the cursor can show line 10 while edits land on line 7. | K1 [keeps the selection](#where-helix-edits-after-wheel-scrolling) and hides the cursor when the target scrolls offscreen. |
| [#546](https://github.com/codersauce/red/issues/546) | Typing `dd` just after Ctrl-T can delete a line before Document Symbols opens. | K1 [queues the filter for the picker](#keeping-document-symbols-input-out-of-the-file). Escape cancels the request. |
| [#547](https://github.com/codersauce/red/issues/547) | Filter keys can edit the file when the theme or buffer picker is disabled. | K1 [blocks typing and paste until Escape](#protecting-the-file-when-a-picker-is-unavailable). The picker stays disabled. |
| [#548](https://github.com/codersauce/red/issues/548) | Vim hides a NUL byte, so two edit targets can share a cursor cell. | K1 [shows a middle dot](#seeing-which-control-byte-an-edit-will-change) in Vim and Helix. |
| [#549](https://github.com/codersauce/red/issues/549) | Vim’s `$x` can target an invisible CR or CRLF line ending. | K1 [deletes the last visible character](#editing-the-last-visible-character) and preserves the line ending. |
| [#550](https://github.com/codersauce/red/issues/550) | A leading tab can make Visual Block delete text outside the highlight. | K1 [uses the same display columns](#matching-visual-block-highlights-to-edits) for highlighting and editing. |
| [#551](https://github.com/codersauce/red/issues/551) | An attached client can exit with status 1 after a successful `:wq`. | K1 [requires a confirmed close](#confirming-a-session-close-after-saving) before reporting success. |
| [#552](https://github.com/codersauce/red/issues/552) | A plugin can recover saved values after `remove --purge` and reinstall. | K1 [purges only the named plugin’s data](#purging-one-plugins-saved-data). |
| [#553](https://github.com/codersauce/red/issues/553) | Resizing with NeoTree above the editor can hide a file that still accepts edits. | K1 [shrinks the dock](#keeping-the-edit-target-visible-after-a-resize) to keep the edit target visible. |

<details>
<summary>Browse milestones by topic</summary>

| Area | Jump to a workflow |
| --- | --- |
| Vim and Helix | [Vim navigation](#vim-navigation-and-crlf-line-endings) · [Key hints](#key-hints-and-helix-selections) · [Mouse input](#scrolling-a-selection-beyond-a-window) · [Clipboard](#helix-clipboard-transfers-and-prompt-history) · [Scrolling](#vim-scrolling-in-split-windows) · [Reloads](#keeping-helix-selections-on-the-right-words-after-a-reload) |
| Files and search | [Find Files](#finding-files-by-name-or-path) · [Find in Files](#typing-into-find-in-files) · [Buffers](#switching-buffers-and-reopening-a-split) · [NeoTree](#opening-the-bundled-neotree-sidebar) · [Git changes](#inspecting-and-staging-local-git-changes) |
| Language servers | [Symbols](#keeping-document-symbols-input-out-of-the-file) · [References](#finding-references-while-the-language-server-is-busy) · [Diagnostics](#jumping-to-diagnostics-in-another-file) · [Completion](#typing-while-completion-results-arrive) · [Signature help](#signature-help-in-vim-and-helix) |
| Agent and inline assistance | [Workspace trust](#agent-conversations-and-workspace-trust) · [Approval input](#waiting-for-approval-choices-to-appear) · [Drafts](#saving-an-inline-draft-without-sending-it) · [File edits](#agent-edits-and-unsaved-work) · [History](#reverting-one-edit-from-history) |
| Plugins and sessions | [Messages and jobs](#searching-messages-and-reviewing-shell-jobs) · [Plugin activation](#starting-a-plugin-on-its-first-command-or-event) · [Lua reloads](#reloading-lua-plugins-and-opening-errors-at-their-source) · [Lua helpers](#lua-text-helpers-and-overlays) · [Panel restore](#restoring-lua-panels-after-their-rows-arrive) · [Large sessions](#reopening-large-sessions-and-preserving-the-last-split) · [Reconnect](#reconnecting-after-a-client-drops) |
| Appearance and platforms | [Themes](#theme-previews-and-saved-preferences) · [Status line](#status-line-colors-and-labels) · [Markdown](#markdown-in-split-windows) · [Desktop accessibility](#desktop-text-input-and-accessibility) · [Windows builds](#how-the-windows-build-works) |

</details>

## Current editor inventory

At `a5f31cd`, K1 moved the editor reference to [Rust Red `80d78e10`](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0). The [December 24 update](port-plan.md#december-24-update) spans 25 commits and 72 files. Counting repeated test names separately, 61 names entered the inventory and 12 left. The [current catalog](../tests/parity/catalog-current.json) covers 6,308 editor entries.

The [inventory tool](../tests/parity/inventory.py) selects the catalog and [its evidence](../tests/parity/evidence-current.json) with `--current`. It rejects evidence for a different Rust revision, including group results. Earlier checks do not count toward acceptance at this revision.

**The complete Rust terminal at `80d78e10` now builds for Apple Silicon and Linux x86-64.** The locked offline builds produced [two Mac terminal executables](#which-complete-mac-terminal-ran-each-comparison), [Mac Revide `946a8776be80`](#building-revide-at-80d78e10) and the [Linux terminal `3618bfeba7cc`](#building-the-complete-linux-terminal-at-80d78e10). Earlier results labeled “isolated Rust” used reduced terminal builds. The inventory retains those results at their original scope.

The runtime now uses [Rust source `b8d11d27`](#copying-a-selection-on-release-in-a-text-panel). Its 199 exported assets match [the earlier runtime at `ee5bda74`](#showing-the-document-symbols-filter-before-results-arrive). Four differ from the editor reference. The new panel copy setting and confirmations use a separate comparison build. The editor inventory remains at `80d78e10`.

| K1 revision | Editor entries | Partial | Unverified | Blocked |
| --- | ---: | ---: | ---: | ---: |
| `d902d9e` | 6,308 | 2,854 | 3,450 | 4 |
| `60e0a2d` | 6,308 | 2,750 | 3,554 | 4 |
| `c41e45e` | 6,308 | 2,669 | 3,635 | 4 |
| `8e21226` | 6,308 | 2,553 | 3,751 | 4 |
| `64dbc1b` | 6,308 | 2,432 | 3,872 | 4 |
| `ebef1aa` | 6,308 | 2,370 | 3,934 | 4 |
| `4762a02` | 6,308 | 2,234 | 4,070 | 4 |
| `9706b7b` | 6,308 | 2,091 | 4,213 | 4 |
| `fcd8a08` | 6,308 | 1,952 | 4,352 | 4 |
| `aa46e1e` | 6,308 | 1,734 | 4,570 | 4 |
| `50240c3` | 6,308 | 1,601 | 4,703 | 4 |
| `6f60684` | 6,308 | 1,338 | 4,966 | 4 |
| `99387d1` | 6,308 | 781 | 5,523 | 4 |
| `a5f31cd` | 6,308 | 684 | 5,620 | 4 |

At `d902d9e`, 104 new partial records brought the total to 2,144. They cover 33 editor actions and 71 Rust test counterparts. All 2,040 records from `ac6bf31` stayed unchanged. The 2,799 distinct test references resolved in 438 file revisions across 87 commits.

**Coverage by area at `d902d9e`.** All 264 Vim bindings and 109 Helix bindings have partial evidence. Overall, partial checks cover 1,718 of 1,807 entries outside the Rust tests and 1,136 of 4,501 Rust tests. No entry has full verification. The four blocked entries cover native Intel Mac and Windows execution. Both inventories still fail `--accept`.

| Area | Partial | Unverified | Blocked | Total |
| --- | ---: | ---: | ---: | ---: |
| Editor actions | 363 | 84 | 0 | 447 |
| CLI | 65 | 0 | 0 | 65 |
| Ex commands | 95 | 0 | 0 | 95 |
| Helix bindings | 109 | 0 | 0 | 109 |
| Vim bindings | 264 | 0 | 0 | 264 |
| Palette, settings and themes | 402 | 0 | 0 | 402 |
| Parsers | 9 | 0 | 0 | 9 |
| Plugin files, calls, events and Lua helpers | 323 | 0 | 0 | 323 |
| Syntax queries | 62 | 0 | 0 | 62 |
| Terminal and desktop builds | 4 | 0 | 4 | 8 |
| Workflows | 22 | 1 | 0 | 23 |
| Rust tests | 1,136 | 3,365 | 0 | 4,501 |

At `ac6bf31`, two references to the [panel clipboard checks](../tests/parity/panel_clipboard.py) were updated to point to the assertion helper. Both retained the tested revision `b793e3b` and its original results.

At `60e0a2d`, 81 new partial records brought the total to 2,040. The additions covered 45 editor actions and 36 Rust test counterparts, including 27 editing cases, five Revide cases and four Markdown panel cases. All 1,959 earlier records stayed unchanged. The 2,628 distinct test references resolved in 415 file revisions across 78 commits. Five scope tests and `make check` passed. Both area reports matched their inventory totals. Partial checks covered 1,685 of 1,807 entries outside the Rust tests and 1,065 of 4,501 Rust tests.

At `c41e45e`, 116 new partial records brought the total to 1,959. They covered 109 Rust tests and seven editor actions. All 1,843 earlier records stayed unchanged. The 2,434 distinct test references resolved in 392 file revisions across 74 commits. Both catalogs were regenerated and all five scope tests passed. Partial checks covered 1,640 of 1,807 entries outside the Rust tests and 1,029 of 4,501 Rust tests.

At `8e21226`, 121 new partial records brought the total to 1,843. The additions covered 82 Vim bindings, 26 editor actions and 13 Rust tests. All 1,722 earlier records stayed unchanged. The 2,113 distinct test references resolved in 363 file revisions across 66 commits. Partial checks covered 1,633 of 1,807 entries outside the Rust tests and 920 of 4,501 Rust tests.

The K1 comparisons used `258a56c` and `945e650`. In a separate locked offline run on Apple Silicon, the clean Rust `80d78e10` checkout passed all 13 individually selected tests. These comprised ten library tests, one CLI test and two movement tests. The run covered only those cases.

At `64dbc1b`, 62 new partial records brought the total to 1,722. All 1,660 earlier records stayed unchanged. The 1,984 distinct test references resolved in 343 file revisions across 64 commits. Five scope tests and `make check` passed. All 95 Ex commands had partial evidence. Partial checks covered 1,525 of 1,807 entries outside the Rust tests and 907 of 4,501 Rust tests.

At `ebef1aa`, 136 new records brought the total to 1,660. The additions covered 80 Rust tests, 30 actions, 18 Ex commands, five workflows, the Vim `Space ?` binding and the Linux terminal and GTK builds. All 1,524 earlier records stayed unchanged. The 1,821 distinct test references resolved in 315 file revisions across 59 commits. Five scope tests passed. Partial evidence covered 1,508 of 1,807 entries outside the Rust tests and 862 of 4,501 Rust tests.

At `4762a02`, the evidence file grew by 147 records to 1,524. Four additions describe Git and Document Symbols files already counted in the plugin group. These records replace the group result for those files, so **143 additional entries** gained partial coverage. The other 61 plugin files still use the group result.

Four records gained updated evidence while keeping their earlier test references. The remaining 1,373 records stayed unchanged. The 1,605 distinct test references resolved in 273 file revisions across 51 commits. Five scope tests passed and both area reports matched their inventory totals. Of the 4,070 unverified entries, 3,719 were Rust tests and 351 fell in other areas.

At `9706b7b`, 139 new partial records brought the total to 1,377. All 1,238 earlier records stayed unchanged. The 1,285 distinct test references resolved in 228 file revisions across 40 commits. Five scope tests passed. Both inventories failed `--accept`.

All 62 syntax queries had partial evidence at `9706b7b`. The [incompatible parser cases](#selecting-helix-functions-with-the-documents-own-language-rules) cover only fallback and error handling. Successful use with those languages’ own grammars still needs separate checks. At that revision, 204 editor actions, 62 Ex commands, 179 Vim bindings, 14 workflows and 660 Rust tests had partial coverage.

At `fcd8a08`, 218 new individual records brought the total to 1,238. All 1,020 earlier records stayed unchanged. The 1,156 distinct test references resolved in 207 file revisions across 37 commits. Five scope tests and both catalog checks passed. Both inventories failed `--accept`. Partial coverage then included 194 editor actions, 59 Ex commands, 169 Vim bindings and 606 Rust tests. Of the 4,352 unverified entries, 3,895 were Rust tests and 457 fell in other areas.

At `aa46e1e`, 133 new partial records brought the total to 1,020. All 887 earlier records stayed unchanged. The 873 distinct test references resolved in 159 file revisions across 31 commits. All 30 [Vim Ctrl-W bindings](#checking-all-30-vim-ctrl-w-bindings) and nine Vim Insert bindings gained partial coverage. The historical inventory stayed unchanged.

| Selected areas | Partial at `50240c3` | Partial at `aa46e1e` | Unverified at `aa46e1e` | Total |
| --- | ---: | ---: | ---: | ---: |
| Helix bindings | 109 | 109 | 0 | 109 |
| Vim bindings | 121 | 167 | 97 | 264 |
| Editor actions | 141 | 161 | 286 | 447 |
| Rust tests | 427 | 494 | 4,007 | 4,501 |

At `50240c3`, 263 new partial records brought the total to 887. All 624 earlier records stayed unchanged. The 720 distinct test references resolved in 139 file revisions across 24 commits. All 109 Helix host bindings gained interactive comparisons. Each remains partial.

Five scope tests passed at `50240c3`. The current and historical reports both passed their area checks. Both inventories failed `--accept`.

At `6f60684`, 127 new records brought the total to 624. All 497 previous records stayed unchanged. The 567 distinct test references resolved in 99 file revisions across 17 commits.

**Why 127 records added 557 partial entries.** Five group records cover 435 items across the command palette (112), plugin host calls (149), Lua helpers (59), events (50) and bundled plugin files (65). The other 122 records cover individual checks, including shared history, language servers, commands and panels. Catalog descriptions, examples and file comparisons give partial coverage. Running each command and testing each event’s delivery require separate evidence.

At `cc850ba`, the [inventory report](../tests/parity/README.md) gained `--by-area`. Its totals matched the CSV for both the current and historical inventories. At `6f60684`, 4,124 of the 4,966 unverified entries were Rust test cases. Five scope tests passed and both inventories failed `--accept`.

At `99387d1`, the inventory added 97 partial records for recovery, language and editing checks. The 400 earlier records stayed unchanged. The 497 records cite 397 distinct test references, verified in 56 file revisions across seven commits. The scope checks and both inventory reports passed. Acceptance remains open.

At `a5f31cd`, all 400 initial records came from fresh checks at `d75eddc`. Their 281 distinct test references resolved in 31 files at that commit. Two group records cover 156 settings and 134 themes, so the number of entries exceeds the number of records. The four blocked checks cover terminal and desktop execution on Intel Macs and native Windows. The 474 excluded Husk entries fall outside the editor count.

The isolated terminal (`a2a0fabe082a`) reported version 0.17.0. All 503 retained package identities and checksums matched the 817-entry lockfile. Wasmtime 48.0.12 was initially unavailable. At 01:16 UTC on December 24, the configured registry also lacked Vimlet 0.2.2 for the [later update](https://github.com/codersauce/red/commit/df7fd7f5f231f121f68b1f6078eefc00ed416781) at `df7fd7f5`. A [later dependency check](#updated-rust-dependency-check) resolved the locked tree for `80d78e10`. The newer source revisions remain outside this inventory.

### Editor inventory at a9af0d1f

At `064ced4`, the reference moved to [Rust Red 0.17.0](https://github.com/codersauce/red/tree/a9af0d1feee8557da3e30a3a2dbe9032c2eae77c). The [six intervening commits](port-plan.md#red-0170) added 17 editor entries and removed none. The catalog and evidence preserved at K1 `1828ff8` cover 6,259 editor entries, with 482 excluded entries outside that count.

| K1 revision | Editor entries | Partial | Unverified | Blocked |
| --- | ---: | ---: | ---: | ---: |
| `64eae66` | 6,259 | 1,879 | 4,376 | 4 |
| `4454a15` | 6,259 | 1,822 | 4,433 | 4 |
| `40f9d05` | 6,259 | 1,753 | 4,502 | 4 |
| `19006a7` | 6,259 | 1,696 | 4,559 | 4 |
| `347e84f` | 6,259 | 1,651 | 4,604 | 4 |
| `3e9670c` | 6,259 | 1,485 | 4,770 | 4 |
| `1726563` | 6,259 | 1,389 | 4,866 | 4 |
| `b390ede` | 6,259 | 1,046 | 5,209 | 4 |
| `4eafef8` | 6,259 | 797 | 5,458 | 4 |
| `f05445f` | 6,259 | 668 | 5,587 | 4 |

At `64eae66`, the inventory added 57 partial records for keyboard input and language workflows. All 1,534 earlier records stayed unchanged. The 1,591 records cite 1,328 distinct test references, verified in 333 file revisions across 64 commits. The scope checks and both inventory reports passed. Acceptance remains open.

At `4454a15`, the inventory added 69 partial records and kept all 1,465 earlier records unchanged. The 1,534 records cited 1,241 distinct test references in 308 file revisions across 58 commits. All four scope tests, both catalog checks and `make check` passed. The `--accept` check rejected incomplete coverage.

At `40f9d05`, the inventory added 57 partial records and preserved all 1,408 earlier records. The 1,465 records cited 1,081 distinct test references in 277 file revisions across 50 commits.

At `19006a7`, the inventory added 45 partial records and kept the 1,363 records from the preceding revision unchanged. The 1,408 records cited 975 distinct test references in 257 file revisions across 47 K1 commits. Both catalog checks, four scope tests and `make check` passed. The `--accept` check rejected incomplete coverage.

At `347e84f`, the inventory added 166 partial records and preserved all 1,197 earlier records. The 1,363 records cited 900 distinct test references in 240 file revisions across 39 K1 commits. At `5da3876`, one reference changed when the first-row comparison moved to a shared helper.

At `3e9670c`, the inventory added 96 records and preserved all 1,101 earlier records. The 1,197 records cited 751 distinct test references in 210 file revisions across 32 K1 commits. Four scope tests and both catalog checks passed. The acceptance check rejected incomplete coverage.

At `1726563`, the inventory added 343 partial records and preserved all 758 earlier records. Of 210 [Rust test functions](#checking-mixed-editor-actions-against-rust-test-assertions) with portable checks, 185 gained new records and 25 were already represented. The 1,101 records cited 670 distinct test references in 186 file revisions across 23 K1 commits.

The current and historical comparisons, four scope tests and `make check` passed at that revision. The `--accept` check still failed.

At `b390ede`, the inventory added 249 partial records and preserved all 509 previous records. The 430 distinct test references in the 758 records resolved across 17 K1 revisions. Both inventory reports, four scope tests and `make check` passed.

The evidence includes 67 offline plugin groups at `ebbae10` and 32 local Agent and inline groups at `a598764` against isolated Rust `a9af0d1f`. The plugin failure cases matched 42 of 46 screens exactly and all 11 jumps to source. Four screens differed in host stack frames.

At `4eafef8`, 129 new partial records brought the total to 509. The earlier 380 records stayed unchanged. The 59 distinct test references in the additions resolved at six K1 revisions.

At `f05445f`, all 238 distinct test references in 380 evidence records resolved across three K1 revisions. Group records cover multiple entries, including 156 settings, 134 themes and five shell completion formats. These counts do not measure a percentage of the editor completed.

Fresh checks covered both protocol v5 client directions, 16 directory restores, transfers with 502 and 1,024 buffers, 406 plugin authoring cases and all 21 recovery groups.

Rust Red’s main branch still pointed to `a9af0d1f` at 20:46 UTC on December 23. A full locked build at 20:46 UTC still stopped because the configured registry lacked Wasmtime 48.0.12. The same dependency blocked earlier attempts at 04:37, 08:39, 10:11, 12:19, 14:58, 16:08–16:09, 17:46, 18:56 and 19:46 UTC. The isolated terminal executable (digest prefix `76f3ad203e4f`) retained 493 dependency identities with the same exclusions as the [earlier terminal build](#testing-the-updated-rust-editor). Of the 61 files in this update, 59 matched upstream byte for byte, including every changed editor source file.

The [published Apple Silicon release](https://github.com/codersauce/red/releases/tag/v0.17.0) provides a second reference. Its tag, `4da31e70`, differs from `a9af0d1f` in [16 files](https://github.com/codersauce/red/compare/4da31e705ffa49919166cee24d485f17c1e9b531...a9af0d1feee8557da3e30a3a2dbe9032c2eae77c). Verification covered the signed checksum list, release archive (digest prefix `744772e5d536`) and terminal executable (`3f2813b1001f`). Release comparisons stay separate from the current inventory.

### Editor inventory at ec516f8d

At `08bc618`, K1 pinned [Rust Red `ec516f8d`](https://github.com/codersauce/red/tree/ec516f8d5b57db916f0bbb2ecfc8f4183009ff87) for editor comparisons, CI and imported assets. The [catalog and evidence at `7b88437`](https://github.com/fcoury/red-k1/tree/7b884376dd1bab6e32e94cd79f3a0908da285147/tests/parity) preserve the results for that revision. The first records covered [recovery](#resuming-a-draft-while-another-editor-is-open) at `cbf477a`.

| K1 revision | Editor entries | Partial | Unverified | Blocked |
| --- | ---: | ---: | ---: | ---: |
| `7b88437` | 6,242 | 647 | 5,591 | 4 |
| `0f50446` | 6,242 | 578 | 5,660 | 4 |

At `7b88437`, 69 new partial records brought the total to 360 records. All 291 earlier records stayed unchanged. The 203 distinct test references resolved across six K1 revisions. The `--accept` check failed at this revision.

The 291 records at `0f50446` include all 17 earlier records unchanged. The 142 distinct test references resolved across three K1 revisions. The inventory expands shared checks across groups of settings, themes and shell completions.

Against the isolated Rust `ec516f8d` terminal, 11,041 key states matched directly and 43 corrections passed separate checks. At `08bc618`, 79 groups passed for comments, reflow, mapped edits, positions and repeat. At `a41be45`, 28 groups passed for inline prompts, clipboard, configuration, Agent and annotations.

## 25 December 2026

### Keeping an unchanged image in the terminal during refresh

With a 128×128 PNG in Kitty, Ctrl-L and `Q` mapped to `Refresh` each sent the following output per refresh in the Mac development check.

| Terminal | Total bytes | Image packets | Image uploads |
| --- | ---: | ---: | ---: |
| K1 `48a5932` | 90,414 | 24 | 1 |
| K1 `971b5fc` (tree `61e623e3683d`) | 22 | 0 | 0 |
| Complete Rust `80d78e10` and published Red 0.17.0, each | 6 | 0 | 0 |

Ctrl-F removes only the placement. Ctrl-B restores it without another upload. Resizing still deletes, uploads and places the image. After correcting the [test](../tests/parity/terminal_graphics.py) to expect `None` for an absent prefix, the old executable failed the new check again.

The revised build matched 72 of 76 Kitty stages directly against each Rust reference, with one split and three separate crop checks. The remaining [graphics counts](#checking-search-highlights-before-the-next-redraw) matched the `9df9c39` run. Five more image cases including the keymap overlay covered 42 direct screens, two controls and four exact saves per editor.

All four focused groups against `7f2a213e0d81` passed. Four count histories matched 64 screens and eight saves, one label history matched 13 screens and two saves, and the key hint checks matched 36 frames including 32 styled popups. K1 passed `make check`, nine focused tests and 1,104 sanitizer tests.

### Keeping the first text row visible when paging through Markdown

At `48a5932` (tree `b30ccfa061cf`), Ctrl-F and Ctrl-B apply the scroll margin to the displayed height of pictures, tables and diagrams. The `H` motion fits that margin to the available screen. The first [regression test](../tests/scroll.k1) found row 13 at the top where it expected row 16, as in the [earlier image comparison](#checking-search-highlights-before-the-next-redraw).

The optimized Mac development build ran 12 histories against each of complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. All six groups against the complete build and all five against the release passed. Each comparison included 98 direct [image screen matches](../tests/parity/markdown_images.py) and three independent top-row checks, plus ten direct matches each for [tables](../tests/parity/markdown_tables.py) and [diagrams](../tests/parity/markdown_blocks.py).

Two strict edit histories matched 17 of 19 frames and all four saves per editor. K1 kept the text of rows 16 and 11 visible throughout the respective edits. The checks used `H` to reach the first text row, deleted its first character with `x`, saved, undid and saved again. K1 passed `make check`, 22 focused checks and 1,103 sanitizer tests.

The wider optimized Mac development run against `7f2a213e0d81` passed 104 of 104 groups across seven suites and 611 histories. The wrapping controls checked literal text. Viewport bindings used eight extra reference runs and wrapped jumps used four additional reference writes.

| Suite | Histories | Direct screen matches | Separate checks | Saves per editor |
| --- | ---: | ---: | ---: | ---: |
| [Pictures](../tests/parity/markdown_images.py) | 71 | 642 | 14 | 20 |
| [Tables](../tests/parity/markdown_tables.py) | 93 | 640 | 39 | 40 |
| [Blocks](../tests/parity/markdown_blocks.py) | 86 | 908 | 28 | 40 |
| [Scrolling](../tests/parity/scrolling.py) | 77 | 971 | 3 | 24 |
| [Viewport bindings](../tests/parity/mapped_viewport.py) | 81 | 549 | 48 | 162 |
| [Wrapped jumps](../tests/parity/wrapped_jumps.py) | 162 | 806 | 2 | 324 |
| [Wrapping](../tests/parity/markdown_wrap.py) | 41 | 450 | 12 | 32 |

The frozen Apple Silicon archive at `48a5932` (terminal SHA-256 prefix `cb761ae61e37`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. The ordinary, optimized and sanitizer runs each passed 1,103 tests. Of 651 process tests, 648 passed and three skipped in 278.905 seconds. Strict verification of the ad hoc signature and hidden AppKit checks passed, including wheel input and a 1080×680 capture. The benchmark took 1,902 ms for 100,000 moves and redraws with a guest and other checks active.

### Checking search highlights before the next redraw

At `9df9c39` (tree `ce88cd72`), the bundled `cool_search` plugin clears the previous highlight on an ordinary Normal-mode cursor move or entry into Insert mode. A counted search such as `2n` keeps the latest match highlighted. A disabled or replaced plugin keeps its own behavior. The [frame driver](../tests/parity/search_frames.py) checks the first reply to each key.

The first Mac development comparisons against complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0 matched 18 of 28 immediate screen sequences and all 56 saves per editor. Subsequent runs matched 27 and then all 28 sequences, covering 452 frames per reference.

The first change to the bundled listener passed 90 settled screen checks but missed two of 35 [event histories](../tests/parity/search_events.py). A typed repeat produced an extra clear, and events arrived in a different order on entry to Insert. Checks for pending input, explicit clearing and disabled or custom listeners initially passed seven of eight cases. The `fe` case sent an incorrect word-end indication. Both initial explicit `:noh` probes missed notifications.

Before the final identity check, both references covered 64 histories with 1,020 direct frames, ten controls and 128 saves per editor. All ten control frames differed in the raw comparison. Another 26 multiple-cursor clipboard histories covered 372 frames, 26 events and 52 saves per editor. The focused run passed 28 process tests. The listener checks covered 45 histories with 336 reference events and 90 settled screens.

**Capturing the first pane’s identity.** The original development run passed 13 of 14 listener groups. The [file-switch test](../tests/parity/cursor_switch.py) saw a shorter event trace. The earlier `059071a` archive and the development build before the fix each repeated 30 switches against the complete Rust terminal. Both missed the same 20 cases across four current-window variants repeated five times each. The split controls passed. All 15 additional edit targets matched on file contents and undo.

A trace showed why a pending `EnterMode` read could be discarded. By the time `ShowTrace` ran, the first pane had acquired an ID. The document and revision were unchanged. A new test reproduced the failure. K1 now [assigns the pane ID when capturing the snapshot](../services/plugin-snapshot.k1). A real revision change still invalidates the read.

The final optimized Mac development build passed all 24 repeated switches. The older archive passed eight of 24. K1 also passed 32 focused checks and 1,102 sanitizer tests.

- Against `7f2a213e0d81`, all 14 groups passed. They covered 18 file switches and 65 events with three cursor snapshots each, 12 plugin cases, 45 search histories with 336 callbacks and 90 settled screens.
- Against published Red 0.17.0, all 13 groups passed, including the same switches, 64 immediate search histories and 26 clipboard histories.

The frozen Apple Silicon archive at `9df9c39` (terminal SHA-256 prefix `afe88d241e3c`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. The ordinary, optimized and sanitizer runs passed 1,102 tests each. Of 651 process tests, 648 passed and three skipped in 289.430 seconds. The desktop passed strict verification of its ad hoc signature and hidden AppKit checks, including native input, wheel movement and a 1080×680 capture. The benchmark took 1,891 ms for 100,000 moves and redraws with a guest and other checks active.

The unchanged `9df9c39` terminal (`afe88d241e3c`) passed all 39 groups against the complete Mac terminal (`7f2a213e0d81`). The earlier development comparison passed 29 of 29 groups with 85 multiple-cursor histories, 125 clipboard histories and 64 immediate search histories. Two cases excluded from that development run passed separately.

| Frozen Mac suite | Results |
| --- | --- |
| [Cursor switches](../tests/parity/cursor_switch.py) | 18 switches and 65 events with three cursor readings each |
| [Search events](../tests/parity/search_events.py) | 45 histories and 336 callback events |
| [Search views](../tests/parity/search_views.py) | 90 settled screens |
| [Plugin events](../tests/parity/plugin_events.py) | 12 histories |
| [Immediate search frames](../tests/parity/search_frames.py) | 64 histories, 1,020 direct frames, ten controls and 128 saves per editor |
| [Vim clipboard](../tests/parity/vim_clipboard.py) | 126 histories, 1,539 styled frames, 118 effects and 252 saves per editor. Includes five blank-line controls, two empty-paste controls and six separately checked selection frames. |
| [Multiple-cursor writes](../tests/parity/multi_cursor_writes.py) | 86 histories, 749 grids and 172 saves per editor |

**Image checks on the same Mac archive.** Against `7f2a213e0d81`, the [terminal graphics comparison](../tests/parity/terminal_graphics.py) covered three startup cases with two corrections, six saves, six undos and four cell sizes. Kitty matched 64 of 68 stages directly, with one split and three crops checked separately. The iTerm2 results included 49 matches and one separate sizing check. Sixel had 15 matches and 35 sizing checks. Thirteen mode and shutdown checks passed. Three invalid images displayed error labels and transmitted no pixels.

The initial Markdown image comparison passed 12 of 13 groups. All 130 [remote image screens](../tests/parity/markdown_remote.py) matched with 21 saves. Of 587 [image screens](../tests/parity/markdown_images.py), 573 matched directly, 12 had separate top-row checks and two differed. All 16 saves per editor matched.

Both differences came from the `tall-page` case. The second Ctrl-F put row 13 at the top instead of row 16. After `G` then Ctrl-B, the top row was 30 instead of 27. Both results repeated in three cycles on `2c40666` and `9df9c39` against the complete Rust terminal and published Red 0.17.0. Among the earlier revisions checked, `3816c65` matched and `161d663` reproduced the differences.

The Windows x64 console (`e7a63d6d3aba`) and GUI (`e2b04e76093d`) and the Intel Mac terminal (`f0eee80fae4b`) and desktop (`50d4eb4e1762`) passed static checks without execution.

### Joining lines within the selected rows

At `059071a` (tree `10be7c65`), a count on a Visual join applies once within the selected rows. A successful join returns to Normal mode, including when a function key invokes it. If joining or deleting text forms one combined character, the next edit starts after that character.

| Vim command | Spacing |
| --- | --- |
| `J` | Removes leading ASCII spaces and tabs from the next line, keeps Unicode spaces and skips the extra space at an empty boundary. |
| `:join` or a direct `JoinLines` binding | Trims Unicode whitespace and can add a space at an empty boundary. |
| `gJ` or `:join!` | Removes the line break and leaves the text on either side intact. |

In the first Mac development probe against complete Rust `80d78e10` (`7f2a213e0d81`), 137 of 216 histories matched exactly. The first save matched in 159 and undo matched in 205. A separate 54 edit histories initially matched 18 first saves and all 54 undos. Both saves later matched in all 54, with some display differences remaining. Thirty follow-up cases for direct bindings matched each Rust reference.

Two of the first 12 join tests failed. A combined-character check also found the cursor at offset zero instead of three. The final build passed `make check`, 46 focused tests and 1,100 sanitizer tests. Thirteen key suites gave 30,170 direct matches and 311 independent checks.

The final [join driver](../tests/parity/vim_joins.py) ran 167 histories against each of the complete Rust terminal and published Red 0.17.0. Each run checked 1,983 direct frames, 84 paired frames, 36 single-join controls, 40 marker frames and 334 K1 saves. A seven-case strict sample retained four join differences and three marker differences.

The separate Mac development comparison against the complete Rust terminal passed 31 of 31 groups. It covered 152 mapped edits with 894 screens and 304 saves, ten binding histories with 62 screens and 20 saves, and 87 Ex screens. The 26 repeat histories covered 225 screens and 104 saves, including #535 and a short-change control. The 60 Visual restore histories checked 516 screens and 124 saves, including six #550 controls. Five Insert histories matched 52 screens and 20 saves per editor.

**Apple Silicon archive.** The frozen `059071a` terminal (`92538048abe5`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks, 63 replays and 1,100 tests in each ordinary, optimized and sanitizer run. The process suite passed 648 with three skips in 278.391 seconds. Strict signature verification and hidden AppKit checks passed with wheel and text input and a 1080×680 capture. The benchmark took 1,961 ms for 100,000 moves and redraws with a guest active.

The frozen rerun passed 19 of 19 groups against `7f2a213e0d81`. It repeated all 167 join histories with the same screen, control and save counts.

### Restoring a Visual selection after formatting

At `e29d6a8` (tree `7627689d`), Vim’s `gv` restores the original columns within the rows formatted by `gq`. A whole-line edit ends before the next untouched row. For example, select the lines `one` and `two` above `KEEP`, format with `gq`, restore with `gv` and delete. The [selection check](../tests/reflow.k1) verifies that `KEEP` survives, including after undo and redo.

Two new reflow tests failed before the change. For an interior range, the undo record now includes the complete LF or CRLF boundary. At the end of the document, the last line ending stays outside the replacement, preserving even a final lone CR. Further [restoration checks](../tests/visual-restore.k1) cover dot-repeat, saved session marks and macro playback.

In the Mac development macro fixture both editors landed on line two after two undos. The saved bytes were checked for LF and CRLF before the driver added `gg` to return to the first line.

**Exploratory Mac checks.** The first 1,088 histories matched 6,237 of 6,732 raw key states. A separate 256 histories matched 1,042 of 1,504 states. After correcting the range boundary, 8,118 of the combined 8,236 states matched. Only the Visual marks still differed at that stage. In 132 additional deletion histories per reference, 78 saves matched directly and 54 used separate checks for the protected rows. All 132 undos matched.

Before final cleanup, the Mac development build passed 44 of 44 groups against complete Rust `80d78e10`. These included 21 [Visual reflow histories](../tests/parity/visual_reflow.py) and the following cases. Screen totals include the indicated controls.

| Suite | Histories | Screens | Saves | Controls |
| --- | ---: | ---: | ---: | --- |
| Comments | 139 | 778 | 278 | 10 checks for #548 |
| Visual restore | 76 | 652 | 156 | 6 checks for #550 |
| Paste | 172 | 1,204 | 344 | |
| Repeat | 58 | 492 | 232 | One check for #535 and three other controls |

The final optimized development build passed seven of seven groups against each of `7f2a213e0d81` and published Red 0.17.0. The 22 reflow histories matched 123 screens and 44 saves per editor. The 21 new restoration histories matched 194 frames directly and 189 against fresh selections of the intended rows, with 42 K1 saves. Before cleanup, strict comparison retained differences in all 21 histories.

K1 passed 30 focused checks, `make check` and 1,094 sanitizer tests. The 13 key suites initially flagged 195 additional selection-end checks, including 162 for put commands. The final run matched 30,102 states directly and verified 311 separately.

The frozen Apple Silicon archive at `e29d6a8` (terminal SHA-256 prefix `f41226bd83a5`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. The ordinary, optimized and sanitizer runs each passed 1,094 tests. The process suite passed 648 with three skips in 278.047 seconds. Strict signature verification and hidden AppKit checks passed with wheel and text input and a 1080×680 capture. The benchmark took 2,126 ms for 100,000 moves and redraws with a Debian guest active.

The frozen terminal (`f41226bd83a5`) passed 41 of 41 groups against `7f2a213e0d81`. It regrouped the earlier 44 development groups into the same five suites and 466 histories. The counts and controls stayed the same, including fresh selections for all 21 Visual reflow cases.

**Debian 12 at `e29d6a8`.** The four-vCPU guest reported `PROCESS_FAILED` solely because of an additional Kitty comparison. The process suite itself passed 644 tests with seven skips in 577.746 seconds. The guest verified 1,878 inputs. Both self-checks, including the 128 MiB run, passed along with 22 keyboard checks and 1,093 tests per configuration across ordinary, optimized and sanitizer runs. The host verified package `0970c80ecd57` and the matching built and installed terminal (`7ebc960e9874`). Both passed 63 replays and the installed terminal passed self-check.

Separate checks against the complete Linux Rust `80d78e10` terminal covered these cases.

- The 21 Visual reflow histories matched 194 screens directly and 189 through fresh selections, with 42 K1 saves.
- Fourteen operator histories matched 167 frames and 28 saves per editor. Eleven clipboard histories checked 141 frames, two clipboard effects and 22 saves per editor.
- The Sixel probe covered 50 stages with 35 separate controls. Kitty matched 62 of 68 stages directly and checked one split and three crops separately.

Two Kitty scroll steps differed in packet count. At step six Rust sent zero packets and K1 sent one. At step seven Rust sent two and K1 sent one. Neither editor uploaded an image in either step. The cause remains open.

**Kitty-only repeats.** Five traced pairs with the original Debian executable and driver each recorded 33 commands per editor and passed all 12 scroll stages. The full Kitty rerun matched 64 stages directly and checked one split and three crops separately, covering all 68 stages.

In a separate Mac diagnostic, the test paused only the private editor process before sending `G` and resumed it after 179 ms. The original driver treated 120 ms of silence as the end of a response. In all three trials per editor, it saw no packet after `G`. After `gg` it saw two packets from Rust `7f2a213e0d81` and one from the K1 development build.

The [test-only change](../tests/parity/terminal_graphics.py) at `e86207e` waits for the image placement to be deleted after `G` and restored after `gg`. Deadlines stayed unchanged. All three delayed trials per Mac editor then showed one deletion followed by one placement. The full Mac run at `e29d6a8` matched 64 stages directly with one split and three crop controls.

The unchanged Debian terminal (`7ebc960e9874`) repeated the five traced pairs and all 68 Kitty stages with only that driver replaced (SHA-256 prefix `9bd709fa4eff`). The results again showed 33 commands per editor in each pair and 64 direct matches plus four controls. These repeats cover Kitty only. The initial guest failure was untraced.

### Editing the last sentence and placing the cursor after a linewise paste

At `6236e2f` (tree `e0b54d99`), Vim’s forward sentence and paragraph operators include the final displayed character or trailing newline when they reach the end of the file. A blocked backward motion at the start leaves the text intact. The [operator tests](../tests/prose.k1) check the register, undo and redo as well as the text.

After a linewise paste, `p` and a printable key such as `Q` mapped to `Paste` place the cursor in column one. With F12 mapped to the same action, the cursor goes to the first nonblank character or column one on a blank line. Pasting an empty line below a final line with no newline adds the missing separator. The [paste tests](../tests/paste-indent.k1) check the visible destination.

A temporary key comparison covered 1,920 histories and 12,702 key states. Matches rose from 10,299 to 12,699 after the operator changes, then to all 12,702 after the blank-line correction. An initial live run against complete Rust `80d78e10` matched 54 of 96 histories. The revised Mac development build matched all 96 against both that terminal and published Red 0.17.0.

Separate linewise trials against each reference matched 60 LF cases and retained 12 CRLF file differences. The 27 new permanent histories matched 327 frames and 54 saves per editor against each reference. K1 passed `make check` and 1,088 sanitizer tests. The 13 key suites yielded 30,235 direct matches and 116 independent controls.

The final Mac development comparison passed all 54 groups against `7f2a213e0d81`.

| Suite | Histories | Frames | Saves per editor | Additional checks |
| --- | ---: | ---: | ---: | --- |
| [Vim clipboard](../tests/parity/vim_clipboard.py) | 115 | 1,378 | 230 | 112 clipboard effects, with separate controls retained |
| [Operator boundaries](../tests/parity/vim_operator_edges.py) | 174 | 2,147 | 348 | |
| [Text objects](../tests/parity/vim_objects.py) | 55 | 365 | 110 | |
| [Prose](../tests/parity/prose_writes.py) | 74 | 538 | 148 | Frame count includes 33 CRLF controls |

The frozen Apple Silicon archive at `6236e2f` (terminal SHA-256 prefix `df2350f32de7`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks, 63 replays and 1,088 tests in each ordinary, optimized and sanitizer run. The process suite passed 648 with three skips in 282.642 seconds. Strict signature verification and hidden AppKit checks passed with wheel and text input and a 1080×680 capture. The benchmark took 2,045 ms for 100,000 moves and redraws with a guest and other checks running.

The frozen terminal passed 44 of 44 comparison groups against `7f2a213e0d81`. The run regrouped the same 418 histories from the 54 development groups above. The screen, clipboard, control and save counts stayed the same.

The Intel Mac terminal (`aff00cdc00c0`) and desktop (`2da9867476ce`) and the Windows x64 console (`02a1267a893e`) and GUI (`5888b4f8639b`) passed static checks without execution.

The unchanged Windows pair at `6236e2f` later passed the offline Wine 8 smoke tests. These covered the private console, a Helix shell pipe, workers, session authentication, desktop captures, tools, 26 cleanup folders and prepared split and draft recovery with 1,010 bytes. All seven inputs and ten export hashes were checked. The host verified the 1072×634 frame (`5fa980dec9c0`) and checked colors, row seams, orientation and transparency in the 160×168 picture (`28ab2a949609`). This run did not test native Windows or line joins specifically.

### Leaving the current Vim line intact when a motion is blocked

At `e190491` (tree `1ab0d63e`), `dk` on the first line stops when the cursor cannot move up. The earlier K1 build deleted that line. On an empty line, `C` and `c$` enter Insert mode while preserving the previous yank and avoiding an empty clipboard write.

The Mac development probes against complete Rust `80d78e10` (`7f2a213e0d81`) moved from 63 to 108 matches out of 108 vertical cases. Other operator checks went from 33 to 125 and then all 126. A set with a prior search went from 89 to 259 of 259. The first grouped run passed 17 of 18 groups. The remaining fixture expected the wrong capitalization on the first row. Only that expectation changed.

The final checks ran against both the complete terminal and published Red 0.17.0. Each comparison covered the following.

- The [operator checks](../tests/parity/vim_operator_edges.py) matched 1,937 styled frames and 312 saves per editor across 156 histories.
- The [clipboard checks](../tests/parity/vim_clipboard.py) covered 106 cases, 1,261 frames, 112 clipboard events and 212 saves per editor, including independent controls. A strict sample of six cases retained 19 differences.

The complete terminal also matched 365 screens and 110 saves per editor in 55 [Vim object histories](../tests/parity/vim_objects.py). K1 passed `make check` and 1,083 sanitizer tests. Thirteen key suites produced 29,143 direct matches and 116 independent checks.

**Open cases.** A temporary backward-word comparison covered 1,785 histories. Direct matches rose from 8,559 to 11,616 of 11,985 key states. The remaining 369 differences involved caret positions on CRLF lines. Text matched throughout that probe. Other exploratory differences in prose movement and undo remain open.

The frozen Apple Silicon archive at `e190491` (terminal SHA-256 prefix `a8fbee5dda5d`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks, 63 replays and 1,083 tests in each ordinary, optimized and sanitizer run. The process suite passed 648 with three skips in 280.528 seconds. Strict signature verification and hidden AppKit checks passed with wheel and text input and a 1080×680 capture. The benchmark took 2,539 ms for 100,000 moves and redraws with a Debian guest and other checks active.

The same terminal passed all 33 groups against `7f2a213e0d81`. The 106 clipboard histories repeated the earlier controls across 1,261 frames, 112 clipboard events and 212 saves per editor. The 156 operator histories matched 1,937 frames and 312 saves per editor. The 55 object histories matched 365 frames and 110 saves per editor.

### Running three Windows builds under Wine 8

An offline x86-64 QEMU guest ran the unchanged Windows console and desktop pairs under Wine 8. For each pair, seven input hashes passed verification. The host verified the two exported images by digest and checked the picture pixels.

| K1 revision | 1072×634 frame SHA-256 prefix | 160×168 picture SHA-256 prefix |
| --- | --- | --- |
| [`78e00dd`](#marking-pasted-text-before-terminal-startup-queries) | `d3fc2f1dea8d` | `0378cf2d5285` |
| [`7f269d2`](#checking-permissions-before-moving-a-workspace-file) | `6ac8285f7760` | `2f277373b30a` |
| [`e91ca03`](#restoring-the-terminal-when-an-output-reader-stalls) | `5a0e821dbdd9` | `bde90e6736c8` |

Each run passed console, Ex, file, self-check, worker, export and tool checks, seven filetype reports and two Lua checks. The session checks covered cleanup across 26 folders, preservation of a 1,010-byte recovery draft and distinct names `trial` and `Trial`. The scope was Windows binaries under Wine. It excluded POSIX shutdown, `chmod` and native Windows execution.

### Checking the order of Vim clipboard data across multiple cursors

The first 15 temporary Mac probes against each Rust reference matched 14 cases directly. All 15 matched the saved bytes and clipboard events. The test-only change at `2883936` added 11 permanent [Vim clipboard cases](../tests/parity/vim_clipboard.py), including ordered selections, skipped matches and pasting across two lines.

The `2c40666` development build ran 100 histories against each of complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Each run checked 1,183 styled frames, 109 clipboard effects and 200 saves per editor. These totals include two empty-paste controls and six separately checked selection frames. The clipboard stayed in memory.

In strict mode, `multi-two-lines` differed on one highlight frame out of 12. The single read and both saves matched. K1 passed `make check` and 27 sanitizer tests.

### Preserving the bottom edge of a cropped image

At `2c40666` (tree `f7dcabd0`), K1 [calculates the two visible edges](../screen/graphics.k1) before taking their difference. Rounding each row’s height first could discard the last pixels. In a 128-pixel image displayed over 15 rows, pressing `j` moved the crop start to pixel 8. The visible height increased from 112 to 120 pixels, reaching the bottom. In a 16-pixel image the start stayed at pixel 1 and the visible height increased from 14 to 15.

An isolated helper compared K1’s `pixels` calculation with the unmodified `KittySourceRect` and `kitty_source_rect` definitions from Rust `49ded77d`. For images spanning 1 through 64 rows it tested every nonempty consecutive range at 16 pixel heights from 1 through 4,096. All 732,160 pairs of offsets and heights matched. The Mac development build passed `make check` and 1,080 sanitizer tests.

A separate `80d78e10` build combined the [Sixel changes from #595](#sizing-sixel-images-to-the-terminal-grid) with the new crop calculation. The Rust change covered one source file with 30 additions and 19 deletions and retained the original lockfile. The terminal digest prefix was `e14e1bf434bb`. The separate scene checker built from `tools/native_images.rs` had prefix `11a98522471f`.

**Scene checks before rendering.** The [scene driver](../tests/parity/desktop_images.py) covered 28 histories, 227 Rust image pieces and 242 frame checks. Against `6110d7e61a0d`, the initial run matched 219 frames directly and checked ten split layouts separately, leaving 13 differences. The final run checked those 13 crops independently. Against `11a98522471f`, 232 matched directly and only the ten split layouts needed separate checks.

**Terminal streams.** The first [graphics comparison](../tests/parity/terminal_graphics.py) against the complete Rust terminal (`7f2a213e0d81`) matched 58 of 60 Kitty stages directly, checked one split and found one crop difference. The iTerm2 run stopped at step six of the popup case. The final counts below apply per terminal.

| Protocol | Complete `80d78e10` and published Red 0.17.0, each | Separate `e14e1bf434bb` build |
| --- | --- | --- |
| Kitty | 64 direct, one split and three separate crops | 67 direct and one separate split |
| iTerm2 | 49 direct and one independent check | 50 strict matches |
| Sixel | 15 direct and 35 separate hash checks | 50 strict matches |

The separate build also matched five loopback stages per protocol in strict mode. These results cover scene data and terminal streams. Physical displays remain untested.

In a separate Rust-only run, 72 filtered unit tests passed. These covered 43 Markdown image tests, 19 `unicode_utils` tests and ten `render_buffer` tests.

The frozen Apple Silicon archive at `2c40666` (terminal SHA-256 prefix `8f93ff4125fa`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks, 63 replays and 1,080 tests in each ordinary, optimized and sanitizer run. Of 651 process tests, 648 passed and three skipped in 276.785 seconds. The signed desktop passed hidden AppKit checks with a 1080×680 capture. The benchmark took 1,886 ms for 100,000 moves and redraws with a guest active.

The frozen terminal (`8f93ff4125fa`) matched 67 of 68 Kitty stages directly against `e14e1bf434bb` and checked one split separately. It passed all 50 iTerm2 and 50 Sixel stages in strict mode, along with three strict loopback graphics checks. Against the separate scene checker (`11a98522471f`), 232 of 242 frames matched directly and ten split layouts passed separate checks. The scene run covered 227 image pieces across 28 histories before GPU rendering.

### Sizing Sixel images to the terminal grid

At `49ed430` (tree `1d5e03e6`), the [Sixel encoder](../terminal/sixel.k1) sends images at their display size in bands of up to six pixel rows. It replaces the earlier `Pq` header with explicit image dimensions and stops after the final band without advancing the display. The Mac development checks covered a default 160×160 image, a 500×240 image and a 495×234 image for measured 9×18 cells. K1 passed 19 focused sanitizer checks and 1,079 tests in the full sanitizer run.

**Separate Rust comparison build.** The Mac terminal `840870e50860` used a separate `80d78e10` checkout with the Sixel changes from [PR #595](https://github.com/codersauce/red/pull/595). Only `src/editor/markdown_images.rs` changed, with 20 additions and 11 deletions. The build used `sixel_pixel_size` verbatim from `49ded77d`, used the body of `sixel_transmit` for `encode_sixel` and selected the new size only for Sixel. The locked offline release build kept `Cargo.toml` and `Cargo.lock` unchanged. This comparison covers only the Sixel changes from that revision.

- All 50 Sixel stages and all 50 iTerm2 stages matched the separate build, including in strict mode.
- Against both complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0, all 50 iTerm2 stages and 15 Sixel stages matched directly. The driver verified the remaining 35 Sixel stages against [separate stream hashes](../tests/parity/sixel.json). All 40 placements matched.
- All three references covered 13 protocol choices, three invalid images and five [loopback server stages](../tests/parity/markdown_remote.py) per protocol. Four loopback Sixel stages differed on each of the two older terminals.

**Peak resident memory.** A separate pilot preceded five alternating Mac pairs per size. A fresh Python process launched each editor on a private terminal and read the child process’s `ru_maxrss`. The table reports median peak resident memory in bytes. All 30 Sixel command bodies were verified. A guest ran concurrently.

| Visible pixels | K1 peak bytes | Rust `840870e50860` peak bytes | Command body bytes | Body SHA-256 prefix |
| --- | ---: | ---: | ---: | --- |
| 160×160 | 8,814,592 | 31,506,432 | 6,620 | `614039a43fec` |
| 500×240 | 9,355,264 | 32,079,872 | 13,064 | `ae4ac60b2e64` |
| 4096×3840 of 4096×4096 | 76,677,120 | 203,948,032 | 745,914 | `8a05cc29a785` |

These are whole-process samples. They do not isolate the encoder’s contribution or measure latency or physical display behavior.

The frozen `49ed430` Mac terminal (`ea7983626c28`) separately matched all 50 Sixel and 50 iTerm2 stages in strict mode against `840870e50860`. The HTTP loopback test matched five stages per protocol.

### Restoring the terminal when an output reader stalls

At `e91ca03` (tree `831f26b5`), the POSIX terminal uses `termios` to change modes immediately. The [terminal handle](../terminal/tty.k1) keeps the original settings until K1 leaves raw mode and takes a fresh snapshot on resume. This removes the terminal’s libuv dependency and the corresponding Intel Mac patch.

On a stop signal K1 ends the current write, cancels queued frames and restores the terminal settings. If the output queue is full, the terminal may still miss the commands that show the cursor and leave the alternate screen. The upstream comparison for [PR #593](https://github.com/codersauce/red/pull/593) covered source only.

In private Mac terminals at `7f269d2`, both clean and edited sessions remained blocked after 7.5 seconds. Once the reader resumed, they exited with the original signal. The unsaved draft was recoverable and the source file on disk stayed unchanged.

The same three checks ran on different development binaries. On the earlier build, the [editor](../tests/terminal_test.py) and [attached client](../tests/session_test.py) timed out at five seconds with output blocked. The slow-reader case passed. An earlier version of that test had stalled because a queued redraw stopped the editor from reading keys. The shutdown test now confirms the edit before blocking output. The ordinary input test lets the reader recover before typing.

The first partial fix still blocked for at least a second in two of seven trials when a stop arrived before the first write of a 640×420 redraw, zero or one millisecond after resize. Both trials with the output queue already full before entering raw mode stayed blocked for at least two seconds.

The final Mac development run at `e91ca03` passed all 42 resize timings, 12 startup trials and 36 cases with the queue filled during editing. The last set used three signals across 18 clean and 18 edited sessions, including recovery of unsaved text. Eight process checks passed five times each. The wider terminal, session and conversation run passed 110 checks. Eight additional suspend and resume trials changed the shell settings.

K1 passed `make check` and 1,077 sanitizer tests. The [startup comparison](../tests/parity/terminal_startup.py) ran nine signal and three input cases against each of the original complete Mac terminal (`7f2a213e0d81`) and published Red 0.17.0. All 12 differences per reference were checked independently.

The frozen Apple Silicon archive at `e91ca03` (terminal SHA-256 prefix `c5a54cd781d3`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. Ordinary, optimized and sanitizer runs each passed 1,077 tests. The process suite passed 648 with three skips in 287.252 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,019 ms for 100,000 moves and redraws. A guest, a separate Rust comparison build and other checks overlapped parts of validation.

The frozen `e91ca03` terminal passed four rounds of six checks. Against each of the complete Mac Rust terminal and published release, nine signal and three input cases retained 12 separately verified differences. The graphics startup comparison covered three input cases including two corrections, six saves, six undos and four exact cell-size checks per reference.

Static checks verified the Windows x64 console (`582a00da65e3`) and GUI (`3a4e1fc3b2e0`) subsystems, DLLs and resources. The Intel Mac terminal (`c61482906461`) and desktop (`f01e5d7d6024`) passed header and signature checks. These checks did not launch the binaries.

**First Debian 12 guest at `e91ca03`.** The four-vCPU guest reported `PROCESS_FAILED`. Of 651 process tests in 591.039 seconds, 641 passed, seven skipped and three failed.

- The [CLI utility test](../tests/cli_test.py) timed out waiting eight seconds for self-check.
- The slow-reader and blocked attached-session cases both stopped at the `fill_output` assertion in [terminal_test.py](../tests/terminal_test.py), line 182 at this revision. Three additional rounds of six cases each had four passes and the same two failures. Their cause remains open.

The guest verified 1,875 inputs. Ordinary, optimized and sanitizer runs passed 1,076 tests each. Both standalone self-checks passed, including the 128 MiB run. The terminal (`77e7cb6b28f4`) passed 22 keyboard checks and 63 replays. Package `344aae76efb7` passed verification and the installed terminal passed another 63 replays.

Against the complete Linux Rust `80d78e10` terminal, nine signal and three input histories retained 12 independently checked differences. The 51 Vim column histories matched 570 frames directly and 76 through separate controls, with 102 saves per editor. Ten multiple-cursor histories matched 85 screens and 20 saves per editor.

**Focused output diagnostics.** On the unchanged Debian executable (`77e7cb6b28f4`) with the original files and deadlines, the CLI self-check test passed five of five repeats. The cause of its earlier timeout is unknown. Both output tests still failed at line 182 in all five repeats each.

All 80 empty pseudo-terminals tested in raw mode stayed blocked after 13,824 bytes. With the editor running, four methods repeated five times produced 20 observations. In 11 the queue became writable again during the first 50 ms check. Those 11 needed one refill and the other nine needed none. All 20 then passed without reaching 4 MiB.

The test-only change at `a597ec5` allows up to eight attempts to fill the queue. The 4 MiB total limit and requirement for 50 uninterrupted milliseconds without write space remain unchanged. Five rounds of six focused tests passed on each of the Mac (`c5a54cd781d3`) and Debian (`77e7cb6b28f4`) terminals with only `terminal_test.py` changed.

**Debian process-only retry.** After the five focused rounds, a fresh four-vCPU guest with the original setup ran the full process suite with only `tests/terminal_test.py` from `a597ec5` (file digest prefix `efaf0276d3da`). The terminal matched `77e7cb6b28f4` before and after. With the original deadlines, 644 tests passed including the CLI self-check, and seven skipped in 575.941 seconds. Build and package results belong to the first run. The retry did not establish the original causes of the two output assertions or the self-check timeout.

### Keeping the cursor aligned with a complete displayed character

At `cb5bea3` (tree `1dafbe33`), K1 uses the full grapheme, the sequence that forms a displayed character, to calculate columns and vertical edit targets. The [grid](../screen/grid.k1) clears any leftover cells when new text overlaps a glyph wider than two columns. The [accessibility test](../desktop/accessibility.k1) verifies that all four cells in one example point to the same starting text offset.

The earlier 228-case exploration now matched **2,103 of 2,103 states**. A separate 328-history sweep went from 1,545 to 1,799 matches out of 1,804. Five keycap states retained intentional differences.

The first Mac sanitizer run passed 1,076 of 1,077 tests. After restoring the visible marker for the Unicode line separator U+2028, `make check` and all 1,077 sanitizer tests passed. Three initial invocations omitted `--oracle`. After correction, 13 suites against `a4cedb5a045f` yielded 29,143 direct matches and 116 independent controls.

The [column comparisons](../tests/parity/vim_columns.py) covered 51 histories against each of complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Each run checked 570 frames directly and 76 frames through six histories using a one-cell accented prefix. There were 102 saves per editor and 12 additional control saves. Strict comparison retained 56 frame differences and four save differences.

Before the final shortcut for a single display cell, both references covered 86 multiple-cursor histories with 749 grids and 172 saves per editor. The complete terminal also covered 12 typing histories with 72 matching frames, 60 separate checks and 48 saves per editor.

The final Mac development rerun passed 16 of 16 groups against `7f2a213e0d81`. It repeated the 51 column histories and all 86 multiple-cursor write histories, including 749 grids and 172 saves per editor for the latter.

**Moving and redrawing the grid.** The [stress test](../screen/stress.k1) timed 100,000 moves and redraws with optimized Mac development executables. Both comparisons used `da4c8be` as the baseline. In seven initial pairs, the medians were 2,055 and 2,130 ms. The median paired change was +77 ms. After adding the single-cell path, nine pairs gave the following results.

| Pair | `da4c8be` (ms) | `cb5bea3` (ms) | Change (ms) |
| ---: | ---: | ---: | ---: |
| 1 | 2112 | 1915 | −197 |
| 2 | 2042 | 1884 | −158 |
| 3 | 2063 | 1894 | −169 |
| 4 | 2073 | 1912 | −161 |
| 5 | 2060 | 1879 | −181 |
| 6 | 2083 | 1882 | −201 |
| 7 | 2071 | 1876 | −195 |
| 8 | 2112 | 1886 | −226 |
| 9 | 2095 | 1882 | −213 |
| **Median** | **2073** | **1884** | **−195** |

At frame 76,000 in the first measured pair, both runs reported 87,736 bytes of peak scratch use and 3,641 retained frame bytes. A guest and comparisons ran concurrently. The test did not measure typing latency.

**Apple Silicon archive.** At `cb5bea3`, the frozen Mac build (terminal SHA-256 prefix `4590da53c91b`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. Ordinary, optimized and sanitizer runs passed 1,077 tests each. The process suite passed 643 with three skips in 285.231 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The separate archive benchmark took 2,042 ms for 100,000 moves and redraws with a Debian guest and other checks active.

The frozen terminal passed 24 of 24 groups against `7f2a213e0d81`. The run repeated the 51 column histories, 86 multiple-cursor write histories and 12 typing histories with the same counts and controls as in development. It also matched 472 screens and 156 saves per editor across 30 [multiple-cursor completion histories](../tests/parity/vim_multi_completion.py).

### Finding a complete match after a partial emoji

At `da4c8be` (tree `314ba9c4`), Vim’s next-occurrence search skips a match that cuts through a displayed character while still considering overlapping matches. For example, replacing both complete occurrences of `👩👩` in `👩👩 👨‍👩👩👩` with `X` leaves `X 👨‍👩X`. The joined emoji stays intact.

The Mac development build passed `make check` and 1,075 sanitizer tests. Six [file histories](../tests/parity/multi_cursor_writes.py) covered joined emoji, flags, accents, skin tones and search order. They matched 50 screens and 12 saves per editor against each of complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0.

The permanent [multiple-cursor checks](../tests/parity/multi_cursor.py) matched all 1,397 states against the Rust key oracle (`a4cedb5a045f`). A temporary sweep of 576 cases matched 5,856 of 5,856 states.

**Cursor differences at `da4c8be`.** A separate 228-case exploration improved from 1,526 to 1,916 matching states out of 2,103. The remaining 187 differences affected horizontal caret positions across four kinds of input. The text matched throughout. The [later column checks](#keeping-the-cursor-aligned-with-a-complete-displayed-character) repeated these cases.

**Time to scan one line.** An optimized Mac helper compared `7f269d2` with `da4c8be` over 17 alternating pairs. The document and compiled literal were ready before each measurement. Each backward search started at the end of the initial selection and scanned one line for the last match. The times are median microseconds per scan. Paired savings are the median of the earlier time minus the revised time within each pair.

| Repeated text | Copies | Earlier (µs) | Revised (µs) | Paired saving (µs) | Scans per sample |
| --- | ---: | ---: | ---: | ---: | ---: |
| `abc` and a space | 2,048 | 74.792 | 75.212 | −1.302 | 12 |
| `a` and 68 spaces | 512 | 16.292 | 16.392 | −0.236 | 12 |
| `é` and a space | 256 | 1,382.364 | 16.416 | 1,366.375 | 4 |
| `é` and a space | 1,024 | 21,919.520 | 57.729 | 21,862.438 | 2 |
| `漢字` and a space | 768 | 21,610.354 | 66.438 | 21,546.125 | 2 |
| `👨‍👩‍👧` and a space, literal search | 512 | 10,138.458 | 62.562 | 10,054.188 | 2 |
| `é` and a space, gap at midpoint | 512 | 5,614.104 | 29.958 | 5,583.396 | 2 |

The two ASCII samples took slightly longer. For the line with the buffer gap at its midpoint, the increase in arena usage per scan fell from 2,356,224 to 1,536 bytes. The other inputs used zero additional arena bytes on both builds. A guest and other checks were active. The measurements exclude typing and drawing.

### Checking permissions before moving a workspace file

At `7f269d2` (tree `e98c0c50`), the editor’s [64-byte file record](../files/disk.k1) includes permission bits. K1 checks them before moving a file or reversing a move, even when the observed change time (`ctime`) matches.

A [Mac test](../tests/workspace-requests.k1) used disposable files and gave the earlier snapshot the same change time as the later one. It tried both a move and a rollback for each permission change.

| Permissions | Before the change | At `7f269d2` |
| --- | --- | --- |
| `0600` to `0400` | Both operations moved the file and reported failure. | Both refused before moving the file. |
| `0600` to `0640` | Both moved the file and reported success. | Both refused before moving the file. |

All four final checks preserved the original bytes `before`. This experiment gives a possible explanation for the [earlier Debian failure](#explaining-a-rejected-workspace-file-operation). It does not establish that the original timestamps matched.

The Mac development build passed `make check`, 15 focused tests in both ordinary and optimized modes, and 1,073 sanitizer tests. The process run passed 53 with one skip.

All 22 comparison groups passed against complete Rust `80d78e10` (`7f2a213e0d81`), including 136 direct workspace requests and ten controls, 379 screens, 364 file checks per editor and 226 document notifications. Both that terminal and published Red 0.17.0 matched 22 file probes, including seven accepted requests, and 12 UTF-16 batches with 31 frames and 31 directory snapshots per editor.

The frozen Apple Silicon archive at `7f269d2` (terminal SHA-256 prefix `67d11a837ae3`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. The ordinary, optimized and sanitizer runs each passed 1,073 tests. Of 646 process tests, 643 passed and three skipped in 281.169 seconds. Strict signature verification and hidden AppKit checks passed, including two carets and a 1080×680 capture. The benchmark took 2,302 ms for 100,000 moves and redraws with a guest and comparisons running.

The frozen terminal (`67d11a837ae3`) passed 31 of 31 groups against the original complete Rust terminal (`7f2a213e0d81`). The 80 multiple-cursor histories matched 699 styled screens and 160 saves per editor. The run repeated 22 file probes, 12 range histories and 136 direct workspace requests plus ten controls. Those requests covered 379 screens, 364 directory snapshots per editor and 226 notifications.

Static checks at `7f269d2` verified the subsystems, resources and DLLs for the Windows x64 console (`c0a26d22a811`) and GUI (`fbf2335d1391`). The Intel Mac terminal (`945dde78050c`) and desktop (`f390a99e7702`) passed header and signature checks. These checks did not launch the applications.

**Debian 12 terminal at `7f269d2`.** The x86-64 QEMU guest verified 1,874 inputs. The ordinary, optimized and sanitizer runs each passed 1,072 tests, including the revised permission test. Five additional repeats passed. Of 646 process tests, 639 passed and seven skipped in 625.485 seconds. Self-checks including the 128 MiB run and all 22 keyboard checks passed. The guest and host verified package `f9457f9ba907` and the identical built and installed executables (`57b7ab7508f8`). Each passed 63 replays.

Separate comparisons against the complete Linux Rust `80d78e10` terminal (`3618bfeba7cc`) covered the following.

- Nine signal and three startup input cases retained 12 independently checked differences.
- Twenty-two file cases included seven accepted requests. Twelve UTF-16 batches matched 31 grids and 31 directory snapshots per editor.
- Twelve Vim multiple-cursor histories matched 105 grids and 24 saves per editor.

This successful guest run used the newer revision. The [original `07a300c` guest run](#explaining-a-rejected-workspace-file-operation) remains a failure of unconfirmed cause.

### Adding several Vim cursors with one count

On four equal lines, pressing `2` then Ctrl-Down now adds two cursors below the original one. Before `cc9022d` (tree `7d12774b`), both that sequence and its F7 mapping added only one. Rows too short for the requested column stay untouched. The [K1 cases](../tests/vim-multi.k1) also cover an insertion point after the final newline. Tab followed by Ctrl-N can still select the word on the last visible line.

The Mac development checks used the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and a separate key oracle (`a4cedb5a045f`). In the temporary experiments, 1,399 of 2,966 vertical movement states and 1,020 of 1,064 count states matched initially. A further 22 of 520 motion histories showed differences. After the change all 8,208 states across 1,007 histories matched.

The permanent [multiple-cursor suite](../tests/parity/multi_cursor.py) initially found six remaining differences on rows of uneven length. Its final run matched 1,143 of 1,143 states. A separate [file comparison](../tests/parity/multi_cursor_writes.py) against published Red 0.17.0 on macOS matched 218 screens and 50 saves per editor across 25 histories. K1 passed `make check` and 1,073 sanitizer tests.

The final Mac development run passed all 17 groups against `7f2a213e0d81`. The 80 multiple-cursor write histories matched 699 styled screens and 160 saves per editor. Another 30 [Vim completion histories](../tests/parity/vim_multi_completion.py) matched 472 screens and 156 saves per editor.

**Separate Rust tests.** At `80d78e10`, 15 filtered `multi_selection` library tests passed. The locked `multi_cursor` integration target (`8452c17d6d52`) passed 70 tests, comprising 42 multiple-cursor cases and 28 shared harness tests. Neither run used the system clipboard. Cargo reproduced the [previously recorded Mac executable](#which-complete-mac-terminal-ran-each-comparison) `ebb6601deaa3`. The archived original `7f2a213e0d81` stayed available for comparisons.

### Explaining a rejected workspace file operation

At `07a300c` (tree `d0c1d1a1`), K1 identifies a symbolic link in a workspace path without following it. It also reports when a target is not a regular file or exceeds the file size limit.

The first Mac development run passed 17 of 22 [workspace file cases](../tests/parity/workspace_files.py). Five rejection messages differed. After the change all 22 passed. The driver checked the outcomes independently in temporary projects, including file identity, permissions, saved bytes, undo and reasons for rejection.

The wider comparison passed all 24 groups against complete Rust `80d78e10` (`7f2a213e0d81`), covering those 22 cases, 12 dense edit histories and 146 workspace requests. A separate run passed all 22 file cases against published Red 0.17.0. K1 passed 15 workspace tests, 1,070 sanitizer tests and 16 process tests.

**Separate Mac archive comparison.** At `07a300c`, the archive passed the check and build steps. Its terminal (`24b81db047d0`) passed all 20 comparison groups against the complete Rust terminal. This run grouped the same 22 file cases, 12 dense edit histories and 146 workspace requests differently.

**Debian 12 result at `07a300c`.** The x86-64 guest reported `PROCESS_FAILED` after testing 1,873 exported inputs. Ordinary, optimized and sanitizer runs each passed 1,068 of 1,069 tests. The same [workspace test](../tests/workspace-requests.k1) stopped with `opt.get on None` at two different permission checks.

- The ordinary run reported `NORMAL_FAILED` at line 313 after `publish()`.
- The optimized run reported `OPT_FAILED` at line 324 after `rollback()`.
- The sanitizer run also stopped at line 324 after `rollback()`.

The timing of the permission changes is unknown. The [equal-timestamp experiment](#checking-permissions-before-moving-a-workspace-file) could account for both outcomes. Their original cause remains open.

The process suite itself passed 639 with seven skips in 596.358 seconds. Self-checks including the 128 MiB run and all 22 keyboard checks passed. The guest and host verified the package (`1f7c30e621d6`). The built and installed executables matched (`7c7df2225d05`) and each passed 63 replays.

The separate comparisons against the complete Linux Rust `80d78e10` terminal covered four sets of checks.

- Nine signal cases and three startup input histories all had independently checked differences.
- The 22 workspace file checks included seven accepted requests.
- Twelve UTF-16 batches matched 31 frames and 31 directory snapshots per editor.
- Ten mapped Vim line, comment and repeat cases matched all 61 grids and 20 saves per editor.

### Marking pasted text before terminal startup queries

In a terminal simulation, a paste of `dd` reached Vim before the editor enabled paste markers. Vim deleted the line, so the saved file was empty. At `78e00dd` (tree `2daa8fd5`), K1 enables bracketed paste before asking about keyboard and image support. The test now saves `ddone` followed by a newline. Without markers, the editor cannot distinguish a paste from typing.

On macOS and Linux, the foreground editor and session owner attempt a recovery checkpoint on SIGTERM, SIGHUP or SIGINT. The editor releases the terminal before raising the original signal again so its parent sees the reason for exit. SIGKILL cannot run this cleanup.

The Mac development [process checks](../tests/terminal_startup_test.py) included 18 signal trials across all three signals, three phases and two file types, plain text and Markdown. The phases were the startup query, the first clean frame and a frame after editing. On macOS, the temporary `PENDIN` flag cleared at the readiness poll. An early driver looked for a word split by escape sequences. The revised driver checked the unsaved indicator and cursor and waited for the raw mode-change sequence.

The [paired startup checks](../tests/parity/terminal_startup.py) used complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. All nine signal checks and three input histories per reference had separately verified differences. K1 passed 77 process tests including a signaled session owner, 1,068 sanitizer tests, 22 keyboard checks and five Mac input tests.

Against the complete terminal, the [graphics checks](../tests/parity/terminal_graphics.py) covered three startup cases with two corrections, four cell-size cases, 59 matching Kitty stages and one separate split layout. They also matched 50 stages each for iTerm2 and Sixel, checked 13 protocol choices and verified three invalid-image fallbacks.

**First Mac archive run.** The frozen `78e00dd` terminal (`0aabc2acc2fd8cfc`) passed self-check, 22 keyboard checks, 63 replays and 1,068 tests each in ordinary and optimized mode. The process suite took 284.267 seconds. Of 645 tests, 641 passed, three skipped and one timed out. The Markdown Ctrl-O test stopped before the heading jump. The editor was in Insert mode with `# Newgg03l` in the document.

The unchanged test and executable passed 16 of 16 isolated repeats. In a separate probe, eight ordinary trials and eight that confirmed Normal mode reached line 1, column 4. Eight trials with queued frames and eight with Escape immediately followed by `gg` stayed in Insert at line 3, column 11.

The [test-only change](../tests/markdown_test.py) at `5d96348` waits for the edited heading in Insert and then for Normal mode before sending `gg03l`. On the same executable, 18 focused checks and 22 Markdown tests passed. The original cause remains open.

**Mac retry.** The verified copy of the 1,872-file archive used only `tests/markdown_test.py` from `5d96348` in place of the original test. The terminal digest stayed unchanged (`0aabc2acc2fd`). The process suite passed 642 with three skips in 285.486 seconds, and all 1,068 sanitizer tests passed.

The desktop build initially stopped because the copied PCRE2 CMake cache still named the original absolute directory. After setting aside only that copied cache, the desktop built and passed strict signature verification and hidden AppKit checks for wheel movement, drafts and input with a 1080×680 capture. The benchmark took 2,063 ms for 100,000 moves and redraws between guest runs.

Static checks passed on the `78e00dd` Intel Mac terminal and desktop (`0ed7b04f378d`, `526301b6e37c`) and Windows x64 console and GUI (`84267efdf5ea`, `534dfd3c9d06`). These checks did not launch the applications.

### Preserving a Visual selection when commenting is unavailable

At `358124d` (tree `87f5efa5`), a direct Vim comment action on a file without comment syntax reports the missing syntax and keeps the selection. In the [three-line test](../tests/mapped-edits.k1), the user selects `alpha` and `beta` and invokes a custom F6 binding. The next `x` removes both lines, leaving `gamma`. Undo restores all three. The default Visual `gc` binding explicitly returns to Normal mode and clears the routine notice.

A mapped formatting range excludes its end line only once. When the last included row is blank, formatting keeps that blank line and leaves the following text alone.

The first 68 Mac development histories against complete Rust `80d78e10` (`7f2a213e0d81`) matched 383 of 387 screens and all 136 saves. Another 36 histories matched 153 of 225 screens and 63 of 72 saves. A focused run then passed 42 histories with 259 screens and 84 saves. Two extra notice frames remained for default `gc`. After correction, all 22 default checks passed. An additional notice on a reversed range brought a later run to 105 of 108 before the final fix.

The final [mapped line comparisons](../tests/parity/mapped_lines.py) matched all 720 screens and 244 saves per editor across 122 histories against the complete Rust terminal. The published Red 0.17.0 subset matched 438 screens and 144 saves per editor across 72 histories. After adding an explicit check on the remaining text, nine mapped cases and one standard case passed again with 64 frames and 20 saves. K1 passed 18 focused checks and 1,068 sanitizer tests.

Before the last reversed-range notice fix, a separate run passed all 28 groups. It covered 106 comment histories with 627 screens and 212 saves, plus 137 reflow histories with 764 screens and 274 saves. Marker checks were separate.

The frozen Apple Silicon archive at `358124d` (terminal SHA-256 prefix `6fa956323868`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,068 tests in each ordinary, optimized and sanitizer run. The process suite passed 638 with three skips in 278.961 seconds. The ad hoc signed desktop passed strict verification and hidden AppKit checks for navigation, draft editing, wheel movement and input with a 1080×680 capture. The benchmark took 2,039 ms for 100,000 moves and redraws during guest activity and other checks.

Two separate runs used the frozen `358124d` terminal against `7f2a213e0d81`. The first passed all 56 groups and the second passed all 88. For rows with two counts, the first gives direct matches and the second gives separate checks. Save counts are per editor.

| Run | Suite | Histories | Screens | Saves or other results |
| --- | --- | ---: | ---: | --- |
| 56 groups | Mapped lines | 122 | 720 | 244 saves |
| | Comments | 106 | 627 | 212 saves |
| | Reflow | 137 | 764 | 274 saves |
| | Dense workspace edits | 12 | 31 | 31 directory snapshots per editor |
| 88 groups | Mapped counts | 138 | 2,996 | 276 saves |
| | Waiting keys | 66 | 989 + 37 | 127 + 5 saves |
| | Temporary labels | 61 | 782 + 11 | 122 saves |
| | Pickers | 146 | 2,289 + 2 | 292 saves |
| | Picker events | 13 | — | 17 callbacks per editor |
| | Viewport bindings | 81 | 549 + 48 | 162 saves and 8 extra Rust runs |
| | Wrapped jumps | 162 | 806 + 2 | 324 saves and 4 extra Rust writes |

### Resolving many language edits on one line

At `08f3856` (tree `e6725ac1`), K1 groups UTF-16 range endpoints by line and [scans each affected line once](../services/lsp-edits.k1) to find byte offsets. The Agent rename preview shares this lookup. Insertions at the same position keep their request order. If a range is invalid, the error identifies the first bad range in the original request.

The [K1 tests](../tests/workspace-requests.k1) compared 512 endpoints with individual lookups and checked 512 insertions at the two ends of a replacement. The Mac development build passed 26 focused checks, 1,066 sanitizer tests and 66 process tests.

All 12 [dense edit histories](../tests/parity/workspace_ranges.py) matched against both complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Each run covered 31 frames and 31 directory snapshots per editor. The 18 development groups against the complete terminal all passed, including these 12 cases, the earlier 146 workspace requests, 192 Agent replies and 43 rename messages.

**Time to answer a workspace edit.** An Apple Silicon comparison timed the interval from the local server flushing its request to decoding the `workspace/applyEdit` reply. It used optimized development builds at `08e89a1` and `08f3856`, the complete Rust terminal (`7f2a213e0d81`) and a private 96×20 protocol v5 client. Twelve rounds used all six execution orders twice. A guest and other validation work ran concurrently.

Each input repeats the indicated text and ends with LF. Ascending and descending refer to the order of edit positions in the request. Times are medians in milliseconds. The paired difference is the median of the new K1 time minus the earlier K1 time within each round.

| Input | Edits | `08e89a1` | `08f3856` | Rust | Paired difference | New K1 faster |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 12,000 × `🌊éx` | 1 | 8.568 | 8.0245 | 12.0265 | −0.5665 | 6 of 12 |
| 12,000 × `🌊éx` | 256 descending | 34.2275 | 13.820 | 18.316 | −23.1305 | 12 of 12 |
| 12,000 × `🌊éx` | 256 ascending plus an invalid endpoint | 30.0545 | 8.0705 | 9.9275 | −22.564 | 12 of 12 |
| 12,000 × `abc` | 256 descending | 15.7565 | 13.0315 | 16.8325 | −2.3655 | 10 of 12 |
| 1,800 × `🌊éx` | 900 descending | 20.814 | 15.8105 | 39.236 | −7.481 | 10 of 12 |

All 180 trials checked the file before and after an explicit save and checked undo for valid edits. The measurements exclude display time. The single-edit sample showed no consistent advantage.

**Endpoint lookup and patch validation alone.** A separate optimized helper in a temporary `08e89a1` archive compared the earlier and revised code on prebuilt inputs. One warm-up pair preceded 11 alternating pairs. The table gives median microseconds per call. No editor, file writes, interprocess communication or rendering entered these timings.

| Input | Edits | Calls per sample | Earlier (µs) | Revised (µs) |
| --- | --- | ---: | ---: | ---: |
| 12,000 × `🌊éx` | 1 | 100 | 47.426 | 45.664 |
| 12,000 × `🌊éx` | 4 | 20 | 184.415 | 34.610 |
| 12,000 × `abc` | 256 | 3 | 4,401.514 | 23.639 |
| 12,000 × `🌊éx` | 256 | 1 | 12,494.458 | 58.041 |
| 12,000 × `🌊éx` | 256 descending plus an invalid endpoint | 1 | 12,614.125 | 186.583 |
| 1,024 × `ab` | 1,000 in reverse order | 4 | 1,252.854 | 42.562 |
| 72 × `abc` | 16 in reverse order | 200 | 2.244 | 0.552 |

### Keeping a copy tied to the selected reply

At `08e89a1` (tree `9ffc7cf8`), K1 cancels a drag if a new turn summary moves the reply under the pointer. After the drag finishes, K1 follows the reply by its unique block ID and checks the selected bytes. If the ID is missing or duplicated, or the selected text has changed, K1 clears the highlight so the user can select the text again.

A new [selection test](../tests/transcript-selection.k1) initially failed when the text under the mouse press changed before the drag began. The Mac development build passed 1,063 sanitizer tests, including checks for changed text, missing or duplicate IDs and a completed selection carried through 32 shifts. Three focused process methods passed three times each.

Manual copy checks used both the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0. They covered mouse and keyboard selection followed by `y` or Enter. The separate [panel build](#copying-a-selection-on-release-in-a-text-panel) (`93ae8cfd8fdb`) and K1 each made 20 in-memory writes across 16 ordinary histories.

The first strict [refresh comparison](../tests/parity/drag_copy.py) stopped when a row moved. After increasing the test terminal from 96×20 to 96×28, three runs against the panel build passed. Each checked four release timings. Two matched directly and K1 blocked two copies during a shift. Six later explicit copies per run used independent checks. The eight raw differences remained visible. These Mac results are separate from the [earlier Debian drag failure](#copying-a-selection-on-release-in-a-text-panel).

**Separate development run.** The `08e89a1` Mac development build passed all 44 groups against the panel build (`93ae8cfd8fdb`). These included the following checks.

| Suite | Histories | Results |
| --- | ---: | --- |
| Selections | 73 | 660 matching frames and 146 saves per editor |
| Lua transcripts | 122 | 766 frames and 122 reports |
| Tables | 62 | 550 direct frames, 42 controls and 124 saves per editor. Eleven copied selections and 41 raw frames differed. |
| Prompt jumps | 20 | 194 frames and 40 saves per editor |
| Clicks | 7 | Four cases used separate controls. |
| Markdown | 78 | 643 frames and 156 saves per editor |
| Inline tags | 5 | 60 original frame differences checked against separate controls |

**Apple Silicon archive.** The frozen `08e89a1` terminal (`4658f642b247`) passed self-check, 22 keyboard checks, 63 replays and 1,063 tests in each ordinary, optimized and sanitizer run. The process suite passed 638 with three skips in 277.849 seconds. The signed desktop passed strict verification and hidden AppKit checks including pointer and draft input with a 1080×680 capture. The benchmark took 2,336 ms for 100,000 moves and redraws with a guest and other checks running.

Against `93ae8cfd8fdb`, the frozen terminal passed all four timing checks and six delayed copy checks. It also passed 16 ordinary histories with 20 in-memory writes and 35 clipboard checkpoints with six writes per editor.

Against complete Rust `80d78e10` (`7f2a213e0d81`), the same frozen terminal passed 35 manual checkpoints with five writes per editor. It repeated all [146 workspace requests](#applying-edits-requested-by-a-language-server) with the same 136 direct cases, ten controls, 379 frames, 364 directory snapshots per editor and 226 document messages.

**Debian terminal at `08e89a1`.** A separate full guest run verified 1,868 inputs. The built and installed terminal digests matched (`f2818fb6f200`, package `52555c0f64f2`). The installed self-check and 22 keyboard checks passed. Each executable passed 63 replays. The ordinary, optimized and sanitizer runs each passed 1,062 tests. The process suite passed 634 with seven skips in 585.056 seconds.

All three focused drag methods passed three times each. Against the complete Linux Rust `80d78e10` terminal, manual copying matched 35 checkpoints and five writes per editor. The 136 direct workspace requests and ten independent controls covered 379 frames, 364 directory snapshots per editor and 226 document notifications. This was a newer K1 build than the [failed Debian run at `7c64a09`](#copying-a-selection-on-release-in-a-text-panel).

### Applying edits requested by a language server

At `c9dfed2` (tree `f4049f25`), an enabled workspace language server can send [`workspace/applyEdit`](compatibility.md#server-edits) without a keypress. K1 rejects these requests from the Copilot completion service. Targets must lie within both the editor project and the requesting server’s workspace.

- **Text edits stay in memory.** On macOS and Linux, K1 opens additional targets as unsaved buffers and keeps focus in the current window. Use `:ls` to see them, `:bn` to visit them and `u` in each buffer to undo its part of the request. Windows accepts only text edits to open files.
- **File operations change disk immediately.** On macOS and Linux, a server can create, rename, replace or delete regular files in existing directories. It can rename an open file but cannot overwrite or delete an open buffer. Editor undo does not reverse file operations.
- **Operations run in order.** A document edited before and after two renames keeps its version and one text undo step. Reusing its old name for a new file starts a separate document. K1 checks the request first and tries to reverse completed moves if a file operation fails. A competing change can prevent restoration.

The Mac development [workspace comparisons](../tests/parity/workspace_requests.py) passed 15 of 15 groups against each of complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Each run covered 136 direct requests and ten independent controls, 379 frames, 364 directory snapshots per editor and 226 document messages. All ten controls differed in an earlier strict sample. K1 passed 1,061 sanitizer tests and 22 process tests.

**Path checks.** A new [K1 test](../tests/workspace-requests.k1) initially failed when an ancestor directory became a symbolic link but the underlying file identity stayed the same. K1 now checks each component from the filesystem root without following links. The test passed. A separate check verified that 32 failed preparations released their file and directory handles.

An earlier Mac development build passed all 32 related comparison groups against `7f2a213e0d81`. They covered 22 multi-server histories, 35 format-on-save cases, 18 reloads, 47 paste cases, 16 jump histories, 53 completion commands, Agent language requests and debug reports.

A separate locked Rust library test binary (`fe8ff933767b`) passed 56 of 57 selected tests with a temporary directory outside `/private/var`. The same binary passed all 57 with `TMPDIR` under `/var/folders`.

**Apple Silicon archive at `c9dfed2`.** The terminal (`7493f0dfefa2`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,061 tests in each ordinary, optimized and sanitizer run. The process suite passed 636 with three skips in 275.979 seconds. The signed desktop passed hidden AppKit checks for pointer input, drafts, typing and selection with a 1080×680 capture. A guest and other checks ran during testing. The benchmark took 2,210 ms for 100,000 moves and redraws with the Wine guest active.

The archived terminal passed all 17 groups against `7f2a213e0d81`. The same 146 histories covered 136 direct requests and ten independent controls, with 379 frames, 364 directory snapshots per editor and 226 document messages.

**Windows dispatch.** The Windows build at `c9dfed2` stopped on an unreachable branch. At `976eb6e`, the [dispatcher](../services/server-resources.k1) rejects unsupported file operations before entering the filesystem handler. Ten focused Mac sanitizer tests passed. Static checks passed for the Windows x64 console and GUI (`6e552e9d7599`, `38673d7743bd`) and Intel Mac terminal and desktop (`068c3495ec2c`, `317a1727a73f`).

The `976eb6e` Windows pair passed the standard offline Wine 8 smoke test after verification of seven hashes. It covered console and Helix input, Lua, tool selection, Lua filetype detection, cleanup across 26 folders, a prepared 1,010-byte draft and separate names `trial` and `Trial`. The host verified the frame (`1f25794506c4`) and picture pixels (`65faefcecf05`). This run did not exercise server edit requests or native Windows.

### Showing prompt feedback inside the panel

An earlier Mac development comparison passed 61 of 70 groups against the separate panel build (`93ae8cfd8fdb`). At `3036dff` (tree `30401bcc`), K1 displays “No prompt selected” or “Prompt loaded, nothing sent” inside the panel where the action started. All eight focused turn groups passed. K1 also passed 12 focused sanitizer checks and the [conversation undo check](../tests/conversation_test.py).

Five [table cases](../tests/parity/panel_tables.py) matched 18 screens directly. The driver separately checked another 30 frames, including the copy amount for each editor’s actual selection and the notice colors. All 30 differed in the raw comparison. Each editor made ten verified saves.

The final Mac development rerun at `3036dff` against `93ae8cfd8fdb` passed 27 of 27 groups. It repeated two of the seven suites from the earlier 61-of-70 run.

- Eighteen [Lua transcript groups](../tests/parity/lua_transcript.py) covered 122 histories. All 766 styled screens and 122 reports matched. The checks also covered 249 reference events and 52 owner drafts.
- Nine table groups covered 62 selections, 550 direct screen matches, 42 independent screen checks and 124 saves per editor. Eleven copied selections differed, with 41 raw screen differences.

### Copying a selection on release in a text panel

At `7c64a09` (tree `e44d44b8`), releasing the left mouse button after a drag in a text panel copies the selection to the default register. K1 also requests a system copy when both `clipboard.enabled` and `clipboard.sync_on_yank` are on. The selection stays active. Set `clipboard.copy_on_select = false` to wait for an explicit copy. Plain clicks, keyboard selections and drags in a document do not trigger automatic copying.

The [runtime source](https://github.com/codersauce/red/commit/b8d11d27f76b15bf9477843f8f9a5b08bd7a41ce) moved to `b8d11d27`. The only new setting in `default_config.toml` and normalized `settings.json` was `copy_on_select`, enabled by default. All 199 exported assets remained byte-identical to `ee5bda74`.

The Mac development checks for automatic copy used the [separate panel build](#upstream-source-and-dependency-check) (`93ae8cfd8fdb`). The initial [selection check](../tests/parity/panel_selection.py) matched 31 of 37 screens. Six “No answer” notices were missing. The corrected run passed 73 histories with 660 matching frames and 146 saves per editor. In the first [notice color check](../tests/parity/drag_copy.py), 124 of 268 screens differed. All 268 matched after the change across 134 themes, with both success and failure colors checked in every theme.

The private protocol v5 client recorded 20 in-memory writes per editor across 16 histories. The checks included an Agent view with a local stand-in, preserving a draft, opting out, delivery failure and timeout. In a narrow panel, the fallback notice initially had the expected text but appeared dim. Its styling passed after correction.

The [clipboard comparison](../tests/parity/panel_clipboard.py) covered 35 checkpoints for explicit copies and drag releases. It recorded six writes per editor against the separate build. With automatic copy disabled in K1, the manual comparison against `80d78e10` recorded five writes per editor.

All 632 checks across 158 settings passed against the separate build. Each setting ran through both configuration sources and both report commands. Other comparisons covered 232 overrides, 158 file settings and 134 themes. K1 passed 1,050 sanitizer tests before the last test addition and 24 focused checks afterward.

**Apple Silicon archive.** The frozen `7c64a09` terminal (`2ec3ab336620`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,051 tests in each ordinary, optimized and sanitizer run. The process suite passed 628 with three skips in 272.651 seconds. The desktop passed strict signature verification and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,116 ms for 100,000 moves and redraws with a guest active.

The frozen comparisons covered 16 drag histories, 35 checkpoints against the panel build and 35 against the older terminal with manual copying, 632 settings checks and nine selection histories with 84 frames and 18 saves per editor.

**Cross-build checks.** The `7c64a09` terminal and desktop SHA-256 prefixes were `a16348b228e1` and `2449c742403c` for Intel Mac, and `e104fe527e62` and `803499011f60` for Windows x64. The offline Wine 8 smoke test passed on two Windows builds, including frame and picture pixel checks. This covered neither drag copying specifically nor native Windows execution.

| K1 revision | Frame SHA-256 prefix | Picture SHA-256 prefix |
| --- | --- | --- |
| `67bc731` | `34161712f012` | `517255a09724` |
| `7c64a09` | `bc7746481fea` | `0047847fa81a` |

**Debian terminal at `7c64a09`.** The guest reported `PROCESS_FAILED`. Of 631 process methods, 623 passed, seven skipped and one failed in two [drag-release subtests](../tests/session_test.py). In `agent`, the selection copied status text and the first letter of `Fixture`. In `agent-off`, release correctly made no copy, but the cursor moved two rows.

The ordinary, optimized and sanitizer runs passed 1,050 tests each. The 22 keyboard checks passed. Package `f85fe448b54a` and the matching built and installed terminals (`8cd151ce4a4f`) passed verification. Each terminal passed 63 replays.

Separate comparisons against complete Linux Rust `80d78e10` covered 11 picker histories with 174 direct screens, two controls and 22 saves per editor, and 12 label histories with 147 direct screens, nine controls and 24 saves per editor. Seven picker event histories checked nine callbacks. Manual copying matched 35 checkpoints and five writes per editor.

In a fresh guest, a diagnostic varied when a local Agent turn finished relative to a drag. The installed executable stayed unchanged.

| Turn completion | Text copied on release |
| --- | --- |
| Before the gesture or after it finished | `Fixture` |
| Between mouse down and drag | `Changes` |
| Between drag and mouse up | No copy |

The first two of three ordinary focused retries failed. The third passed with the original test. The full guest result remains a failure.

### Opening a picker from a Vim binding

At `15679b7` (tree `ba9009d2`), a mapped picker keeps filter input in the list and restores the opening mode when it closes. For example, this binding opens two choices. Enter sends the selected string to `picker:selected:823`.

```toml
keys.normal.F12 = { OpenPicker = ["Choose", ["alpha", "beta"], 823] }
```

The list displays tabs and line breaks as escapes. A [Lua subscriber](../tests/parity/mapped_picker_events.py) receives the original string. The event checks also cover selection changes, cancellation and recalled queries.

In the first 68 Mac development histories, 29 pairs of saved files differed. The next check matched the file bytes, followed by a run matching 1,052 screens. The expanded [picker comparisons](../tests/parity/mapped_pickers.py) ran against complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Each covered 146 histories, 2,289 direct screen matches, two separately checked screens and 292 saves per editor including undo. A separate 13 histories checked 17 subscriber events per editor against each reference.

Before the final settings change, all 48 groups passed, including 77 Lua and 58 RPC histories. K1 passed 1,048 sanitizer tests. Two settings cases then needed missing defaults. After the correction, all 228 [overrides](../tests/parity/settings.py) matched against each reference. K1 passed `make check` and 13 focused checks. All 17 mapped groups passed against the complete terminal.

**Frozen Apple Silicon build.** At `15679b7` the Mac terminal (`5634bfc4cff6`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,048 tests in each ordinary, optimized and sanitizer run. The process suite passed 627 with three skips in 270.800 seconds. The desktop passed strict verification of its ad hoc signature and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,417 ms for 100,000 moves and redraws with a guest and a Rust build running.

The unchanged terminal passed all 37 groups against `7f2a213e0d81`. It repeated the 146 picker histories and 13 subscriber histories. The run also covered 64 key hint screens including 46 styled popups, 77 Lua histories with 288 grids and 4,494 callbacks, and 66 RPC replies with 198 styled screens and 43 events.

### Checking local Helix change motions

The scope and test update at `6f7bc39` used the frozen Mac `67bc731` build. The [six direct motions](../tests/plugin_git_test.py) left the checkout filter idle and preserved the cursor, file and index. The checks also covered stopping a macro and navigating ordinary changes. All nine [Helix comparison groups](../tests/parity/helix_changes.py) passed against complete Rust `80d78e10`, with 52 histories, 340 styled screens and 109 saves per editor.

### Showing temporary labels on the triggering frame

At `67bc731` (tree `ff96e875`), a `BufferText` binding draws a label for one frame. Coordinates start at zero, so column 1 places the first character in the second cell. A negative column clips text at the left edge. Labels in one action list appear together even after a cursor movement. The command row stays clear. Drawing leaves the document, selection and undo history unchanged.

The first 25 exploratory cases on Mac used only complete Rust `80d78e10` (`7f2a213e0d81`). The expanded 76 cases included those 25 and ran against both that terminal and published Red 0.17.0. Four histories showed screen differences. All saves matched. The final [label comparison](../tests/parity/mapped_labels.py) separately covered 61 named histories against both references.

- Each run matched 782 frames directly and 11 through controls that drew shorter adjacent spans or placed labels before moving. All 122 saves per editor matched.
- The seven-case strict sample matched 80 frames and differed on 11 against each reference. All 14 saves matched.
- A separate run across all 134 themes against the complete terminal matched 1,742 frames and 268 saves per editor including undo. It covered overlapping labels, transparency, combining marks and wide text.

The wider development comparison passed 37 groups against the complete terminal. K1 passed `make check` and 1,046 sanitizer tests. The [redraw test](../tests/plugin-overlays.k1) ran 32 cycles.

The frozen Apple Silicon terminal at `67bc731` (`21f9c4aa6a7b`) passed all 51 comparison groups against `7f2a213e0d81`. Its digest stayed unchanged. The run repeated the 61 label histories, 66 [waiting-key histories](#waiting-for-a-second-key-in-vim) and 138 [count histories](#keeping-a-vim-count-with-its-binding) with the same controls as in development.

- All 64 key hint screens matched, including 46 styled popups.
- [Lua decorations](../tests/parity/lua_decorations.py) matched 173 screens across 38 workflows. [Gutter signs](../tests/parity/lua_gutter.py) matched 103 across 26.
- [Lua surfaces](../tests/parity/lua_surfaces.py) covered 193 styled screens and 35 active buffer and window layout checks.

**First Mac archive run.** The ordinary and optimized runs at `67bc731` each passed 1,046 tests. In 281.791 seconds, 625 process tests passed, three skipped and one timed out. The [small-window Welcome test](../tests/first_run_test.py) expected “What’s new in Red” and saw “Discover every command.”

With the original executable and test, 12 isolated repeats and 24 traced repeats passed. Before each of three `xcit` inputs, every trace located “Esc edit” on rows 6, 6 and 7. The last two readings came from earlier layouts.

The test-only change at `3ed9460` waits for the new grid and the prompt on its expected row. At 36×13, 35×14 and 35×11, all 24 traced repeats on the same executable saw rows 6, 7 and 5 respectively. All 28 ordinary focused repeats also passed. The original timeout’s cause remains open.

**Mac retry.** The original `make check` had passed before the stop. The archive retry kept terminal `21f9c4aa6a7b` unchanged and substituted only `tests/first_run_test.py` from `3ed9460`. It passed self-check, 22 keyboard checks, 63 replays and 1,046 tests in each ordinary, optimized and sanitizer run. The process suite passed 626 with three skips in 270.335 seconds. The desktop passed strict verification of its ad hoc signature and a hidden AppKit check with a 1080×680 capture. The benchmark took 2,104 ms for 100,000 moves and redraws with a guest active. The original test file was restored afterward.

The Intel Mac terminal and desktop (`5f759e5716e9`, `b6ef27d64d2f`) and Windows x64 console and GUI (`756b84e1d4a1`, `77d001afc094`) passed static checks without execution.

### Waiting for a second key in Vim

At `2a7787d` (tree `91b10851`), `SetWaitingKey` looks up the next key in the table supplied by the binding. For example, the following setting makes F12 followed by `x` move the cursor right.

```toml
keys.normal.F12 = { SetWaitingKey = { x = "MoveRight" } }
```

An unmatched key ends the wait without running its usual action. A nested binding can open another menu. The configuration check rejects a bare action where the next-key table belongs. A [reload test](../tests/key-hints.k1) checked that K1 releases the waiting state over 48 cycles.

The first 35 histories against Rust `80d78e10` matched 149 screens and 29 of 70 saves. The final Mac development [comparison](../tests/parity/mapped_waiting.py) ran 66 histories against each of the complete Rust terminal (`7f2a213e0d81`) and published Red 0.17.0.

- Each run matched 989 screens and 127 saves per editor directly. Another 37 screens and five saves per editor used separate checks with a letter as the macro prefix, a paste without a pending shortcut or a regular nested movement in Insert mode.
- In earlier strict runs of five cases per reference, 42 screens matched and 37 differed. Five saves matched and five differed.

The wider development run passed all 45 groups against the complete terminal. Separate [key hint checks](../tests/parity/key_hints.py) matched 107 screens including 60 styled popups against that terminal, and seven screens including six styled popups against the release. K1 passed `make check` and 1,044 sanitizer tests. The CLI and macro plugin process checks had 49 passes and one skip.

The frozen Apple Silicon terminal at `2a7787d` (`80f03078d89f`) passed all 35 comparison groups against `7f2a213e0d81`. These included the 66 waiting-key histories and the 138 [count histories](#keeping-a-vim-count-with-its-binding). The executable digest stayed unchanged.

That Mac archive also passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,044 tests in each ordinary, optimized and sanitizer run. The process suite passed 626 with three skips in 269.566 seconds. The desktop passed strict verification of its ad hoc signature and hidden AppKit checks with a 1080×680 capture. A guest ran during testing. The benchmark took 2,240 ms for 100,000 moves and redraws with Wine active.

**Debian terminal at `2a7787d`.** The guest verified 1,854 source inputs and passed 1,043 tests in each ordinary, optimized and sanitizer run. The process suite passed 622 with seven skips in 592.697 seconds. All 22 keyboard checks passed. The built and installed terminals matched (`cb5fccf6a745`, package `2c98fb4fc48f`) and each passed 63 replays.

Against complete Linux Rust `80d78e10`, 14 count histories matched 284 screens and 28 saves per editor. The 16 waiting-key histories matched 217 screens and 27 saves directly, with 37 screens and five saves checked separately. The remaining checks covered three key hint screens, 13 Git range screens and index checks, six HEAD checks and six Git marker checks.

### Keeping a Vim count with its binding

At `d57bcd8` (tree `558d59cd`), a resolved binding consumes the count even when its action takes no count. A count repeats a whole sequence, including any repetition inside it. For example, with F6 bound to a vertical split, `2` then F6 creates two new panes. The next `i!` inserts one exclamation mark. Moving a divider requires an active resize.

The initial Mac comparison at `161d663` against complete Rust `80d78e10` (`7f2a213e0d81`) matched 62 of 130 cases. The 68 differences included 46 file differences, with 41 extra insertions. All three new [unit tests](../tests/binding-counts.k1) failed before the change and passed afterward. An early candidate matched all 130 cases against both the complete Rust terminal and published Red 0.17.0.

The final Mac development build included the Git warning changes at `6aff307`. It passed `make check`, 1,043 sanitizer tests and 63 comparison groups against the complete terminal. The per-key checks recorded 7,551 direct matches and seven separate controls.

The expanded [count comparisons](../tests/parity/mapped_counts.py) covered 138 histories against each Rust reference. Each run matched 2,996 styled frames and 276 saves per editor. The checks covered pane movements, action lists, notices, saves, the next edit and undo. A temporary profile let the driver check which theme changes persisted after a preview.

The frozen Apple Silicon archive at `d57bcd8` (terminal SHA-256 prefix `0440caf0d0cc`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,043 tests in each ordinary, optimized and sanitizer run. The process suite passed 625 with three skips in 279.351 seconds. The signed desktop passed strict verification and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,339 ms for 100,000 moves and redraws while a guest and comparisons ran.

**Frozen Mac comparisons.** The terminal digest stayed `0440caf0d0cc` throughout the separate run against `7f2a213e0d81`. All 120 groups passed across 939 histories. The save counts are per editor.

| Suite | Histories | Matching screens | Separate screens | Matching saves | Separate saves |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Counts](../tests/parity/mapped_counts.py) | 138 | 2,996 | 0 | 276 | 0 |
| [Positions](../tests/parity/mapped_positions.py) | 146 | 816 | 3 | 289 | 3 |
| [Input](../tests/parity/mapped_input.py) | 188 | 1,036 | 72 | 541 | 23 |
| [Selection](../tests/parity/mapped_selection.py) | 295 | 2,231 | 56 | 872 | 13 |
| [Navigation](../tests/parity/mapped_navigation.py) | 172 | 1,190 | 24 | 344 | 0 |
| **Total** | **939** | **8,269** | **155** | **2,322** | **39** |

Static checks passed for the Intel Mac terminal (`e615211442fb`) and desktop (`e8e0e698a90c`), and for the Windows x64 console (`5f048b6d22ca`) and GUI (`5b1a8db1d3cd`). These checks did not launch the applications.

The unchanged `d57bcd8` Windows pair later passed the offline Wine 8 smoke tests. The host verified the 1072×634 frame (`42edb9f8295d`) and picture pixels (`dfcd065758cd`). Tool and language checks passed. Session cleanup removed only folders 20, 21 and 24 of 26. Other checks covered reuse of a session claim, names that differ by case and preservation of a 1,010-byte draft. This run did not test individual mapped actions or native Windows.

### Reporting a Git check cancelled by a file reload

At `6aff307` (tree `c0434943`), reloading a file during a Git hunk check discards the outdated callback and its effects. The editor can still show “Git target changed. Select the lines again.” It does so only if the original pane, document and last input still match.

Only exit events for the bundled hunk reader and its dry run carry those identifiers. Navigation and the command that applies the patch do not carry them. The [ownership rules](architecture.md#memory-ownership) leave user plugin permissions and arguments unchanged. The [regression tests](../tests/plugin-process.k1) cover newer input, changes of pane or document, unrelated callbacks and the identities of queued processes.

The first Mac candidate delivered the warning in 76 of 76 timing trials. The final isolated build used `161d663` with the six product and test files from `6aff307`. Its terminal (`87b48c26b13f`) delivered all 80 warnings. No trial applied a patch. Every trial preserved the replacement bytes and Git index. The build passed 45 focused sanitizer checks and the full 1,040-test sanitizer run. The process run had 30 passes and two skips.

These trials verified cancellation on reload. The [earlier timeout](#keeping-the-edit-visible-after-a-scroll-or-jump) was untraced and its cause remains open.

**Rejected Git ranges.** The isolated build passed 36 of 38 groups against the complete Rust `80d78e10` terminal. Five frames for rejected ranges lacked the `~` marker on row two in Rust. All five differences recurred against both that terminal and published Red 0.17.0.

A separate timing probe saw the marker in all five K1 cases by the first sample, about 0.45 seconds after the command. Neither Rust terminal showed it then. Both showed it by about 5.1 seconds, including the final 60 ms wait.

The test-only change at `00ae28a` calls the existing `first_sign` check in the [range driver](../tests/parity/git_range.py) before issuing those five invalid commands. With the same K1 executable, all five checks in three focused groups passed against each reference.

**Apple Silicon archive.** The frozen `6aff307` terminal (`2d571170a19a`) passed `make check`, self-check, 22 keyboard checks, 63 replays and 1,040 tests in each ordinary, optimized and sanitizer run. The process suite passed 625 with three skips in 281.624 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,467 ms for 100,000 moves and redraws while a guest and other tests ran.

During verification, the only file temporarily updated was the comparison driver `git_range.py` from `00ae28a`. The broader comparison passed 37 of 38 groups. On the first 80×36 frame of `stack`, K1 showed a `~` beside `fresh();` and Rust did not. That group matched 44 of 45 grids, all 45 index checks and all five HEAD checks. The original driver was restored. The terminal executable stayed unchanged.

**First resize.** A Mac diagnostic on the unchanged archive resized the terminal before opening the comparison. Neither editor showed the marker at 180 ms in any of four histories. The following times show when the probe first observed it.

| History | Rust (seconds) | K1 (seconds) |
| --- | ---: | ---: |
| `stack` | 5.008 | 0.202 |
| `shorter` | 5.044 | 0.200 |
| `fallback` | 5.047 | 0.215 |
| `narrow` | 5.038 | 0.208 |

At `c0b15e9`, the driver waits for the first Git marker after a leading resize. The focused run on those four histories and the five rejected ranges matched all 38 grids, 38 index checks and nine HEAD checks.

The full rerun with the `c0b15e9` tests passed **38 of 38 groups** against `7f2a213e0d81`. The list of 175 histories was byte-identical to the earlier 37-of-38 run. It covered selected lines, hunks, jumps, ranges, marker order and marker positions. The Mac executable still matched `2d571170a19a` afterward. This retry does not establish the cause of the earlier untraced failures.

### Keeping the edit visible after a scroll or jump

At `161d663` (tree `1e8d11206dd1`), a Vim scrolling binding consumes its count. Previously, pressing `2` then F6 followed by `i!` inserted two exclamation marks with eight bindings. The next edit now inserts one. A binding for `MoveLineToViewportBottom` places the current line on the last row allowed by the scroll margin. Jumps and undo use display cells to track the visible part of a wrapped line.

Both new [scroll tests](../tests/scroll.k1) failed before the change. All 21 focused tests then passed. The Mac development build passed `make check` and 1,039 sanitizer tests. Restoring both Ctrl-F cases took movement from 3,518 to 3,520 direct matches plus three controls. Across the four key suites, 7,551 states matched directly and seven used separate controls.

The [mapped viewport checks](../tests/parity/mapped_viewport.py) ran against complete Rust `80d78e10` (`7f2a213e0d81`) on the final Mac development build and against published Red 0.17.0 on an earlier candidate. Each run covered 81 histories, 549 direct screen matches, 48 separately checked screens and 162 writes per editor. Eight extra Rust runs used a separate line-scroll binding to check the intended bottom position.

An earlier run passed 31 of 32 groups with seven differing frames after `H`, `M` or `L`. A separate run passed 18 of 21 mapped groups, with differences in wrapped paging and an expectation for a count prefix. All 13 focused groups then passed.

Two broader development runs passed 42 of 44 groups and 40 of 43 groups. The first missed horizontal insertion and history cases. The second missed line, remap and horizontal cases. Each of the five passed three unchanged repeats. Delaying driver reads by 220 ms reproduced four misses covering line movement, remapping, horizontal scrolling and Insert followed by undo and `X`. All four passed using the existing waits for replies. The original causes remain open. The horizontal mapping checks also verify modes and writes after edits.

The final development comparison against the complete terminal passed 33 of 33 groups. These included 77 [scrolling histories](../tests/parity/scrolling.py) with 971 direct screen matches, three separate first-row checks and 24 saves. A separate run passed 23 of 23 groups for windows, editor views, mouse scrolling and history. The broader runs were not repeated as a single suite.

**Jumps on wrapped lines.** In the initial protocol v5 checks, 26 of 160 histories matched the expected positions across three steps. After all 160 matched, adding edits exposed 16 differences on undo screens even though all saved bytes matched.

The final [wrapped jump tests](../tests/parity/wrapped_jumps.py) covered four terminal sizes, ten line lengths and four margins, plus two edit targets. Against each of the complete Rust terminal and published release, the 162 histories matched 806 frames directly and two more after scrolling the reference to reveal the target. Each editor made 324 verified writes. Each Rust reference made four extra writes. Before the last paging change, a strict run of the two targets matched six of eight frames and all four writes per editor.

**Variable line lengths.** A separate exploration checked text and cursor position at 15 steps in each of 144 histories. It did not compare styles. Differences fell from 1,012 at `3816c65` to 98 in the final development comparison. All K1 edit targets were visible. Independent checks accounted for 78 corrected displays. The other 20 viewport differences remain open.

Before the final refactor, all 98 positions were also checked by deleting with `x`, saving, undoing and saving again. K1 and both Rust terminals wrote identical bytes in that check.

**Frozen Mac comparison.** The `161d663` terminal (`f36e895749d0`) passed all 77 groups against `7f2a213e0d81`, with the earlier counts for the seven sets of scripts. The separate `make verify` run stopped at a Git reset timeout. Of 628 process tests, 624 passed, three skipped and one timed out.

**Mac retry.** The timed-out test passed 12 of 12 isolated repeats. The separate `make -o build verify sanitize desktop bench` run kept both the original executable (`f36e895749d0`) and tests unchanged. It passed self-check, 22 keyboard checks, 63 replays and 1,039 tests in each ordinary, optimized and sanitizer run. The process suite passed 625 with three skips in 285.885 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,074 ms for 100,000 moves and redraws with a guest and diagnostics running.

**Git reset notices remain under investigation.** Every diagnostic trial preserved the file and index. The warning did not always appear.

| Mac diagnostic at `161d663` | Notices seen | File and index preserved |
| --- | ---: | ---: |
| Original frozen executable | 35 of 36 | 36 of 36 |
| Same executable with a temporary Git wrapper logging commands | 61 of 64 | 64 of 64 |
| Separate build tracing callbacks | 65 of 72 | 72 of 72 |

The wrapper recorded no `git apply` without `--check`. In the traced build, seven missed notices coincided with a revision change. Two occurred when requesting a warning, four when returning with a staged warning and one when starting the next process. The original timeout had no trace, so its cause remains open.

**Debian 12 terminal at `161d663`.** The offline x86-64 QEMU guest verified 1,851 tracked inputs and passed both self-checks, 22 keyboard checks and 1,038 tests in each ordinary, optimized and sanitizer run. Of 628 process tests, 621 passed and seven skipped in 549.502 seconds. The guest and host verified package `425993e7c0d3`. The built and installed executables matched (`cdeef75e5914`) and passed 63 replays each.

The complete Linux Rust `80d78e10` comparison covered four sets of checks.

- Nine wrapped jumps matched 41 screens directly and two targets after scrolling to reveal them. Each editor made 18 writes, with four extra Rust writes.
- Eleven viewport histories matched 51 screens directly and 30 through five extra Rust runs. Each editor made 22 saves.
- Scrolling matched 37 styled screens without saving files.
- The `insert-Undo-X` [mapped history](../tests/parity/mapped_history.py) used separate controls for all seven screens and five saves.

### Keeping the next Vim edit on target after dragging in Insert mode

Start with `abcdef`, press `i`, drag across `bcd` and press `d`. The file now reads `aef`. At `3816c65` (tree `02e11752`), Escape keeps the cursor on `e`, so the next `x` leaves `af`. The earlier K1 build left `ef`. A [focused test](../tests/text-mouse.k1) first found the cursor at offset zero instead of one.

Deleting a selection with `d` or `x` finishes the deletion before typing starts. With `c`, the change and replacement text share one undo step. A mapped `MoveRight` stays with typing. Plain clicks still allow the arrow keys and Delete, and edits before and after the click undo independently. A separate check used local Neovim 0.12.6.

In a Mac development comparison against complete Rust `80d78e10` (`7f2a213e0d81`), matching drag histories rose from 80 of 140 to all 140. The protocol v5 client kept clipboard data in memory. The histories included typing, cancellation and the next `x`. K1 passed `make check`, 1,035 sanitizer tests and 41 process tests. All 51 development comparison groups passed before the final test-only changes.

**Mouse and clipboard checks.** An intermediate 71-case run against the complete Rust terminal exposed eight differing frames in two histories that returned to Insert. The final [mouse clipboard driver](../tests/parity/mouse_clipboard.py) ran 91 histories against that terminal and separately against published Red 0.17.0. Each run checked 118 clipboard requests in memory and 182 saves per editor. The system clipboard stayed untouched.

| Frame checks per reference | Count |
| --- | ---: |
| Direct matches | 1,271 |
| Matches from four independent gestures starting on the last visible letter, `f` | 39 |
| Separate column checks for line endings | 26 |
| Separate column checks for mapped movements | 10 |

Before the final test changes, each `--strict` run matched 1,285 frames directly, with 61 frame differences and four differing pairs of clipboard and file results. Both ways of checking the frames account for 1,346 observations.

A separate terminal probe expected one undo to restore a file after multiple edits. That cleanup check failed. The repeat checked saved bytes through every undo in all 17 scenarios, plus eight separate cases per reference. These exploratory runs remain outside the comparison totals.

The frozen Mac terminal at `3816c65` (`272acaca7d01`) passed all 51 comparison groups against `7f2a213e0d81`. It repeated the 91 mouse clipboard histories with the same controls and all 87 [pointer histories](#reporting-the-caret-for-rectangular-selections-on-macos). The 89 [Vim clipboard histories](../tests/parity/vim_clipboard.py) checked 1,020 styled frames, 91 clipboard events and 178 saves.

**Apple Silicon archive.** The terminal digest prefix stayed `272acaca7d01` before and after those 51 groups. Ordinary, optimized and sanitizer runs each passed 1,035 tests. The archive passed self-check, 22 keyboard checks and 63 replays. The process suite passed 625 with three skips in 279.487 seconds. Strict signature verification and the hidden AppKit test passed, including wheel input, the block caret and a 1080×680 capture. The benchmark took 2,113 ms for 100,000 moves and redraws with a guest and other checks active.

The frozen `3816c65` Mac terminal also passed 39 of 39 groups against `7f2a213e0d81`.

- The 68 [multiple-cursor histories](../tests/parity/multi_cursor_writes.py) matched 594 screens and 136 saves.
- The 38 [window histories](../tests/parity/windows.py) matched 410 pane screens and cursor positions.
- The 77 [scrolling histories](../tests/parity/scrolling.py) matched 971 screens and 24 saves, with three separate top-row checks.
- The 38 [editor view histories](../tests/parity/editor_views.py) matched 287 screens and three saves. The driver also checked five #535 cursor positions and two startup frames separately.

**Separate key checks.** Local tests used the same K1 code with only log and parity evidence changes through `60e0a2d`. The Rust key oracle (`a4cedb5a045f`) came from the complete locked `80d78e10` clone with three test examples added. Across four suites, 7,551 states matched directly and seven used separate controls.

| Key suite | Direct matches | Separate controls |
| --- | ---: | ---: |
| [Multiple cursors](../tests/parity/multi_cursor.py) | 970 | 0 |
| [Movement](../tests/parity/movement.py) | 3,520 | 3 |
| [Source actions](../tests/parity/source_actions.py) | 1,798 | 4 |
| [Editor](../tests/parity/editor.py) | 1,263 | 0 |

**Debian x86-64 terminal.** A loopback-only QEMU guest verified the source changes across 1,849 inputs at `3816c65`. It passed both self-checks, 22 keyboard checks and 1,034 tests in each ordinary, optimized and sanitizer run. The process suite passed 621 with seven skips in 555.880 seconds. Package `4ef939f99e2a` passed host verification. The built and installed executables matched (`2577dc6bf23e`) and each passed 63 replays.

The guest completed all four comparisons against the complete Linux Rust `80d78e10` terminal (`3618bfeba7cc`).

| Histories | Screens | Saves per editor |
| --- | --- | --- |
| 91 pointer histories | 1,271 direct, 39 from four repeated gestures and 36 separate column checks | 182 |
| 6 Insert histories | 44 direct | 20 |
| 8 position cases | 37 direct and 3 separate | 13 direct and 3 separate |
| 4 register histories | 28 direct | 12 |

The pointer checks recorded 118 clipboard requests in memory.

### Reporting the caret for rectangular selections on macOS

At `b056d83` (tree `bcfee327d19c`), K1 reports `VisualBlock` mode and the active caret to AppKit. A single continuous range across a rectangle would include text outside the selection and a line number. The [K1 test](../desktop/accessibility.k1) checks the caret in a fresh file and after three earlier selections.

The new focused K1 and hidden AppKit checks both failed before the change and passed afterward. The Mac development build passed `make check`, desktop checks and build, five focused sanitizer tests including two wheel cases, strict signature verification and a hidden AppKit check with a 1080×680 capture.

Separate offline test modules exercised embedded Revide and AccessKit at 100×30 using Rust `80d78e10` and the 0.17.0 release source (`4da31e70`). Each ran eight histories in fresh processes, covering the four block scenarios, Escape, character and line selections, and command entry. The files stayed identical. These checks did not launch a native Rust window or assess spoken output.

The frozen Apple Silicon archive at `b056d83` (terminal SHA-256 prefix `dfab1dcbd7e0`) passed self-check, 22 keyboard checks, 63 replays and 1,032 tests in each ordinary, optimized and sanitizer run. The process suite passed 625 with three skips in 281.786 seconds. Strict signature verification and the hidden AppKit test passed, including the `VisualBlock` caret check and a 1080×680 PNG. The benchmark took 2,040 ms for 100,000 moves and redraws with a guest and other checks active.

The archived terminal passed all 23 pointer comparison groups against complete Rust `80d78e10` (`7f2a213e0d81`).

| Pointer checks | Histories | Matching styled screens | Matching saves |
| --- | ---: | ---: | ---: |
| [Selection](../tests/parity/mouse_selection.py) | 41 | 187 | 82 |
| [Insert mode](../tests/parity/mouse_insert.py) | 12 | 87 | 39 |
| [Scrolling during a drag](../tests/parity/mouse_scroll.py) | 34 | 109 | 66 |

A separate locked offline Rust release run passed 27 filtered tests in `editing`. The `mouse_selection_` filter picked 26 tests and `test_undo_insert_text_action` picked one.

### Comparing mapped Vim keys across 1,130 histories

The first Apple Silicon run at `da40faa` passed 144 of 145 groups. The exception was the [CRLF block insertion](#checking-line-endings-after-a-mapped-block-insertion) in `mapped_positions-17`. The frozen `b056d83` terminal (`dfab1dcbd7e0`) passed **145 of 145 groups** against complete Rust `80d78e10` (`7f2a213e0d81`). The table separates direct matches from results checked against independent expectations.

| Suite | Histories | Matching screens | Separate screens | Matching saves | Separate saves |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Edits](../tests/parity/mapped_edits.py) | 165 | 979 | 0 | 330 | 0 |
| [Positions](../tests/parity/mapped_positions.py) | 146 | 816 | 3 | 289 | 3 |
| [Input](../tests/parity/mapped_input.py) | 188 | 1,036 | 72 | 541 | 23 |
| [Selection](../tests/parity/mapped_selection.py) | 295 | 2,231 | 56 | 872 | 13 |
| [History](../tests/parity/mapped_history.py) | 18 | 84 | 46 | 54 | 30 |
| [Navigation](../tests/parity/mapped_navigation.py) | 172 | 1,190 | 24 | 344 | 0 |
| [Registers](../tests/parity/mapped_registers.py) | 27 | 189 | 0 | 81 | 0 |
| [Files](../tests/parity/mapped_files.py) | 55 | 468 | 3 | 116 | 0 |
| [Save commands](../tests/parity/mapped_saves.py) | 64 | 486 | 1 | — | — |

Navigation included 24 separate Insert-mode screens. The Files suite checked three #550 highlights separately. Save commands verified **487 disk states** across 64 histories. Those are checks on file contents, so the save columns for that suite are blank.

### Checking line endings after a mapped block insertion

The first Mac comparison stopped in `mapped_positions-17` at step two of `extra-block-ends-0`. Complete Rust `80d78e10` (`7f2a213e0d81`) and the frozen K1 `da40faa` terminal (`5b7ff4395730`) displayed the same two rows. Rust wrote 13 bytes, including an extra carriage return on each row. K1 preserved the original CRLF pairs and wrote 11 bytes. Published Red 0.17.0 split the rows at the carriage returns. Undo restored the same seven bytes in all three editors.

The test-only change at `23d002f` passed `make check`. The [mapped position driver](../tests/parity/mapped_positions.py) checks the exact expected bytes and write notice for each editor. Eight focused histories ran against each Rust terminal on the unchanged Mac build.

| Rust terminal | Matching screens | Separately checked screens | Matching saves per editor | Separately checked saves per editor |
| --- | ---: | ---: | ---: | ---: |
| Complete `80d78e10` | 37 | 3 | 13 | 3 |
| Published 0.17.0 | 31 | 9 | 13 | 3 |

With `--strict`, the three CRLF cases matched 12 of 15 screens against the complete terminal and six of 15 against the release. Each matched three of six saves. The full mapped position rerun against `80d78e10` passed 19 of 19 groups across 146 histories. It matched 816 screens and 289 saves directly, with separate checks for three screens and three saves per editor.

### Accumulating fractional scrolls in a desktop window

At `da40faa` (tree `24a3d8e6`), each window keeps its own fractional wheel movement. K1 applies `mouse_scroll_lines` once per whole tick. Precise scrolling on macOS uses the current text row height. A single event can emit at most 64 ticks in either direction.

The original Mac adapter scrolled on each of three synthetic −25-point inputs at a row height of 20 points. A three-tick wheel event scrolled only once. With three lines per tick, the [expected counts](../tests/revide-wheel.json) for the three point inputs are now `0, 0, -1`. The wheel event gives `3`.

The updated adapter delivered signed amounts and heights for ten synthetic Core Graphics samples. The final hidden AppKit check ignored Command-wheel, verified movement at three and four lines per tick and left a pending paste intact during partial input. Before the last modifier check, K1 passed `make check`, 1,031 sanitizer tests and two separate desktop tests.

The unmodified Revide `80d78e10` source passed five input tests and 14 accessibility and grid tests. The locked Rust 1.99.1 release test build with `--no-run` took 117.36 seconds. Cargo warned about future compatibility of `block` 0.1.6.

In a separate source export, a [test-only Rust probe](../tools/revide_wheel.rs) reproduced the fixture exactly across 11 sequences and 79 counts. The reference executables stayed unchanged. These [scrolling checks](testing.md#compare-desktop-scrolling) use synthetic input. Physical mouse and trackpad behavior remains unverified.

The frozen Apple Silicon archive at `da40faa` (terminal SHA-256 prefix `5b7ff4395730`) passed self-check, 22 keyboard checks, 63 replays and 1,031 tests in each ordinary, optimized and sanitizer run. The process suite passed 625 with three skips in 273.680 seconds. The desktop passed strict signature verification. Its hidden AppKit `--desktop-test` checked wheel magnitude and fractional scrolling through the native event handler and captured a 1080×680 PNG. The benchmark took 2,236 ms for 100,000 moves and redraws while a guest and other checks ran.

Static checks at `da40faa` verified x86-64 architecture and local signatures for the Intel Mac terminal (`1ef2e69c398f`) and desktop (`227ded26364b`). The Windows x64 console (`932b36a13885`) and GUI (`f10df73a7b80`) passed subsystem, resource and DLL checks. These checks did not launch the binaries.

**Windows under Wine 8.** An offline guest with Symbola verified seven input hashes three times and ran the same `da40faa` console and GUI builds. The [Windows smoke test](../tests/windows_smoke.py) ran `--desktop-test`. The [Windows input check](../desktop/window-win.c) sent wheel messages to its own window. The Windows message handler ignored the Ctrl gesture. The [desktop bridge](../desktop/bridge.k1) verified the next two reports as +3 and −¼ ticks. This was synthetic input under Wine. Native Windows and physical devices remain unverified.

Console, protected write, worker, filter, filetype, Lua, tool, export and cleanup checks passed. The recovery test preserved a prepared 1,010-byte draft and kept names differing by case separate. The host verified the 1072×634 frame (`8c589e8f4423`) and the 160×168 picture (`33eea2a9457e`), including orientation, seams, corner colors and transparency.

**Debian x86-64 desktop.** The [GTK checks](../tests/linux_desktop.py) at `da40faa` ran under GTK 3.24.38 and Xvfb. Package `efb902689fae` passed verification. The built and installed desktop executables matched (`f6eb8fc8bbee`). Four hidden-window test calls passed the synthetic wheel check. The host verified three 1080×655 captures (`d507f565cd62`, `96c45fde2da2`, `e9e52f73a99e`) and checked the 160×168 picture region for orientation, seams, corner colors and transparency in both the built and installed versions.

### Copying fields from a Markdown reply table

At `d706b65` (tree `1f6f694c`), copying a complete row rejoins wrapped text within each field and keeps empty fields in place with tabs. A partial selection copies only the highlighted fragments. If a word cannot fit in a column, the panel stacks labels above values. A header without data still shows the labels. Inline code keeps repeated spaces, including spaces inside a quoted argument.

The [layout code](../screen/panel-tables.k1) reserves space for the first set of rows and grows that space geometrically as tables accumulate. K1 shows the table as source if the layout would exceed 16,384 fields or if the header size multiplied by the row count would exceed 2 MiB.

The first Mac development run passed 43 of 44 cases. Searching for `eV` crossed the boundary between `Name` and `Value`. The final run passed 23 groups against complete Rust `80d78e10` (`7f2a213e0d81`) and 12 against published Red 0.17.0. Each comparison included the following.

- [Table selections](../tests/parity/panel_tables.py) covered 62 histories with 570 matching screens, 22 independently checked screens and 124 saves per editor. Eleven copied selections differed. The driver checked the expected bytes for each editor and retained 21 raw screen differences.
- Five [inline code and header cases](../tests/parity/panel_literals.py) used separate Rust runs with visible markers for spaces or hard breaks between labels. The driver checked 45 control screens, ten saves per editor and ten additional Rust saves. All 45 original screens differed.

The complete Rust run also covered 78 other Markdown histories with 643 matching screens and 156 saves per editor, five tag cases with 60 control screens and ten saves per editor plus ten extra Rust saves, and seven click cases. K1 passed 23 focused checks and 1,029 sanitizer tests. Seven separately selected Rust library tests for selection passed.

The frozen Apple Silicon archive at `d706b65` (terminal SHA-256 prefix `c929bc9a75f7`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. Ordinary, optimized and sanitizer runs each passed 1,029 tests. The process suite passed 625 with three skips in 274.603 seconds. The signed desktop passed strict verification and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,055 ms for 100,000 moves and redraws with overlapping builds and guest activity.

The same Mac archive passed 28 of 28 groups against `7f2a213e0d81`. The driver split the earlier 23 groups differently. The histories, screen and save counts, and separate checks remained the same.

The `d706b65` terminal and desktop cross-builds passed static checks for Intel Mac (`c8804192ccd8`, `f38c64050700`) and Windows x64 (`9fb0b950fe65`, `d426646e359a`). The Intel Mac checks were static only.

An offline Wine 8 guest ran those Windows binaries and repeated all seven checksum checks. Keyboard, Helix, shell, file and tool checks passed, along with ten exports, seven file associations and Lua filetype checks. Session tests covered 26 cleanup folders, preservation of a prepared 1,010-byte recovery draft and names that differed by case. The host verified the 1072×634 frame (`3a5ad5411547`) and 160×168 picture (`bca9a0ddd72b`). This run covered neither native Windows nor wheel input.

**Debian 12 terminal at `d706b65`.** An x86-64 QEMU guest with loopback only verified the source changes across 1,846 tracked inputs. Both self-checks, 22 keyboard checks and 1,028 tests in each ordinary, optimized and sanitizer run passed. The process suite took 543.083 seconds with 621 passes and seven skips. Zsh was unavailable, one case required Finder and five required the Mac terminal.

The guest and host verified package `f847a5a264ab`. The built and installed executables matched (`0914884d4723`) and passed 63 replays each. The terminal comparisons against complete Linux Rust `80d78e10` (`3618bfeba7cc`) covered the following.

| Cases | Screen checks | Saves per editor | Additional checks |
| --- | --- | ---: | --- |
| 14 panel selections | 117 styled matches | 28 | |
| 2 inline tag histories | 24 controls | 4 | 4 extra Rust saves and 24 raw screen differences |
| 18 tables | 164 direct matches and 8 separate checks | 36 | 4 differing copied selections and 8 raw screen differences |
| 5 literal selections | 45 controls | 10 | 10 extra Rust saves and 45 raw screen differences |
| 3 panel links | 24 matches | 2 | No warnings |

**Layout time and scratch space.** An optimized Mac helper compared the development code just before reserving space for lists with the final code at `d706b65`. All 645 K1 inputs outside the tests matched the final revision. Each width used 11 alternating pairs of processes. Each process ran one warm-up batch and five measured batches of four layouts each. The times below are medians of the process medians, in microseconds per layout.

| Tables in one reply | Width in columns | Before (µs) | After (µs) | Peak bytes reserved before | Peak bytes reserved after |
| --- | ---: | ---: | ---: | ---: | ---: |
| One 256-row table | 24 | 510.74 | 398.79 | 4,111,496 | 2,620,792 |
| One 256-row table | 42 | 390.20 | 299.83 | 2,620,792 | 1,572,504 |
| One 256-row table | 96 | 312.18 | 230.64 | 2,358,720 | 1,310,432 |
| 256 one-row tables | 24 | 359.25 | 309.20 | 2,801,136 | 2,229,792 |
| 256 one-row tables | 42 | 401.76 | 327.78 | 2,882,864 | 1,834,576 |
| 256 one-row tables | 96 | 397.01 | 325.82 | 2,882,864 | 1,834,576 |

The final layout took less time in all 11 pairs at each width for both workloads. The line counts and checks on the last rows agreed. The measurement covered CPU work through `panel-lines`, including row construction and sampling scratch reservations starting at 262,144 bytes. It excluded drawing and did not measure total memory. A guest was active. The one-minute load averages were about 5.92 for the single table and 6.93 for the many small tables.

### Showing character references and following displayed file paths

At `e43564d` (tree `0f1bd0bf`), Markdown replies decode named and numeric character references. For example, `&#x96EA;` displays as 雪 in prose and stays literal inside code. For an automatic file link with escaped punctuation, K1 checks the full displayed filename. An explicit Markdown link keeps its own destination.

The [generator](../tools/html_entities.py) uses Python’s `html.entities` table. All **2,125 names** matched the pinned `pulldown-cmark` 0.13.6 table in an offline comparison. The [generated JSON](../services/html-entities.json) has 2,127 lines including the opening and closing brackets. The installed editor uses the embedded table.

The initial Mac development run passed 20 of 21 [character reference cases](../tests/parity/panel_markdown.py). One escape sequence differed in color. After the correction, all 21 passed against each of the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0, with 170 matching screens and 42 saves per editor in each run.

The complete Rust comparison also passed 11 related groups. The 92 [Markdown table histories in source files](../tests/parity/markdown_tables.py) covered 630 matching screens, 39 separate checks and 40 saves per editor. K1 passed 12 focused checks, 27 process tests and 1,022 sanitizer tests.

The frozen Apple Silicon archive at `e43564d` (terminal SHA-256 prefix `1f6064e8ebbe`) passed self-check, 22 keyboard checks, 63 replays and 1,022 tests in each ordinary, optimized and sanitizer run. Of 628 process tests, 625 passed and three skipped in 265.633 seconds. The signed desktop passed strict verification and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,347 ms for 100,000 moves and redraws with a guest and other checks running.

The same archive passed all seven groups against `7f2a213e0d81`. The 21 character reference histories, one literal code case and three path cases matched 214 frames and 50 saves per editor. Five additional tag histories retained 60 original differences. A separate Rust run supplied 60 control frames and ten additional saves alongside the ten saves per editor. Four [panel link cases](../tests/parity/panel_links.py) matched 28 screens and two saves per editor.

### Copying lists and following links in quoted replies

At `1357f30` (tree `ec16f3c4`), selections keep the displayed list numbers, indentation, task boxes and link labels. The quotation bars stay on screen. In a reply containing `<em>src/main.rs</em>`, the next-link command `]l` can visit the file path and skips the closing tag.

The initial Mac development run passed 29 of 31 cases. The two differences concerned spacing at an empty heading and HTML coloring. The final [Markdown comparisons](../tests/parity/panel_markdown.py) ran against the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0. Each run covered two sets of checks.

- The 57 shared histories included the earlier 24 code cases. They matched 473 styled screens and 114 saves per editor.
- Five tag cases used a second Rust run with character references that displayed the same closing tags. The driver checked 60 frames against those controls and retained all 60 raw differences. It verified ten saves per editor and ten extra Rust saves.

The [K1 reflow test](../tests/panel-markdown.k1) checked the copied text and link target across 74 widths from 16 through 89 columns. The build passed 14 focused checks and 1,020 sanitizer tests. Twelve related comparison groups passed against the complete Rust terminal.

The frozen Apple Silicon archive at `1357f30` (terminal SHA-256 prefix `615912e8cad8`) passed self-check, 22 keyboard checks, 63 replays and 1,020 tests per configuration across ordinary, optimized and sanitizer runs. The process suite passed 624 with three skips in 264.338 seconds. Signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,406 ms for 100,000 moves and redraws with guest and validation work running.

The same archive passed all 12 comparison groups against `7f2a213e0d81`. It repeated the 57 shared histories and the five separate tag checks.

### Selecting code in a Markdown reply

At `cb7a375` (tree `a6182fbc`), Visual selection in a reply copies the displayed code with its indentation and internal blank lines. A long line still copies as one line when the panel wraps it. The language label and frame stay outside the selection and the searchable text. Copying the entire reply keeps the original Markdown.

The [terminal checks](../tests/parity/panel_markdown.py) pasted selections into a disposable file, saved, undid the paste and saved again. The Mac development build passed 24 cases against each of the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0. Each run matched 195 styled screens and verified 48 saves per editor against the expected bytes. Seven earlier regression groups also passed against the complete Rust terminal.

K1 passed `make check` and 1,017 sanitizer tests. The 11 focused sanitizer checks included [copy, search and cursor positions](../tests/panel-markdown.k1) at all 88 widths from 8 through 95 columns. They also checked plain text and which closing fences end a code block.

The wider Mac development comparison at `cb7a375` passed all 29 groups against `7f2a213e0d81`.

### Upstream source and dependency check

At 00:55:00–00:55:10 UTC, Rust Red’s main branch remained at `1c0e8725`. Of the 11 [tracked reports](#rust-red-bugs), nine were closed and #551 and #552 remained open. The locked checks still needed Vimlet 0.2.2 at `77c52609` and `merman` 0.13.1 at `1c0e8725`. The configured registry offered versions through 0.2.1 and 0.12.5 respectively. Comparisons continued against `80d78e10`.

The 01:54:56–01:55:07, 02:54:57–02:55:20 and 03:55:56–03:56:12 UTC rechecks still found `1c0e8725` at the tip, the same registry limits and only #551 and #552 open among those 11 reports.

**Separate panel build.** At 04:36 UTC, an isolated Mac build (`93ae8cfd8fdb`) used a clean `80d78e10` archive with the code and configuration from [PR #578](https://github.com/codersauce/red/pull/578) (`b8d11d27`). It omitted the documentation changes and a test relocation in `window.rs`. The one conflict resolution kept the pinned plugin imports and added `TextPanelNotice` and `TextPanelYank`. The lockfile stayed byte-identical. This build was separate from the complete pinned Rust terminal.

The command `cargo +1.99.1 build -p red --bin red --locked --release --offline -j 4` took 5 minutes 5 seconds. The separate test build initially stopped because `focus_panel` took different arguments. Removing only the width argument from the test allowed all 21 selected tests to pass, with 3,508 filtered out.

**Later source review.** At 04:54:59–04:55:52 UTC, main had advanced three commits and 70 changed files from `1c0e8725` to `9521de7c`.

- [PR #586](https://github.com/codersauce/red/pull/586) (`fde925bf`) added image paste in the Agent.
- [PR #588](https://github.com/codersauce/red/pull/588) (`3e11bc81`) changed startup, plugins, signals and accents.
- [PR #589](https://github.com/codersauce/red/pull/589) (`9521de7c`) changed pickers, settings and session recovery.

`Cargo.toml` and `Cargo.lock` matched the files at `1c0e8725`. At both revisions the locked check required `merman` 0.13.1. The registry still offered versions through 0.12.5. At `77c52609` it still offered Vimlet through 0.2.1 while the lock required 0.2.2. Only #551 and #552 remained open among the 11 tracked reports. The editor comparison target stayed at `80d78e10`.

At 05:54:58–05:55:45 UTC on December 25, the source review found [PR #590](https://github.com/codersauce/red/pull/590) at `8af4e5f5`, one commit beyond `9521de7c`. It changed 16 files with 632 additions and 592 deletions. The changes covered preserving keystrokes and paste during startup, terminal queries, signals and images. Locked resolution still lacked Vimlet 0.2.2 at `77c52609` and `merman` 0.13.1 at both `9521de7c` and `8af4e5f5`. Nine reports were closed. Only #551 and #552 remained open. The comparison target stayed at `80d78e10`.

At 06:09 UTC, a separate dependency check for `8af4e5f5` found no `detty` package in the configured Cargo registry. That revision requires exactly 0.1.0.

At 06:55:03–06:55:46 UTC on December 25, a source review found two more commits after `8af4e5f5`. [PR #593](https://github.com/codersauce/red/pull/593) (`dcd769fe`) addressed terminal shutdown when output blocks. [PR #595](https://github.com/codersauce/red/pull/595) (`49ded77d`) changed Sixel image proportions. The lockfile stayed unchanged. The `cargo tree --locked` checks still lacked `merman` 0.13.1 at `8af4e5f5` and `49ded77d`, and Vimlet 0.2.2 at `77c52609`. Of the 11 tracked reports, only #551 and #552 remained open. The comparison target stayed at `80d78e10`.

At 07:55:01–07:55:50 UTC on December 25, main had advanced four commits and 139 changed files beyond `49ded77d`. The source review covered the following.

- [PR #596](https://github.com/codersauce/red/pull/596) (`95317fb3`) changed comments and Copilot behavior.
- [PR #587](https://github.com/codersauce/red/pull/587) (`9ca8e4c1`) changed terminal handling.
- [PR #591](https://github.com/codersauce/red/pull/591) (`e377d27e`) changed Insert mode.
- [PR #592](https://github.com/codersauce/red/pull/592) (`627a57d8`) added `update.picture` to `agent:activity` in plugin API 0.25.0.

The `cargo tree --locked` checks still lacked `merman` 0.13.1 at `627a57d8` and `49ded77d`, and Vimlet 0.2.2 at `77c52609`. Only #551 and #552 remained open among the 11 reports. The editor comparison target stayed at `80d78e10`.

The 08:54:52–08:55:46 UTC source review on December 25 verified four commit hashes beyond `627a57d8`. The changes touched 43 files with 1,298 additions and 496 deletions.

- [PR #597](https://github.com/codersauce/red/pull/597) (`a8418530`) changed Escape after arrow movement on a newly indented line.
- [PR #600](https://github.com/codersauce/red/pull/600) changed Windows image detection and early keystrokes at `cbe42ff7`.
- [PR #598](https://github.com/codersauce/red/pull/598) (`f8220eea`) covered licenses and terminal self-check.
- [PR #602](https://github.com/codersauce/red/pull/602) (`0b7d9509`) changed how Windows handles pasted input at startup.

The configured Cargo registry lacked `detty` at `0b7d9509`, whose lockfile specifies 0.2.0. The earlier locked checks still lacked `merman` 0.13.1 at `627a57d8` and Vimlet 0.2.2 at `77c52609`. Nine of the 11 reports were closed and #551 and #552 remained open. The comparison target stayed at `80d78e10`.

At 09:55:00–09:55:47 UTC on December 25, Rust Red’s main branch was at `79fee143` ([PR #603](https://github.com/codersauce/red/pull/603)), one commit and seven changed files beyond `0b7d9509`. The Rust change blocks OSC 52 clipboard writes while the Agent controls a shared terminal. After control returns, writes stay blocked until the user runs a command. This was a Rust source review only.

The configured registry still lacked `detty` 0.2.0 at `0b7d9509` and `79fee143`, `merman` 0.13.1 at `627a57d8` and Vimlet 0.2.2 at `77c52609`. Only #551 and #552 remained open among the 11 reports. The editor comparison target stayed at `80d78e10`.

### Editing a multiline draft

At `6b20c5e` (tree `ed63faa7`), Alt-Enter, Shift-Enter and Ctrl-J insert a line break in a docked draft. In Insert mode, Left and Right cross line breaks in drafts and stop at line ends in ordinary files. The [focused tests](../tests/composer-history.k1) check both cursor behaviors and undo each newline shortcut in one step.

The initial Mac development comparison against complete Rust `80d78e10` (`7f2a213e0d81`) passed 17 of 20 histories. Alt-Enter missed the line break and the arrows stopped at it. After the change, all 20 [draft histories](../tests/parity/composer_history.py) passed against that terminal and published Red 0.17.0. Each run matched 109 styled screens and the exact text of 20 Lua submissions.

K1 passed `make check`, 24 focused checks and 1,015 sanitizer tests. A separate filtered run of the compiled Rust `80d78e10` library passed 36 `prompt_buffer` examples and four panel examples.

The wider Mac development run at `6b20c5e` passed all 17 groups against `7f2a213e0d81`. The [Vim Insert tests](../tests/parity/vim_insert_keys.py) covered 78 histories, 791 screens and 312 saves per editor. Other checks covered 88 [Agent draft frames](../tests/parity/agent_prompt.py), 109 [Lua composer screens](../tests/parity/lua_composer.py) with 26 replies and 25 history checks, seven panel search click cases, 26 Agent search screens and five Agent draft requests.

The frozen Apple Silicon archive at `6b20c5e` (terminal SHA-256 prefix `70d160e7c556`) passed 1,015 tests in each ordinary, optimized and sanitizer run, along with self-check, 22 keyboard checks and 63 replays. The process suite passed 624 tests with three skips in 263.573 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,215 ms for 100,000 moves and redraws while a guest and other checks were active.

The same frozen terminal passed all 40 comparison groups against the complete Rust terminal (`7f2a213e0d81`).

| Suite | Results |
| --- | --- |
| Prompt history | 76 histories and 497 matching screens, including eight keyboard controls. Four original click differences remained. Each editor made 79 callbacks, plus one extra Rust callback. |
| Agent | 26 search screens and five draft requests to the local fixture. |
| Vim Insert | 78 histories, 791 screens and 312 saves per editor. |
| Draft search | 94 histories with 314 direct matches, 46 typed controls and 168 separately checked query bars. Each editor made 94 submissions, with ten extra Rust controls. The raw inputs retained 188 screen differences. |
| Command entry | 52 histories, 238 styled screens and six saves per editor. |

**Debian terminal at `6b20c5e`.** The QEMU guest verified 1,836 inputs. Both self-checks, 22 keyboard checks and 1,014 tests per configuration passed. Of 627 process tests, 620 passed and seven skipped in 543.700 seconds. The guest and host verified the package (`5ba7997ff0ab`). The built and installed terminals were identical (`9d90ff902fea`) and each passed 63 replays.

Against the complete Linux Rust `80d78e10` terminal (`3618bfeba7cc`), 22 prompt history cases matched 141 screens and 23 submissions per editor with one extra Rust keyboard control. Four raw click differences remained. Agent search checked 26 transcript screens across two local turns per editor and five draft screens with five explicit local submissions. Vim repeat matched all 18 screens and eight saves.

### Recalling a prompt without sending it

At `c2491ca` (tree `0a2137b9`), pressing Up on the first visible line of a docked draft browses up to 50 distinct prompts from that panel. Down restores the unsent text and cursor. In Insert mode, Ctrl-R opens a literal history search with its own cursor. Up and Down preview matches. Enter accepts one as a single undoable edit. A second Enter sends it. In Normal mode, Ctrl-R still performs redo.

If the panel refreshes its history, K1 clears the selected match and keeps the search open. A pending Enter cannot submit the draft. Escape or Ctrl-G cancels the search and keeps the original text.

The first Mac development run passed 20 of 22 groups. Two misses involved narrow styling and the expected cursor position. Of 19 added cases, 17 passed initially. All six focused retries passed.

Before the final changes to restoration, disabled input and status display, the Mac development build ran against the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0. Each run covered the following.

- The [history driver](../tests/parity/composer_history.py) checked 56 cases and 388 styled screens. Eight screens used a separate keyboard run to check where a click placed the query cursor. The driver inserted a marker and checked 59 exact submissions per editor plus one extra Rust submission. The strict sample retained the four original click differences.
- The [Agent driver](../tests/parity/agent_search.py) checked 26 screens, two local turns per editor and five draft requests. Recall and undo sent no additional requests.

Against the complete Rust terminal, the final focused run covered 14 cases, 96 screens and 15 submissions per editor plus the extra keyboard control. It also repeated the Agent checks. K1 passed 1,013 sanitizer tests and 18 process tests.

The frozen Apple Silicon archive at `c2491ca` (terminal SHA-256 prefix `6781c2a35bf7`) passed self-check, 22 keyboard checks, 63 replays and 1,013 tests in each ordinary, optimized and sanitizer run. The process suite passed 624 tests with three skips in 272.088 seconds. The signed desktop passed strict verification and hidden AppKit checks with a 1080×680 capture. The benchmark took 2,223 ms for 100,000 moves and redraws with guest and test activity underway.

That archive passed all 19 groups against the complete locked Rust terminal (`7f2a213e0d81`). The 56 history cases repeated the 388 screen checks, including eight keyboard controls, and 59 callbacks per editor plus one extra Rust callback. The four original click differences remained. The local Agent checks covered 26 search screens, five draft requests and 88 prompt frames. The Lua composer checks covered 109 screens, 26 replies and 25 history checks.

The Intel Mac and Windows x64 cross-builds at `c2491ca` passed static checks. The Intel Mac terminal and desktop SHA-256 prefixes were `5c9948cbe798` and `eda4c684311b`. Neither Intel Mac binary ran.

**Windows under Wine 8.** An offline Debian guest verified seven checksums and ran the unchanged Windows console (`b15bfa3352dd`) and GUI (`a196f3234b5d`) builds. Console, worker, directory, shell, Helix, session ownership and desktop checks passed. The host verified the 1072×634 frame (`6a1fe539536b`) and checked the pixels of the 160×168 picture (`d9e67f1863be`).

The run also checked ten assets, seven file associations and Lua filetype rules. Cleanup removed only folders 20, 21 and 24 of 26. The checks covered name reuse, names differing by case and a prepared 1,010-byte recovery draft. Native Windows execution and prompt history under Wine remain untested.

### Repeating a Vim replacement on a shorter row

An earlier Mac development run for draft search passed 68 of 69 groups against the complete Rust `80d78e10` terminal (`7f2a213e0d81`). K1 showed an extra warning in `replace-count`. All 32 saves in that group matched.

At `486e022` (tree `c9a7e098`), a direct replacement still warns if it extends past the row. Dot silently skips that row and remembers the count. In the [new test](../tests/vim-repeat.k1), `3r` then Enter replaces three characters on the first row. Dot leaves `ef` intact and the next dot replaces the first three characters of `ghij`. Two undos restore the original file.

The exact revision passed `make check`, self-check and 12 focused sanitizer tests. A Mac development build that also included pending history changes matched all 129 [repeat screens](../tests/parity/vim_repeat_writes.py) and all 54 saves per editor against each of the complete Rust terminal and published Red 0.17.0.

The subsequent Mac run used the development executable and comparison scripts from `486e022` itself. All 69 groups passed against `7f2a213e0d81`, including the new `break-short` case.

### Using command bindings and searching an unsent draft

At `1a2ac5c` (tree `f23471023a60`), a Normal-mode binding for command entry works in a panel, workspace or draft. Filters, a pending character search and Insert mode still accept the typed character. A more specific Visual binding takes precedence.

In a draft, use `/` or `?` for a literal search and `n` or `N` to repeat it. Enter confirms the search without sending the draft. Escape cancels it. Paste supplies the first line of the query. K1 cancels a pending deletion if it rejects the paste, so it cannot reuse an old search term. Dot repeats a completed search edit. Each edit has its own undo.

Before the final changes to disabled input and draft state, the Mac development build ran the following comparisons against both complete Rust `80d78e10` (`7f2a213e0d81`) and published Red 0.17.0. Counts are per reference.

- [Command entry](../tests/parity/command_entry.py) passed 14 of 36 initial cases before the changes. The expanded run passed 52 histories with 238 styled screens and six saves per editor.
- [Draft search](../tests/parity/composer_search.py) covered 94 histories. Matching screens totaled 360 including typed controls. The driver checked 168 search bars separately and compared every other cell. It verified the exact text of 94 Lua submissions per editor and ten extra Rust submissions with the command retyped. The original inputs produced 188 raw screen differences.
- [Agent search](../tests/parity/agent_search.py) matched 18 transcript screens and five draft screens. The local provider received each expected request only after explicit submission.

The process run passed 37 checks with one skip. The final Mac development build passed `make check` and 1,007 sanitizer tests. The 30 focused checks included draft reuse and 32 close and reopen cycles. A final comparison against the complete Rust terminal covered 24 draft cases and the Agent checks. Three histories run with `--strict` retained 12 differences.

The frozen Apple Silicon archive at `1a2ac5c` (terminal SHA-256 prefix `587e12675b56`) passed `make check verify sanitize desktop bench`, self-check, 22 keyboard checks and 63 replays. Ordinary, optimized and sanitizer runs each passed 1,007 tests. The process suite passed 624 with three skips in 264.723 seconds. Strict signature verification and hidden AppKit checks passed with a 1080×680 capture. The benchmark took 2,333 ms for 100,000 moves and redraws while a guest and comparisons were active.

That same archive passed 26 of 26 groups against the complete Rust terminal (`7f2a213e0d81`).

- Across 94 draft searches, 314 screens matched directly and 46 matched after typing the equivalent command in Rust. The driver separately checked 168 query bars, 94 callbacks per editor and ten additional typed controls. The raw comparison retained 188 differences.
- All 52 command-entry histories passed with 238 styled screens and six saves per editor.
- Agent search matched 18 transcript screens. The local fixture received the five expected draft requests and none before submission.

**Debian terminal at `1a2ac5c`.** The QEMU guest with loopback verified 1,833 inputs, passed both self-checks and 22 keyboard checks, and passed 1,006 tests in each ordinary, optimized and sanitizer run. The process suite passed 620 with seven skips in 541.224 seconds. The guest and host verified the package (`af77710fe034`). The built and installed executables matched (`c21420a21973`) and passed 63 replays each.

The guest completed all additional checks against the complete Linux Rust `80d78e10` terminal (`3618bfeba7cc`).

- Twelve command-entry histories matched 69 styled screens and six saves per editor.
- Twelve draft searches matched 31 screens directly and 20 using typed controls. The driver checked 22 query bars separately and verified 12 callbacks per editor plus four extra controls. The original inputs retained 30 differences.
- Vim transformations matched 50 screens and 20 saves. Repeat matched 16 screens and eight saves.
- Agent search covered 18 transcript screens, two local turns per editor and five draft screens.

### Replacing text with line breaks in Vim

At `02ff03e` (tree `515f1ba4`), typing `2r` then Enter in Normal mode replaces two characters with one line feed and moves the cursor to the start of the new line. In Visual mode, `r` then Enter inserts a line feed for each selected character or rectangular cell. Existing line endings stay intact. The exact revision passed `make check` and 15 focused sanitizer tests.

The Mac development build also included pending composer changes. It ran 22 new [replacement](../tests/parity/vim_transform.py), [block](../tests/parity/vim_block_cells.py) and [repeat](../tests/parity/vim_repeat_writes.py) histories against each of the complete Rust `80d78e10` terminal (`7f2a213e0d81`) and published Red 0.17.0. Each comparison matched 115 styled screens and all 48 saves per editor, including a repeat and an independent undo of each edit.

One more screen needed a separate [#550](https://github.com/codersauce/red/issues/550) check. In a block spanning `a🌊z` and a row with a tab between `b` and `Q`, the editors highlighted the final `z` differently. Both replaced it. The test checks the highlighted display columns independently.

## 24 December 2026

### Unstaging the hunk under the cursor in Vim and Helix

At `81eb750` (tree `9109556b`), the bundled editor actions for whole Git hunks map the visible row back to the index in Vim Normal mode and Helix. For example, after staging changes to `one NEW` and `three NEW`, insert 11 unstaged lines above both. Unstaging at line 13 now restores `one old` in the index and keeps `three NEW` staged.

The [whole-hunk cases](../tests/parity/git_selected_lines.py) also cover the reverse shift after deleting lines, overlapping local edits, changed reset targets and preservation of executable permissions. These checks concern stage, unstage and reset.

The earlier Mac build passed six of the 13 new Vim Normal cases against the complete Rust `80d78e10` terminal. An intermediate run passed 17 focused checks. Two later runs passed 11 of 12 and then 18 of 19 checks. The first missed a notice about unsaved changes. The second captured an empty Rust status line when a command repeated the same warning. Six unchanged paired traces did not reproduce the latter result. The driver now waits for a fresh warning.

The final Mac development run passed 15 groups against the complete terminal.

- The 33 selection cases included all 26 new whole-hunk cases across Vim and Helix. They covered 46 shared screens, 12 dialogs and 20 independently verified outcomes.
- Eleven hunk cases matched 58 screens, 58 index checks and two saves. Four marker-order cases, four Vim routes and three Helix routes also passed.
- Local verification passed 991 sanitizer tests and 16 process tests.

**Frozen Apple Silicon archive at `81eb750`.** The terminal (`ce0a4b7f2a9b`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 991 tests per runtime configuration. Of 622 process tests, 619 passed and three skipped in 246.803 seconds. The AppKit build passed strict verification of its ad hoc signature and a hidden-window capture check. The benchmark completed 100,000 moves and redraws in 2,208 ms with a guest active.

The frozen terminal passed all 33 groups against the complete Mac Rust `80d78e10` build `ebb6601deaa3`. The unchanged K1 executable repeated all 33 successfully against `7f2a213e0d81`. The comparison retained separate checks for Git marker colors.

| Area | Results |
| --- | --- |
| 73 Visual and whole-hunk cases | 92 shared screens, 24 dialogs and 54 independent outcomes |
| 11 hunk histories | 58 screens, 58 index checks and two saves |
| Four marker-order controls | Eight screens |
| 19 Git dialog cases | 102 screens and 19 working tree and index checks |
| 20 Vim routes | 48 screens |

### Reviewing the latest image and diagram changes in source

The 23:55:07–23:56:04 UTC check on December 24 found two commits and 25 changed files since `2b8b2d85` (#583). At `8a688f71`, [#584](https://github.com/codersauce/red/pull/584) changed image handling in splits, during scrolling and when zooming. At `1c0e8725`, [#585](https://github.com/codersauce/red/pull/585) added more diagram support, including in the Agent, and new virama tests.

This was a source review only. The locked check at `1c0e8725` first stopped at `merman` 0.13.1. The highest version available in the configured registry was 0.12.5. At `df7fd7f5` and `77c52609`, Vimlet 0.2.2 remained unavailable, with 0.2.1 the highest version offered. Only #551 and #552 remained open among the 11 [tracked issues](#rust-red-bugs). The comparison target stayed at `80d78e10`.

### Keeping early keystrokes with the Lua command’s destination

At `e248fa5` (tree `6dd16901`), a configured Lua command started from a file in Normal mode can display a panel before that panel takes focus. K1 holds early keys until it knows whether the command left focus in a panel, picker, prompt or the original file. A failure, a change of file or a dismissed prompt cannot send leftover keys into the document. New keys can edit the newly focused file.

On the earlier K1 build, pressing `x` as the header appeared deleted the first letter in all four trials. Sending the shortcut and `x` together did the same in four of four trials. Waiting for the panel cursor left the file intact in all four. Both Rust references kept the file intact in these probes.

The final [Mac development comparison](../tests/parity/lua_command_input.py) covered 24 histories against each of the complete Rust `80d78e10` terminal and the published 0.17.0 release. Nineteen matched directly, and five protected outcomes used independent checks. Each editor made 48 verified saves including undo. The build passed 1,000 sanitizer tests. The focused process run had 50 passes and two skips.

**Replaying edits after Lua.** An early run passed 11 of 12 cases. Typing `ihello` produced a buffer completion popup only after the Lua command. K1 now publishes each replayed edit through the ordinary typing path. Before the final change to invocation IDs, a [local server](../tests/lua_command_input_test.py) recorded versions 2 through 6 and the same text after each letter in both input paths on all three builds.

An earlier version also rejected a fresh `x` after a target change. The corrected behavior passed focused checks. The 19 focused sanitizer tests included a late success and a late rejection. In 32 cycles, the test queued `l` and `h`, resumed input in order and checked that the queue released its storage.

Before the final invocation ID change, a wider Mac development comparison passed 82 of 82 groups against the complete Rust `80d78e10` terminal.

The frozen Apple Silicon archive at `e248fa5` (terminal digest prefix `d4599d91db2e`) passed its self-check, 22 keyboard cases, 63 terminal replays and 1,000 tests per runtime configuration. The process suite took 273.245 seconds, with 624 passes and three skips. The signed AppKit build passed strict signature verification and a 1080 × 680 capture check. The benchmark completed 100,000 moves and redraws in 2,189 ms with a guest active.

**Frozen Lua comparison.** The first run of `d4599d91db2e` against the complete Rust terminal (`7f2a213e0d81`) passed 79 of 82 groups. One frame showed only `a` after `iabc`. Two still showed the previous split after `:q`, and another showed the previous file after `:e other.txt`. The first of four unchanged repeats captured `ab`. The other three passed.

After the [buffer driver](../tests/parity/lua_buffers.py) waited for the requested text or file view, four focused checks passed three times each. The next wider run passed 79 of 82 groups. A picker remained visible after Escape, a status line showed `ga` for `gam`, and a composer cancellation reached storage before the screen showed `Recorded`. Eight action repeats and six composer repeats passed unchanged.

The test-only change at `ebcdd7c` also waits for [picker dismissal and status](../tests/parity/lua_picker.py) and the [composer message](../tests/parity/lua_composer.py). It retains the exact screen, callback, file and history checks. Twenty picker groups, seven composer groups and six paired picker repeats passed. Both executables stayed unchanged for the final **82 of 82** groups. The causes of the earlier differences remain open.

**Debian 12 terminal.** A headless QEMU guest with loopback verified 1,828 source inputs from `e248fa5`. Both self-checks and 22 keyboard checks passed. Ordinary, optimized and sanitizer runs passed 999 tests each. Of 627 process tests, 620 passed and seven skipped in 544.123 seconds. The guest and host verified the package (`dc61da098f74`). The built and installed terminals were byte-identical (`475abb139df8`) and passed 63 replays each.

The guest completed the following comparisons against the full Linux Rust `80d78e10` terminal (`3618bfeba7cc`).

- Of 14 Lua command histories, 11 matched directly and three checked protected outcomes separately. Each editor made 28 verified saves.
- Five [Lua read histories](../tests/parity/lua_reads.py) covered 17 matching screens, eight live replies and two offline fixtures. Separate checks covered two #550 block highlights and two #548 control screens.
- Three [Lua context cases](../tests/parity/lua_context.py) yielded two identical replies and two identical styled screens. The driver separately checked one #548 marker and one #550 block context.
- [Agent search](../tests/parity/agent_search.py) matched 18 visible screens and cursors with two local turns per editor.

### Searching sent prompts and answers

At `2049e9c` (tree `391a8ef4`), press Tab in a conversation to read the transcript. Search forward with `/` or backward with `?`. Matching is literal and case-sensitive across soft wraps. Results include sent prompts and answers. Queued prompts, plain logs and tool activity stay outside the search. The composer keeps its unsent draft.

Enter keeps the result. Escape cancels a preview or hides the current highlights. Use `n` or `N` to repeat, with a count such as `2n`. Digits typed in the search stay in the query. A standalone zero-width mark appears as a dot. The search bar blocks clicks on controls it covers.

The first Mac development comparison with the complete Rust `80d78e10` terminal passed 42 of 45 cases. Differences involved wrapped Markdown, a zero-width mark and a digit. A later run passed 61 of 62 cases, with a repeat screen missing after Escape. All five unchanged repeats matched. The cause remains unconfirmed.

The final Mac development run passed all 25 groups against the complete terminal. Against the published 0.17.0 release, all 32 search and Agent groups passed before the final click change. All seven click cases then passed on the final build. The two references gave the following results.

- [Transcript search](../tests/parity/panel_search.py) matched 738 styled screens directly in 60 histories. Two additional cases checked 22 screens independently and retained 15 raw differences for a digit and a standalone mark. Each comparison verified 124 saves per editor and two extra Rust control saves.
- [Agent search](../tests/parity/agent_search.py) matched 18 visible screens and their cursor positions in private tmux sessions. The comparison ignored foreground colors on invisible blank cells. The draft stayed intact and the local provider received only the two explicit submissions per editor.
- The [pointer driver](../tests/parity/panel_search_clicks.py) initially passed five of seven cases before accounting for Escape events. Four cases checked independently that a covered control stayed inactive. Strict samples for search and clicks still flag the raw differences.

The build passed 996 sanitizer checks and 40 process tests. Lifetime checks covered 32 panel owner cycles.

**Earlier development runs against the complete terminal.** The [theme comparison](../tests/parity/panel_search_themes.py) initially matched 393 of 402 screens. The remaining differences concerned foreground colors on blank cells in the prompt cards and search bar under two Community Material Lighter profiles and `solarized-osaka-day`. After the color fix, all nine focused checks passed, followed by all 402 screens across 134 themes with the query active, after Enter and after `n`.

Before the pointer changes, a separate run passed 77 of 77 panel groups. Coverage included 73 selection histories with 660 screens, 54 motion histories with 480 direct matches and 42 separate checks, 43 link histories, 20 prompt jumps, dispatch and annotations. The same run covered 122 Lua transcripts with 766 screens, 100 RPC cases with 430 replies, 758 screens and 101 events, and 17 tree cases. The #553 layouts retained separate checks.

The frozen Apple Silicon archive at `2049e9c` (terminal digest prefix `7d439a5eb50e`) passed its self-check, 22 keyboard cases, 63 replays and 996 tests in each of the ordinary, optimized and sanitized runs. Of 625 process tests, 622 passed and three skipped in 259.737 seconds. The desktop build passed strict signature verification and signed hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 3,378 ms. A guest ran during earlier stages and other checks overlapped archive validation.

The Intel Mac terminal (`ea6fcf511b5f`) and desktop (`667d31719694`) passed static checks. So did the Windows x64 console (`21f69f361d33`) and desktop (`2db473d00817`).

The frozen Mac terminal passed all 53 groups against the complete Rust `80d78e10` terminal (`7f2a213e0d81`). The 60 direct histories matched 738 screens. Two more histories checked 22 screens independently, with 15 raw differences. Each editor made 124 saves, plus two additional control saves in Rust. The run repeated the 18 visible Agent screens with two local turns per editor, seven click cases including four covered controls, and all 402 search screens across 134 themes.

The same Windows binaries passed console and desktop smoke tests under Wine 8 in an offline guest with a local font. All seven hashes matched on three checks. The tool and recovery checks covered cleanup across 26 folders, a prepared 1,010-byte draft and separate `trial` and `Trial` sessions. The host verified both exports, including the 1072 × 634 frame and 160 × 168 picture. This run covered neither transcript search on Windows nor native Windows execution.

**Frozen Debian terminal at `2049e9c`.** The guest verified 1,825 inputs, package `2f8db779b4bb` and matching built and installed terminals (`86f7e338114e`). Both self-checks passed, including the 128 MiB limit. The run passed 22 keyboard cases and 995 tests per runtime configuration. The process suite took 601.786 seconds, with 618 passes and seven skips. Both executables passed all 63 replays.

The additional Linux comparisons used the complete Rust `80d78e10` terminal.

- Twelve transcript search histories matched 146 screens directly. Two more cases checked 22 screens independently. Each editor made 28 saves, plus two additional Rust control saves. The pointer tests covered seven cases with four separate controls. Four themes matched 12 screens.
- Five Git marker cases covered seven views and 23 cells, including 13 placement checks. The startup comparisons covered a disabled plugin and an attached terminal. From the first visible file text, the first marker appeared at 5.068 seconds in Rust and 1.202 seconds in K1.

### Checking what Lua receives from a partial selection

An earlier development run passed 75 of 77 Lua groups. Two differences reflected existing K1 behavior, also seen on the preceding build. When a block covers only the first cell of `🌊`, the excerpt contains one space for that cell. Hidden control characters appear as dots.

At `dd1ec60`, only the tests changed. The [context driver](../tests/parity/lua_context.py) uses a second Rust session with two spaces in place of the wide character. The [read driver](../tests/parity/lua_reads.py) uses visible dots in a separate session to locate hidden controls. The live and offline checks still use the original buffer bytes. Strict samples retained the partial-block difference and two hidden rows.

The frozen Mac terminal from `2049e9c` (`7d439a5eb50e`) first passed 14 of 15 groups against the complete Rust `80d78e10` terminal. The fifth `line-end` frame still showed Visual mode in Rust after Escape. Five unchanged repeats passed. Waiting for Escape alone gave 13 of 15 groups, with a late mode in `line-callback` and a late row change in `line-end`. The original causes remain unconfirmed.

The driver now checks progress after each step, including the requested mode and destination. Both affected cases passed four repeats each, followed by all 15 groups on the same binary. No provider started.

- The 39 read histories covered 178 direct screen matches, ten separate #550 highlight checks and two #548 marker checks, with 69 live replies and 12 offline fixtures.
- The 34 context cases matched 33 replies directly and checked the block excerpt independently. They also matched 33 screens directly and checked the NUL marker separately.

### Showing Git markers after repository discovery

At `1c2076f` (tree `79962fa9`), K1 schedules its first check as soon as it finds the repository, using the bundled Git plugin’s existing delay for grouping refresh requests. An earlier experiment ran an extra status check. The final Mac development build issued five Git calls during the first 6.1 seconds with the plugin enabled. Two identified the repository, one read status and two compared the index and working file. With the plugin disabled it made no Git calls.

The [startup test](../tests/parity/git_startup.py) measured seconds from the first visible file text. A local wrapper recorded calls outside the watched `.git` directory. These are individual observations, including a separate run for the next quiet poll.

| Reference | Terminal | First marker, Rust | First marker, K1 | Second poll, Rust | Second poll, K1 |
| --- | --- | ---: | ---: | ---: | ---: |
| Complete `80d78e10` (`7f2a213e0d81`) | Direct | 5.083 | 0.443 | 10.072 | 10.262 |
| Complete `80d78e10` (`7f2a213e0d81`) | Attached | 5.153 | 0.418 | 10.043 | 10.268 |
| Published 0.17.0 | Direct | 5.086 | 0.437 | — | — |
| Published 0.17.0 | Attached | 5.143 | 0.429 | — | — |

Each reference run covered four cases, including `:GitRefresh` and a disabled plugin. Direct terminals checked three source rows, both cursors and the marker style. Attached sessions compared the complete styled screen. Both paths checked the working file and index and used separate controls for marker colors.

In K1-only trials that held the first scan, an explicit refresh and a save each queued one follow-up. A failed scan retried at 10.462 seconds. With a 1.45-second status delay, the next check began 15.30 seconds after the file appeared.

After correcting the tabbed row in the process test, the old build failed the check at 4.087 seconds and the new one passed in 0.382 seconds. The development build passed 41 process tests and 993 sanitizer tests. A separate Git plugin override comparison covered eight draft histories and 48 screens.

The wider Mac development comparison passed 66 of 67 Git and Helix groups. In a 70 × 21 terminal, only K1 showed a staged marker in the first frame before the dashboard opened. The commit group matched 33 of 34 screens, all 34 index and working file checks and both commit objects. The [narrow-window test](../tests/parity/git_commit.py) at `1c2076f` waits for the staged marker in both editors. All five commit groups then passed on the same binary.

The frozen Apple Silicon archive at `1c2076f` (terminal digest prefix `72800a8389d7`) passed its self-check, 22 keyboard cases, 63 replays and 993 tests per runtime configuration. The process suite took 267.738 seconds, with 622 passes and three skips. The signed desktop build passed strict signature verification and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,393 ms while a guest and other checks ran.

**Frozen comparison at `1c2076f`.** All 68 groups passed against the complete Rust terminal (`7f2a213e0d81`), including the narrow case. In the four startup cases, the first marker appeared after 5.079 seconds in Rust and 0.452 seconds in K1 on direct terminals, measured from visible file text. Attached terminals took 5.109 and 0.439 seconds respectively. Three marker colors were checked separately.

| Area | Checks on `72800a8389d7` |
| --- | --- |
| Dashboard and hunks | 32 dashboard cases with 208 screens and 11 hunk cases with 58 screens |
| Commits and dialogs | 19 commit histories with 119 frames and nine commit objects, plus 19 dialog cases with 102 screens |
| Local generation fixtures | 26 histories and 105 screens |
| Visual selections and whole hunks | 73 cases, including 54 independently checked outcomes |
| Marker placement and navigation | Four job-order cases, seven position cases and 13 Git jumps |
| Helix bindings | All 109 bindings, including 201 direct screen matches, five warnings, two sample cards, two help checks and separate Git marker checks |

### Placing staged Git markers on the visible rows

At `e7ec808` (tree `f02a4b82`), K1 maps index positions to the working file separately for each file, including in split panes. Staged markers wait for the working file comparison. An unstaged change on the same row takes priority. A successful empty result clears stale markers after a reset or commit.

The initial Mac development comparison against the complete Rust terminal (`7f2a213e0d81`) passed one of six [position cases](../tests/parity/git_sign_positions.py). Overlap passed. Insertions, deletions, a change in the middle, shifts that cancel out and a clean refresh differed. The updated run also covered split panes.

The first wider run passed 51 of 56 groups. Newly staged lines and clean commit or reset results needed precise position checks. The [marker controls](../tests/parity/git_sign_colors.py) identify each affected row, glyph and foreground color. Other cells, styles and cursors still need to match. The final 18 focused groups passed with those controls.

| Area | Development checks |
| --- | --- |
| Staged positions | Seven histories and nine pane views |
| Job completion order | Four cases and eight screens |
| Dashboard | 32 histories, 208 screens and 205 index checks |
| Commits | 19 cases, 119 screens and nine commits |
| Dialogs | 19 cases and 102 screens |

The separate Git draft ownership comparison with the reviewed plugin override initially matched 42 of 48 screens, including a difference during cancellation. In six K1 trials, markers returned after 196–211 ms, beyond the earlier 160 ms capture. The final override comparison passed all 48 screens. The Mac development build passed 18 process tests and 993 sanitizer tests.

The frozen Apple Silicon archive at `e7ec808` (terminal digest prefix `940b20a8c0fb`) passed its self-check, 22 keyboard cases, 63 terminal replays and 993 tests in each of the ordinary, optimized and sanitized runs. The process suite took 258.570 seconds, with 621 passes and three skips. The desktop build passed strict signature verification and signed hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,015 ms. A guest and other validation work overlapped the archive checks.

The frozen Mac terminal (`940b20a8c0fb`) passed all 56 Git groups against the original complete Rust `80d78e10` terminal (`7f2a213e0d81`). The run covered marker positions and job order, hunks, selected lines, the dashboard, commits, dialogs, generation with local fixtures and range edits. The driver retained separate checks for differing marker colors and positions.

### Waiting for a Vim Git hunk before the next edit

At `e668e6c` (tree `8cb84938`), Vim waits for the bundled Git plugin to return a destination for `]h` or `[h`. K1 checks the starting pane, document revision, caret and file on disk before delivering the next key or continuing a mapping or macro. A failed request, a missing hunk, a changed target or a ten-second timeout stops the pending sequence. Escape and Ctrl-C cancel the jump and discard waiting keys.

Cancellation stops only the diff for that jump. Both process exit probes failed before this change and passed afterward. An unrelated Git status job survived all five cancellation trials. Three earlier checks with long paths expected a clipped undo notice. They now wait for the restored text and check the exact saved bytes. The Mac development build passed 62 process tests and 993 sanitizer checks.

The development run passed 32 groups against the complete Mac Rust terminal `ebb6601deaa3`. Two separate focused runs passed seven groups each, one against the published 0.17.0 terminal and one against the original complete build `7f2a213e0d81`.

Each focused run covered 13 [delayed Git jump histories](../tests/parity/git_jump.py), 14 shared screens including marker color controls, 12 separately checked targets, 24 Rust saves and 21 K1 saves. The 11 hunk cases matched 58 screens, 58 index checks and two saves.

The frozen Apple Silicon archive at `e668e6c` (terminal digest prefix `f5fdd4f79a22`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 993 tests per runtime configuration. The process suite took 261.328 seconds, with 620 passes and three skips. The desktop build passed strict verification of its ad hoc signature and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,343 ms under load.

Against the original complete Rust terminal (`7f2a213e0d81`), the frozen K1 build (`f5fdd4f79a22`) passed all 32 groups. These included 13 delayed jumps, 11 hunk cases, 73 selection and whole-hunk cases, four marker-order controls and 20 Vim routes.

The Intel Mac builds at `e668e6c` passed static x86-64 architecture and signature checks. The Windows x64 console and desktop builds passed static checks for PE subsystems, DLLs and resources.

The same Windows pair ran under Wine 8 with Symbola in a guest without an external network interface. Seven hashes matched on three checks. The console and desktop smoke tests passed, along with language and tool checks, cleanup across 26 folders, preservation of a 1,010-byte draft and separate recovery folders for `trial` and `Trial`. The host verified the 1072 × 634 frame and pixels in the 160 × 168 picture. This smoke run covered neither Git jumps nor native Windows execution.

**Debian x86-64 at `e668e6c`.** The guest verified 1,815 source files. K1 passed both self-checks, including the 128 MiB limit, 22 keyboard cases and 992 tests per runtime configuration. Of 623 process tests, 616 passed and seven skipped in 523.084 seconds. Both the guest and host verified the package (`43894798ac78`). The built and installed terminals matched (`b7166077ab0c`) and each passed all 63 replays.

The Linux comparisons used the complete Rust `80d78e10` terminal (`3618bfeba7cc`). Marker colors were checked separately.

| Area | Checks |
| --- | --- |
| Six delayed Git jumps | Six shared screens, six separate target checks, 12 Rust saves and ten K1 saves |
| Five Git selections | Five shared screens, two reset dialogs and five independent checks of file bytes, mode, index and HEAD |
| Four job-order and theme cases | Eight working file, index and HEAD checks per editor |
| Two delayed definition jumps | Seven direct screen matches, one separate target and four saves per editor |

### Keeping Git marker colors independent of job order

At `fc911dd` (tree `a3781bb5`), K1 copies each Git marker’s style when the plugin supplies it. An earlier approach also changed preview colors and was discarded. In six Mac development trials, the `+` marker kept RGB 134, 179, 134 and a staged modification kept RGB 115, 90, 54.

Two initial 27-case probes at `dbf77f6` timed out waiting for the wrong glyph or row. The corrected diagnostic ran twice in each of three orders on the complete Rust `80d78e10` terminal, the published 0.17.0 release and K1. These 18 trials let either job finish first or left the order unrestricted. In both forced orders, markers inherited the deletion color of whichever job finished last. This result leaves the cause of the earlier `stage-change` discrepancy open.

Against the complete Rust terminal, the first wider development run passed 40 of 42 groups. The `uneven-u` and `complete-u` tests needed separate expectations for added and modified rows in the index. After that change, all 11 focused groups passed.

The 47 Visual selections covered 54 shared screens, 14 reset dialogs and 40 independent checks of the file, mode, index and HEAD. The [color checks](../tests/parity/git_sign_colors.py) verified 163 marker colors separately on 64 of those screens and dialogs. They still require matching glyphs, positions, backgrounds, styles outside the marker foreground and cursors. The [two job orders](../tests/parity/git_sign_order.py) across light and dark themes covered eight screens and 12 color checks.

Strict comparisons exposed the intended marker differences in `staged-last`, `character-r` and `review`. The `word-insert` case matched directly.

The first Mac development run passed 13 of 14 Git process tests. After fixing a helper import, the affected test passed in isolation and all 14 passed together. Seven comparison groups passed against the complete Rust `80d78e10` build, covering eight local generation and plugin histories, six Vim routes and five Helix routes. With the separate `ee5bda74` Git plugin override, eight draft cases matched 48 screens with six marker colors checked independently. The published 0.17.0 comparison covered four job-order cases and six selection cases.

**Frozen Apple Silicon archive at `fc911dd`.** The terminal (`f68b3e332116`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 990 tests per runtime configuration. The process suite took 236.158 seconds, with 617 passes and three skips. The desktop build passed strict verification of its ad hoc signature and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,016 ms under load.

On the same frozen Mac terminal, all 43 comparison groups passed against the complete Rust `80d78e10` build `ebb6601deaa3`. The run covered both job orders under two themes, 47 selection cases, 11 hunk cases, 32 dashboard histories, 19 commit cases, 19 dialog cases and 67 range cases. The Git marker colors still used separate checks.

A separate comparison against `7f2a213e0d81` passed 42 of 43 groups. At step five of `stage-both`, Rust still showed `Loading sample.rs…` while K1 showed the completed view. Working files and indexes matched. Three paired traces and a trial with a delayed cached diff reached the completed view. The original cause remains open.

The test-only change at `1878d12` keeps the 1.25-second settling interval and checks that the final [dashboard frame](../tests/parity/git_dashboard.py) has finished loading. All 30 screens in the affected subgroup passed on the same K1 archive.

The full retry used the unchanged `fc911dd` archive (`f68b3e332116`) with only `git_dashboard.py` from `1878d12`. All 43 groups passed against `7f2a213e0d81`, including 208 dashboard screens, 205 index checks and 208 working tree checks. The separate Git marker color checks stayed in place.

### Keeping Vim history keys in order during a definition request

At `945e650` (tree `f44e7b0c`), K1 can queue up to 100 history steps while Vim waits for a `gd` reply. Ctrl-O, Ctrl-I and direct mappings run in order after the jump. A mapped jump counts as one step. A failed jump or the end of the history stops later recorded edits. A new manual key still works.

Repeated failures of the same request on the same file share a count while the error is active for four seconds. The status notice lasts five seconds. The unread badge remains. Open `:messages` for the cause and press `i` on the report to inspect the relevant language tools.

The Mac development build passed all 13 groups against each of the complete Rust `80d78e10` terminal and the published 0.17.0 terminal.

| Area | Checks per reference |
| --- | --- |
| [History while waiting](../tests/parity/definition_history.py) | 16 cases, 62 direct screens, two separate targets and 32 saves per editor |
| [Delayed edits](../tests/parity/definition_replay.py) | 13 cases with 26 Rust and 18 K1 saves |
| [Failed jumps](../tests/parity/jump_failures.py) | Nine cases, three direct matches, six protected targets, 18 Rust and 12 K1 saves |
| [Error notices](../tests/parity/definition_messages.py) | Eight histories, 29 styled screens and 11 matching requests |

All 990 sanitizer checks passed. The initial process run passed 56 of 57 methods. Two subcases in `test_queued_edits_wait_for_the_actual_definition`, `rejected` and `back-error`, encountered a long path clipped beside the missed-message badge. After the test accounted for clipping, all 57 methods passed on the same binary in 52.695 seconds.

After the badge test change and before final cleanup, the wider Mac development comparison passed 36 groups against the complete Rust `80d78e10` terminal. The 50 Messages cases matched 392 screens and three register saves. The 33 Document Symbols cases covered 235 screens, 147 requests and two saves. The 29 Find References cases matched 171 screens and 75 messages. Eight position cases included three direct matches and five separate checks, with 16 saves per editor.

The frozen Apple Silicon archive at `945e650` (terminal digest prefix `5781cfd58be2`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 990 tests in each of the ordinary, optimized and sanitized runs. The process suite took 238.349 seconds, with 615 passes and three skips. The desktop build passed strict verification of its ad hoc signature and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,288 ms while a guest and other checks ran.

The frozen Mac terminal passed all 15 groups against the complete locked Rust `80d78e10` build. This repeated the 46 histories in the table, including the independent controls, plus eight definition position cases. Three positions matched directly and five used separate checks, with 16 saves per editor.

**Static cross-build checks at `945e650`.** The Intel Mac terminal (`c46f413d5403`) and desktop (`52f03dfcd3b2`) passed x86-64 architecture and local signature checks. The Windows x64 terminal (`1de94fd7d97d`) and desktop (`238fbc29f2a8`) passed checks for the console and graphical subsystems, DLL imports and resources.

**Wine 8 at `945e650`.** An offline guest ran the same Windows binaries after verifying seven file hashes. Console, file I/O and desktop checks passed. The host verified the 1072 × 634 frame (`e610b9e0b396`) and the 160 × 168 picture (`ce003b889e0e`), including opaque regions, row seams and transparency.

The guest also passed ten runtime export checks, a digest check on a 131,333-byte tool, seven filetype calls, Lua checks and cleanup across 26 folders. Detached session trials reused a clean folder, preserved a prepared 1,010-byte draft and kept `trial` and `Trial` separate. Native Windows execution remains unverified.

**Debian at `945e650`.** The guest verified 1,810 files and completed successfully. K1 passed 989 tests per runtime configuration, 22 keyboard cases and both self-checks, including the 128 MiB limit. The process suite took 511.041 seconds, with 611 passes and seven skips. Both host and guest verified package `dd6c31b7994d`. The built and installed executables were identical (`afd592545ed0`), and each passed 63 replays.

| Linux comparison against the complete Rust `80d78e10` terminal | Results |
| --- | --- |
| Six delayed jumps | 23 matching screens, one independent target and 12 saves per editor |
| Five delayed edits | Five matching starts and separately checked targets, with ten Rust saves and six K1 saves |
| Five server notice cases | 20 screens and eight requests |
| Nine jump histories | Three direct matches, six protected targets, 18 Rust saves and 12 K1 saves |

### Rechecking the selected Git rows before confirming a reset

At `dbf77f6`, K1 checks the document, pane, revision, selected rows and file on disk before accepting a Visual Git reset. A changed target, conflict or unsaved edit stops the reset before Git’s dry run. The plugin still checks the diff again after the dry run.

The Mac development trial missed the warning for an external change in two of 76 runs. In those captures `HEADER` appeared within 2 ms of pressing `y`. Two [regression tests](../tests/plugin_git_test.py) caught dry runs on stale targets. After the change, all 76 trials passed.

The development build, which also included ongoing jump work, passed 20 groups against the [complete Rust terminal](#building-the-complete-rust-terminal-at-80d78e10). The 47 Visual Git cases included 54 direct screen matches, 14 matching dialogs and 40 independently checked outcomes. Eleven hunk cases matched 58 screens, 58 indexes and two saves. The 32 dashboard cases matched 208 screens with working file checks and 205 index checks.

After the final naming cleanup, the optimized Mac executable (`6f22170b373b`) passed ten process tests. Nine focused sanitizer checks also passed.

The frozen Apple Silicon archive at `dbf77f6` (tree `f6ee3c90`, terminal digest prefix `30230868e8f9`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 986 tests in each of the ordinary, optimized and sanitized runs. Of 615 process tests, 612 passed and three skipped in 224.708 seconds. The desktop build passed strict verification of its ad hoc signature and the hidden AppKit test with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,215 ms with a guest active.

**Frozen Git comparison against the complete Mac terminal.** The first launcher named a nonexistent `git_amend` module and ran no cases. The six-script run at `dbf77f6` then passed 41 of 42 groups. Before unstaging in `shifted-index`, a marker on the first row used RGB 229, 72, 77 in Rust and 123, 44, 49 in K1. File and index checks passed. The color discrepancy remains open.

**First Debian run at `dbf77f6`.** The guest verified 1,807 input files. K1 passed 985 tests per runtime configuration, both self-checks including the 128 MiB limit, and 22 keyboard cases. Of 615 process tests, 608 passed and seven skipped in 519.076 seconds. The host rechecked package `69c7c4b3d542`. The installed executable matched the built terminal (`377f9c97913e`). Both passed all 63 replays.

Against the complete Linux Rust `80d78e10` terminal (`3618bfeba7cc`), six keyboard profiles covered 24 attachments and 88 saves. The owner comparisons matched 98 screens directly and checked four separately. Client comparisons matched 92 directly and checked ten separately. Twenty Vim routes matched 48 screens.

The overall guest command reported `PROCESS_FAILED` during the additional Git comparisons. In a Rust reset trial, the path disappeared between the existence check and the read. A separate hunk boundary test expected line 2 while the K1 capture still showed line 1. The check of the saved deletion then failed. The cause of the movement discrepancy remains open.

**Git-only Debian retry.** The same K1 terminal (`377f9c97913e`) ran against the complete Linux Rust build with the driver changes recorded in `81eb750`. The [selection driver](../tests/parity/git_selected_lines.py) retries a missing file read within the original deadline. The [hunk driver](../tests/parity/git_hunks.py) waits for the requested movement or warning. The first retry matched 58 hunk screens, 58 index checks and two saves. A separate `separate-s` capture still showed the staged marker `┃` only in K1.

After waiting for the markers from both Git jobs, the original screen comparisons passed in one guest. The 47 selection histories covered 54 direct screen matches, 14 matching reset dialogs and 40 independently checked outcomes. The hunk comparison again matched all 58 screens and index checks and both saves. This retry covered only the additional Git checks. The original causes remain unconfirmed.

### Building the complete Rust terminal at 80d78e10

At 21:00:01 UTC on December 24, the unmodified Rust terminal built from [`80d78e10`](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0) on an Apple Silicon Mac using Rust 1.99.1. The checkout was clean, with Git tree prefix `b87ec3ae`. The build used the original lockfile and omitted no terminal components.

```fish
cargo build --locked --release --offline -j 5 -p red --bin red
```

The build took 246.46 seconds with a guest and other checks running. The executable reported `red 0.17.0`.

| Artifact | SHA-256 |
| --- | --- |
| Rust terminal | `7f2a213e0d812e9bd82ec2cb29f10732fade8524bb980d6d12b867ac06478e70` |
| Cargo.lock | `2e84aa31a97ffdd0ea0ac5819f094a91f8513a8fe522b382d978d92c0430bd5e` |

The earlier reduced Mac terminal (`a2a0fabe082a`) also reported 0.17.0. Checks on the reduced terminal remain separate from checks on the complete build. The published 0.17.0 release remains a separate reference. These builds cover the pinned revision only.

**First checks with the complete terminal.** Against K1 `258a56c` (`80f9bad1f1d7`), the catalog and runtime checks passed. The [runtime comparison](../tests/parity/runtime_source.py) matched 199 exported assets, 13 plugin declarations, 40 tests and 13 fixture results using the `ee5bda74` scripts.

The [Document Symbols tests](../tests/parity/symbol_input.py) covered 12 protected input histories, 13 K1 saves and four Rust saves including deletion and undo. A separate run using the newer Symbols script matched ten pending and completed screens.

### Checking the redraw that completes a Markdown layout

At `de15636`, the first Debian run passed 918 ordinary tests and 918 sanitizer tests. The optimized suite passed 917 of 918. The assertion at `tests/markdown-images.k1:101` expected a redraw from a single scheduler tick.

The 553 process tests took 592.324 seconds, with 547 passes, two skips, three failures and one error. The failures involved an Agent timeout, a missing pair of `didOpen` notifications and a cancellation shown after retrying consent. A separate `--self-check` subprocess exceeded eight seconds. Other work ran concurrently. The causes remain unconfirmed.

The standalone self-checks passed normally and under a 128 MiB address-space limit. All 22 keyboard cases passed. The built, exported and installed executables matched (`34aff241bbec`), the package checksum matched (`c221a4bd0d9e`) and all 63 terminal replays passed before and after installation.

Against isolated Rust `80d78e10` on Linux, eight multi-cursor completion histories matched 131 screens and 44 saves per editor. Eight Vim snippet histories matched 187 screens directly and checked 39 with separate controls, with 80 saves per editor.

In six Mac trials with the normal 2 ms scheduler budget, the short document finished in one tick. Adding 900 sections took two to three ticks. Adding 3,000 took seven to nine, even when the first tick already requested a redraw. This demonstrates that a redraw can occur while parsing continues. The cause of the original Debian failure remains unconfirmed.

At `d519c08`, only the [Markdown layout tests](../tests/markdown-images.k1) changed. They check that the tick completing the expected document revision requests a repaint. A 900-section case forces a parser pause with a 1 µs budget. All four optimized Mac tests passed 20 repeats, and 60 sanitizer checks passed.

**Debian retry at `de15636`.** The retry kept the original terminal (`34aff241bbec`) and replaced only `tests/markdown-images.k1` with the version from `d519c08`. All four previously unsuccessful process tests passed three times each. The four focused optimized Markdown tests then passed six times each.

The full optimized suite passed all 918 tests in 49.6105 seconds. The original 553 process tests ran with unchanged deadlines, with 551 passes and two skips in 368.422 seconds. This retry covered only those stages. The ordinary, sanitizer and package results came from the original run. The causes of the original failures remain unknown.

The frozen Apple Silicon archive at `d519c08` (terminal digest prefix `b45135b91098`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 930 tests per runtime configuration. The process suite took 175.366 seconds, with 555 passes and three skips. Strict signature verification and the hidden AppKit test passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,151 ms alongside a virtual machine and other checks.

### Verifying the Apple Silicon archive at f91258e

The archived Mac terminal (`54a1ad0b7850`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 932 tests per runtime configuration. Of 564 process tests, 561 passed and three skipped in 179.113 seconds. The desktop build passed strict signature verification and the hidden AppKit test with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 3,582 ms during a Debian build and other tests.

### Which complete Mac terminal ran each comparison

At 21:54:15 UTC on December 24, preparing the Rust movement test replaced the executable at `target/release/red`. The command built the test without running it.

```fish
cargo +1.99.1 test --locked --offline --release -j4 -p red --test movement --no-run
```

The new terminal’s SHA-256 was `ebb6601deaa3070065d8bb727312c791012ffad7f0f00160c94cf3c34869ec99`. Both complete Mac terminals used the same clean `80d78e10` checkout, [original lockfile](#building-the-complete-rust-terminal-at-80d78e10), compiler flags and features (`default` and `helix`). Their dependency artifacts differed. Separate copies of the executables were verified by digest.

| Rust terminal digest prefix | K1 revision and comparison |
| --- | --- |
| `7f2a213e0d81` | Frozen `258a56c`, `945e650` and `e668e6c` comparisons, `fc911dd` development runs, and separate frozen repeats at `fc911dd` and `81eb750` |
| `ebb6601deaa3` | Frozen `fc911dd` run of 43 groups, plus the `81eb750` development runs and its 33 frozen groups |

A cached, locked offline release rebuild from the clean source reproduced `7f2a213e0d81` byte for byte. The [Git jump development runs](#waiting-for-a-vim-git-hunk-before-the-next-edit) used both complete Mac terminals and the published release separately. The change to the default Mac executable left Revide, the published release and the Linux terminal unchanged.

### Building Revide at 80d78e10

At 21:04:48 UTC on December 24, the complete Apple Silicon Revide build finished in 266.38 seconds alongside other work. It used the same clean Rust checkout, lockfile and build directory as the terminal. The terminal executable stayed unchanged.

```fish
cargo build --locked --release --offline -j 5 -p revide --bin revide
```

The executable reported `Revide 0.17.0`. Its SHA-256 was `946a8776be80f7cc3bfbd71a77455c834aa0e9746535cc25c38c076bbb45983f`. Cargo issued a future compatibility warning for `block` 0.1.6.

The [windowless desktop settings comparison](../tests/parity/desktop_settings.py) matched all 258 checks in 137 cases against the signed K1 build at `258a56c`. It checked settings and diagnostics without opening a native Rust window.

### Building the complete Linux terminal at 80d78e10

The unmodified Rust terminal built for Linux x86-64 in 250.31 seconds using the existing C and C++ compiler wrappers for the Debian sysroot.

```fish
cargo +1.99.1 build -p red --bin red --locked --release --offline --target x86_64-unknown-linux-gnu -j 5
```

The offline Debian guest verified version 0.17.0 and SHA-256 `3618bfeba7cce70f1e7ae8db46ce656a1cd4baed74d254bf77079c93c576096e`. This complete build is separate from the earlier reduced Linux terminal (`3eacb12b9c64`).

Against K1 `987d3e4`, three [Vim shortcut workflows](../tests/parity/vim_routes.py) matched nine styled screens. They opened Statusline Layout with `Space s`, Messages with `Space m` and Commands with `Ctrl-Shift-p`.

### Sending the visible Vim block to the Agent

At `258a56c` (tree `4ec97052`), `Space A` in Visual Block mode uses the same screen columns for the prompt, the editor state reply and the next edit. If the selection cuts through a tab or a two-cell character, only the selected cells contribute spaces. A NUL anywhere in the selected columns prevents a text excerpt, even beyond its length limit.

The [Mac development comparison](../tests/parity/agent_selection.py) covered 11 histories per reference against isolated Rust `80d78e10` and the published 0.17.0 terminal. Six cases checked the excerpt and tool reply independently. Each run matched 32 screens directly, checked 12 #550 highlights separately and verified 22 saves per editor. The tests used a local stand-in and left the system clipboard untouched.

The initial `Space X` checks failed all four Visual clear cases. The command now clears inline comments and returns to Normal mode. The expanded [sample comment checks](../tests/parity/sample_comments.py) covered 13 workflows including those four, five separate hint checks and 38 saves across both editors per reference. After correcting the development launcher path, local verification included 986 sanitizer tests, 38 process tests and a signed hidden AppKit check.

The earlier `258a56c` development comparison passed 49 groups covering block selections, paste and transformations against the reduced `80d78e10` terminal. The [complete terminal checks](#building-the-complete-rust-terminal-at-80d78e10) covered a separate set of workflows.

**Frozen Apple Silicon archive at `258a56c`.** The K1 terminal (`80f9bad1f1d7`) passed its self-check, 22 keyboard cases, 63 replays and 986 tests per runtime configuration. The process suite took 260.393 seconds, with 610 passes and three skips. The desktop build passed strict signature verification and an AppKit check with a 1080 × 680 capture. The benchmark completed 100,000 moves in 2,370 ms while a guest and other checks ran.

**Complete Rust terminal comparison.** The same K1 archive passed 23 of 23 groups against the full locked Rust `80d78e10` build (`7f2a213e0d81`). Independent controls remained part of the comparison.

| Area | Checks on the complete terminal |
| --- | --- |
| Vim bindings and routes | 42 bindings with 315 screens and 84 saves per editor, plus 20 routes with 48 screens |
| Git hunks | 58 styled screens, 58 index checks and two saves |
| Selection and sample comments | The 11 Agent selection histories and 13 sample comment workflows above |
| Definition playback | Eight cases with independent edit targets |
| Modified keys | Six profiles, 98 direct and four controlled owner comparisons, 92 direct and ten controlled client comparisons |
| Annotations and Inline | 96 annotation screens and 157 Inline checkpoints |

**Further checks against the complete terminal.** The same K1 archive (`80f9bad1f1d7`) passed all 21 groups in a separate comparison with `7f2a213e0d81`.

| Area | Checks |
| --- | --- |
| Language features | 41 histories, 261 matching screens, six separate #535 controls, 41 requests and 42 saves |
| Find References | 29 histories, 171 screens and 75 messages |
| Document Symbols | Six histories, 46 screens and 28 messages |
| Find in Files | Six histories, 33 screens and three saves |
| Definition positions | Three direct cases, five independent checks and 16 changes and 16 saves per editor |

**Protocol, scene and per-key checks.** A separate clone of `80d78e10` added only three Rust examples for images, editor state and protocol v5. The Rust client tested chunked paste, resizing, heartbeat and two reconnect revisions against the K1 owner. Alt-click on screen rows 0 and 1 covered the two header layouts. After reconnecting, an edit reached both carets. The K1 client tested paste, resize, detach, reconnect, save and stop against the complete Rust owner.

The scene comparison covered 28 histories and 227 Rust image pieces before GPU rendering. Of 242 checks, 232 matched directly and ten used independent split layouts. These checks cover scene data only.

The per-key comparison checked all 55 differences independently.

| Suite | Direct matches | Separate checks | Total states |
| --- | ---: | ---: | ---: |
| Vim keys | 4,563 | 12 | 4,575 |
| Movement | 3,520 | 3 | 3,523 |
| Numbers | 1,105 | 13 | 1,118 |
| Repeat | 1,629 | 27 | 1,656 |

### Waiting for a Vim definition jump before replaying edits

At `f1cb1c8` (tree `b58c45aa`), Vim follows the first definition in server order. Helix still offers a choice when there are multiple results. A Vim mapping or macro pauses at `gd` and resumes only after a fresh reply places the caret at the exact target in the original document. A jump to a different file opens it and stops playback.

The [delayed definition tests](../tests/parity/definition_replay.py) covered a `Q` mapping, a recorded `@a` macro, nested playback, missing results and server errors. The initial run passed seven of eight cases. The driver now accepts the exact `[1 missed · :messages]` suffix on the rejection notice while still checking the rest of the message.

Against each of isolated Rust `80d78e10` and the published 0.17.0 terminal, eight starting states matched. The tests checked the eight differing outcomes independently, including 16 Rust saves and 12 K1 saves. The strict macro case retained its difference. Nine K1-only cases covered invalid UTF-16 positions, deleted targets, cross-file jumps and new input. The Mac development build passed 984 sanitizer checks and 49 process tests, including coverage of 32 playback interruptions.

**Earlier comparisons.** Before the playback guard, four of seven new Vim language cases matched initially. All seven then passed, including a nested `Space c a` binding. The release comparison matched 40 screens, seven requests and ten saves. The isolated run covered 36 cases, with 228 direct screens, three #535 checks, 27 requests and 34 saves. Before the final document-open validation, the [position tests](../tests/parity/definition_positions.py) matched three cases directly and checked five independently against each reference, with 16 changes and 16 saves per editor.

With target validation in place, but before the final check for a retired server, all 40 development groups passed against isolated Rust `80d78e10`. The 174 language workflows matched 988 screens directly, checked six #535 positions separately and covered 169 requests and 78 saves. The 43 panel link cases matched 300 screens, checked two warnings and verified 32 saves. The definition position tests again covered three direct and five independent cases with 16 changes and saves per editor. The plugin macro checks also passed.

**Frozen Apple Silicon run at `f1cb1c8`.** The archive (`3ceac305177b`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 984 tests per runtime configuration. The process suite took 220.102 seconds, with 608 passes and three skips. The desktop build passed strict local signature verification and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,203 ms with a guest active.

The frozen Mac terminal passed 15 additional groups against isolated Rust `80d78e10`.

| Area | Checks on `3ceac305177b` |
| --- | --- |
| Definitions | Eight playback and eight position cases, including independent controls |
| Vim and Helix language features | 30 workflows, 196 direct screen matches, three separate #535 checks, 21 requests and 34 saves |
| Document Symbols | Seven workflows, 53 screens and 35 messages |
| Project search | Nine workflows, 51 screens and three saves |
| Annotations and Inline | 96 annotation screens and 157 Inline checkpoints including 145 screens |

All eight [Find References](../tests/parity/references.py) groups passed separately on the same archive, with 29 histories, 171 matching screens and 75 protocol messages.

### Applying Git changes to selected Vim lines

At `987d3e4` (tree `b14b8c53`), the bundled Git plugin’s Visual commands act on the rows touched by the selection. Use `Space h s` to stage, `Space h u` to unstage and `Space h r` to request a reset. Each row counts as a whole line, including in Visual Block mode. Normal mode still targets the whole hunk. User-installed plugins and the 199 imported runtime assets stayed unchanged.

For example, selecting the middle of three added lines previously reset all three. K1 now keeps both neighbors. Selecting only unchanged lines leaves the file and index untouched. When a replacement has unequal old and new line counts, select the entire replacement. K1 maps unstaged line shifts back to the index, refuses overlapping changes and preserves the file mode. Reset requires confirmation. K1 checks the diff again after Git’s dry run.

The first probes exercised all three actions on four fixtures per editor in disposable repositories. An intermediate run passed 46 of 47 cases per reference. A reset capture still displayed the old text at 320 ms, while K1 polls for file changes every 400 ms. Four paired traces observed the transition. The driver now checks the displayed rows. A separate pause during `git apply --check` exposed a stale reset, which prompted the final diff check. The delayed selection and reset tests each passed eight repeats.

The final Mac development build ran [47 selection workflows](../tests/parity/git_selected_lines.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each run matched 54 screens and 14 reset dialogs directly. For 40 differing outcomes the driver independently verified each editor’s working file, mode, index and HEAD. The strict `character-r` case retained its difference against the isolated build.

The build passed 983 sanitizer tests and 64 focused checks. After correcting an earlier invocation that named the missing `plugin_reload_test` Python module, the process run had 64 passes and two skips. Two initial [Git draft ownership](#keeping-git-submit-and-cancel-tied-to-the-original-draft) groups failed with the older embedded plugin. Using the `ee5bda74` Git plugin on the isolated `80d78e10` host matched eight cases and 48 screens.

An earlier wider Mac development run passed 49 of 50 groups against isolated Rust `80d78e10`. At step five of `stage-change`, after staging, unstaging and leaving the view, the `▁` marker was brighter in Rust (RGB 229, 72, 77) than in K1 (123, 44, 49). The files and indexes matched. Six paired repeats and five later pairs, including a 1.55-second wait per editor, showed the dim marker in both. The original cause remains open.

The frozen Apple Silicon archive at `987d3e4` (terminal digest prefix `ad5780fc9c00`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 983 tests per runtime configuration. The process suite took 205.937 seconds, with 606 passes and three skips. Strict signature verification and hidden AppKit checks passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,053 ms. A guest and other validation work overlapped parts of the build.

The frozen terminal passed all 60 groups against isolated Rust `80d78e10`, including the earlier 50 groups and ten additional Git selection groups. This rerun leaves the earlier marker color difference unexplained.

| Git checks at `987d3e4` | Frozen results |
| --- | --- |
| 32 dashboard histories | 208 styled screens with working file checks and 205 index checks |
| 47 Visual selections | 54 direct screens, 14 matching prompts and 40 independently checked outcomes |
| 20 Vim routes, including six Git cases | 48 matching screens |
| Five Helix Git routes | Ten matching screens |
| 67 range and 11 hunk cases | 527 matching range screens and 58 matching hunk screens |

**First Debian run at `987d3e4`.** The guest verified 1,805 inputs and passed 982 tests per runtime configuration and 22 keyboard cases. The process suite took 536.936 seconds, with 602 passes and seven skips. Both host and guest verified package `34d6848dde76`. The installed executable matched the built terminal (`53e90eff5118`). Each passed 63 replays.

Additional comparisons used the **reduced** Rust `80d78e10` Linux terminal. Six modifier profiles covered 24 attachments, 98 direct and four controlled owner comparisons, 92 direct and ten controlled client comparisons, and 88 saves in total. Thirteen Vim routes matched 33 screens.

The overall guest command reported `PROCESS_FAILED`. The `context-r` case did not see the `~` marker on row 2. In two diagnostic trials per editor, Git markers appeared after 1,512 and 1,317 ms in K1 and 180 and 211 ms in Rust. After only the test changed to wait for the markers, a separate check missed the external change warning. The file still contained `HEADER` and one copy of `NEW`.

**Focused Linux retry.** The same K1 terminal (`53e90eff5118`) ran against the [complete Linux Rust build](#building-the-complete-linux-terminal-at-80d78e10). Only the readiness wait in `git_selected_lines.py` changed. All 15 cases passed, with 18 direct screen matches, six matching dialogs and 12 independently checked outcomes. The driver verified the working bytes, Git index, file mode and HEAD. This retry covered only the selection cases. The [later reset guard](#rechecking-the-selected-git-rows-before-confirming-a-reset) was a separate Mac development change.

### Preserving Shift across terminal clients and session owners

At `8b2ef79` (tree `bd0aeaa2`), K1 keeps Ctrl, Alt and Shift when resolving shortcuts on letters and Space. Insert mode preserves the case of the actual text. In Vim Normal mode, `Space m` opens Messages and `Space s` opens Statusline Layout. A custom binding takes precedence.

On Mac, all 20 development groups passed against each of isolated Rust `80d78e10` and the published 0.17.0 release. The [modified key comparison](../tests/parity/shifted_shortcuts.py) used six profiles and all four client and owner pairings per profile, with 88 saves per reference across the pairings.

| Comparison per reference | Direct matches | Separate checks |
| --- | ---: | ---: |
| Same terminal client, different owners, styled cells and cursors | 98 | Four edit targets |
| Same owner, different clients, text and cursors | 92 | Ten shortcut and edit targets |

The strict samples retained two distinctions. With a custom mapping, an alternate encoding of `Ctrl-Shift-p` opened Messages or Find Files depending on the client. After `0l` in `one`, K1 treated Shift-X as deleting the previous character, leaving `ne`. The comparison also checked the alternate result `oe` against a literal `x`.

The [Vim shortcut checks](../tests/parity/vim_routes.py) covered 14 cases and 36 styled screens per reference. Each run kept all three files unchanged and used a missing local catalog. Before the Shift-X cases were added, 54 groups passed against isolated Rust, including 78 Insert histories with 791 screens and 312 saves, and 110 modified movement histories with 624 screens and 220 saves per editor.

The final Mac development checks passed 983 sanitizer tests, 22 keyboard cases and a separate 46-stream comparison with 148 key reports. An initial process command named a nonexistent Python module. The corrected run passed 34 process tests, and the sanitizer run covered `messages.k1`. The signed hidden AppKit test checked `Ctrl-Shift-J`.

The frozen Apple Silicon archive at `8b2ef79` (terminal digest prefix `3a1f3d0212b4`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 983 tests per runtime configuration. The process suite took 191.990 seconds, with 602 passes and three skips. The desktop build passed strict verification of its ad hoc signature and hidden AppKit checks including `Ctrl-Shift-J` and a 1080 × 680 capture.

The benchmark completed 100,000 moves and redraws in 2,220 ms while a Debian guest was active. Other checks overlapped archive validation. The Intel Mac and Windows x64 builds passed static checks.

The frozen Mac terminal passed 64 of 64 groups against isolated Rust `80d78e10`. All six key profiles repeated the 98 direct and four controlled owner comparisons, the 92 direct and ten controlled client comparisons and the 88 saves. Other checks covered 14 Vim routes, 78 Insert histories with 791 screens and 312 saves, and 110 modified movements with 624 screens and 220 saves.

The comparison also covered all 109 Helix routes, 34 structural histories and 17 [macro cases](../tests/parity/helix_macro_targets.py). An earlier launcher invocation named the missing module `helix_macros` and ran no cases. The completed run used `helix_macro_targets`.

**Windows x64 at `8b2ef79`.** The console (`a005846f35b2`) and desktop (`3394b1d34da5`) ran under Wine 8 in an offline Debian guest. All seven input checksums matched. The desktop checks covered synthetic Ctrl-Shift-J input, undo, drafts and tree navigation. The host verified the 1072 × 634 frame (`fd2447d4a9e8`) and the 160 × 168 picture (`bf3d09115b19`), including colors, seams, orientation and transparency.

Other checks passed for the private console, Helix shell commands, Lua, filetype detection, tools and exports. Recovery tests covered 26 folders, session name capitalization, reuse of a clean folder and preservation of a prepared 1,010-byte draft. Native Windows execution remains unverified.

**Debian GTK at `8b2ef79`.** Both the built and installed apps passed GTK 3.24.38 checks under Xvfb. The tests covered synthetic Ctrl-Shift-J input, fonts, padding, settings recovery, text entry, save and undo. Package verification (`8b29e32b5db6`) confirmed that both executable copies were byte-identical (`d3041a43a2b8`).

The host verified three 1080 × 655 PNGs (`b16420866126`, `468ba48b9b55` and `6903ca023fb6`). Both picture captures passed seam, orientation and transparency checks on the virtual display.

### Following links in a panel transcript

At `2a2055d` (tree `c8841ace`), `]l` and `[l` move between links. Enter, Ctrl-click and double-click use the same destination even when a label wraps. A file link must point to an existing file. A relative path can also match the current file or a unique open file by suffix.

K1 checks the UTF-8 byte column against the live document, including unsaved edits. If the destination is missing, ambiguous, a directory or inside a multibyte character, the panel keeps focus and shows a warning.

The initial [Mac development run](../tests/parity/panel_links.py) passed 40 of 42 cases. Six focused cases passed after correcting two expectations. The final 43 histories matched 300 styled screens directly, checked two explicit warnings separately and verified 32 saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

The theme sweep against isolated Rust initially matched 122 of 134 themes. After correcting italics, all 1,206 screens matched across 134 themes. The first URL dispatch test stopped on the isolated terminal when the test environment lacked `tput`. With `tput` available, a [local recorder](../tests/parity/panel_link_dispatch.py) verified all three actions per reference. No browser opened.

An [annotation card](../tests/parity/panel_annotations.py) stays within its source pane. Four link histories per reference matched 21 views and cursor positions directly and checked seven with a separate dismissal sequence. Agent activity initially matched 71 of 85 screens. A focused run matched all 30, followed by all 85 screens including 72 style checks.

All 47 groups passed against isolated Rust. The release passed 25 of 26 groups. Only the Lua definition case differed, with two warnings absent. A separate repeat confirmed the difference. The warning behavior changed after the release at `89f75006`. Ten mapped file groups covered 55 histories, 468 direct screens, three separate checks and 116 saves.

Two new live-document tests sent the next input before Escape had returned the editor to Normal mode. Waiting for that mode on the same executable passed all four cases and three further rounds of four. The Mac development build passed 26 targeted checks and 981 sanitizer tests.

The Intel Mac and Windows x64 builds at `2a2055d` passed static checks.

The frozen Apple Silicon archive at `2a2055d` (terminal digest prefix `497f24c21b0a`) passed its self-check, 22 keyboard cases, 63 replays and 981 tests in each of the ordinary, optimized and sanitized runs. The 604 process tests took 199.102 seconds, with 601 passes and three skips. Strict signature verification and the hidden AppKit test passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,114 ms while a guest and other validation work ran.

On the same frozen terminal, the annotation checks for notes, overlapping ranges and safeguards matched all 43 tool replies and three final screens against isolated Rust `80d78e10`.

All 101 groups in the wider frozen comparison passed against isolated Rust `80d78e10`.

| Area | Results on `497f24c21b0a` |
| --- | --- |
| Panel links | 43 histories, 300 direct screens, two separate warnings and 32 saves per editor |
| URL dispatch | Three actions checked with a private recorder |
| RPC panels | 100 histories, 430 replies, 758 matching screens, 19 separate #553 layouts and 101 events |
| Lua transcripts | 122 histories and 766 screens |
| Docking | 16 checks, seven matching resize screens, five separate visibility checks and two saves |

**Debian at `2a2055d`.** The guest used only loopback networking and verified the source changes and Rust reference executable. The K1 terminal (`69ecf1631514`) passed its self-check, 22 keyboard cases and 980 tests per runtime configuration. The process suite took 439.770 seconds, with 597 passes and seven skips. The verified package (`eef611c10cfa`) contained the same executable as the export. Both the original and installed terminals passed 63 replays.

Additional Linux comparisons against isolated Rust `80d78e10` covered 20 link histories, 129 matching styled screens, two separate warnings and 22 saves per editor. A local opener recorded three calls per editor, each with one literal URL argument. Four annotation dismissals covered three different edit targets and eight saves per editor. Four annotation link cases matched 21 views directly and checked seven independently, with seven raw differences. Two Agent jumps matched all 22 styled screens.

### Verifying the next edit after a default Vim binding

The test-only change at `3dca012` used the same frozen `2a2055d` Mac terminal. The first driver treated 14 terminal dimensions as keys. The [revised tests](../tests/parity/vim_bindings.py) handle resizing separately, verify the expected file bytes independently and check horizontal movement through both the first visible text and the caret column.

Against each of isolated Rust `80d78e10` and the published 0.17.0 terminal, all 42 binding workflows matched 315 screens and 84 saves per editor, including undo. A separate per-key comparison against the isolated reference checked the following states.

| Suite | Direct matches | Separate checks |
| --- | ---: | ---: |
| Vim keys | 4,563 | 12 |
| Movement | 3,520 | 3 |
| Number edits | 1,105 | 13 |
| Repeat | 1,629 | 27 |

The same frozen `2a2055d` Mac executable (`497f24c21b0a`) also passed a separate run of 98 groups covering 575 Vim histories against isolated Rust `80d78e10`.

### Preserving the caret when an Agent tool removes a note

At `e8f903a` (tree `ff32ddb5`), removing an annotation by ID leaves the source caret in place even when another note overlaps it. Dismissing a note directly can still move to the next overlapping note. In one test, the tool removed a note on line 2 while the caret stayed at line 3, column 3. Pressing `x` changed `third` to `thrd`, and undo restored the original bytes.

The optimized Mac archive build (`295ceb965dce`) ran six [dismissal cases](../tests/parity/annotation_focus.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. The driver verified 12 saves per editor in each comparison. Five cases had different edit targets. All undo results matched. Archive verification covered the build, `make check` and eight Agent process tests.

An earlier development build that included ongoing link work passed 13 process tests and 14 sanitizer checks. The strict `above` case exited with status 1. A separate comparison against isolated Rust matched 43 tool replies and three screens.

### Recovering a draft after restarting a detached session

At `fa473f4` (tree `7c222f80`), K1 locks a private recovery folder for the session name. It reuses the folder only when it is empty or the saved state is known to be clean. A busy, damaged or uncertain folder stays untouched. When a previous session has unsaved work, K1 starts the replacement in a separate folder and shows **`red-k1 --resume`** on the first screen.

K1 at `edf5929` already kept detached drafts in separate folders with random IDs. Those drafts remain available for ordinary recovery, but the session name alone cannot identify them. In an early version of the new behavior, the recovery notice appeared only in history.

The [Mac development test](../tests/parity/detached_restart.py) started a replacement session with the same name and let it write two checkpoints. While it was still running, K1 opened the old draft, undid and redid the edit, and saved it under a different name. Both the original file and the replacement session’s latest edit stayed intact.

The isolated Rust `80d78e10` terminal and the published 0.17.0 release both predate [#577](https://github.com/codersauce/red/pull/577). After two new checkpoints, neither retained the earlier draft in its recovery files. The newer upstream change was reviewed in source only.

The final Mac development build passed `make check`, 976 sanitizer tests and 61 focused process tests. Both older references passed separate [ownership](../tests/parity/ownership.py) and resume checks. The imported Rust store stayed unchanged.

The [startup cleanup test](../tests/parity/session_cleanup.py) used 32 folders per editor. K1 and isolated Rust `80d78e10` removed the same three folders on first launch and the previously locked folder after its owner released it. The published 0.17.0 terminal predates automatic cleanup and timed out waiting for removal.

**Frozen Apple Silicon archive at `fa473f4`.** The terminal (`c9048a0f6e6b`) passed its self-check, 22 keyboard cases, 63 replays and 976 tests per runtime configuration. The process suite took 189.954 seconds, with 596 passes and three skips. Strict signature verification and the hidden AppKit smoke test passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,099 ms. A virtual machine and other comparisons ran during parts of validation.

The same archive repeated the two-checkpoint restart test against isolated Rust `80d78e10`. The driver used `--expect-rotation` for that older Rust host and required K1 to recover the draft, undo, redo and save separately without changing the original file. It also checked ownership, read-only import of the Rust store and cleanup with 32 folders per editor.

**Windows x64 at `fa473f4`.** The terminal (`774ac166a7d5`) and desktop (`935e6bf7ebe1`) passed static checks and ran under Wine 8 in an offline guest. Seven input hashes matched on three checks. The smoke tests covered the console, session owner, Lua, desktop, tools, seven filetypes, two Lua rules and retention across 26 folders. The host verified the 1072 × 634 frame (`30875c031ca0`) and the picture’s seams, orientation and transparency (`0d193a59a575`).

Four additional launches used disposable recovery data. Starting `trial` twice reused the clean folder and rotated the latest checkpoint to the previous slot. After the fixture inserted a 1,010-byte snapshot with unsaved text, the third launch preserved every byte and used a fresh folder. Starting `Trial` with an uppercase T used a second named folder. This Wine test used a prepared snapshot without simulating a crash. Native Windows execution remains unverified.

**Debian x86-64 at `fa473f4`.** The QEMU guest verified 1,791 inputs and passed its self-checks, 22 keyboard cases and 975 tests per runtime configuration. The process suite took 424.393 seconds, with 592 passes and seven skips. The verified package (`70372991eb29`) contained the same executable as the build (`b45150508d2d`). Both passed 63 terminal replays.

Additional checks passed for session ownership and cleanup with 32 folders per editor. Twelve panel motion cases covered 93 direct screens, 21 controls, 24 saves per editor and six extra reference saves. Ten prompt jump cases matched 99 screens and 20 saves per editor.

The overall guest command reported `PROCESS_FAILED` because the separate detached restart driver could not import `replay`. The path fix at `d73df4b` passed the standalone Mac check. The first guest retry of the additional tests used the unchanged executable. In that fixture, the Rust session owner had neither an attached terminal nor `tput` for sizing. It reported OS error 2 (`No such file or directory`) and exited with status 1.

At `c465c0f`, the driver gives each session owner a private 96 × 20 output terminal for sizing. All keystrokes still travel through protocol v5. The standalone Mac check passed with `PYTHONPATH` unset.

The second Debian retry ran only the additional tests. It replaced just `tests/parity/detached_restart.py` in the original guest and left `PYTHONPATH` unset. The terminal digest (`b45150508d2d`) matched before and after the run. All additional cases passed against isolated Rust `80d78e10` on Linux, including the older host’s two rotations, K1 draft recovery through undo, redo and Save As, retention, ownership, 12 panel motions and ten prompt jumps.

### Jumping between prompts in a transcript

At `850eb9f` (tree `2c10d432`), `[p` moves to the previous prompt and `]p` to the next, including queued follow-ups. K1 finds the first selectable character when the second key arrives. This lets the jump use the current text even if a streamed response changed the panel between keys.

The initial Mac development run passed one of ten selected groups. From the live end of a transcript, the test copied “Reply 10” instead of “Question 12.” The final [prompt jump tests](../tests/parity/panel_jumps.py) matched 194 styled screens and 40 saves per editor in 20 cases against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. The build passed `make check` and 976 sanitizer tests.

The test-only change at `f10c894` passed six focused sanitizer checks. Two [32-cycle tests](../tests/transcript-selection.k1) included a panel replacement between `[` and `p`. After warm-up, the live arena count and reserved space for the panel owner, panel content and default register stayed stable. These checks measured only those allocations and the arena count.

### Finding characters and paragraphs in panel text

At `edf5929` (tree `52919681`), panel selections support `f`, `F`, `t`, `T`, repeats with `;` and `,`, counts and paragraph movements. Counts go before the motion. A digit immediately after the motion names the target. For example, starting on the first character of `var 20b`, `vf2y` copies `var 2`.

The Mac development build ran 54 [panel motion histories](../tests/parity/panel_motion.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison matched 480 styled screens directly. Six digit cases checked 42 screens against equivalent horizontal movements in a separate Rust session. The tests verified 108 saves per editor and 12 additional reference saves. Those six cases contained 24 raw differences, also checked with `--strict` against the isolated build.

Each reference run included 32 in-memory clipboard checks and five explicit writes. Against isolated Rust, 12 RPC cases covered 35 replies, 97 screens and 21 events. The build passed `make check` and 975 sanitizer tests.

**Backward search cost.** The optimized Mac helper previously stepped backward one grapheme at a time. The revised search uses at most two forward passes. Each sample searched four times from the last of 1,000 identical graphemes to the first. After one warm-up pair, nine alternating pairs produced these medians in nanoseconds per four calls.

| Repeated character | Earlier search | Revised search |
| --- | ---: | ---: |
| ASCII `a` | 4,500 | 7,583 |
| `雪` | 17,500,708 | 41,750 |
| `e` followed by a combining acute accent | 20,741,250 | 42,583 |

The ASCII case took longer and the two multibyte cases took less time. A guest was active. The measurements cover only the search helper. Separate sanitizer checks compared 13,920 results, including misses, offsets and wrap separators.

Static checks at `edf5929` verified the Intel Mac terminal and desktop Mach-O architecture and signatures. The Windows checks verified the PE subsystem, dependencies and resources.

The frozen Apple Silicon archive at `edf5929` (terminal digest prefix `605acaa7d729`) passed its self-check, 22 keyboard cases, 63 terminal replays and 975 tests per runtime configuration. The process suite took 196.079 seconds, with 592 passes and three skips. The signed desktop build passed strict signature verification and hidden AppKit tests with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,197 ms. A guest and other comparisons ran during validation.

The same frozen terminal passed all 47 groups against isolated Rust `80d78e10`. The 54 motion histories repeated the 480 direct screen matches, 42 independent checks, 108 saves per editor and 12 additional Rust control saves.

| Other checks at `edf5929` | Results |
| --- | --- |
| Panel selection | 73 histories, 660 styled screens and 146 saves per editor |
| In-memory clipboard | 32 checks and five explicit copies |
| Lua panels | 37 histories, 95 records and 224 matching screens |
| RPC panels | 100 histories, 430 replies, 758 direct screen matches, 19 additional #553 layout checks and 101 events |

### Selecting and copying rendered panel text

At `b793e3b` (tree `7dfa7f04`), Agent and plugin panels let readers select characters with `v`, whole lines with `V` or text with a mouse drag. Releasing the mouse leaves the selection local. Press `y` to copy it, or Enter to copy and return to the composer when available. Escape clears the selection. Copies preserve actual line breaks and omit breaks introduced by wrapping.

The initial selection trial passed 41 of 42 cases and exposed a focus difference. The [selection tests](../tests/parity/panel_selection.py) cover Unicode text, whitespace at a wrap, resizing to 80 × 22, focus changes, header actions, F1 help, pasted bytes and undo. A pre-final Mac development build matched 551 styled screens and 124 saves per editor across 62 histories against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. In an expanded run against the release, 73 histories matched 660 screens and 146 saves per editor.

The [in-memory clipboard checks](../tests/parity/panel_clipboard.py) covered 32 checkpoints and five explicit writes per editor. Clicks, repeated releases and disabled synchronization produced no writes. No system clipboard was involved. After correcting selection and save colors, the isolated theme comparison improved from 32 to all 134 themes, covering 1,072 screens and 268 saves.

An earlier wider run passed 78 of 80 groups. Two Lua snapshots showed stale content, one on each side. At `237d681`, the test driver waited for the panel title and first row where applicable. The same executable then matched 95 records and 224 screens across 37 Lua cases. The initial cause remains unconfirmed.

An intermediate sanitizer run passed 972 of 973 tests. A binding lookup depended on focus in an inactive view. Separating lookup from input handling brought the count to 973 of 973, and `make check` passed. The final development build passed nine focused groups against the isolated reference, including 13 Lua cases with 128 screens and 26 saves, and 12 RPC cases with 39 replies, 103 screens and 23 events.

The frozen Apple Silicon archive at `b793e3b` (terminal digest prefix `b3dd69c9ed57`) passed its self-check, 22 keyboard cases, 63 terminal replays and 973 tests per runtime configuration. The process suite took 189.225 seconds, with 592 passes and three skips. Strict signature verification and hidden AppKit checks passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,286 ms while a guest and other validation work ran.

The frozen Mac terminal passed all 84 groups against isolated Rust `80d78e10`. This run followed the earlier 78-of-80 development comparison.

| Area | Frozen comparison |
| --- | --- |
| Panel selections | 73 histories, 660 styled screens and 146 saves per editor |
| In-memory clipboard | 32 checks and five explicit writes per editor |
| Lua transcripts | 122 reports, 766 screens, 249 events and 52 owner drafts |
| Lua panels | 37 histories, 95 records and 224 screens |
| RPC panels | 96 histories, 419 replies, 729 direct screen matches, 19 additional #553 layout checks and 93 events |
| Messages and RPC clipboard | 50 message history cases and 22 RPC clipboard checks |

**Debian 12 x86-64 at `b793e3b`.** The offline QEMU guest had tmux 3.3a and verified 1,788 inputs. It passed the self-checks, 22 keyboard cases and 972 tests per runtime configuration. The process suite finished in 427.295 seconds, with 588 passes and seven skips, and reported `PROCESS_SUITE_OK`. The host extracted the verified package (`89d25aea6134`) and confirmed that the executable (`96b8c5e2ff8e`) matched the built and installed copies. Both passed all 63 replays.

Against isolated Rust `80d78e10` on Linux, 22 panel selection histories matched 204 styled screens and 44 saves per editor. The in-memory clipboard test covered 32 checks and five explicit writes. Eight RPC histories matched 24 replies, 68 screens and 13 events. Five Lua cases matched 13 records and 30 styled screens.

### Upstream review of Agent copy on selection

At 17:54:42–17:54:52 UTC on December 24, upstream main pointed to `b8d11d27` ([PR #578](https://github.com/codersauce/red/pull/578)), one commit after `ee5bda74`. A clean checkout confirmed 17 changed paths. Only #551 and #552 remained open among the 11 [tracked issues](#rust-red-bugs).

This was a source review only. K1’s copy behavior and the [comparison target](#current-editor-inventory) at `80d78e10` stayed unchanged. At 17:55:39 UTC the full locked build still needed Wasmtime 48.0.12. The isolated dependency check at `df7fd7f5` needed Vimlet 0.2.2. The configured registry offered 0.2.1 and 0.2.0.

### Upstream source review of four further changes

Between 18:54:48 and 18:55:46 UTC on December 24, GitHub and local Git showed four more commits on upstream main after `b8d11d27`.

| Upstream revision | Area reviewed |
| --- | --- |
| `c1c2a795` · [#579](https://github.com/codersauce/red/pull/579) | Transcript pinning and jumps |
| `2a3dceae` · [#576](https://github.com/codersauce/red/pull/576) | Session failure handling and language server cleanup |
| `18949dd0` · [#577](https://github.com/codersauce/red/pull/577) | Detached session recovery |
| `17a2279d` · [#580](https://github.com/codersauce/red/pull/580) | Language server restart |

The review covered source only. The full locked dependency check at `17a2279d` still lacked Wasmtime 48.0.12. The separate editor-only retry at `df7fd7f5` still needed Vimlet 0.2.2. The active comparison host stayed at `80d78e10`. Only #551 and #552 remained open among the 11 [tracked issues](#rust-red-bugs).

At 19:55–19:56 UTC, upstream main had advanced two commits to `77c52609`. The source review of [#581](https://github.com/codersauce/red/pull/581) at `bf2af3f6` found that a user binding for a transcript jump takes priority over the default Follow action, with an `Alt-f` test. [#582](https://github.com/codersauce/red/pull/582) changed only Apple Silicon CI jobs.

The locked dependency check at `77c52609` still lacked Wasmtime 48.0.12. The isolated retry at `df7fd7f5` still lacked Vimlet 0.2.2. The active comparison target remained `80d78e10`. A fresh check of all 11 tracked issues found only #551 and #552 open.

### Updated Rust dependency check

At 20:54:46–20:55:35 UTC on December 24, the configured registry supplied Wasmtime 48.0.12 and the locked dependency tree resolved at `80d78e10`. The [full terminal build](#building-the-complete-rust-terminal-at-80d78e10) finished at 21:00:01 UTC. The isolated check at `df7fd7f5` and the full dependency check at `77c52609` both required Vimlet 0.2.2. The registry returned 0.2.1.

Upstream main reached `2b8b2d85` ([#583](https://github.com/codersauce/red/pull/583)). The source review found 11 changed files since `77c52609`, limited to CI policies, tests and documentation. Only #551 and #552 remained open among the 11 tracked issues. The comparison target stayed at `80d78e10`.

At 21:54:46–21:55:07 UTC, upstream main still pointed to `2b8b2d85`. Nine of the 11 tracked issues were closed. Only #551 and #552 remained open. Both the reduced check at `df7fd7f5` and the locked check at `77c52609` still required the unavailable Vimlet 0.2.2.

At 22:55:04–22:55:17 UTC the source revision and all 11 issue states were unchanged. The configured registry offered Vimlet 0.2.1 and still lacked the 0.2.2 version required by both later checks. The active comparison target remained `80d78e10`.

### Inspecting the editor and language server log

At `167e75c` (tree `aa1ff11b0871`), five [inspection commands](compatibility.md#inspecting-editor-state) append reports to the configured log. Use **View logs** in the command palette. The reports can include file paths and document text.

| Command | What it records |
| --- | --- |
| `:db` | Visible cells, with dots for spaces and continuation cells |
| `:dh` | The focused pane’s jump history and zero-based positions |
| `:di` | Diagnostic ranges in UTF-16, severities and messages grouped by file |
| `:dc` | Client and server capabilities, omitting initialization settings |
| `:dt` | Active, created and cancelled Lua timers by worker |

The Mac development build ran each command directly and through F6. The [ten histories](../tests/parity/debug_reports.py) matched 30 styled screens and 30 log checks against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

The initial isolated run passed four of five cases. The clients advertised different capabilities. The revised check compares each report with that client’s actual initialization request and also checks the server replies. Three diagnostic snapshots per editor cover the original document, insertion of an emoji and undo. K1 reported two active timers after creation, one after expiry and zero after cancellation. The strict comparison still reports a timer count difference.

The Mac development build at `167e75c` passed 970 sanitizer tests and 44 focused process tests. All 20 groups against isolated Rust `80d78e10` passed. Lua context checks matched 34 replies and checked one #548 marker separately. The 22 multi-server cases covered 43 attachments, 232 document events, six format requests and 44 saves. The diagnostic comparison matched 42 screens.

**Frozen Apple Silicon archive at `167e75c`.** The terminal (`5a02495c0ce1`) passed its self-check, 22 keyboard cases, 63 replays and 970 tests per runtime configuration. The process suite took 187.308 seconds, with 592 passes and three skips. The desktop build passed strict signature verification and an AppKit check with a 1080 × 680 capture. The benchmark took 2,074 ms while a guest and other checks ran.

**Debian 12 x86-64 at `167e75c`.** The guest had tmux 3.3a and no external network interface. The build, self-checks, 22 keyboard cases and 969 tests per runtime configuration passed. Of 595 process tests, 588 passed and seven skipped in 404.188 seconds. Verification covered the package (`86bbd746a079`) and matching built and installed executables (`d10f603d1a4f`). Each passed all 63 terminal replays.

The Linux comparison against isolated Rust `80d78e10` covered 22 Welcome histories with 116 styled screens and 11 local release views. Ten debug command histories matched 30 screens and 30 log checks. The driver checked each client’s initialization separately. The timer control recorded 0, 0, 0 in Rust and 2, 1, 0 in K1 at creation, expiry and cancellation.

The same guest passed 30 release-note checks, 11 write-all workflows with 94 document messages, and four Lua context cases with four matching screens.

### Checking full command names and startup preferences

The test-only update at `6a7c5e3` used the frozen `167e75c` Mac terminal (`5a02495c0ce1`) against each of isolated Rust `80d78e10` and the published 0.17.0 release.

- The [Inline history checks](../tests/parity/inline.py) included `:InlineHistory` and matched all 27 screens, exported bytes and file permissions.
- The [language tool checks](../tests/parity/language_tool_setup.py) matched 29 CLI reports and 55 styled screens. Dismissing `:LspStatus demo`, `:LspInstall demo` and `:LspUpdate demo` left the settings unchanged and installed nothing.
- The comparisons also covered `:MarkdownOutline` and eight wrapping screens.

The first offline Copilot run against the release stopped while reading an empty preferences file. The failure did not recur in 28 starts per build. A separate monitor observed an empty file followed by 187 bytes in 17 of 25 release starts and none of 25 isolated starts.

The [startup driver](../tests/parity/welcome.py) now validates the first complete JSON value within the original deadline. Five offline device and completion trials per reference and nine quick checks passed. No live account authentication was involved.

### Choosing a tour or release highlights on the Welcome screen

At `b0d20b6` (tree `1f6516ce9824`), `j`, `k` and the vertical arrows move between the two Welcome cards. Pressing `j` then Enter now opens release highlights. It previously opened the tour. Welcome keeps focus when the window shrinks and ignores hidden choices until they fit again. F1 and the help footer open the same shortcut browser.

The Mac development build ran 22 [Welcome histories](../tests/parity/welcome_panel.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. The driver verified both version strings and accounted for the extra digit in the Rust title when comparing 116 styled screens. It checked 11 release views against each editor’s installed notes and verified paging with six visible rows. Both tours and the Essentials lessons passed again.

The selected-card comparison against isolated Rust initially passed 130 of 134 themes. All 134 then passed, covering 402 screens. Before the last cleanup, each reference matched 185 status layout screens, eight saves and 12 inline style checks. The Mac build passed 23 process tests and 968 sanitizer checks.

The final development build also matched all 402 selected-card screens across the 134 bundled themes against the published 0.17.0 terminal.

**Frozen Apple Silicon archive at `b0d20b6`.** The terminal (`7fa10d999bad`) passed its self-check, 22 keyboard cases, 63 replays and 968 tests per runtime configuration. The process suite took 191.479 seconds, with 592 passes and three skips. The signed app passed the hidden AppKit check with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,328 ms with a guest and other checks running.

The locally packaged terminal, ZIP and DMG had SHA-256 prefixes `34e0921111de`, `ab69a1c41367` and `e2839100636e` respectively. The ad hoc signature and hidden app checks passed in staging, after unzipping and on the read-only mounted image. The checks also covered contents, resources and the Applications link. The volume detached successfully after the same disk image deprecation warning as at `736ddb5`. The packages stayed local and unnotarized.

The extracted `b0d20b6` terminal matched the original bytes. It passed all 18 groups against isolated Rust `80d78e10` with the tests through `3e9f69c`. This included the 22 Welcome histories with 116 styled screens and 11 release views, the quick tour, Essentials lessons, conversation, release notes and all 25 two-file saves. The inline prompt checks covered 145 screens and 12 additional style checks.

### Navigating Helix changes against local HEAD

At `988606a` (tree `752e99342ee6`), Helix compares the current buffer with the committed file. The result includes staged and unsaved edits. Use `]g` and `[g` to move between changes, `[G` and `]G` to jump to the first or last change, and `mig` or `mag` to select the change under the caret. These commands leave the Git index and file untouched.

K1 honors built-in LF and CRLF conversion and keeps a bare CR inside its row. It allows three seconds for Git and 32 MiB per version. If a comparison cannot finish or needs an external checkout filter, K1 preserves the selection and reports the refusal. The test filter recorded zero calls for individual commands and replay.

The initial Mac development run passed 32 of 36 cases. The driver mistook `unsaved` for `saved` and expected a deletion and insertion to share an undo step. After correcting the expectations, 52 [Git change histories](../tests/parity/helix_changes.py) matched 340 styled screens and 109 saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

Six additional bare-CR cases checked 12 saves per editor against independent expected bytes. All 33 screens differed in strict mode against each reference. The six deletions differed from the isolated reference and matched the release. The Mac checks included 968 sanitizer tests, four Git plugin tests and five repeats of the macro refusal test.

**Time to show the new position.** The test alternated `]G` and `[G` in a ten-line file, waiting for `9:5` and `2:6` in the decoded terminal status. It verified the Git index bytes. After a warm-up, the test ran all six orders of the three executables and excluded the first two of 22 keystrokes in each run. That left 120 measured keys per executable, with no guest or build running.

| Mac terminal | Median | 95th percentile |
| --- | ---: | ---: |
| Isolated Rust `80d78e10` | 8.551 ms | 11.597 ms |
| Earlier K1 with serial reads | 36.332 ms | 44.334 ms |
| K1 with concurrent reads | 11.551 ms | 15.284 ms |

**Frozen Apple Silicon run at `988606a`.** The archive (`31ade078d0d2`) passed its self-check, 22 keyboard cases, 63 replays and 968 tests per runtime configuration. The process suite took 190.382 seconds, with 592 passes and three skips. The signed app passed the hidden AppKit check with a 1080 × 680 capture. The benchmark took 2,021 ms with concurrent checks and no guest. The Intel Mac and Windows builds passed static checks.

All 28 groups against isolated Rust `80d78e10` passed. They covered 52 Git change histories, 31 jumps, 12 link routes, 17 macros including the guarded cases, six Agent writes and six Helix reloads involving repeated text, and five other reload workflows.

The same Mac archive also ran the following checks against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

- The [welcome tours](../tests/parity/welcome.py) matched nine quick and 22 guided states, including the starter file bytes. The [Essentials lessons](../tests/parity/learn.py) matched 31 checkpoints, four completions and two practice saves.
- The [conversation fixture](../tests/parity/conversation.py) matched 55 screens and eight submissions using a local stand-in. No live provider was involved.
- [NeoTree restoration](../tests/parity/neotree_restore.py) matched text and cursor positions on 107 screens across 21 saved workspaces. Sixteen snapshots transferred directly between editors per reference.

A separate first run against the isolated terminal passed 33 of 34 groups. The checks included 162 command views, 210 configuration screens, 392 message screens with three register saves and 198 status rows. Only release-note paging differed.

**Release-note paging check.** The first run passed 25 of 26 checks. After Page Down, Rust displayed lines 12–22 of 29 and K1 displayed lines 7–17 of 17. Both windows held 11 lines. The shorter changelog had reached its last page.

At `baa5a00`, only the [release notes test](../tests/parity/release_notes.py) changed. It verifies the exact first line, last line and total for each changelog after every move and includes Ctrl-D and Ctrl-U. The unchanged Mac terminal passed all 30 checks against each of the isolated and published references.

The combined rerun with the `baa5a00` test on the original `988606a` executable passed all 34 groups against isolated Rust `80d78e10`.

**Windows x64 at `988606a`.** In an offline Wine 8 guest, seven input hashes matched on three checks. The standard smoke tests passed, including the console, exports and tools. Additional checks covered seven file associations, Lua and recovery across 26 folders. Verification included a 1072 × 634 frame and a 160 × 168 picture. Native Windows execution remains unverified.

**Debian at `988606a`.** All 1,782 exported files matched. The terminal (`dd69640c2b7a`) passed 967 tests per runtime configuration, 22 keyboard cases and both self-checks, including the 128 MiB limit. The process suite took 406.605 seconds, with 588 passes and seven skips. The verified archive (`eeef28aaf241`) contained the same executable. Both the built and installed terminals passed all 63 replays.

Against isolated Rust `80d78e10`, 52 Git change histories matched 340 screens and 109 saves per editor. Six bare-CR cases used the same independent checks as on Mac. The 31 jump histories matched 340 screens and 62 saves per editor. Twelve link routes matched 126 screens and verified 60 unchanged files per editor.

The overall guest run reported `PROCESS_FAILED`. A separate [repeated-text comparison](../tests/parity/repeated_changes.py) could not launch its Agent trial because the guest lacked `tmux`.

**Repeated-text retry on the same `988606a` executable.** With tmux 3.3a, `TERM=linux` first blocked cleanup. With `TERM=xterm-256color`, the comparison reached a timeout waiting for Rust to undo the reload. Four trials varied direct writes and file replacement, with a delay of either zero or 360 ms after saving.

In four Linux Rust cases, the listener recorded two reload events and restoring the original text took two undos. It recorded one event in the two Linux controls, all Mac cases and all K1 cases. The test-only driver at `83542ee` requires the exact intermediate bytes and both events before accepting the extra undo step.

Each run covered six local Agent writes and six Helix reloads. Debian matched 28 screens directly and checked two independently. It verified four extra reference reloads through both events and saves. On Mac, each reference matched 20 screens directly and used ten independent checks. In each comparison, three Agent files and four reload histories differed. The strict `words` case still failed as expected. This was a separate comparison on the existing binaries.

**Separate OpenSSH recovery trial at `988606a`.** The Debian guest used only loopback networking, with no external network interface or shared disk. It ran the original terminal (`dd69640c2b7a`) and the unchanged [SSH test](../tests/parity/ssh_loss.py) from that commit (SHA-256 prefix `4e734c9d1419`). The executable digest matched before launch and inside the guest. The trial used fresh client and server keys, an unprivileged account and a fixed remote command.

The editor retained the session owner and history IDs through connection loss during a local provider simulation and a shell filter. Selective revert and undo preserved later user edits. Only the final explicit write changed the file on disk. The test verified session cleanup and reported `SSH_TRIAL_OK`. No external host participated.

### Checking retained drafts after two-file saves

The test-only update at `3e9f69c` expanded the [two-file save tests](../tests/parity/write_all.py) on the frozen Mac terminal at `988606a` (`31ade078d0d2`). It covered `:xall`, `:wqall`, their forced forms, overwriting an external change, conflicting writes and typing during a save. The driver checks both original files and writes the retained draft and the result of one undo to separate temporary paths.

The first isolated run passed 22 of 25 cases. One expectation assumed an unformatted draft after a conflict. The first focused retry passed none of seven while the driver sampled partial redraws of the modified marker. Full rows distinguished the formatted draft after a conflict from newer text typed during a save.

After requiring the fresh row and saved bytes, all seven focused cases passed. The same executable then matched 25 workflows and 222 document messages against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

### Preserving the order of repeated text during edits

At `736ddb5` (tree `0122900d`), the [shared comparison code](../files/line-diff.k1) searches for edits from both ends and keeps only the latest set of reachable positions in each direction. When repeated text allows equally short edits, both searches use a consistent order. The tests reconstruct the requested text from the resulting ranges.

A temporary Rust helper used the [range calculation from `ee5bda74`](https://github.com/codersauce/red/blob/ee5bda74f80426cba47ed888e749e0e5b62fd7ff/src/diff_ranges.rs) with the existing `similar` 2.6 library. The optimized K1 helper matched every range in 42,575 small and 2,500 longer cases. Another 1,000 K1 checks used an independent minimum edit distance calculation. This comparison covered the helper alone. The upstream source includes changes `7bb682f0` and `4821cc38`, while the terminal comparisons still use older builds.

The [live comparisons](../tests/parity/repeated_changes.py) ran six local Agent writes and six automatic Helix reloads against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. They matched 20 screens directly and checked ten independently. K1 preserved every requested target. Three Agent files and four reload results differed from the older references.

An early assertion compared a disk fingerprint with a live revision counter. After correcting it, the older K1 build passed five of six cases. The `ab` case also exercised a deletion and undo at the restored cursor. The separate Helix reload suite matched 32 screens and ten saves against the isolated terminal. The development build passed 964 sanitizer checks before the additional boundary and Agent tests. The subsequent run passed 26 focused checks and 12 Agent write tests.

**Time and scratch space per workload.** One optimized helper reused prepared views. After a warm-up pair, 11 alternating pairs ran without a virtual machine. The time columns cover each batch in milliseconds. Scratch columns show peak bytes per comparison within a fixed 16 MiB region that did not grow. The measurements exclude the prepared views, output text, file operations and process memory.

| Input | Comparisons per batch | Earlier time | New time | Earlier scratch | New scratch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two disjoint sets of 512 lines | 3 | 2.9659 | 2.6881 | 4,272,376 | 17,136 |
| 128 alternating replacements | 16 | 1.5729 | 2.3070 | 285,688 | 22,800 |
| One replacement in 20,001 lines | 64 | 2.3175 | 2.3597 | 608 | 32 |
| Characters from `ab` to `bba` | 20,000 | 0.9788 | 2.5645 | 704 | 896 |

The disjoint case used less time and scratch space. The other three batches took longer, and the short character case used more scratch space.

**Frozen Apple Silicon run at `736ddb5`.** The archive (`a4480e9685b6`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 terminal replays and 965 tests per runtime configuration. Of 593 process tests, 590 passed and three skipped in 188.622 seconds. The signed AppKit build passed strict signature verification and produced a 1080 × 680 capture. The editor benchmark completed 100,000 moves and redraws in 4,290 ms while a Debian GTK guest and other local validation ran.

**Frozen comparison at `736ddb5`.** All 31 groups passed against isolated Rust `80d78e10`. The archive repeated the six Agent writes and six Helix reloads with the independent checks above.

| Other checks | Results |
| --- | --- |
| Helix reload | 32 matching screens and ten saves per editor |
| Split reload | 116 direct screens, three separate cursor checks and 28 saves |
| [Agent changes](../tests/parity/agent_changes.py) | 30 screens and 28 tool replies |
| [Agent history](../tests/parity/agent_history.py) | 122 frames, 57 replies and two separately checked previews |
| [Agent writes](../tests/parity/agent_writes.py) | 69 screens, 135 replies and 18 file checks |
| [Git range edits](../tests/parity/git_range.py) | 527 matching screens, 527 index checks and 67 HEAD checks |

**Local Mac packages.** The same clean archive produced a terminal package (`86dec975acc0`), ZIP (`06704e0b994b`) and DMG (`58f597cf2af0`). These are SHA-256 prefixes. The app used an ad hoc signature. Strict signature verification and hidden app checks passed in the staging directory, after unzipping and on the read-only mounted image. The checks compared contents, resources and the Applications link. The disk image tool printed a deprecation warning during attachment and detachment. The volume detached successfully. The packages stayed local and were neither notarized nor published.

The terminal extracted from the `736ddb5` tar archive matched the original (`a4480e9685b6`). Repeating the [repeated-text](../tests/parity/repeated_changes.py) and [Helix reload](../tests/parity/helix_reload.py) comparisons against isolated Rust `80d78e10` gave the same results.

**Paired editor benchmark on December 24.** The same Mac ran the frozen terminals from `cc34524` (`13f2ecce4920`) and `736ddb5` (`a4480e9685b6`) between 16:51:33 and 16:52:17 UTC. After one excluded warm-up pair, nine pairs alternated the order of the executables. Each trial covered 100,000 moves and redraws. Times below are milliseconds in pair order.

| Revision | Nine measured runs | Median |
| --- | --- | ---: |
| `cc34524` | 2035, 2085, 2035, 2023, 2001, 2007, 2935, 2847, 2192 | 2,035 |
| `736ddb5` | 2028, 2005, 2020, 2021, 2039, 2442, 2882, 2681, 2202 | 2,039 |

Subtracting the earlier time from the newer time within each pair gave a median difference of −7 ms. No guest or build ran during this sample. The one-minute load average rose from 3.92 to 5.38. These results show no consistent speedup and do not explain the earlier 4,290 ms run.

### Keeping Helix jump history in the pane that moved

At `6008499` (tree `8f73f0ed`), a link jump uses the history of the pane that moves. A fresh split opens the destination without adding the other pane’s source document to its history. A syntax motion records one jump when a tree is available. Expanding a selection adds none.

The [jump history tests](../tests/parity/helix_jumps.py) use Ctrl-O and Tab to restore selections. Each case deletes the restored selection, checks the file, undoes the edit and checks both files. The initial isolated run passed 28 of 31 cases. The remaining three passed after corrections to the expected deletions for two repeated words and a reversed selection.

The final Mac development run matched all 31 histories, 340 styled screens and 62 saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. The build passed 964 sanitizer tests, including 200 jumps through repeated history compaction, and 53 process tests. A separate Vim link run matched 50 screens against the isolated terminal.

The wider development run passed all 56 groups against isolated Rust `80d78e10`. It included the 31 jump histories above and the following comparisons.

| Area | Screens | File checks per editor |
| --- | --- | --- |
| 12 link routes | 126 direct | 60 unchanged files |
| Syntax parent navigation | 409 direct | 110 saves |
| Structural queries | 217 direct | 68 saves |
| Helix panes | 1,024 direct | 172 saves |
| Helix views | 436 direct and 52 separate #548 checks | Two edit-target saves and four saves across two panes |

### Bounding plain Helix bracket jumps

At `cc34524` (tree `9fc7b46c`), `mm` in plain text can jump to a matching bracket up to 10,000 Unicode scalars away in either direction. At 10,001 scalars, K1 previously jumped while both Rust references stayed put. The limit counts Unicode values, so a combining accent counts separately from the letter it follows.

The limit applies to the jump. Commands such as `md「`, `mdm`, `mim` and `mam` still find the enclosing pair beyond that distance. On Mac, 12 [bracket histories](../tests/parity/helix_parents.py) matched 66 screens directly and verified 24 saves per editor, including undo, against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. All 26 focused sanitizer checks passed, including combining marks at 9,999, 10,000 and 10,001 scalars.

The frozen Apple Silicon archive at `cc34524` (terminal digest prefix `13f2ecce4920`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 terminal replays and 961 tests per runtime configuration. The process suite took 187.755 seconds, with 589 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks with a 1080 × 680 capture. The benchmark completed 100,000 redraws in 2,173 ms while a guest and other checks ran.

**Cross-builds at `cc34524`.** The Intel Mac terminal (`7c7f54dc7740`) and desktop (`bb6f1d1a1f87`) passed static checks and local signature verification. The Windows x64 builds passed static checks with one unused receiver warning in `wait-output`.

At `21b6a57`, the Windows branch marked the receiver unused and kept the same wait behavior. Static checks on the rebuilt Windows console (`1ddee564f4fb`) and desktop (`fd49d75f0142`) passed without warnings. Eighteen focused sanitizer tests passed on Mac.

The rebuilt Windows executables passed the standard console and desktop checks under Wine 8 in an offline guest. Seven input hashes matched on three checks. The runtime trials verified ten NeoTree and theme hashes, including forced exports after conflicts, plus 25 Git and Document Symbols export hashes. Both plugin test lists matched by name and count, with 17 Git tests and two Document Symbols tests.

Language tools, seven filetype cases and Lua checks passed. The 26-folder retention trial removed only folders 20, 21 and 24. The host verified the 1072 × 634 frame (`cf4d3567e36f`) and the picture (`81cc6e4d4829`), including a 160 × 168 test region. Native Windows execution remains unverified.

The frozen Mac terminal at `cc34524` (`13f2ecce4920`) also matched five foreground input cases against isolated Rust `80d78e10` and passed all five K1 terminal input tests on private pseudoterminals.

**Debian 12 at `cc34524`.** The four-CPU guest verified 1,775 input files. ELF checks, the self-check with a 128 MiB address-space limit, 22 keyboard cases and 960 tests per runtime configuration passed. Of 592 process tests, 585 passed and seven skipped in 403.846 seconds. The archive checksum matched (`c7e7b25e6daf`). The installed executable matched the built terminal byte for byte (`428e2f7fc137`), and each passed 63 replays.

Additional Linux checks used isolated Rust `80d78e10`.

| Area | Screen or input checks | Saved files |
| --- | --- | --- |
| Helix syntax limits | 42 paired screens | Six saves per editor and four K1-only Tab saves |
| Bracket jumps | Eight cases and 44 matching screens | 16 saves per editor |
| Helix macros | Eight macros, 57 direct screens and 19 K1 protection checks | 35 Rust and 29 K1 saves, including six independently checked histories |
| Document Symbols | 12 protected input histories | 13 K1 and four Rust saves |

**GTK desktop at `cc34524`.** In a separate Debian 12 guest with GTK 3.24.38 and Xvfb, the built and installed apps both passed [desktop tests](../tests/linux_desktop.py) covering live settings, private input, editing, undo, clipboard, resize, capture and quit. The host rechecked the archive (`fb282483a1d1`) and confirmed that both executable copies were identical (`1e6cc5c596a6`).

Verification covered a 1080 × 655 result capture (`4893f8e0035e`) and separate 1080 × 655 image captures from the built (`87fbb167b54e`) and installed (`4ed1cab6c1e5`) apps. In each, the 160 × 168 picture region passed checks for orientation, row seams, opaque corners and a transparent center. This run covered the guest’s virtual display.

### Checking indentation after Unicode edits

The test-only change at `ad0ce18` added 19 Rust source examples to the [indentation driver](../tests/parity/indent_commands.py). Each example used LF, CRLF and bare CR, with both the expected column and a deliberately wrong column. The frozen Mac terminal from `cc34524` (`13f2ecce4920`) matched 114 CLI reports, 276 decisions and expected errors across 15 language IDs, and 17 conditional cases against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

A [single-document test](../tests/indentation.k1) alternated `if café {` and `// 🦀` across 12 edits. The next line’s indentation alternated between eight and four columns. Twelve undos restored the original text and the four-column indent. Fourteen focused sanitizer checks and six filetype process tests passed.

### Toggling Markdown views in two panes

The test-only update at `48a234e` used the same frozen `cc34524` binary. Six [split-pane cases](../tests/parity/markdown_rich.py) alternate F6 and a colon command for frontmatter, tables, Mermaid, math, concealment and extended marks. Each checks the source fragments visible in both panes and confirms that changing the view leaves the document clean. Four more cases cover literal, nested and highlighted text, a light theme and undo.

The first run passed four of five groups. A new split starts on the first line and reveals the frontmatter. The driver now checks that initial view separately and moves to the last line with `G` before comparing the pane settings. All ten workflows matched 95 styled screens and two saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

### Restoring Markdown panes without reusing a link destination

The test-only change at `975099b` ran on the frozen `cc34524` Mac terminal (`13f2ecce4920`) against isolated Rust `80d78e10` and the published 0.17.0 terminal separately. Each comparison matched 12 [link navigation workflows](../tests/parity/link_routes.py) across 126 styled screens and verified 60 unchanged files per editor. Cases covered nested destinations, two source files, buffer reindexing, manual replacement, wrapping and an unsaved heading followed by undo.

The [session tests](../tests/parity/markdown_restore.py) exchanged layouts in both directions. Each comparison matched 30 terminal text and cursor screens and checked six cross-editor restores and 12 layouts. The cases included cropped images, diagrams and a new link after restart. Both panes and their cursor positions survived. The new link could not reuse the previous temporary destination.

### Stopping a Helix macro when its target is missing

At `77cad82` (tree `e2c6115d`), a failed search or a missing delimiter, character or syntax object stops the macro, its callers and remaining repeats. This keeps a later recorded delete from acting on the previous selection. A successful match under the caret still counts, even if the selection stays put. The next live key is independent.

The [Mac development comparison](../tests/parity/helix_macro_targets.py) recorded 17 macros against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison matched 115 screens directly and checked 44 K1 screens against the cursor, selection and styled document before playback. The tests verified the expected file bytes through undo for 72 Rust saves and 58 K1 saves. Fourteen edit histories differed. A strict five-case sample flagged four.

The first attempt to stop playback on every error failed the self-recursion test. After narrowing the check, all 21 focused tests and 960 sanitizer tests passed. They included two-caret edits and 24 nested trials with delayed clipboard replies.

### Preserving Helix delimiters when syntax is unavailable

On a 2,145,006-byte Rust file, `mdm` previously removed parentheses by falling back to plain character matching. At `9591d92` (tree `8930297d`), K1 leaves the selection and text intact when a syntax-aware command cannot resolve a pair. This covers `mdm`, `mrm`, `mim`, `mam` and `mm`. Naming a delimiter explicitly with `md(` still works, as does plain-text matching.

The [Mac development checks](../tests/parity/helix_limits.py) matched 32 styled screens for commands above the 2 MiB limit, five for an explicit delimiter and five for plain text against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each editor made six exact saves.

Separate K1-only Insert Tab checks covered a clean document and one with a pending edit. The caret stayed in place, typing continued and all four saves including undo matched the expected bytes. The build passed 30 focused checks and 958 sanitizer tests. The [long Markdown timing cases](#retrying-a-missing-syntax-tree-before-a-helix-selection) remain open.

The wider development comparison against isolated Rust `80d78e10` passed 48 groups covering Helix parent navigation (nine), structural edits (seven), embedded syntax (13) and bindings (19).

The launcher also split the [Helix clipboard driver](../tests/parity/helix_clipboard.py) into eight jobs. The driver accepts no case names, so it rejected all eight before testing. A separate intact run on the same candidate matched 315 screens and 135 ordered operations across 38 cases. Three client and owner combinations matched 15 terminal frames, four OSC 52 writes and two saves. These checks used an in-memory clipboard and private pseudoterminals.

### Showing the Document Symbols filter before results arrive

At `8aa9aa9` (tree `7b929a68`), the Document Symbols picker shows typed filter text while the server is still working. With the newer script alone, six queries remained invisible until the reply arrived. K1 now delivers queued input before direct filter edits and checks for cancellation or a change of target.

**Runtime source and editor builds.** The [importer](../tools/runtime.py) read 337 inputs from Git objects at [`ee5bda74`](https://github.com/codersauce/red/commit/ee5bda74f80426cba47ed888e749e0e5b62fd7ff). A disposable clone with an older checkout produced 338 expected outputs including the manifest and preserved an existing local edit. A missing revision was rejected before writing. Of 199 exported assets, the four changed files were the Git commit and controller modules, the Document Symbols script and its test.

The [source comparison](../tests/parity/runtime_source.py) matched all 199 K1 exports byte for byte. The isolated Rust `80d78e10` host and the published 0.17.0 terminal each ran the updated Lua files in temporary profiles. Both comparisons matched 13 plugin declarations after normalizing source paths, 40 plugin tests and 13 exact fixture results. The host reference stayed at `80d78e10`. These checks did not run a full `ee5bda74` editor build.

An intermediate comparison against the older embedded scripts matched 23 of 26 plugin author reports. All 149 runtime reports matched, but only 195 of 199 files matched. Separate checks of those scripts covered 12 protected input histories, 13 K1 saves and four Rust saves including undo.

The [filter comparison](../tests/parity/symbol_input.py) with the updated Symbols script matched ten styled screens per reference, covering pending and completed requests. It waited for the same spinner cell and checked the cursor and filter label. All 26 groups against the isolated editor passed, including seven symbol groups, three symbol input groups and 16 Lua picker groups.

The Mac development build passed 51 process tests. Before the final K1 burst-input test, 956 sanitizer tests passed. Nine focused checks afterward covered input order and Escape.

The frozen Apple Silicon archive at `8aa9aa9` (terminal digest prefix `a40d4677d06d`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 957 tests per runtime configuration. Of 591 process tests, 588 passed and three skipped in 195.551 seconds. The desktop build passed strict signature verification and the full hidden AppKit test with a 1080 × 680 capture.

The benchmark completed 100,000 redraws in 2,238 ms, with 87,736 bytes of peak scratch space and 3,641 bytes retained for the frame. A Debian guest and other validation work ran concurrently.

**Runtime comparisons on the frozen `8aa9aa9` archive.** With the embedded data in each Rust host, all four combinations of pipes and terminals matched 49 reports and 12 files apiece. The full export matched 149 reports and 195 of 199 files. The plugin author comparison matched 23 of 26 checks. The differences concerned Git and Document Symbols declaration lines and the number of Document Symbols tests.

With the separate `ee5bda74` scripts, the same K1 binary matched all 199 exported files, 13 plugin declarations, 40 tests and 13 fixture results against each host.

### Keeping Git Submit and Cancel tied to the original draft

At `0c5fb74` (tree `5774c42d`), K1 checks the original scratch buffer number and the plugin instance that opened it. Switching files or reusing the slot of a closed draft must leave other text alone. Earlier tests in disposable repositories showed that Submit could commit unrelated draft text after a file switch or `:bd!`.

The shipped Git `commit.lua` and `controller.lua` matched the two files at [`ee5bda74`](https://github.com/codersauce/red/commit/ee5bda74f80426cba47ed888e749e0e5b62fd7ff) byte for byte. The catalog now takes command locations from the shipped Lua files. Only the declaration of `GitCancelMessage` moved in the generated catalog, from line 19 to line 26.

The [draft tests](../tests/parity/git_message_owner.py) used isolated Rust `80d78e10` as the host and loaded the Git plugin from [PR #575](https://github.com/codersauce/red/pull/575) in a temporary profile. Eight cases matched 48 styled screens and checked the index, working files and commit history. The repositories had no remotes. This comparison covered the updated plugin only. A separate run passed 31 groups against the unmodified isolated terminal. Local checks passed 30 process tests and five sanitizer tests.

At 14:55:41 UTC, upstream main pointed to `ee5bda74`. The source review covered 16 files. The dependency checks through 14:55:56 UTC still could not resolve the required Vimlet and Wasmtime versions. The active [inventory](#current-editor-inventory) remained pinned to `80d78e10`.

The 15:55:46–15:56:15 UTC check found upstream main unchanged at `ee5bda74`. The configured registry still lacked Vimlet 0.2.2 for the follow-up comparison and Wasmtime 48.0.12 for the full locked build.

At 16:55:28 UTC, only #551 and #552 remained open among the 11 [tracked issues](#rust-red-bugs). Upstream main still pointed to `ee5bda74` at 16:55:46 UTC. Both registry limits remained at 16:56:11 UTC, so the comparison target stayed at `80d78e10`.

**Frozen Apple Silicon archive at `0c5fb74`.** The terminal (`23ee85434ff9`) passed its self-check, 22 keyboard cases, 63 replays and 956 tests per runtime configuration. The process suite took 179.744 seconds, with 583 passes and three skips. The signed desktop build passed the hidden AppKit test with a 1080 × 680 capture. The benchmark completed 100,000 moves in 2,302 ms with a guest active.

The test-only update at `656c95d` ran 34 focused checks on that same K1 executable. These checks used selected cases from #575. They did not run the complete upstream revision.

- The 116-byte PNG with an incomplete palette matched the expected SHA-256 prefix `4f80d45ce5c9`. Both a local file and a loopback response produced an unsupported-image notice. Keyboard editing and saving still worked.
- The [Markdown tests](../tests/markdown_test.py) used `x`, save and undo to verify flag characters separated by formatting. A header put document line 3 on screen row 4. The corrected test follows the displayed caret.
- The [docked panel test](../tests/panel_draft_test.py) hid and restored a 40-word question above and below the file at widths of 80, 55 and 96 columns. It checked all 40 words and focus, then returned to the file and verified an edit and undo.

### Keeping bracket colors hidden while filtering completions

At `e0b0fb8`, Vim and Helix keep matching bracket accents hidden while a completion filter is active, even after the last matching suggestion disappears. The [filter tests](../tests/parity/bracket_filter.py) check Backspace, dismissal, save and undo. Three cases turn automatic suggestions off.

The initial comparison matched 85 of 140 screens. The final 13 histories matched all 140 screens and 26 saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Two focused sanitizer tests passed. All 29 wider comparison groups against the isolated build passed, covering Matchit and 134 themes.

### Accepting a completion with an attached command

At `c8beb46` (tree `a775a563`), K1 sends a completion command only after the user accepts a current suggestion with Tab or Enter in Vim, or Enter in Helix. K1 publishes the edit first, then sends the command to the server that supplied the suggestion. Typing punctuation can insert text without sending a command. If a later reply changes the selected item, K1 keeps the original choice and skips the command. Undo restores local text.

The Mac development build ran 53 [command histories](../tests/parity/completion_commands.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. The local recorder captured requests without executing commands. Each comparison checked 445 screens, including 85 independent fallback screens, and 153 saves. K1 sent 22 commands. The driver checked 25 command differences separately. A strict four-case sample per reference flagged four command differences, one differing list of saves and three screens.

Five two-server cases per reference covered 43 screens and 15 saves. The second server received the edits and no commands.

The first wider run passed 26 of 27 groups. The `vim-exact` fixture requested item 1 and returned item 2. K1 withheld the import and the test timed out waiting for it. The [revised driver](../tests/parity/completion_resolve.py) keeps that case and adds a control and a matching-ID case. Each reference run covered 43 histories, 363 direct screen matches, 12 control screens, 124 saves, 84 matching requests and four extra K1 requests. In strict mode, `vim-exact` matched six of nine screens and differed on the first save.

In temporary projects, installed rust-analyzer matched six screens and four saves per editor, and clangd with `--sync` matched 28 screens per reference. The Mac checks included 954 sanitizer tests, two process tests covering 11 command cases, and 12 focused sanitizer checks including RPC. In-memory RPC clipboard checks matched 15 transfers and verified seven blocked writes.

The frozen Apple Silicon archive at `c8beb46` (terminal digest prefix `fb80231073d5`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 954 tests per runtime configuration. The process suite took 191.238 seconds, with 581 passes and three skips. The signed desktop build and hidden AppKit checks passed. The benchmark completed 100,000 moves in 2,054 ms with a virtual machine and tests running.

All 38 groups on the frozen Mac build passed against isolated Rust `80d78e10`, including deferred completion and attached commands, Helix completion, Vim multi-cursor input and snippets.

**Debian at `c8beb46`.** The four-CPU QEMU guest verified 1,769 files and used loopback networking. ELF checks, the self-check, 22 keyboard cases and 953 tests per runtime configuration passed. The 584 process tests took 405.686 seconds, with 577 passes and seven skips. The host rechecked the archive hash (`42ce87c82681`) and matching built and installed executable hashes (`944b2107f5ea`). Both terminals passed all 63 replays.

Two additional Linux comparisons ran against isolated Rust `80d78e10`.

- Ten completion command histories covered 83 screens, including 17 controls, and 29 saves per editor. The recorder captured four K1 commands and the driver checked five differences separately.
- Six deferred completion cases matched 51 screens directly and checked three with controls. They covered 17 saves and 14 matching requests. K1 sent no extra requests in these cases.

### Reading Mac keyboard input while standard input is redirected

At `db255ed` (tree `dc9bc211`), an interactive Mac editor can read keystrokes from the terminal connected to standard output, even when the output handle is write-only. K1 opens a separate reader and leaves the file or pipe on standard input untouched. It checks that the terminal is the same device and that the editor belongs to its foreground process group, including after resume.

K1 never searches standard error for a keyboard. The `keys` diagnostic and detached launch still require terminal input. Five [local test methods](../tests/terminal_input_test.py) passed three times each, including suspension, mismatched terminals, redirected output and a background process.

The Mac development build matched all five [foreground input cases](../tests/parity/foreground_input.py) against isolated Rust `80d78e10`, including saved bytes. Only one matched the published 0.17.0 terminal. In the other four, the release reported `Failed to initialize input reader`. Rust changed this behavior at `8ac6bdf6`.

The process run had 95 passes and one Linux-only helper skip. All 22 keyboard cases and 63 replays passed. The separate [session size comparison](../tests/parity/headless_size.py) retained the earlier no-size difference and passed both controls that supplied a size.

Both Intel Mac and Windows x64 builds at `db255ed` passed static checks. The Windows build reported two unused parameters. At `4bc21aa`, only the device parameter in `terminal/device.k1` was renamed. The Mac self-check, five local terminal tests, five foreground input comparisons and 22 keyboard cases passed after that change.

**Windows x64 at `db255ed`.** The frozen console (`dbd5583441a1`) and desktop (`6d759dd7e3a7`) ran under Wine 8 with Symbola in an offline Debian guest. All seven hashes matched on three checks. The standard smoke tests passed, including Helix shell filters. Additional tests covered ten runtime export checks, seven filename associations, Lua choices and cleanup across 26 folders.

The host verified the 1072 × 634 frame (`f9e9662f9e16`) and the 160 × 168 picture (`77e5f167fcae`), including corner colors, seams, orientation and the transparent center. Native Windows execution remains unverified. The foreground terminal fallback applies only to macOS.

### Retrying a missing syntax tree before a Helix selection

At `68dfc52` (tree `76316fcb`), an explicit [structural command](../services/syntax-structure.k1) can retry parsing the current revision if highlighting left no usable tree. For documents up to 2 MiB, this attempt has a 1.5-second budget. If a required selection query remains incomplete, K1 leaves every caret’s range unchanged.

In Helix Insert mode, when no completion or snippet is active, Tab after code follows the surrounding document’s grammar. `Alt-e` can follow the embedded language. Inside a JavaScript identifier in a Markdown fence, `Alt-e` stops after the identifier and Tab moves to the closing fence. The editor also shows the line number of the empty final row while inserting there.

A Mac test with a cached missing tree reproduced the one-letter deletion observed at `73dd1fd`. An older Mac development build also reproduced it on a 480,032-byte Markdown file. These trials establish a possible explanation for the earlier Debian observation. Its cause remains unconfirmed.

An intermediate build passed 43 groups against isolated Rust `80d78e10` before the Tab changes. Nine of 24 early Tab histories differed. A later run passed eight of nine groups, missing only the line 4 label after a second Tab at the end of the file.

The Mac development candidate (`5a9278966408`) matched all 343 styled screens and 86 saves per editor in 43 new [navigation histories](../tests/parity/helix_parents.py) against each reference. All 29 groups against the published 0.17.0 terminal passed, including 62 injection cases and 34 Helix structure cases. The build passed 950 sanitizer checks and 64 process tests.

The wider isolated comparison passed 54 of 56 groups. Two undo frames differed in the separate set of 132 line-opening histories. Five ordinary CRLF repeats passed. Delaying the first undo read by 180 ms reproduced both frames, one in the Rust CRLF control and one in the K1 TSX case. The [driver](../tests/parity/helix_open_lines.py) now waits for the modified marker. The forced trial and all 27 line-opening groups passed, with 649 direct screens, 32 separate checks and 276 saves per editor.

The frozen Apple Silicon archive at `68dfc52` (terminal digest prefix `843813176d2b`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 950 tests per runtime configuration. The process suite took 169.063 seconds, with 574 passes and three skips. The desktop build passed strict signature verification and the full hidden AppKit smoke test with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,334 ms while a Debian build and some development tests ran.

**First Debian run at `68dfc52`.** The ordinary suite passed 948 of 949 tests. After an edit, `tests/markdown.k1:297` expected one alert and found none.

In a separate Mac development diagnostic, a fresh parser with a 1 µs budget initially found no alerts in all 36 trials. Each trial found one after the pending work finished. With budgets of 10,000 and 1,000,000 µs, all 36 trials per budget found the alert immediately. At `34361fc`, only the test changed to wait for an already pending job. Fifteen sanitizer checks passed. The cause of the Debian failure remains open.

The original Debian terminal at `68dfc52` (`e214f80cb15b`) passed all 949 optimized and 949 sanitizer tests, its self-check and 22 keyboard cases. Of 577 process tests, 575 passed and two skipped in 389.754 seconds. The verified package (`8e641569e1ec`) contained a byte-identical executable. Both the built and installed terminals passed all 63 replays. The overall guest run failed because of the ordinary suite result above.

Against isolated Rust `80d78e10`, eight embedded syntax cases matched 56 screens and 16 saves. Sixteen link cases covered 92 screens, including two separate K1 checks, and 24 saves per editor.

With only `tests/markdown.k1` from `34361fc` changed, the same executable passed six focused checks and all 949 ordinary tests. The 13 short Helix navigation histories matched 105 screens and 26 saves per editor.

**Long Markdown comparison still open at `68dfc52`.** The separate Debian guest command failed. In all three expansion traces on a 480,032-byte document, both editors saved 480,031 bytes. Only the `e` in `hello` was removed. Undo restored the original bytes in both editors.

Both editors allowed 1.5 seconds for structural parsing. All three Rust captures and two K1 captures reported that parsing exceeded its time budget. The remaining K1 capture showed a blank notice. Further traces timed out while collecting K1 selection shrinking and the Rust Tab result. K1 reported a timeout on Tab and inserted `X` at the original caret. The ordinary test recovery above does not resolve these long-document cases.

### Requiring a complete result from check-indent

At `b07016e`, `language check-indent` allows one second each for parsing and querying on its own parser state. A source can contain up to 2 MiB. An incomplete parse or query produces an error. A completed query with no applicable rule can retain the existing indentation. Interactive editor limits stayed unchanged.

A [forced interruption](../tests/indentation.k1) with a 1 µs budget produced an error. Retrying the same fixture with the command’s normal budget returned eight columns. K1-only checks covered 48, 116,048 and 464,048 bytes three times per expectation. The boundary checks ran twice each at 2,097,152 bytes and one byte over. These trials leave the cause of the earlier Debian sanitizer failure open.

On Mac, six focused sanitizer tests and 19 process tests passed. Against each of isolated Rust `80d78e10` and the published 0.17.0 terminal, the [indentation driver](../tests/parity/indent_commands.py) matched 114 validation reports, 162 decisions and expected errors across 15 language IDs, and 17 conditional cases.

### Following multiline Markdown links

At `77741e0` (tree `3b7cb7f1`), `gx` and link concealment use the same parsed positions for labels and destinations. K1 validates positive 64-bit line and column numbers and checks range order before limiting a jump to the file. Links that share a definition also share one stored destination per document revision.

An early trial found nine navigation differences in 71 visits. The expanded comparison passed against isolated Rust `80d78e10`. The first published 0.17.0 comparison passed 21 of 22 groups. One frame showed the original position before `20l` finished. Split checks also captured an unfinished Ctrl-W command and a missing pane. The driver now waits for the source position and pane changes.

On the unchanged Mac development binary (`7e63855478b1`), all 22 groups passed against each reference. The [128 link histories](../tests/parity/link_targets.py) included 56 with concealment. They matched 687 screens directly and checked four against the source view. Each editor made 174 saves. In the strict two-table sample, ten of 14 screens and all four saves matched directly.

The [split routing checks](../tests/parity/links.py) matched 50 screens per reference. Separate panel checks covered two Lua records and four screens, plus three RPC replies, one event and six screens. The build passed 945 sanitizer checks and 74 process tests.

**Cost of sharing a destination.** Eleven alternating pairs of optimized helpers timed only `collect-links` after parsing. Each document contained one 16,384-byte destination definition and the stated number of references. The storage columns show bytes reserved by the Markdown index, including its initial reservation. The time columns show median nanoseconds per collection and the median saving within pairs.

| References | Source bytes | Initial bytes | Final bytes before sharing | Final bytes with sharing | Time before | Time with sharing | Paired saving |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 16,404 | 4,096 | 36,946 | 24,545 | 58,583 | 60,708 | −1,458 |
| 64 | 17,223 | 4,096 | 1,076,449 | 25,249 | 327,708 | 55,125 | 273,208 |
| 512 | 23,047 | 47,248 | 8,510,257 | 100,657 | 2,958,125 | 84,458 | 2,873,292 |

The single-reference case took slightly longer with sharing. The test used a fixture parse budget while a guest and other comparisons ran. It excluded parsing time, drawing, scratch storage and process memory.

### Preserving a literal carriage return in a linewise copy

At `7f54d2d` (tree `a1e23041`), K1 distinguishes a copied line ending in CRLF from one ending in a literal CR where the register supplies the LF. In the latter case, pasting below an unterminated line keeps the CR. Only those register records include `k1_literal_cr` in [session snapshots](../sessions/navigation.k1). The named-register test passed after enabling `vim_register_prefix` explicitly.

The [linewise tests](../tests/parity/trailing_cr.py) ran 21 histories with in-memory clients against each reference. Each editor made 23 clipboard writes and 42 saves, including undo. Independent expectations covered four payloads and 14 saves against isolated Rust `80d78e10`, and four payloads and nine saves against the published 0.17.0 terminal. Both reference editors opened a copy of a K1 snapshot and restored the initial bytes on undo. Only the release matched K1’s paste bytes in that restore case.

K1 also recognizes a tab inside an unchecked Markdown task marker. The [Markdown action tests](../tests/parity/markdown_actions.py) bind F6 to each spelling of the code block copy action. A refused action displays a neutral notice and still stops macro playback. The Mac development build passed `make check`, 942 sanitizer tests and 18 Markdown process tests.

Before the final change to read back the register’s own stored text, separate Mac development reruns matched 379 screens and 112 saves across 56 Markdown histories per reference. Earlier checks found seven notice color differences and an unbound code block copy action. A driver also treated the word `works` as a match for the temporary directory `work`. At `e2909e0`, it masks only the generated directory in a confirmed save notice.

The wider isolated comparison passed 91 of 96 groups. One task case and four layout groups differed. The task passed six unchanged repeats. At `cd350bd`, the drivers began waiting for the requested size, completed movements and a fresh header before comparing layouts.

In a separate [linewise block paste](../tests/parity/vim_block_lines.py) case, the driver read the previous file bytes after undo. Eight retries passed. With a 200 ms delay, the diagnostic saw stale bytes twice before the wait change and the correct bytes twice afterward. A later capture still showed Visual Block mode too early. The `e2909e0` driver waits for a mode or position change and fresh bytes for each write. All 36 block histories passed, with 312 direct screens, 14 separate screen checks, 68 matching saves and four independent byte checks. The original causes remain open.

Two other runs on the earlier Mac development binary passed 55 of 58 clipboard and Visual groups and 55 of 56 layout groups. The first included the stale short paste and two Visual restoration misses. In the second, one Markdown math jump after `gg` showed `6:1` and `1:1` across the two editors. The remaining 130 of 131 screens matched. Eight individual Visual traces matched on repeat. The causes remain unconfirmed.

The test-only change at `84618b3` waits for the expected [Visual mode and saved edit](../tests/parity/visual_restore.py) and for [Markdown jumps](../tests/parity/markdown_blocks.py) to reach the first line. The keys, independent controls and full cell and byte comparisons stayed unchanged. The earlier executable passed all 19 focused groups, including 16 Visual restoration groups and three covering the affected Markdown jumps.

The frozen Apple Silicon archive at `7f54d2d` (terminal digest prefix `10df11f2129c`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 942 tests per runtime configuration. The process suite took 174.472 seconds, with 571 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks. The benchmark completed 100,000 moves in 2,740 ms while a Debian QEMU guest and other tests were active.

**Frozen comparisons against isolated Rust `80d78e10`.** The first clipboard and Visual run at `7f54d2d` passed 49 of 58 groups. Eight Visual paste groups and one mapped edit group differed. Three undo checks saw the previous saved bytes. A separate Markdown run passed 88 of 96 groups, with differences in four table groups, three rich text groups and one block group. Host load was high. The causes remain unconfirmed.

At `b9ec793`, the [test driver](../tests/parity/terminal_views.py) sends each original input batch intact and reads a minimum number of frames before checking the result. Background redraws can add frames, so the driver still checks the cursor, mode, styles and file bytes. Changed Visual pastes also require fresh bytes after undo.

The same Mac terminal (`10df11f2129c`) passed six pilot groups and then all 58 clipboard and Visual groups with separately staged, byte-identical copies of the revised test scripts.

The frozen Markdown retry on the same Mac terminal with only the `b9ec793` comparison scripts passed 93 of 96 groups. Four frames differed across three block cases, after Escape in `math-down`, after `gg` and `G` in `trailing`, and after `gg` in `clip-before`. In separate traces on the same executables, the first two cases matched four times each and the third matched once. Some frames after `gg` still showed `6:1` in Rust and `2:36` in K1 before later reads showed row 1. The cause remains unconfirmed.

The test-only change at `1cf426c` waits for the first or last source row on jumps and for Normal mode after Escape. The [Markdown block driver](../tests/parity/markdown_blocks.py) still checks the exact column, styles and file bytes. The same frozen `7f54d2d` terminal passed all 15 focused groups across 85 histories against isolated Rust `80d78e10`.

The full Markdown rerun on that terminal (`10df11f2129c`) passed **96 of 96 groups** against the isolated reference. It kept the same 546 histories across nine suites. Only the Markdown block script from `1cf426c` replaced a file in the `b9ec793` test drivers.

**Debian 12 x86-64 at `7f54d2d`.** The QEMU guest verified 1,761 source inputs and passed 22 keyboard cases and 941 tests per runtime configuration. The process suite took 430.923 seconds, with 572 passes and two skips. The verified package (`1f674c852e96`) contained the same executable as the local build (`169d28f459a2`). Both passed their self-checks and all 63 terminal replays.

Against isolated Rust `80d78e10`, nine Markdown cases matched 56 screens and 18 saves. The 21 linewise register cases used in-memory clients and checked 23 clipboard writes and 42 saves per editor, with separate expectations for four payloads and 14 saves. Both editors opened K1 snapshots. The paste bytes differed as expected, and undo restored the original file in each editor.

### Highlighting and selecting code inside Markdown and HTML

At `73dd1fd` (tree `c2545584`), [injection rules](../services/syntax-injections.k1) can name a language directly or read it from the document. A fixed name takes precedence. A document can select a bundled parser or an alias for one. Text inside a code fence cannot load a native library.

Each document can retain 32 nested parsers across three levels and up to 4 MiB of query data. A paint pass allows 64 KiB of embedded code and shares a limit of 256 nested parses. Helix can expand a selection across combined regions. The [comparison](../tests/parity/query_injections.py) checks the visible selection across two script tags before deleting the selected text.

The initial Mac run matched 12 of 84 styled screens and all 28 saves. Screen matches rose to 60 and then 84. A later case needed inherited colors when the outer highlighting file was empty. A subsequent guard reduced an inline expansion to one letter instead of the phrase. Both references reproduced the discrepancy, and the release run passed 16 of 17 groups.

An earlier wider development run passed 94 of 96 groups against isolated Rust `80d78e10`. The two misses were the inline expansion above and a separate Escape capture in the `plain-crlf` case.

The final Mac development candidate (`e2fbd9ececc7`) matched all 400 styled screens and 124 saves in 62 histories against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. It passed `make check`, 941 sanitizer tests and 140 process tests.

The development run passed all 20 groups against the published 0.17.0 terminal, including 34 Helix structure cases without a native grammar. The wider development comparison against isolated Rust `80d78e10` passed all 99 groups, including 19 Markdown table groups, before the test change at `466f66e`.

**Table alignment after Escape.** Ten unchanged traces of `plain-crlf` passed. Insert mode shows the header’s original spacing. Normal mode aligns the columns. A 220 ms pause in the terminal reader reproduced the stale Insert row in four of four trials. The cause of the original capture difference remains unconfirmed.

At `466f66e`, the [table driver](../tests/parity/markdown_tables.py) waits for the mode change before comparing the full styled grid. The first attempt expected `NORMAL` even in narrow windows. Waiting for the `INS` and `NOR` prefixes passed all four delayed trials on the unchanged earlier development build. Eight focused cases matched 80 screens directly and checked one edit separately.

At `de1bb13`, the [per-key comparison](../tests/parity/structure_state.py) matched 916 states across 192 histories against isolated Rust `80d78e10`. This included 334 states in 94 new language histories. Five cases with custom bindings or queries used only the live comparison.

**Cost of finding the selected code.** The optimized helper expanded a selection to `value` inside the final JavaScript fence. The document and syntax tree were already available. Each trial made 24 warm calls. Eleven alternating pairs compared scanning the entire document with looking up the selected range. Combined rules still examine sibling regions.

| Preceding paragraphs | Document bytes | Whole scan, median | Selected range, median | Median saving within pairs |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 30 | 0.093708 ms | 0.090458 ms | 0.005708 ms |
| 512 | 22,960 | 9.996500 ms | 0.075500 ms | 9.923542 ms |
| 4,096 | 187,336 | 86.375583 ms | 0.071833 ms | 86.304667 ms |

The fixture used extended deadlines while a guest and other checks ran. The measurements exclude drawing, typing and process memory.

The frozen Apple Silicon archive at `73dd1fd` (terminal digest prefix `62530eb2e17b`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 941 tests per runtime configuration. The process suite took 167.907 seconds, with 567 passes and three skips. Strict signature verification and hidden AppKit checks passed. The editor benchmark completed 100,000 moves and redraws in 2,017 ms with a Debian guest and other comparisons active.

**First Debian run at `73dd1fd`.** The guest verified 1,759 inputs. The terminal (`79368556091a`) passed its self-check, 22 keyboard cases and 940 tests each in ordinary and optimized builds. The process suite took 693.852 seconds, with 559 passes, two skips and nine timeouts. The sanitizer suite passed 939 of 940 tests. The nested Blood match expected 8 and received 0.

The installed executable from package `6ad8a4e6bff9` matched the original, and both passed 63 replays. Against isolated Rust `80d78e10` on Linux, nine Vim object histories matched all 39 screens and 18 saves. A separate query comparison stopped at `helix-inline-1`. The edit left `**hllo world**` instead of deleting the entire `**hello world**` phrase. Undo restored the original bytes. The causes of the sanitizer and selection failures remain open.

**Focused Debian repeats at `73dd1fd`.** In a fresh guest, the original query suite on the same binary (`79368556091a`) matched 79 styled screens and 24 saves across 12 histories. Four earlier attempts to add logging depended on a newer driver helper and stopped before running any trials.

The nine process tests that had timed out kept their original deadlines. Three rounds passed nine, nine and eight cases respectively. One session restore still showed `Loading neotree…` while waiting for the saved plugin tree.

The same Debian executable then ran all 570 original process tests with unchanged deadlines. In 429.972 seconds, 568 passed and two skipped. The overall guest command still returned failure because it included the unsuccessful diagnostic attempts and the earlier focused timeout. This process rerun did not establish a full sanitizer pass.

In a fresh Debian guest, five further traces on `79368556091a` showed the position changing from `3:6` to `3:17` before `d` in both editors. Each trace matched six screens and two saves per editor. Five repeats of the original saved-tree check passed. A [later Mac reproduction](#retrying-a-missing-syntax-tree-before-a-helix-selection) tested a missing tree. The earlier causes remain unconfirmed.

### Checking inherited rules with a replacement grammar

At `57f1d90` (tree `e24f71ea`), K1 checks inherited queries against the replacement parser. Omitting a rule file keeps the inherited patterns. Providing an empty file disables them. The distinction applies to highlighting, indentation and structural edits.

The [test fixture](../tests/parity/native_fixture.py) verified the same local Neovim C grammar used at [`24be121`](#selecting-helix-functions-with-the-documents-own-language-rules) (SHA-256 prefix `1f574de9e277`) before approving a copy in each temporary profile. An incorrect digest stopped the test. Only the C cases used the parser for its own language. Registering it under other language IDs checked query compatibility and fallback behavior.

The earlier [configuration comparison](../tests/parity/native_queries.py) matched 28 of 64 reports. The Mac development candidate (`43238f345f60`) matched all 65 reports, including 36 expected rejections, against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each reference run covered 20 Vim histories with 100 styled screens and 40 saves per editor, and 38 Helix histories with 243 screens and 76 saves per editor.

If validation fails on first use, K1 withdraws the affected filetype rules until a successful reload. Tests repeated the settings change 32 times. In one case, `dak` previously deleted a comment even with an explicitly empty rule file. The driver now waits for the saved path and the line and byte counts because a warning can clip the word “written.”

Each reference also matched 114 [indentation reports](../tests/parity/indent_commands.py), 162 decisions and expected errors across 15 language IDs and 17 rules, 114 configuration checks and 456 filetype reports. The Mac build passed `make check`, 937 sanitizer tests and 139 process tests. Import checks covered 199 runtime assets and 20 highlighting queries.

At `a1bc31e`, the [Vim text object tests](../tests/parity/vim_language_objects.py) added 94 selection, jump and swap histories across 17 bundled syntax IDs. One initial expectation changed. The HTML query selects only a whole comment, so `dik` leaves the file unchanged. The `57f1d90` Mac development build matched 422 styled screens and 188 saves per editor, including undo, against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

The wider Mac development run passed all 90 groups against isolated Rust `80d78e10`, including 973 source screens and separate checks for query predicates, Markdown and restored styles.

The Intel Mac and Windows x64 builds at `57f1d90` passed static checks. In an offline Wine 8 guest, seven checksums matched. Input and output, console commands, recovery, seven filetype cases, Lua rules, cleanup across 26 folders and runtime tools passed. The Mac host verified the 1072 × 634 frame and 160 × 168 picture, including corner colors, seams, orientation and transparency. Native Windows execution remains unverified.

The frozen Apple Silicon archive at `57f1d90` (terminal digest prefix `922e58dd98b1`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 937 tests per runtime configuration. The process suite took 166.868 seconds, with 566 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks. The benchmark completed 100,000 moves and redraws in 2,090 ms while other comparisons ran.

**Debian 12 at `57f1d90`.** The four-CPU guest used loopback networking and verified 1,755 source files. The terminal (`aeaa7f85b2a4`) passed its self-check, 22 keyboard cases and 936 tests per runtime configuration. Of 569 process tests, 567 passed and two skipped in 377.602 seconds. The package (`b09bbb2fb33e`) and installed executable passed verification. Both built and installed terminals passed all 63 replays.

The run stopped during additional comparisons. Ten Helix histories matched 59 of 63 screens and all 20 saves per editor. The Vim cases matched all 20 screens and ten saves. The guest also passed 15 highlight checks, 114 indentation reports, 162 indentation decisions and expected errors, and 17 conditional cases.

In a fresh Debian guest, the same executable repeated the four affected Helix cases twice. All eight first motions in Rust files still showed the earlier position at 130 ms. The expected positions appeared after 136.5–191.8 ms and matched once settled. A repeat with the original driver matched 58 of 63 screens. The initial cause remains open.

**Helix comparison retry at `57f1d90`.** A fresh four-CPU guest used the original Linux terminal (`aeaa7f85b2a4`) with only the [test driver](../tests/parity/helix_structure.py) from `c0df3c6`. The driver waits for a changed position on movements and allows stationary controls to stay put. It still compares the complete styled screen.

The four affected cases passed three repeats, each with 26 matching screens and eight saves per editor. The full set of 34 cases without a native parser then matched 217 screens and 68 saves per editor. With the same driver and the approved local C grammar, the unchanged Mac development build matched 243 screens and 76 saves across 38 histories against each Rust reference.

### Selecting Helix functions with the document’s own language rules

Before `24be121` (tree `c5516b8d`), `]f` could leave the selection on a slash in a C header comment. A custom Vim text object query could cause the same problem in Rust. Conversely, a user language borrowing the Rust parser and a JSONC file could inherit Rust and JSON movements respectively. All three initial regression tests failed.

K1 now loads the Helix structural query on first use, choosing it by the document’s language ID and compiling it with the active parser. Vim overrides remain separate. If compilation fails, K1 remembers the failure for that parser’s lifetime and leaves the caret in place.

The [Mac development comparison](../tests/parity/helix_structure.py) covered 34 built-in, alias and error cases. Ten deliberately used incompatible parsers. Nine IDs for eight languages, including two spellings of C#, used the Rust parser. The tenth paired the Rust ID with the JSON parser.

Four additional cases used an explicitly approved local Neovim C grammar (`c.so`, SHA-256 prefix `1f574de9e277`) in fresh temporary profiles. K1’s separate JSON reload test used its own explicitly approved local fixture.

Each comparison against isolated Rust `80d78e10` and the published 0.17.0 terminal matched 243 styled screens and 76 saves per editor. The isolated build also matched 582 Vim structural key states. The Mac build passed 936 sanitizer tests and 112 process tests after the JSON reload test’s expected wording was corrected.

The wider Mac development comparison passed 44 of 45 groups against isolated Rust `80d78e10`. In the unbound F12 case, a capture after the next `l` showed Rust at `1:1` and K1 at `1:2`. Six unchanged repeats matched all 11 screens each. The test-only change at `e3b723c` makes the [Helix view driver](../tests/parity/helix_views.py) wait for column 2 before checking the notice. All nine Helix view groups passed on the same development executable. The initial discrepancy remains unexplained.

The frozen Apple Silicon archive at `24be121` (terminal digest prefix `06bac8787d7f`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 936 tests per runtime configuration. Of 565 process tests, 562 passed and three skipped in 162.796 seconds. Strict signature verification and the hidden AppKit test passed with a 1080 × 680 capture. The benchmark completed 100,000 redraws in 2,109 ms during a Debian build and other checks.

### Verifying the Debian terminal at f91258e

The Debian 12 x86-64 QEMU guest used four virtual CPUs and loopback networking. It verified 1,748 inputs. The build, self-checks, 22 keyboard cases and 931 tests in each of the ordinary, optimized and sanitized runs passed. The process suite took 365.144 seconds, with 562 passes and two skips. Zsh was unavailable and the Trash restore check applies only to macOS.

The host verified the archive (`a47ff321edd5`) and confirmed the built and installed executables matched (`76951bdecd8b`). Each passed 63 terminal replays.

Against isolated Rust `80d78e10` on Linux, eight [deferred completion histories](../tests/parity/completion_resolve.py) matched 62 screens directly, checked six separately and verified 22 saves per editor. Seventeen requests matched and K1 sent four extra requests. All 120 [utility reports](../tests/parity/utility_arguments.py) matched. The [runtime comparison](../tests/parity/runtime_files.py) used `--layers-only`. Each of the four stream combinations matched 49 reports and 12 files.

### Checking startup reports with pipes and terminals

At `5240a5c`, K1 chooses colors separately for standard output and standard error. The [startup tests](../tests/parity/startup_profiles.py) checked 21 cases in four combinations of pipes and terminals. The self-check ran with a 1 MiB stack and reported the status of all 13 bundled plugins.

The first driver matched 39 of 76 reports. It then compared structured TOML values when theme resolution failed after printing partial settings and when print and check options overlapped. Adding two destination error cases brought the baseline to 45 of 84. The final Mac development build matched all 84 reports and file checks against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

The sequence editor helper also ran against ordinary and missing targets. A separate K1-only test reordered two commits in a local repository and left the working tree clean.

The build passed 930 sanitizer checks. The initial process suite had 80 passes and one skip. The final CLI subset had 36 passes and one skip. Further checks against isolated Rust covered the following areas.

| Area | Coverage |
| --- | --- |
| CLI | 125 help routes, 101 key argument lists and 108 stream and environment checks |
| Launch | 82 direct comparisons and four separate shell checks |
| Settings | Three sets of 370, 134 and 628 checks |
| Language commands | 144 argument lists and 277 reports, 212 tool argument lists and 424 reports, plus 59 configuration and standard-input cases |

### Checking clipboard and update arguments before acting

At `090ea4b`, K1 validates utility switches before starting a clipboard write or update check. The [argument comparison](../tests/parity/utility_arguments.py) exercised only invalid requests and help through pipes and pseudoterminals. It disabled clipboard access, checked that neither output stream contained a copy request and verified that the temporary profiles stayed empty.

The initial Mac development run matched 18 of 120 reports. After the change, all 120 matched each of isolated Rust `80d78e10` and the published 0.17.0 terminal. A separate clipboard suite matched 148 reports per reference, including 12 isolated OSC 52 writes.

The process run had 78 passes and one skip. A separate `--` separator check passed. Additional comparisons against isolated Rust matched 125 help routes, 101 key argument lists, 108 stream and environment checks and 748 plugin management reports.

**Separate signed update trial.** A K1 build from `090ea4b` used Minisign 2.0.1 and local test keys. The trial stopped partway through the version mismatch case when `/usr/bin/bsdtar` timed out.

**Separate syntax comparison at `d519c08`.** The frozen Mac terminal (`b45135b91098`) passed 72 of 73 groups against isolated Rust `80d78e10`. The [syntax views](../tests/parity/syntax_views.py) matched 972 of 973 screens. After `G` in the Blood case with the Nord theme, one capture showed Rust at `4:1` and K1 at `9:1`. Six unchanged retries matched all nine screens each. The original cause remains open.

The structural editing checks matched 591 screens and 206 saves in 103 histories. The 92 Matchit histories matched 563 screens and 184 saves. Text object predicates covered 18 direct cases and nine controls, with 108 screens and 54 file comparisons. The 18 highlight predicate cases matched 90 screens.

**Syntax rerun on the unchanged `d519c08` executable.** The first draft of the jump wait counted a trailing newline as another Vim line. After correcting that count, 127 focused screens matched. A wider run passed 22 of 23 groups. One `large.rs` capture after Escape still showed K1 in Insert mode. A separate style difference after `G` remains unexplained.

At `e3b723c`, the driver waits for the destination row after a jump and for Normal mode after Escape. The same 113 cases ran in 19 groups with the final waits. All 19 groups and 973 screens matched isolated Rust `80d78e10`.

### Validating plugin options before changing an installation

An earlier K1 build removed a disposable plugin and its test data when `--purge` appeared twice. Both Rust references rejected the command. At `6c93894` (tree `0778b28e`), K1 rejects that request with status 2 and leaves the installed record and data intact.

The [installation test](../tests/package_test.py) checked eight malformed requests. It also verified that `plugin update -- --all` treats `--all` as a literal plugin ID. A final valid purge removed the intended installation and data while keeping the source manifest.

The first plain-output comparison matched 24 of 224 reports against isolated Rust `80d78e10`. The final Mac development build matched all 748 [offline reports](../tests/parity/package_arguments.py) per reference against that terminal and the published 0.17.0 release. The driver ran 374 argument lists through both pipes and pseudoterminals. It compared exit status and both output streams, accounting for the executable name, profile location and grammar trust wording.

Each reference also matched ten plugin command results, nine tool approval transcripts and eight native grammar records. Additional comparisons against the isolated terminal covered 125 help routes, 101 key argument lists, 108 stream and color checks, 144 language argument lists with 277 reports, 212 tool argument lists with 424 reports, 59 configuration and standard-input cases, and 439 plugin author checks.

The Mac build passed 930 sanitizer tests. Of 111 focused process tests, 110 passed and one Linux-only test skipped.

**Reading package output on Mac.** A separate diagnostic used the `090ea4b` helper to extract the 27,765,224-byte `d519c08` executable from a gzip-compressed tar archive. A direct Python capture took 593 ms. The K1 helper reached its 30-second deadline after reading 8,851,456 bytes and waiting 8,150 times without checking pipe readiness.

At `bf68ba2`, the [POSIX reader](../services/child.k1) waits for data on either standard output or standard error. The deadline, byte limit and Windows behavior stayed unchanged. Four repeats of the same extraction took 643, 472, 473 and 464 ms. All four extracted executables matched the expected digest (`b45135b91098`).

The Mac build passed `make check` and nine [focused sanitizer checks](../tests/package-output.k1), including 1 MiB on each pipe, one byte over the limit and a late error. The process suite had 91 passes and one skip. Against isolated Rust `80d78e10`, the checks covered ten plugin commands, nine tool approvals, eight native grammar records, 62 tool choice reports and the local package manager.

**Signed update retry.** At `bf68ba2`, the original trial passed extraction and rejected the wrong version. It then stopped while compiling a deliberately damaged `red-light.json` because the compiler reads that theme. At `56c2af2`, only the [update test](../tests/parity/update.py) changed. Damaging `andromeda.json` in the disposable source allowed the candidate to compile so its runtime self-check could reject the theme.

The full 0.1.0 to 0.1.1 trial passed with fresh builds in temporary homes, a test key, Minisign 2.0.1 and a local curl fixture. All 12 rejection cases preserved the existing executable. The trial checked deferral during a detached session, both notification and automatic modes, and retention of an unsaved draft until an explicit write. The installed test bytes, version and self-check matched expectations. The trial ran offline with test keys only and left the user installation untouched.

### Listing and exporting runtime files

At `18d4ea6` (tree `fd091974`), K1 formats output and error messages independently according to which stream goes to a terminal. It checks the planned module exports before writing. Three conflict cases in temporary directories left the original contents unchanged.

The [runtime file comparisons](../tests/parity/runtime_files.py) checked `--runtime-files`, asset precedence, exported bytes, exit status and both output streams. The first pipe test matched ten of 11 reports before an existing-module error message was corrected. The expanded set included 38 invalid argument cases.

| Terminal streams | Matching reports before terminal colors | Final matches per reference |
| --- | ---: | ---: |
| Neither, both piped | 49 of 49 | 49 reports and 12 files |
| Standard output only | 40 of 49 | 49 reports and 12 files |
| Standard error only | 9 of 49 | 49 reports and 12 files |
| Both | 0 of 49 | 49 reports and 12 files |

The Mac development build ran separately against isolated Rust `80d78e10` and the published 0.17.0 terminal. The full pipe comparison matched 149 reports and all 199 files byte for byte per reference. The [runtime checker](../tools/runtime.py) verified 199 assets. The build passed `make check` and 930 sanitizer tests. Of 156 focused process tests, 155 passed and one Linux-only test skipped.

The Windows x64 and Intel Mac builds at `18d4ea6` passed static checks.

**Windows x64 under Wine 8.** The offline guest had Symbola installed and no external network interface. All seven payload hashes matched twice. Console commands, Helix pipes, recovery, desktop input, file operations, plugin workers, tools, callbacks and cleanup passed. The host verified the 1072 × 634 frame (`4916039f448d`) and the exported picture (`066f6316ab99`), including corner colors, row seams, orientation and the transparent center.

Ten additional CLI calls covered two `--runtime-files` listings, ordinary and forced exports, the legacy `neotree.hk` alias for the Lua entry point, `red.json`, module and theme conflicts, and two invalid names. A rejected ordinary export preserved the competing bytes. SHA-256 checks covered the NeoTree entry point, eight modules and one theme before and after the forced export. Native Windows execution remains unverified.

### Applying a completion and its import together

At `decd8f5` (tree `052bcefa`), Vim and Helix keep the selected completion while the language server supplies its import edits. K1 checks the server, document, range and caret before applying the result as a single edit. If an import needs another lookup, K1 retries once while preserving the typed prefix. A pending lookup expires after 20 seconds.

The first [deferred completion comparison](../tests/parity/completion_resolve.py) at `466d04c` passed three of nine histories. A later candidate passed 31 of 33. Two requests lacked an explicit null field. Both references matched all 33 after the correction. An existing echo case then exposed a separate need to treat `textEdit: null` as an absent edit.

The expanded run captured one preview early. After waiting for the document and popup, all 42 histories passed against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison covered 357 direct screen matches, nine independent screen checks and 121 saves per editor. Of the requests, 81 matched and K1 sent four more to retry imports. Tests with two local servers also checked a matching request ID from the wrong server and 24 replacement cycles.

The final Mac development build passed `make check`, 927 sanitizer tests and 124 process tests. All 38 groups against the isolated terminal and ten against the release passed. Both runs included 71 local completion screens, 19 saves and 11 requests. The isolated run also covered the following cases.

| Area | Screens | Requests | Saves per editor |
| --- | ---: | ---: | ---: |
| Word completion | 117 | — | — |
| 30 multi-cursor histories | 472 | — | 156 |
| 43 Helix completion histories | 442 | 79 | 65 |
| 12 menus inside snippets | 474 | 25 | 162 |
| 41 snippet histories | 1,014 direct and 116 separate | — | 410 |

**Installed language servers before the final caret check.** The [rust-analyzer test](../tests/parity/rust_import.py) used version 1.99.1 (`58cf8f9c`) and a temporary offline Cargo project. It waited for the missing-name diagnostic, accepted one completion and compared the editor before saving. Earlier trials included six of ten matches with missing label details, five of six with a save notice still visible in one editor, and a timeout after 51 requests and 50 cancellations.

After the timing and cleanup retries, the test matched all six rust-analyzer screens and four saves per editor against each reference. Apple clangd 21.0.0 with `--sync` matched all 28 screens per reference and the saved bytes.

**Frozen Apple Silicon archive at `decd8f5`.** The terminal (`3eb05c7ebd9d`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 927 tests in each of the ordinary, optimized and sanitized runs. Of 553 process tests, 550 passed and three skipped in 166.308 seconds. The desktop build passed strict signature verification and hidden AppKit checks for input, undo and accessibility with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 3,091 ms alongside a virtual machine and other tests.

The same frozen Mac executable (`3eb05c7ebd9d`) also repeated the installed-server checks with the drivers from its archive. In disposable offline projects, [rust-analyzer](../tests/parity/rust_import.py) matched all six screens and four saves per editor against each of isolated Rust `80d78e10` and the published 0.17.0 release. [Apple clangd](../tests/parity/clang_completion.py) with `--sync` matched all 28 screens and the expected file bytes against each reference.

**Session protocol checks on the same archive.** The [two-way test](../tests/parity/wire.py) used a [Rust client](../tools/wire-check.rs) built as a locked offline example against isolated Rust `80d78e10` (client digest prefix `298f4dddd093`). The lockfile and editor source stayed unchanged.

- With K1 hosting the session, the Rust client tested a paste sent in chunks, resizing, heartbeat and two reconnect revisions. It Alt-clicked the first source line on screen row 0 without a header and row 1 with a header. The two-caret edit after reconnecting left the file unchanged on disk.
- With the isolated and published 0.17.0 Rust terminals each hosting a session, the K1 client pasted Japanese text, resized and detached without changing the file. After reconnecting, it saved the exact expected bytes and stopped the session.

The [detach tests](../tests/parity/detach.py) on the frozen `decd8f5` executable matched 40 styled screens, 74 diagnostics and five saves against each Rust reference. The [session update tests](../tests/parity/session_updates.py) matched 188 screens directly, checked one notice separately and verified 15 in-memory clipboard chunks and 26 exact saves per reference. Separate resume and [ownership checks](../tests/parity/ownership.py) respected active sessions and left the imported Rust store unchanged.

The [cleanup comparison](../tests/parity/session_cleanup.py) passed with 32 temporary folders per editor against isolated Rust `80d78e10`. The published release timed out waiting for removal. Its tag, `4da31e70`, predates the cleanup change at `c8da97b0`.

**Completion reruns at `decd8f5`.** The first frozen comparison against isolated Rust passed 27 of 31 groups. Five Vim snippet screens, one edit after dismissal and one Helix selection differed. The corresponding saves matched. One of four groups failed again on the original snippet retry.

Separate traces showed intermediate frames during a single input batch. The text progressed from `word:t` to `word:tail`, and the selection indicator changed from `1/1` to `1/2`. At `f452450`, only the tests changed to wait for the complete visible edit or confirmed selection. All five focused groups passed on unchanged executables, including an extra case with multiple linked fields. The causes of the original differences remain unconfirmed.

With only the `f452450` test updates, the original Mac executable (`3eb05c7ebd9d`) passed **all 31 groups** against isolated Rust `80d78e10`. The rerun confirmed the five rows in the development comparison table above and the local server’s 71 screens, 19 saves and 11 requests. The 42 deferred completion histories again matched 357 screens directly, checked nine separately and verified 121 saves per editor. Of the requests, 81 matched and K1 made four additional calls to retry imports.

**Buffer and history comparisons.** A separate run on the frozen `decd8f5` terminal (`3eb05c7ebd9d`) passed 44 of 45 groups against isolated Rust `80d78e10`. Checks covered macros, default diffs, undo, 101 prompt drafts and history. The 27 mapped register cases matched 189 screens and 81 saves. The 55 mapped file histories matched 468 screens directly, checked three #550 highlights separately and matched 116 saves.

The [buffer command comparison](../tests/parity/buffer_do.py) matched 721 of 722 screens and all file checks. The first `:b 3` screen in the `enew` case differed. Six paired traces with matching temporary paths passed. Earlier traces used different paths visible in `:ls`. The cause of the original difference remains open.

The test-only change at `f91258e` watches the command prompt open and close while still sending the command and Enter together. Thirteen focused checks passed on the same executables. The full buffer rerun then passed 28 of 28 groups across 165 histories, 722 screens and 2,166 disk checks per editor.

### Completing a word inside a Vim snippet

At `466d04c` (tree `76f66636`), Tab accepts a visible completion before moving to the next argument. For example, accepting `alpha` in `call(a, next, last)` leaves the caret in the first argument. The next Tab selects `next`. When the menu has no matches, Tab and Shift-Tab navigate the fields again.

The [nested completion tests](../tests/parity/snippet_menu.py) use local words and a test language server. One reply inserts a line containing `λ` above the call. The driver checks the shifted arguments, the server’s copy of the document and the saved bytes at each undo step.

At `a18415a`, only the Escape case passed among 12 histories. The first fix matched 471 of 474 screens and all 162 saves. After the driver waited for the caret and typed text, the Mac development build matched all 12 histories against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison covered 474 styled screens, 25 requests and 162 saves per editor with matching document digests.

The build passed `make check`, 923 sanitizer checks and 82 process tests. Focused tests covered linked fields and rejection of overlapping edits.

### Placing punctuation at the final snippet stop

At `a18415a` (tree `5509d71e`), a semicolon that accepts a completion goes at the snippet’s final cursor stop, before any trailing text. K1 adjusts the other field positions by the number of inserted UTF-8 bytes. Editing an adjacent field keeps the separator intact, including when the field starts empty.

Initially none of the 11 new [acceptance histories](../tests/parity/vim_snippets.py) matched. One intermediate case still needed a cursor correction when the control placed a literal separator before the last field. The final Mac development build matched 247 screens directly and checked 38 with a literal separator outside the argument against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each editor produced 110 saves matching its expected bytes.

In a strict four-case comparison with the isolated terminal, 66 of 104 screens and 32 of 40 saves matched directly. The separate local server comparison matched 71 screens, 19 saves and 11 requests. The build passed `make check` and 23 focused sanitizer tests.

### Keeping Vim snippet edits in the active field

At `de15636` (tree `0955cf83`), the active snippet belongs to its original view and document revision. K1 records the insertion position when accepting a completion, keeps linked fields aligned and skips nested fields removed by a replacement. The [snippet tests](../tests/parity/vim_snippets.py) follow the caret and compare both the saved file and the local server’s copy through three undo steps, redo and another undo.

The first Mac development run against the published 0.17.0 terminal matched 766 screens directly and checked 78 separately. One nested Tab case showed column 13 in Rust and column 14 in K1. All 300 saves passed. Six traces per build then showed the same caret position in all three builds. The initial difference remains unexplained.

After the driver waited for the field cursor, all 30 histories passed against each of isolated Rust `80d78e10` and the release. Each run matched 767 styled screens directly, checked 78 using separate reference sessions and verified 300 saves per editor. The controls used literal linked values, omitted a removed child field or checked the replacement without the indentation from a modified Tab. In a four-case strict sample against the isolated build, 72 of 113 screens matched directly and 11 of 40 saves differed.

The Mac build passed `make check`, 919 sanitizer checks including four new tests, and 82 process tests. Before the final cursor wait, the multi-cursor comparison against the isolated build matched 472 screens and 156 saves. Local server tests against each reference matched 71 screens, 19 saves and 11 requests.

The final Mac development candidate at `de15636` also passed 43 Helix completion histories against isolated Rust `80d78e10`, with 442 matching screens, 79 requests and 65 saves.

The frozen Apple Silicon archive at `de15636` (terminal digest prefix `0912ab8bfc72`) passed `make check`, its self-check, 22 keyboard cases, 63 terminal replays and 919 tests per runtime configuration. Of 553 process tests, 550 passed and three skipped in 157.112 seconds. The desktop build passed strict signature verification and hidden AppKit checks for input, undo, save and accessibility with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,016 ms with a Debian guest active.

**Frozen comparison at `de15636`.** The same Mac terminal (`0912ab8bfc72`) passed 30 of 32 groups against isolated Rust `80d78e10`. The snippet run confirmed 767 direct screens, 78 independent checks and 300 saves. Multi-cursor completion matched 472 screens and 156 saves. Helix completion matched 442 screens, 79 requests and 65 saves. The local completion server matched 71 screens, 11 requests and 19 saves.

Word completion matched 112 of 117 screens, with differences in the light, fuzzy and race cases. Across 68 [multi-cursor histories](../tests/parity/multi_cursor_writes.py), 591 of 594 screens and all 136 saves matched. The differing screens came from the seed and multiline cases. Each affected history passed four isolated repeats without changes. The causes remain unknown.

**Focused driver reruns.** The first change to the waits passed six of 13 groups. One Unicode case expected the wrong initial prefix. Other cases missed mode or caret changes. Two subsequent runs each passed 12 of 13 groups. One matched all 117 word screens and 593 of 594 multi-cursor screens, missing the redraw after undo. The other matched 116 word screens after a Backspace discrepancy and all 594 multi-cursor screens.

At `f1b27ac`, the drivers waited for the relevant mode, caret or edited state. The same frozen executable passed all 13 focused groups against the isolated reference, matching 117 word screens, 594 multi-cursor screens and 136 saves. All 68 multi-cursor histories kept their original inputs, source files and expectations. A separate word comparison against the release matched all 117 screens.

Six evidence records now cite the same [completion driver function](../tests/parity/completion.py) present at `5577af6`. The inventory totals stayed unchanged.

**Command-line comparisons at `de15636`.** The frozen Mac terminal (`0912ab8bfc72`) ran these checks against isolated Rust `80d78e10` only.

| Area | Coverage |
| --- | --- |
| Launch and completion | 82 direct editor launches and four shell checks, excluding three standalone commands |
| Terminal help and key reports | 125 help routes, 101 argument lists through pipes and pseudoterminals, and 108 stream and color checks |
| Clipboard | 148 reports across 24 fixtures, including 12 private OSC 52 writes |
| [Agent readiness](../tests/parity/agent_check.py) | 306 reports across 75 local fixtures with `--version` stand-ins |
| [Plugin author tools](../tests/parity/plugin_author.py) | 439 CLI and file checks |
| Settings | 370 checks |
| [Language detection and trust](../tests/parity/language_commands.py) | 144 argument lists and 277 reports |
| Language tools | 212 argument lists and 424 reports |
| Configuration and invalid standard input | 59 reports |
| [Grammar definitions](../tests/parity/grammar_definitions.py) | 114 configuration checks and 456 exact filetype reports |
| [Indentation](../tests/parity/indent_commands.py) | 114 reports with exit statuses and error locations, plus 15 conditional cases |
| [Tool selection](../tests/parity/tool_choices.py) | 62 reports |

The [terminal package tests](../tests/parity/package_terminal.py) matched ten plugin command results including colors, nine tool approval transcripts and eight native grammar approval records. The driver declined two Rust prompts. K1 required explicit trust. A local package manager trial installed, disabled, enabled and removed a package without using a catalog.

**Ex command comparisons at `de15636`.** The frozen Mac terminal (`0912ab8bfc72`) passed all 58 groups in a separate run against isolated Rust `80d78e10`.

| Area | Coverage |
| --- | --- |
| Commands | 87 Ex screens, 162 command views and 86 plugin command screens with four replies |
| Startup | Seven histories and six receipts |
| [Quitting](../tests/parity/quit.py) | 119 matching screens, 11 matching exits and four independently checked quit safeguards |
| [Mapped saves](../tests/parity/mapped_saves.py) | 64 mappings, 486 direct screens, one separate check and 487 disk checks |
| Shell filters | 285 of 298 screens matched directly, 13 cursor positions checked separately and 107 saves |
| [Shell input and output](../tests/parity/shell_io.py) | 15 cases, 37 direct screens, 12 control screens and 12 writes |
| Shell and language servers | Six cases, 23 messages and ten saves |
| Substitution | 82 cases, 431 screens and 164 saves including undo |
| Substitution and language servers | Nine cases, 37 messages and 18 saves |
| [Repeated substitution](../tests/parity/substitute_repeat.py) | Seven histories with 31 of 58 screens matching directly. The driver checked all 58 against a separate control and verified 14 file results including undo. |

**Static checks at `de15636`.** The Windows x64 console (`5eb1919900cf`) and desktop (`815e3ef11edc`) passed system DLL and resource checks. The Intel Mac terminal (`2a3c3aa9d056`) and desktop (`b096c2827643`) passed architecture and local signature checks. These checks did not launch the cross-built executables.

**Windows x64 under Wine 8 at `de15636`.** The first guest run passed the file and split checks. The console helper then exited with status 1 after reporting mode 152, before the command marker appeared. The cause remains unknown.

A fresh boot with the same seven checksums passed the suite. The guest had Symbola installed and no external network interface. Checks covered console Ex commands, a private Helix pipe, workers, files, profiles, session ownership and desktop input. Additional trials covered seven filetypes, Lua callback execution and validation, and 26 recovery fixtures. Verification included the exported 1072 × 634 frame (`65ab658eb2a0`) and the colors, seams and transparency of the 160 × 168 picture (`8bf32193aae9`).

### Keeping the Vim completion menu open across multiple edits

At `5577af6` (tree `e7fc2cde`), typing at several carets can leave the original completion menu visible. K1 keeps its prefix and rejects stale edits and replies. Ctrl-Space requests suggestions for the updated range. Accepting a fresh suggestion applies it at the primary caret and retires the other carets.

Before the late-reply notice changed, five of eight groups passed against isolated Rust `80d78e10`, including 117 single-word screens. The server comparison matched 62 of 63 screens, all 17 saves and ten requests. The remaining screen lacked an explanation for the late reply.

One Helix snippet trial recorded seven requests in Rust and six in K1. A separate typing case matched 70 of 71 screens, with the file visible in one editor and a completion menu in the other after Ctrl-X. Three paired repeats recorded all seven requests on both sides. On the final code, eight focused snippet histories matched 83 screens, 23 requests and 16 saves. The initial differences remain unexplained.

The Mac development build ran two local comparisons against each of isolated Rust `80d78e10` and the published 0.17.0 terminal.

- The [multi-cursor tests](../tests/parity/vim_multi_completion.py) matched 472 styled screens and 156 saves per editor across 30 histories.
- The [local completion server](../tests/parity/completion_server.py) matched all 71 screens, including popup styles, 11 requests and 19 saves per editor. One case held the reply until after Backspace.

The build passed `make check`, 915 sanitizer checks and 51 process tests.

**Helix completion on the same Mac development binary.** Waiting for the completion list brought the wider run to 11 of 12 groups against isolated Rust `80d78e10`. One subgroup matched 37 of 38 screens, five requests and nine saves. After Enter, the capture showed signature help only in K1. A separate trace from each editor showed the same two requests and the popup.

At `a03c53b`, only the [Helix completion driver](../tests/parity/helix_completion.py) changed. It waits for the requested list, the signature after accepting an item and the next server request after each field change. Input bursts stayed intact. All 11 Helix groups then matched across 43 histories, 442 screens, 79 requests and 65 saves. The original cause remains unconfirmed.

### Resolving modified Vim keys before inserting text

At `6d952ed` (tree `4ecfa5bbee5e`), an active command or custom mapping takes precedence over text entry. In a Vim file, an unbound Ctrl or Alt character in Insert mode types that character at each caret. For example, Ctrl-W types `w`. Ctrl-L inserts nothing when there is no suggestion to accept.

With an operator pending, Ctrl-Left supplies a one-character left motion. Otherwise Ctrl-Left and Ctrl-Right are unbound by default. Set `vim_extra_keys = true` to move by words in Normal and Insert modes.

The Mac development build ran the following comparisons separately against isolated Rust `80d78e10` and the published 0.17.0 terminal.

| Input | Histories | Screen checks per reference | Saves per editor |
| --- | ---: | --- | ---: |
| [Modified Insert keys](../tests/parity/vim_insert_keys.py) | 78 | 791 matching screens | 312 |
| [Modified movements](../tests/parity/vim_modified_moves.py) | 110 | 624 matching screens | 220 |
| [Unicode input](../tests/parity/vim_grapheme_input.py) | 12 | 72 direct matches and 60 separate paste checks | 48 |

When several typed characters form one displayed character, K1 keeps the next edit at its boundary. The Unicode checks pasted the same components together in a second reference session to verify the next insertion or Backspace. A strict two-case sample matched ten screens directly and showed 12 raw differences.

Each reference also matched 46 terminal streams and 148 key reports. The isolated comparison included 40 attachment screens, 74 diagnostics and five saves. Local checks passed 22 keyboard protocol tests, 913 sanitizer tests and 43 process tests.

**First frozen Mac run at `6d952ed`.** The terminal (`a04b70e046d7`) passed 913 ordinary and 913 optimized tests, 22 keyboard cases and 63 replays. The 553 process tests took 194.965 seconds, with 549 passes, three skips and one failure. The [child process test](../tests/child_test.py) confirmed that the inherited file descriptor was closed, then timed out while quitting. The editor still showed Insert mode. The run stopped before sanitizer checks.

The same binary passed 20 isolated repeats. Skipping the wait after Escape reproduced the screen in all eight trials, leaving the original cause unconfirmed. The test-only change at `ad72e5c` waits for the file cursor, visible source text and a closed Jobs panel on the same screen. The deadline stayed unchanged. All 24 forced trials and 12 child process and job tests passed on the same executable.

**Full Mac retry at `6d952ed`.** Only `tests/child_test.py` from `ad72e5c` replaced a file in the archive. This time `make` rebuilt the executable. Its digest prefix changed from `a04b70e046d7` to `3e0b4cf9360f`.

The rebuilt archive passed `make check verify sanitize desktop bench`, its self-check, 913 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 180.624 seconds, with 550 passes and three skips. The desktop build passed strict signature verification and hidden AppKit input and undo checks with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,778 ms while a Debian guest and other builds ran.

The rebuilt terminal (`3e0b4cf9360f`) passed 35 groups against isolated Rust `80d78e10`. It repeated all 78 Insert, 110 movement and 12 Unicode histories with the screen and save counts above. The attachment checks again matched 40 screens, 74 diagnostics and five saves.

Four additional invocations supplied case names to [the key report driver](../tests/parity/key_reports.py), which accepts only the reference binary. Argument parsing stopped those invocations before testing. The corrected standalone run matched 46 terminal streams and 148 key reports against each reference and restored all terminal modes. The 22 keyboard protocol checks also passed again.

### Sending Vim shortcuts and early input to the Agent

At `f5fcb65` (tree `ab49b2b2ff1e`), `Alt-a` toggles the conversation, `Alt-n` starts a new one, `Alt-m` opens model selection and `Alt-s` opens session search. Leaving search restores panel focus unless the user switched panes. `Ctrl-W a` focuses the conversation.

On the earlier Mac development build at `cf1360b`, sending any of those four Alt shortcuts and `dd` in a single terminal write deleted the file’s first line. Saving and undoing confirmed the edit in all four cases. The new routing keeps that input with the receiving worker. The [shortcut tests](../tests/parity/vim_agent_keys.py) check the draft or filter, the local stand-in’s recorded turns and the first file edit after closing the panel.

Two intermediate runs passed 14 and then 16 of 18 cases. One check inspected initialization too early. Before adding the six remappings, 33 groups passed, including the original 18 cases, Vim panes and all 109 Helix bindings.

Before the final source line wrapping, the Mac development build ran 24 histories per reference against isolated Rust `80d78e10` and the published 0.17.0 terminal. Each run matched 117 screens directly, checked 16 protective notices and their dismissal separately, and verified 48 saves per editor. Two disabled cases retained four differences in strict mode.

The [session picker comparison](../tests/parity/session_themes.py) covered opening the list, changing the selection, previewing the last exchange and returning to panel navigation. Across 134 themes, 476 of 536 screens matched the isolated terminal initially, 524 matched after correcting transparency and all 536 matched after the remaining fixes. Six release themes matched 24 screens.

After an ellipsis correction the separate session run improved from 48 to all 54 screens and checked 53 fixture requests. The lifecycle run went from 52 of 53 to all 53 screens after the driver also waited for the divider on close. All 30 model screens and ten launch checks passed. The live comparisons preceded the final line wrapping in the color table source.

An initial process command included a nonexistent test module. All 48 actual tests passed on rerun. The Mac build passed 910 sanitizer checks, with 15 focused checks after the source formatting change.

The frozen Apple Silicon archive at `f5fcb65` (terminal digest prefix `bd165a8befb4`) passed `make check`, its self-check, 22 keyboard cases, 63 replays and 910 tests in each of the ordinary, optimized and sanitized runs. The process suite took 245.751 seconds, with 550 passes and three skips. The desktop build passed strict signature verification and a hidden AppKit test with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 4,724 ms while an emulated guest and other tests ran.

The Intel Mac terminal (`48a254f5786a`) and signed desktop (`6f4bec68b4c1`) passed static checks at `f5fcb65`. So did the Windows x64 console (`f20999bfdfbc`) and desktop (`61ee0921add1`).

The Windows build at `f5fcb65` ran under Wine 8 with Symbola in a guest without an external network interface. All seven input hashes matched twice. The smoke tests covered split recovery, unsaved work, the recovery grace period, console Ex commands and writes, Helix pipes and errors, plugin and Lua file operations, and session startup and shutdown. The desktop checks included input, tree navigation, undo, live font and padding changes, and recovery.

The host verified the exported 1072 × 634 frame (`84ab461d37eb`) and the 160 × 168 picture (`95bbbd78b745`), including its opaque corners, row seams, orientation and transparent center. Tool checks, seven filename associations and Lua filetype rules passed. Cleanup removed only folders 20, 21 and 24 from a set of 26. Native Windows execution remains unverified.

**Debian 12 at `f5fcb65`.** The four-CPU QEMU guest used only loopback networking and verified 1,729 source files. The build passed both the ordinary self-check and the check with a 128 MiB address-space limit, 22 keyboard cases and 909 tests per runtime configuration. The process suite took 491.049 seconds, with 551 passes and two skips. Zsh was unavailable and the Finder check applies only to macOS. The guest and host verified the terminal archive (`36eccfba6dad`). The built and installed terminals shared the same digest prefix (`207b53571ecf`) and each passed all 63 replays.

Against isolated Rust `80d78e10` on Linux, nine Vim pane workflows matched 57 screens directly and checked two protective notices separately. Nine Agent shortcut workflows with a local provider matched 46 screens directly and checked four warnings separately. Each set verified 18 saves per editor.

### Checking all 30 Vim Ctrl-W bindings

The test-only change at `28cc405` exercises [30 Vim pane shortcuts](../tests/parity/vim_windows.py) and one case that follows a Markdown link into a focused split. Each workflow verifies the active file, neighboring files, cursor, styles, saved edit and undo.

The first run passed 30 of 31 cases. The driver assumed the warning would vanish on Escape. The revised test checks the disabled `AgentOpen` notice and its dismissal separately. K1 blocked `dd` until Escape. The strict run of that case showed two raw screen differences.

The Mac development build at `cf1360b` completed all 31 workflows against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison matched 202 screens directly, checked two separately and verified 62 exact saves per editor. The 30 groups against the isolated build also included 410 pane screens, 87 window bar screens and 65 callbacks across 18 switches.

### Indenting new Helix lines from a single snapshot

At `cf1360b` (tree `fedf31dd7e81`), Helix uses syntax rules for `o`, `O` and Enter. All insertion points share one scan of the original document. For a single split, K1 can reuse the tracked syntax tree without changing it. If the text exceeds 2 MiB or analysis runs out of time, K1 keeps the existing indentation.

The [open-line tests](../tests/parity/helix_open_lines.py) check the Insert column before Escape can remove unused indentation. At `b01662c`, 19 of 80 new histories matched. Saved bytes differed in 58 cases and only the screen differed in three. The development build at `cf1360b` matched all 400 screens and 160 saves in those 80 histories against each Rust reference.

The first published-release run passed 21 of 22 groups. One TSX capture still showed Insert mode after Escape. Once the driver waited for the mode change, the same executable passed all 22 groups against each reference.

| Reference | Open-line histories | Direct screens | Separate checks | Saves per editor |
| --- | ---: | ---: | ---: | ---: |
| Isolated Rust `80d78e10` | 132 | 649 | 32 | 276 |
| Published 0.17.0, excluding four final-CR cases | 128 | 649 | 12 | 268 |

The [earlier CRLF and standalone CR controls](#keeping-existing-indentation-when-helix-opens-a-line) still apply. A strict six-case sample against the isolated build showed all 32 raw differences. Each reference also matched 114 CLI indentation reports and 15 conditional cases.

The Mac development build passed 908 sanitizer tests. All 101 groups against isolated Rust passed, covering 695 cases across paste indentation (361), paste formatting (47), comments (106), Helix indentation units (49) and opening lines (132).

The shared scan matched 5,238 decisions from the earlier helper across 25 repeated fixtures, checking every row with two indentation flags and three buffer gap positions. Separate checks covered 32 lifetime cycles and a stale revision. Two preliminary timing trials produced only 56 of 64 and 178 of 256 correct answers. The cause remains unknown. With a forced 1 µs query deadline, an intermediate build indented only two of 1,024 sites correctly in each of six trials. K1 now [discards incomplete query results](../services/syntax-indent.k1).

**Cost of the indentation scan.** The optimized Mac test used 1,024 Rust functions in 27,648 bytes. After a warm-up, each of 11 alternating pairs used five measurements per approach. The table shows the median of those medians. A guest ran concurrently. The test used fixture time limits and measured only the helper.

| Insertion sites | Independent scans | Shared scan | Pairs faster with sharing |
| ---: | ---: | ---: | ---: |
| 1 | 2.547 ms | 2.645 ms | 3 of 11 |
| 64 | 6.187 ms | 4.851 ms | 10 of 11 |
| 256 | 10.127 ms | 4.999 ms | 11 of 11 |
| 1,024 | 28.865 ms | 5.384 ms | 11 of 11 |

The shared scan was slightly slower at one site and faster at larger counts in these samples. The test did not measure typing latency.

The frozen Apple Silicon archive at `cf1360b` (terminal digest prefix `c78192825398`) passed `make check`, its self-check, 22 keyboard cases, 63 replays and 908 tests per runtime configuration. The process suite took 211.487 seconds, with 550 passes and three skips. The signed desktop build passed strict signature verification and the hidden AppKit test with a 1080 × 680 capture. The separate editor benchmark completed 100,000 moves and redraws in 4,553 ms while a virtual machine and other checks ran.

**Debian 12 x86-64 at `cf1360b`.** The four-CPU QEMU guest used only loopback networking and verified 1,726 source files. The build and checks passed, including self-checks with and without a 128 MiB address-space limit, 22 keyboard cases and 907 tests per runtime configuration. The process suite took 463.557 seconds, with 551 passes and two skips. Zsh was unavailable and the Finder check applies only to macOS.

The host and guest both verified the archive (`2b49f8e3686b`). The installed executable matched the built terminal (`a7b132c64ae7`), and both passed all 63 replays. Twelve additional Helix open-line histories against isolated Rust `80d78e10` passed with 51 direct screen matches, 17 separate line-ending checks and 28 saves per editor.

### Upstream source review of register, cursor and panel changes

At 07:46 UTC on December 24, upstream main and the clean source checkout pointed to [`0479d2da`](https://github.com/codersauce/red/commit/0479d2da87d19033b1a8225046432ae74315c951) from [PR #573](https://github.com/codersauce/red/pull/573), directly after [`3d23e0d8`](#upstream-source-review-of-picker-and-selection-changes). The source changes cover register prefixes, matching nearby Windows line endings, visible dots for control characters, hover displays and panel sizing.

The updated Rust source moves the Helix selection with scrolling. K1 keeps its [existing selection policy](#where-helix-edits-after-wheel-scrolling). Scrolling preserves an established edit target and hides the caret when it leaves the view.

GitHub marked #533, #535, #536, #548 and #553 closed at 07:14 UTC. A check of all 11 [tracked issues](#rust-red-bugs) at 07:47 UTC found only [#551](https://github.com/codersauce/red/issues/551) and [#552](https://github.com/codersauce/red/issues/552) open.

This was a source review only. At 07:46:55 UTC the configured registry still lacked Wasmtime 48.0.12 for the full locked build. The isolated build at `df7fd7f5` still needed Vimlet 0.2.2. The [editor inventory](#current-editor-inventory) and K1 comparison evidence remain at `80d78e10`.

Checks at 08:46, 09:46, 10:45:49–10:46:05, 11:46 and 12:45:55–12:46:06 UTC still found upstream main at `0479d2da`. On December 24 the 13:45:54 UTC check confirmed the same revision. At 13:46 UTC the registry still lacked the required versions of Wasmtime and Vimlet. The active target remained `80d78e10`.

### Keeping existing indentation when Helix opens a line

At `b01662c` (tree `bd164d30be52`), leaving Insert mode can remove generated indentation on a newly opened blank line inside the document. K1 first checks that reversing the insertion would recover the original bytes. This protects existing whitespace and earlier edits. The [insertion check](../document/history.k1) was compared with 36,739 randomized snapshots.

Enter, open and join use the longest matching comment prefix for the language, such as `///` before `//` in Rust. A selected CRLF includes both bytes. A final standalone CR stays visible, and appending text keeps it at the end.

The Mac development build ran 52 [open-line histories](../tests/parity/helix_open_lines.py) against isolated Rust `80d78e10`, checking 116 saves per editor. It matched 249 screens directly. Twelve screens used a separate reference session that erased the generated tab, and 20 checked the visible marker for a final CR. A six-case strict sample retained 32 raw differences.

The published 0.17.0 terminal passed the 48 shared cases, with eight of nine groups passing overall. Four independent probes confirmed different file bytes in the remaining four final-CR cases. After adding layout to the unit test setup, all 903 sanitizer checks passed on Mac.

A separate Mac development run passed 72 groups against isolated Rust `80d78e10` across Helix line editing, bindings, indentation, reflow, completion, language features and views. This run preceded the final change to the write wait and excluded the four additional standalone-CR cases.

The frozen Apple Silicon archive at `b01662c` (terminal digest prefix `417da7d97cb7`) passed `make check`, its self-check, 22 keyboard cases, 63 replays and 903 tests in each of the ordinary, optimized and sanitized runs. The 553 process tests took 189.529 seconds, with 550 passes and three skips. Strict signature verification and the hidden AppKit test passed with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 3,297 ms while QEMU, a build and other tests ran.

### Exercising all 109 bundled Helix shortcuts

At `c139922`, a [test driver](../tests/parity/helix_routes.py) follows every bundled Helix binding in a temporary project. It compares the screens before and after each input and requires a visible response. The first attempt had 37 differences across 218 screens and 13 cases with no visible effect. Five Git cases waited for the Rust gutter. The `Space L` case reached a failing default catalog lookup in both editors. The final fixture uses an invalid local catalog path.

Before the final plain-file fixture adjustment, the Mac development build ran all 109 bindings against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison matched 209 screens directly and checked five protective warnings, two variable sample cards and two Explore help screens separately. A strict sample retained nine differences across 18 screens. After the adjustment, 40 binding histories ran again, covering all nine of those screens.

**Git effects.** The tests use temporary repositories without remotes. They check working files, index contents and commit history. The reset case stops at the confirmation prompt and cancels it.

The wider isolated run passed 38 of 40 groups. Both misses waited for the older amend buttons. The [amend driver](../tests/parity/git_commit.py) now recognizes those buttons or the current keyboard footer. It still compares the complete styled dialog and verifies the commit. Four amend checks passed on each reference. The isolated rerun covered 19 commit cases, 119 screens with file and index checks, and nine commits including two amends. A separate Git dialog run covered 19 cases and 102 screens.

**Frozen Apple Silicon run at `c139922`.** The archive (`7aa1e5f5e6b8`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 900 tests per runtime configuration. The process suite took 162.028 seconds, with 550 passes and three skips. The desktop build passed strict signature verification and the hidden AppKit test with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,019 ms alongside Debian and other comparisons.

The frozen terminal passed all 77 groups against isolated Rust `80d78e10`. This reran all 109 bindings with the final fixture, confirming 209 direct matches and the same five warning, two sample and two help checks. Explore matched 772 styled screens across 152 cases. The 29 shortcut help histories matched 205 screens directly and checked nine separately. Git coverage included 119 commit, 102 dialog and 58 hunk screens.

The separate [Helix clipboard comparison](../tests/parity/helix_clipboard.py) matched 315 screens and 135 ordered operations with an in-memory clipboard. Three client and owner pairings matched 15 terminal frames, four private OSC 52 writes and two saves.

**Debian 12 x86-64 at `c139922`.** The four-CPU QEMU guest had no external network interface. All 1,724 input files matched the Mac archive. The build and checks passed, including self-checks with and without a 128 MiB address-space limit, 22 keyboard cases and 899 tests per runtime configuration. The process suite took 477.588 seconds, with 551 passes and two skips. The verified package (`538c8654fb1a`) contained a byte-identical copy of the built executable (`507d83af4a06`). Both passed all 63 terminal replays.

Against the isolated Linux terminal at Rust `80d78e10`, five [shortcut help workflows](../tests/parity/helix_help.py) covered three corrected bindings and seven saves across both editors. The [Explore declaration tests](../tests/parity/explore_names.py) matched two jumps directly and checked four independently, with 12 saves per editor.

### Showing Explore highlights across themes

At `c23868c`, Explore uses the active theme for the sidebar, navigation trail and source highlights. Dimming leaves nested functions and calls into the project visible across wrapped rows. For a plain file without a grammar, the index can now report zero files.

The first Mac development run matched 639 of 718 [styled screens](../tests/parity/explore_colors.py) across eight focused cases and five screens per bundled theme. Correcting transparency left 12 brace cells across six themes where a rule set only the font style. After that correction, all 718 screens matched isolated Rust `80d78e10` before the bounds check and the published 0.17.0 terminal after it. An expanded set of 18 focused cases then matched all 102 screens per reference.

The [declaration jump tests](../tests/parity/explore_names.py) ran six histories per reference in Vim and Helix. Two ASCII cases matched directly. Four separately checked K1’s jumps to the declarations of `écho` and `猫乙`. The tests replaced the character under the caret and verified the saved bytes before and after undo, with 12 saves per editor. The build passed 80 focused sanitizer checks, including 32 resize cycles.

### Following the keys shown in F1 and Explore

At `1cae89f`, shortcut help uses the active editing model for both the labels and the actions it runs. With the default bindings, Explore help opens with `Space o ?` in Helix and `Space e ?` in Vim. Requesting a next or previous reference when none is available leaves Explore closed.

The Mac development build passed 15 comparison groups against isolated Rust `80d78e10`. In 29 [shortcut help histories](../tests/parity/shortcut_help.py), 205 screens matched directly. Nine were checked against a second temporary Rust profile with Helix bindings. The original Select topic differed on three screens. One control rerun missed the reserved F1 shortcut until the test profile restored it.

The three Helix topics also ran against the published 0.17.0 terminal. Comparing the unmodified profiles with `--strict` retained all nine differences across the 12 topic screens. Each reference run included five [live help cases](../tests/parity/helix_help.py) with seven saves across both editors, plus nine sample comment cases.

The checks also covered 26 Explore screens, a Git navigation history in an isolated repository and 49 focused sanitizer tests. The comparison against `80d78e10` verified 396 public actions, 238 parsed spellings and the Helix key table with 106 Normal and three Insert bindings.

### Scrolling before the first Helix selection

At `b2d395d`, K1 handles editor shortcuts before creating the first Helix text selection. In a fresh 80 × 12 window, pressing Alt-Y twice and then `rZ` previously changed line 1. It now changes the visible target on line 10. Starting with `6j` first establishes a selection on line 7, so the same scroll and replacement still edit line 7.

Eight new [keyboard histories](../tests/parity/helix_wheel.py) also covered Alt-W and Ctrl-Y. Against each of isolated Rust `80d78e10` and the published 0.17.0 terminal, the Mac development build matched 49 screens directly, checked seven #536 cursor positions separately and matched 16 saves including undo.

Before the final adjustment to preserve the picker mode for Visual actions, 36 groups passed against the isolated build. The full scrolling comparison included 258 matching screens, 68 separate cursor checks and 80 saves. The 93 binding histories matched 769 screens and 136 saves. The 43 completion histories covered 442 screens, 79 requests and 65 saves. After the adjustment, six focused groups passed, including the eight new keyboard histories. The build also passed 68 sanitizer checks.

The frozen Apple Silicon archive at `b2d395d` (terminal digest prefix `d973bbf27805`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 replays and 894 tests per runtime configuration. Of 553 process tests, 550 passed and three skipped in 155.677 seconds. The desktop build passed strict signature verification and hidden AppKit checks for saving, menus, the project tree and input, with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,203 ms while a Debian guest and other checks ran.

The Intel Mac builds at `b2d395d` passed x86-64 architecture and signature checks. The Windows x64 builds passed static checks for system imports and resources. Neither platform had a native run.

Under Wine 8 in a four-CPU guest without a network interface, seven input hashes matched. Checks passed for console Ex commands, Helix pipes, sessions, recovery, plugin workers, file operations, keyboard input, settings and the desktop. Additional checks covered 13 tool commands in private directories, seven file associations, Lua filetype rules and recovery retention across 26 folders.

The host verified the exported 1072 × 634 frame (`bc95137b1841`) and 160 × 168 picture (`152858e624ac`), including the picture’s corner colors, orientation, row seams and transparency.

**Debian 12 x86-64 at `b2d395d`.** All 1,720 inputs matched the frozen Mac archive. The four-CPU QEMU guest used only loopback networking. It passed `make check build`, self-checks with and without a 128 MiB address-space limit, 22 keyboard cases and 893 tests per runtime configuration. Of 553 process tests, 551 passed and two skipped in 363.243 seconds. Zsh was unavailable and the Finder check applies only to macOS.

The package checksum matched (`f2c54d0c6480`). The installed executable matched the original (`ba589d8e2e75`) and passed its self-check. Both executables passed all 63 replays.

Against isolated Rust `80d78e10`, the guest matched 49 keyboard scrolling screens and 16 saves, with seven separate cursor checks. Nine sample comment cases covered five corrected hints and 22 saves across both editors. The control character tests checked 52 screens independently and matched both saves.

### Showing the active keys for sample annotations

At `8d7bd75`, the replace and clear hints for a sample comment come from the active standalone bindings. An unbound clear action has no hint. After adding a comment from Vim Visual mode, the cursor returns to the start of the range. Helix keeps its selection.

The Mac development build ran nine [sample comment workflows](../tests/parity/sample_comments.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each run checked five corrected hints and 22 saves across both editors. A strict sample retained two hint differences and checked eight saves. Separately, 96 Agent annotation screens matched the isolated reference and 16 sanitizer checks passed.

### Keeping a Helix caret visible over a control character

At `655a329`, a dot representing a control character takes the foreground color of the caret covering it. The [tests](../tests/helix.k1) initially expected an inactive caret after `C`. They now check the active caret after `C` and a secondary caret after `2C`. In the three-caret test, `rQ` replaces three characters including a lone CR and leaves U+2028 intact. One undo restores all three characters.

The initial run of frozen `29ec3a2` passed 90 of 93 groups against isolated Rust `80d78e10`. One Rust frame still showed the previous filename after `:e beta.txt`. At `5af1374`, the [pane driver](../tests/parity/helix_windows.py) began waiting for both the active filename and Normal mode. The same binary then matched 306 screens and 36 saves in 20 affected cases.

The 52 screens containing mixed controls used a separate Rust run with literal dots to check each position. After the caret color fix, matches rose from 47 to all 52. With `--strict`, the mixed-copy sample retained six raw screen differences. Both saves matched.

The final Mac development run passed 35 focused sanitizer checks and all 100 comparison groups against isolated Rust `80d78e10`, covering 391 histories.

| Area | Histories | Results |
| --- | ---: | --- |
| Helix panes | 88 | 1,024 matching screens and 172 saves |
| Language servers | 167 | 948 matching screens, six #535 checks, 162 requests and 68 saves |
| Indentation | 49 | Indent and undo checked |
| [Helix views](../tests/parity/helix_views.py) | 49 | 436 direct matches, 52 screens checked with literal dots and six saves |
| Counted history | 12 | 102 independently checked screens and 24 saves |
| Visible controls | 26 | 52 direct matches, 208 independent checks and 104 saves |

### Keeping Inline input local when AI is disabled

At `c13a661`, the Inline prompt still accepts typing when AI is disabled. K1 checks the setting both when the prompt opens and when the user submits it. If AI was off at either point, K1 starts no provider. If the target cannot accept a prompt, input stays blocked until Escape.

With history enabled, K1 records the failed turn. Restoring the session keeps the history without reopening an active failure card. The [disabled Inline tests](../tests/parity/inline_disabled.py) also check `persist_inline_history=false`, preserve the preceding file edit and verify undo. The local test provider never started.

The first Mac development run matched 21 of 24 histories. After fixes to narrow wrapping and the Helix cursor column, all 24 Vim and Helix histories matched 90 styled screens and 48 saves against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. All 20 groups against the isolated build passed. The local checks included 31 process tests and 19 sanitizer tests, with 32 cycles switching the setting.

The frozen Apple Silicon archive at `c13a661` (terminal digest prefix `0d0bc4933d84`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases and 63 terminal replays. It passed 890 tests per runtime configuration. The 553 process tests took 156.743 seconds, with 550 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks for menus, drafts and undo, with a 1080 × 680 capture. The benchmark completed 100,000 moves and redraws in 2,067 ms. No guest was running, though other checks overlapped.

**Debian 12 at `c13a661`.** The four-CPU QEMU guest used only loopback networking. All 1,719 source files matched the Mac archive. The guest passed `make check build`, self-checks with and without a 128 MiB address-space limit, 22 keyboard cases and 889 tests per runtime configuration. Of 553 process tests, 551 passed and two skipped in 363.464 seconds. Zsh was unavailable and the Finder check applies only to macOS.

The package checksum matched (`bf968f785001`). The exported and installed terminals matched byte for byte (`402e8cc8574a`). The installed self-check passed, and both terminals passed 63 replays each.

**Separate terminal comparison.** Against isolated Rust `80d78e10`, all 19 protected workflows passed, with six reference controls. The first disabled Inline run matched 88 of 90 screens and all 48 saves across 24 histories. Both differences involved the long prompt. No provider started.

Four Vim and four Helix trials tracked a single UTF-8 write. At the first check, 140.89–142.07 ms after input, Rust showed 74–86 of 94 characters and K1 showed all 94. Rust showed the complete text by 156.43–180.06 ms. The test-only change at `c7236fb` waits until the wrapped rows contain the full prompt before comparing the styled screen.

With only `tests/parity/inline_disabled.py` updated, the unchanged Debian executables matched 90 of 90 screens and all 48 saves across 24 histories. Both long cases passed three more repeats. No provider started. The same driver also matched all 90 screens on the frozen `c13a661` Mac build.

### Protecting the file when the Agent prompt is unavailable

At `863e13f`, an unavailable Agent prompt shows **Esc to resume · Agent unavailable**. K1 keeps keyboard input, clicks, pasted text and replayed actions out of the document. Pressing Escape directly restores editing. A pasted or recorded Escape leaves the guard in place. This shares the [picker protection](#protecting-the-file-when-a-picker-is-unavailable) used for themes and buffers.

The Mac development build passed 19 [protected workflows](../tests/parity/unavailable_picker.py), including seven new Agent cases, with six reference controls against isolated Rust `80d78e10`. The seven new cases also passed with two controls against the published 0.17.0 terminal. The checks verified exact file bytes after saving and undo.

All 28 separate comparison groups passed, including 88 Agent draft screens, 30 model screens, 54 session screens and the buffer and theme pickers. The build passed `make check`, seven process tests and five sanitizer checks.

### Comparing bundled plugins and the command catalog

At `cc850ba`, the [plugin author comparison](../tests/parity/plugin_author.py) grew from 406 to 439 checks. The frozen Apple Silicon terminal from `7b84990` (`8644e16f423a`) matched the replies, exit codes and file snapshots against isolated Rust `80d78e10`. The additions covered JSON checks and tests for all 13 bundled entry points plus seven launcher steps in temporary homes. The driver verified each launcher’s executable before comparing the remaining bytes. All 13 bundled scenarios and 39 reported tests matched separately.

The CLI checks compared descriptions and examples for the plugin symbols and events. Help covered 125 routes across 44 editor topics. The [runtime check](../tools/runtime.py) compared 199 assets byte for byte, including all 65 bundled Lua files. Live invocation and event delivery still need their own checks.

For the palette comparison, a temporary Rust source copy retained the five changes used to isolate the terminal. The test appended `tools/palette-probe.rs` to the otherwise unchanged `command_palette.rs`. The locked offline `export_catalog` test produced matching metadata after JSON formatting for 112 built-in commands, 316 action labels, 147 palette rows, 262 shortcuts and 44 queries.

The K1 archive passed its [registry tests](../tests/palette.k1). All 12 comparison groups passed, including 17 live choices, 162 styled command screens and 87 Ex screens. The [inventory](#current-editor-inventory) counts the catalog evidence as partial.

### Selecting the panel text visible at mouse down

At `29ec3a2` (tree `9f56dc5d`), K1 checks the clicked row before focusing a panel changes its shortcut bar. A click on a blank separator selects the nearest text row, favoring the row above on a tie. Keyboard movement after a resize uses the last explicit scroll position. Previously, clicking line 39 in an 80 × 12 terminal could move the top of the view to line 19.

Against isolated Rust `80d78e10`, the Mac development build (`c7f1091bd4f6`) matched 33 replies in 14 [panel click histories](../tests/parity/rpc_panels.py). Matching styled screens rose from 59 to 83 and then all 102. The cases included wide characters, gaps, wheel input, clicks before and after focus, and movement after resizing. Sixteen focused sanitizer checks, including cursor columns after three clicks, and 39 process tests passed.

The wider comparison passed 59 of 60 groups. Its 88 RPC panel histories covered 395 replies, 642 matching screens, 19 separately checked #553 layouts and 80 events.

The remaining [dock layout test](../tests/parity/panels.py) showed different project contents. Both K1 builds displayed a state folder that the Rust session lacked. The driver now keeps settings and session data outside the project and verifies that only `demo.txt`, `docs` and `src` are present. A separate rerun of that group on the same binary passed 16 dock checks, seven matching screens, five #553 visibility checks and both file comparisons.

The frozen Apple Silicon archive at `29ec3a2` (terminal digest prefix `473ba23012fc`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 terminal replays and 887 tests per runtime configuration. The process suite took 185.429 seconds, with 547 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks for keyboard input, the project tree, drafts, menus and undo with a 1080 × 680 capture.

The benchmark completed 100,000 moves and redraws in 2,271 ms. Scratch usage peaked at 87,736 bytes and the retained frame used 3,641 bytes. A guest and other work overlapped validation.

**Separate Mac typing comparison.** The [latency driver](../tools/latency.py) compared the frozen terminals at `7b84990` (`8644e16f423a`) and `29ec3a2` (`473ba23012fc`). It typed 64 keys on the first line of a plain text file and verified the saved bytes in each run. Timing started with the key write and ended when the glyph reached the pseudoterminal, excluding display time.

Each case used one warm-up pair and six alternating measured pairs, for 48 measured runs in total. The table shows medians of the per-run 50th and 95th percentiles in milliseconds.

| File size | Terminal | `7b84990` p50 | `7b84990` p95 | `29ec3a2` p50 | `29ec3a2` p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 MiB | 80 × 24 | 0.1285 | 0.1955 | 0.1210 | 0.1850 |
| 1 MiB | 160 × 50 | 0.1675 | 0.2460 | 0.1815 | 0.2605 |
| 10 MiB | 80 × 24 | 0.1045 | 0.1690 | 0.1125 | 0.1675 |
| 10 MiB | 160 × 50 | 0.1670 | 0.2450 | 0.1725 | 0.2795 |

No guest or port build ran during these trials. The host’s one-minute load average was about 11. The results show no consistent speedup and cannot isolate the effect of a particular change.

### Entering a Lua command before registration finishes

At `d3c6ddc`, pressing Enter on an unresolved command during initial Lua registration leaves the prompt visible and editable. Editing the prompt or pressing Escape cancels the pending submission. Known commands still run immediately. This covers the interval before the plugin declares its commands. The [earlier queue](#running-a-declared-lua-command-during-startup) handles commands it has already declared.

Before running a newly registered command, K1 [checks the original target](../modal/registration.k1). The worker must be one of the instances that were starting when Enter was pressed. The command, document, revision, path, workspace, pane and cursor must still match.

On Debian with two virtual CPUs at `ddb0b24`, two of five early `RestoreNote` calls were unknown. Five of five trials that waited for registration passed. In a Mac copy of `7b84990`, delaying only the test plugin’s registration by 550 ms made all three early calls fail. A later call worked.

Before the final color adjustment, both ordinary and delayed Mac development runs matched seven [command histories](../tests/parity/startup_commands.py) and six receipts against isolated Rust `80d78e10`. The process suite passed 101 checks. The [cancellation test](../tests/plugin-requests.k1) initially assumed one extra arena. It now checks that pending storage empties, the total stays stable through 64 cycles and teardown releases the remaining storage.

The first wider comparison passed 51 of 52 groups. With an existing warning badge, K1 colored a refused `:set number` command as an error. The earlier build, candidate and Rust reference each repeated the case three times. K1 now keeps the notice neutral while stopping playback before the following `x` can delete text. The final build passed 24 focused sanitizer checks, 33 repeated notice screens and 21 comparison groups, including 187 manifest screens across 23 histories.

**Cross-builds at `d3c6ddc`.** Both Intel Mac targets passed architecture, system library and local signature checks. The Windows x64 console (`c3b77c6ef59f`) and desktop (`a90b418f6b27`) passed static checks. Neither platform had a native run.

Under Wine 8 with Symbola in an offline Debian guest, all seven input hashes matched. The private console, Helix, Lua file operations, recovery, authenticated session and desktop checks passed. Verification covered the 1072 × 634 frame and the digest, colors, seams and transparency of a separate 160 × 168 picture.

Thirteen additional calls included the digest of a 131,333-byte tool, seven filename cases and fallback after a Lua rule reached its budget. In a 26-folder cleanup trial, K1 removed only folders 20, 21 and 24.

### Restoring a file from Linux Trash

At `7b84990`, K1 validates Trash records before ranking matching files. The first path and date govern the record. A second field cannot redirect a restore, and an unreadable record cannot displace the intended file. The [restore tests](../tests/parity/trash_records.py) check both the restored bytes and the files and records left behind.

The Linux reference was a cross-build of the isolated Rust `80d78e10` terminal (digest prefix `3eacb12b9c64`). It used Rust 1.99.1, the installed Linux GNU libraries, the Debian guest’s system files, Clang and LLD in a locked offline release build. Startup without a terminal failed in the guest. With a private 96 × 26 controlling terminal, all 12 Rust Lua cases passed.

In the earlier K1 guest build at `ddb0b24`, a second path or invalid date could select the wrong file. Some padded fields were rejected. Two controls timed out. A separate run with two virtual CPUs had seven timeouts. In ten further trials, two commands arrived before registration. All five trials that waited for readiness passed. These observations leave the other timeouts unexplained.

On Mac, two initial failures in the synthetic freedesktop cases led to five passing focused checks. Finder coverage was limited to command arguments.

The Linux candidate (`1039b55c47bf`) used `93ad916` with the `7b84990` parser and K1 tests, before the Git changes. Verification covered all 1,714 source files. Before the extra readiness check, all 12 K1 Lua replies, restored files and retained files and records matched a separate harness using the exact Rust `80d78e10` filesystem module with `trash` 5.4.0. The harness excluded file transfers. The upstream damaged-record test also passed. K1 passed its self-check, nine focused sanitizer checks and six process tests, with one Finder skip.

The frozen Apple Silicon archive at `7b84990` (terminal digest prefix `8644e16f423a`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 terminal replays and 880 tests in each of the ordinary, optimized and sanitized runs. The process suite took 161.572 seconds, with 547 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks for input, the project tree, undo, drafts and menus, including a 1080 × 680 capture.

A separate development build overlapped part of validation. No guest ran during the benchmark. It completed 100,000 moves and redraws in 2,087 ms, using up to 87,736 bytes of scratch space and retaining 3,641 bytes for the frame.

**Full Debian run at `7b84990`.** A Debian 12 x86-64 QEMU guest with four virtual CPUs and only loopback networking verified the source changes and passed `make check build`. The terminal passed its self-check both normally and with a 128 MiB address-space limit, 22 keyboard cases and 879 tests per runtime configuration. The 550 process tests took 534.470 seconds, with 548 passes and two skips. Zsh was unavailable and the Finder check applies only to macOS.

The package checksum matched (`a37da74c565a`). The installed executable matched the built terminal byte for byte (`8b8bc2dc3d84`) and passed its self-check. Both passed all 63 terminal replays.

The same K1 executable ran against the isolated Rust `80d78e10` terminal in the guest. All 12 Trash restore cases matched, including the replies, restored files and remaining records. The [session startup comparison](../tests/parity/headless_size.py) checked three environments per editor, with one difference when no size was available. In 14 [shared preference trials](../tests/parity/window_preferences.py), four pairs of simultaneous writes landed in different orders. K1 preserved the damaged preferences file.

### Sharing Git status counts across visible files

Previously, K1 immediately started a second count after a 2.25-second `git status`, dropped a count held past five seconds and could start a second reader when switching files in one repository. At `30c0949`, each visible repository shares one reader. K1 keeps the previous totals while refreshing, waits two seconds after completion before refreshing again and limits each job to 30 seconds. The reader disables optional Git locks and `fsmonitor`.

The Mac development build (`9a5e45ac6fe7`) included pending Trash parser work. It passed ten groups against isolated Rust `80d78e10`, including 11 [controlled Git histories](../tests/parity/git_counts.py) and 24 Lua status screens with 21 replies. After sharing the full-row test helper, 12 groups passed, including those 11 histories, 14 shared-profile trials and 28 styled status lines. The build passed 17 process tests and 17 sanitizer checks.

The [streaming test](../tests/plugin-git.k1) sent 1,024 chunks of 1,024 rows each, over 32 MiB in total. The queue reservation stayed fixed after the first chunk. The final status line read `+1048576 ~1 -0`, and K1 released the last reader.

An initial 36 MiB simulated status stream exceeded the 30-second limit. A progress-reporting writer and a repeat with a completion marker passed on unchanged code. After a shorter follow-up poll, two runs each of 32,768 and 1,048,576 records matched the reference totals with one job per run. The host was busy. These checks establish the counts and reader lifetime only.

### Starting a session without a terminal size

The test-only change at `c530709` adds a [session startup comparison](../tests/parity/headless_size.py). On Apple Silicon (development build at `93ad916`) and Debian under QEMU (`ddb0b24`), K1 started and stopped `--core-session` with the test file intact in three environments. One had neither a terminal nor `tput`, one supplied a test `tput`, and one attached output to a pseudoterminal.

On both systems, the two controls that supplied a size matched isolated Rust `80d78e10` and the published 0.17.0 terminal. The driver checked one no-size startup outcome separately per reference. Linux ran the first driver version. The later Mac version narrowed the accepted error result. All 38 Mac session process checks passed.

### Recalling each window’s own prompt history

At `93ad916` (tree `ee158a09`), each open window recalls its own searches, commands and picker queries. A new window reads the saved history. When a window accepts an entry, K1 merges it into the latest preferences on disk under a writer lock. Each prompt retains up to 100 accepted entries.

Previously, holding the lock for 140 ms lost two searches in K1. After one window chose `alpha` in Find Files and another chose `beta`, Ctrl-H recalled `beta` in both. With the change, each window recalled its own choice and both searches reached disk.

If the lock is busy, K1 [queues accepted entries](../services/pending-history.k1) in order, up to 300 entries or 8 MiB of keys and text. It retries every 40 ms during editing. At quit it waits up to 500 ms, then reports any unsaved history. Other errors stop the write. K1 never queues permission or trust decisions.

The Mac development build (`5e61e5717e15`) passed 25 groups against isolated Rust `80d78e10`. After capturing a loading screen and an earlier picker, the [two-window driver](../tests/parity/window_preferences.py) was updated to wait for the selected filename and fresh rows.

- Of 14 shared-profile trials, three concurrent writes differed only in the order of the last two entries. Earlier entries stayed in order. K1 preserved the original bytes of a damaged preferences file, a separate difference under `--strict`. Seven strict cases covering ordered writes, quit, duplicates, late updates and recall matched.
- The wider checks included 101 prompt drafts, 162 styled command screens, 109 Lua composer screens and 27 shutdown records, with the existing #551 distinction.
- The build passed 24 focused sanitizer tests and 124 process tests. After adding restart coverage, all four [preference tests](../tests/preferences_test.py) passed five times each.

The frozen Apple Silicon archive at `93ad916` (digest prefix `818fee401b22`) passed `make check verify sanitize desktop bench`, its self-check, 875 tests per runtime configuration, 22 keyboard cases and 63 replays. The 550 process tests took 168.692 seconds, with 547 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks for drafts, save and undo, selection, menus, keyboard input and the project tree, including a 1080 × 680 capture.

The benchmark completed 100,000 moves and redraws in 2,922 ms. No QEMU guest was running. Some local tests overlapped validation.

The same frozen Mac terminal passed all 30 comparison groups against isolated Rust `80d78e10`. The run covered 101 drafts and 14 shared-profile trials. In two trials the newest pair of concurrent writes landed in a different order. K1 again preserved the damaged preferences file.

| Other checks in the frozen run | Coverage and separate checks |
| --- | --- |
| Reload during formatting | 18 histories and 124 document messages |
| Format on save | 35 saves and 251 messages |
| Multiple servers | 22 cases, 43 attachments, 232 document messages and 44 saves |
| Document positions | 16 synchronization histories with two corrected positions and eight definition cases with five independent checks |
| Server output | Four reader runs, including two separate checks of stalled process lifetimes |
| Agent language tools | 192 replies, 20 screens and 43 rename messages |
| Agent server selection | 44 replies, 113 messages and ten undos per editor, with four reordered pairs of simultaneous diagnostic requests |

### Keeping edits moving when a language server stops reading

At `81a0f24`, K1 tracks [recent message sizes](../services/lsp-output.k1) without copying the queued document text. It checks for input between writes. If a full queue makes no progress for a second, K1 stops the stalled server and reports the problem once. A responsive second server continues to receive every version.

The optimized Mac candidate passed 26 comparison groups against isolated Rust `80d78e10`. Four [local server cases](../tests/parity/lsp_output.py) covered immediate, paused and stalled readers. After 1,500 keystrokes, each case saved exactly 5,779 bytes, then 4,279 bytes after undo. Two cases checked the stalled process lifetime separately. The strict subset exited with status 1 on that distinction.

Early captures included the Welcome screen and a partial redraw after closing Messages. In the first sanitizer run, 54 of 55 checks passed. A diagnostic fixture retained one arena with the new queue. Closing the server during teardown brought the result to 55 of 55.

**Timing with a paused reader.** The server paused for 180 ms after `didOpen`. One warm-up and seven alternating Apple Silicon pairs compared an optimized build with the `a94bb8b` save changes before the hidden diagnostic refresh against the `81a0f24` candidate. A Debian guest and other comparisons ran concurrently.

| Time from sending the keys | Earlier median | Candidate median | Median change within pairs |
| --- | ---: | ---: | ---: |
| Server observed the save | 1.9583 s | 0.3545 s | −1.6353 s |
| File bytes observed on disk | 0.0348 s | 0.0432 s | −0.0007 s |

The last column uses the difference within each pair. The disk observations showed no consistent change.

The frozen Apple Silicon archive at `81a0f24` (terminal digest prefix `7e5930b93568`) passed its self-check, 22 keyboard cases, 63 terminal replays and 869 tests in each of the ordinary, optimized and sanitized runs. Of 546 process tests, 543 passed and three skipped in 181.877 seconds. The desktop build passed strict signature verification and hidden AppKit input, undo, selection and focus checks with a 1080 × 680 capture.

This full Mac run finished before the next Debian guest started. The benchmark completed 100,000 moves and redraws in 2,490 ms, with 87,736 bytes of peak scratch space and 3,641 bytes retained for the frame. It also completed six pseudoterminal samples.

### Reloading language servers while a save waits for formatting

K1 previously refused a reload if it would replace the formatter during a save or if a Save As was pending. At `a94bb8b`, K1 checks the proposed configuration first. A server that keeps the open document version can finish its request. If the server goes away, K1 checks the document revision and destination before completing the write. A newer edit cancels the pending save.

The [reload comparison](../tests/parity/format_reload.py) matched 18 histories and 124 document messages against isolated Rust `80d78e10`. It covered unchanged and invalid settings, added and removed servers, disabled language services, later edits, competing writes and undo. Before the diagnostic refresh change, 67 sanitizer tests passed, including 24 changes of server roles with two live processes and late replies.

The first wider comparison passed 13 of 14 groups, including 35 ordinary formatting histories, 22 multi-server cases and the 18 reload cases. The Agent provider group failed. Waiting until idle reproduced a missing diagnostic request for the hidden file `extra.rs` twice.

### Refreshing diagnostics for hidden Agent edits

At `b47dd58`, K1 requests fresh diagnostics on each attached server after advancing a hidden document’s version. The development candidate included the pending save changes from `a94bb8b`. The [provider comparison](../tests/parity/agent_providers.py) now waits for diagnostic requests for both files before undo.

Four Rust trials showed both request orders after the same edit. The driver permits only an adjacent swap of the two otherwise identical requests for those files immediately after both version 2 changes. A strict two-history sample failed on two such swaps.

Each comparison checked six histories, 44 Agent replies, 113 document messages and ten undos per editor. There were six swapped pairs against isolated Rust `80d78e10` and four against the published 0.17.0 terminal. The separate [Agent language rerun](../tests/parity/agent_language.py) against the isolated build matched 192 replies, 20 screens and 43 rename messages.

### Choosing a language server for each Agent operation

At `931f12c` (tree `8c9561ea`), the Agent chooses a server that supports the requested operation. Rename previews retain the server instance, project root and document version across a change in server order. K1 checks for stale work before applying an edit, keeps hidden documents in sync and lets each file undo its own changes.

The first run timed out waiting for a diagnostic request. After the first fix, all four initial cases differed on diagnostics. All four later differed on context or document messages. A follow-up case counted four diagnostics instead of three when JSON keys arrived in a different order. The [combined diagnostics](../services/lsp-reports.k1) now ignore object key order when checking duplicates and preserve each server’s original data for code actions.

The optimized Mac build passed 20 groups against isolated Rust `80d78e10` and eight against the published 0.17.0 terminal. Both runs included the 22 [server attachment cases](../tests/parity/multi_servers.py) and six new [Agent histories](../tests/parity/agent_providers.py). Those six matched 44 Agent replies, 85 document messages and ten undo checks per editor. The build passed 50 focused sanitizer checks. The 78 process tests passed before the last change to key comparison.

**Cost of tracking duplicate reports.** Two optimized intermediate builds before the key-order fix received the same 512 diagnostics from each of two servers. On Apple Silicon, 11 alternating pairs after warm-up timed 64 calls to update reports for a simulated one-character replacement. Median time fell from 35.771 to 3.666 ms. The first call reserved 192,112 bytes of scratch space in the earlier build and 4,096 in the later one.

A Debian guest was busy during this test. The measurements cover only the report update function. The [final regression test](../tests/companions.k1) alternates 32 actual insertions and removals before the diagnostic ranges and checks that scratch storage stays within the initial page.

### Upstream source review of picker and selection changes

On December 24 at 03:31 UTC, GitHub marked four [previously recorded issues](#rust-red-bugs) closed as completed. They cover Document Symbols input (#546), unavailable pickers (#547), Vim line endings (#549) and Visual Block selection (#550).

At 03:45–03:46 UTC, upstream main pointed to [`3d23e0d8`](https://github.com/codersauce/red/commit/3d23e0d852a6859823ead110951f084b4c7bf5bf) from [PR #572](https://github.com/codersauce/red/pull/572). The review covered 17 source files. No executable comparison ran at that revision. On the unmodified source, `cargo tree --locked` still required Wasmtime 48.0.12. The isolated build at `df7fd7f5` still required Vimlet 0.2.2. The [active inventory](#current-editor-inventory) stays at `80d78e10`.

Upstream main still pointed to `3d23e0d8` at 04:46 and 06:45:43 UTC. The isolated check still lacked Vimlet 0.2.2, and the full `cargo tree --locked` check remained blocked on Wasmtime 48.0.12 at 04:47 UTC. The configured registry still lacked both versions at 06:45–06:46 UTC.

### Looking up language server positions in mixed line endings

At `bab435c` (tree `d9d036e3`), K1 keeps the editor’s LF row index. For documents with a standalone carriage return, a [second index](../document/line-ranges.k1) records the language server row and its start after each complete KiB scanned. Edits and undo invalidate the affected part of the index. A carriage return next to an edit can gain or lose its paired LF.

The optimized Mac build ran eight [definition jump histories](../tests/parity/definition_positions.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Three matched directly. Five used independent checks of the UTF-16 position, the caret and the character deleted. The local server recorded 16 changes and 16 saves per editor in each comparison. With `--strict`, the isolated run showed five differences.

A separate [synchronization run](../tests/parity/line_sync.py) against `80d78e10` matched 14 histories directly and checked two corrected positions, with 32 changes and 32 saves per editor. The development build passed `make check`, three process tests and 65 focused sanitizer checks. The [index tests](../tests/lsp-lines.k1) included a comparison with a linear scan, 20 edits replayed in both directions and a check that storage shrank after removing 2 MiB.

**Time spent looking up positions.** An optimized Apple Silicon test warmed the index with a round trip to the end of the file. After one warm-up, 11 alternating pairs measured the following medians. The 360,453-byte input began with `head` and a bare CR, followed by 32,768 rows of `abc💡de` ending in CRLF. Replacing the bare CR with CRLF gave a 360,454-byte control.

| Work per trial | `b57e41b` | `bab435c` |
| --- | ---: | ---: |
| 128 round trips from byte offset to server position and back in the last 2,048 rows | 88.321833 ms | 0.121458 ms |
| 32 alternating `b` and `z` replacements in the last content row, checking each position | 23.271333 ms | 0.066833 ms |
| 128 lookups in the CRLF-only control | 0.011958 ms | 0.011541 ms |

A Debian guest was busy during the tests. The measurements excluded document construction, rendering and transport. They do not measure typing latency.

### Reading fractional split sizes during Windows recovery

The first cleanup fixture at `ddb0b24` used parent directories that failed the privacy check. With private directories, the worker reached a separate failure while reading a split ratio of `0.5`. Under Wine 8, only the three decimal cases failed in nine diagnostic trials.

The [compiler field log](../meta/k1_fieldlog) traces the crash to how Win64 returns a C structure. The caller expected the parser’s 16-byte result in registers, but the parser needed a pointer to storage for that result. At `b57e41b`, the Windows compiler patch follows the Win64 calling convention at the C boundary and handles vectors separately. Calls within K1 keep their existing convention.

In the [24-folder recovery test](../tests/windows_smoke.py), the original executable exited with status 1. An intermediate patch returned 0 and passed all nine diagnostic variants. The final build passed static checks and ran under Wine 8 with Symbola.

- Of 24 private split snapshots, cleanup removed only the two eligible clean stores. The other 22 kept their original bytes and ownership markers. A separate 26-folder check removed only folders 20, 21 and 24.
- Seven input hashes matched on three checks. The console, Helix, Lua, session owner and desktop checks passed. Both PNG digests matched, covering the 1072 × 634 frame and 160 × 168 picture. The picture also passed pixel checks.
- The CLI checks covered seven file associations, Lua captures, the instruction limit, an invalid callback and a 131,333-byte tool.

The local K1 `ffi_abi_test` harness checked aggregates, callbacks, vectors, globals and extra double-precision cases in ordinary and optimized builds. Native Windows execution remains unverified.

**First frozen Mac run at `b57e41b`.** The terminal (`15ec25910dc8`) passed 22 keyboard cases, 861 ordinary and 861 optimized tests, and 63 replays. The 546 process tests took 268.329 seconds, with 542 passes, three skips and one failure. The [workspace tab test](../tests/workspace_test.py) typed `wq` into the file while still in Insert mode. The run stopped before sanitizer checks.

The same executable passed 16 ordinary repeats. Forcing a resize before Escape reproduced the failure ten times in ten attempts. All four raw input probes showed Alt-colon. Waiting for the mode changes passed ten of ten trials. The test-only change at `26c15b5` waits for the expanded tab at column 5, then for Normal mode before sending `:wq`. It compares every saved byte against the original prefixed by four spaces. All 18 forced resizes and 18 ordinary repeats passed on the unchanged binary.

**Mac retry at `b57e41b`.** Only `tests/workspace_test.py` came from `26c15b5`. The terminal digest (`15ec25910dc8`) matched before and after the retry. The full process suite passed with 543 passes and three skips in 255.768 seconds. All 861 sanitizer tests passed. The signed desktop build passed strict signature verification and a hidden AppKit test with a 1080 × 680 capture.

On a busy host, 100,000 redraws took 4,789 ms. The maximum sampled scratch use was 87,736 bytes, and the retained frame used 3,641 bytes. The benchmark also completed six pseudoterminal samples.

### Finding an invalid shortcut inside a key group

At `1023f1c`, `--check-config` reports the line and byte column of the invalid key inside a nested TOML group. For example, in `Q={a="MoveUp",b="Nope"}`, the diagnostic points to `b` at byte column 15. The scanner skips examples inside multiline strings and follows groups across lines.

Valid bindings already worked alongside invalid ones. In the [live test](../tests/cli_test.py), pressing `ja` moved the cursor from row 3 to row 2 at column 1 and left the file unchanged. Ten group fixtures checked valid actions, inherited bindings and error locations. Three more examples covered a commented heading, a multiline group and an embedded settings example.

The Mac development build passed 23 focused sanitizer checks. The process suite had 43 passes and one skip. The comparison with isolated Rust `80d78e10` covered 370 settings checks and 210 matching [styled configuration screens](../tests/parity/config_diagnostics.py).

### Preserving unsaved work during Agent writes

Following the source review of #571, K1 added an explicit [check for unsaved edits](../services/agent-unsaved.k1) at `8e62d52`. If a proposed full-file write would replace an edited buffer with its last saved contents, K1 refuses the write before comparing character ranges.

The previous code already rejected that restoration for all 19,834 unequal pairs among 20,000 generated inputs. The new check makes the rule explicit. On the Mac development build, 14 sanitizer checks and 11 [Agent write tests](../tests/agent_writes_test.py) passed, including cases with repeated lines. This was a K1 check following source review. The Rust comparison target remained `80d78e10`.

### Stopping automated edits after a failed definition jump

At `ddb0b24`, Vim, Helix and Lua share a warning when no server can handle a definition jump. K1 sends a definition request only to a server that advertises support. An unavailable jump stops the rest of a mapping or macro. The next interactive edit and both directions of jump history remain available.

At `279f8da`, 36 of 39 comparison groups passed against isolated Rust `80d78e10`. Eight Helix warnings and one Lua warning were missing. A separate Helix capture lacked the Diagnostics header. Three unchanged repeats of seven diagnostic cases passed. Delaying one terminal write by 290 ms showed the header missing on frame six and present on frame eight. Waiting for the header gave frame eight on both observations. All six diagnostic groups passed on the same executable. The original early capture has no confirmed cause.

The Mac development build at `ddb0b24` matched all 53 [navigation and diagnostic screens](../tests/parity/helix_language.py) and all six [Lua screens](../tests/parity/lua_language.py). The test server for the successful case now advertises definition support. The tests recorded one request. The build passed 31 process tests and 29 focused sanitizer checks.

The frozen Apple Silicon archive at `ddb0b24` (terminal digest prefix `0eaf6e5a414a`) passed its self-check, 859 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 198.475 seconds, with 538 passes and three skips out of 541. The desktop build passed strict signature verification and the hidden AppKit check with a 1080 × 680 capture. The benchmark ran under load.

The same frozen Mac binary passed all 39 groups against isolated Rust `80d78e10`. The earlier 36-of-39 run used `279f8da`.

| Check | Coverage on `ddb0b24` |
| --- | --- |
| [Helix language features](../tests/parity/helix_language.py) | 167 histories, 948 direct screen matches, six separate #535 checks, 162 requests and 68 saves |
| [Formatting on save](../tests/parity/format_save.py) | 35 workflows and 251 messages |
| [Tool selection](../tests/parity/tool_selection.py) | 56 workflows, 37 formatter calls and 17 server opens |
| [Lua](../tests/parity/lua_language.py) | 56 screens and 51 requests |
| [Agent](../tests/parity/agent_language.py) | 192 replies, 20 screens and 43 rename messages |
| Diagnostics | 42 of 42 screens |

**First Debian run at `ddb0b24`.** The exported terminal (`b6264705478a`) passed 858 ordinary and 858 optimized tests, 22 keyboard cases and 63 replays. The 541 process tests took 875.582 seconds, with 523 passes, two skips and 16 assertion timeouts. These affected 15 methods across conversation, Copilot, Explore and language tests. One method timed out in two subcases. The run stopped before sanitizer and packaging checks. Other work was running under high load, but the cause of the timeouts remains unknown.

**Debian retry with four virtual CPUs.** A fresh guest used the original `ddb0b24` executable (`b6264705478a`), tests and deadlines. Of the 15 focused methods, 13 passed in 71.471 seconds and two Agent waits timed out again. The full rerun took 722.670 seconds, with 523 passes, two skips and 16 failures. Only one failing method appeared in both full runs.

Thirteen assertions timed out, two cases reported `Stopped agent. Timed out` and one `--self-check --no-typecheck` subprocess exceeded its deadline. The cause remains unknown. Separately, all 858 sanitizer tests, both self-checks and 22 keyboard cases passed. The verified package (`b1b2821dbd9a`) contained the same executable. All 63 replays passed before and after installation.

**Debian process tests with one virtual CPU.** The same executable ran only the process suite in 1,703.539 seconds. It had 439 passes, two skips and 100 failures. Of those, 99 were assertion timeouts and one concerned raw Mermaid source. The cause remains under review.

**Debian process suite recovery.** A fresh Debian 12 x86-64 QEMU guest with four virtual CPUs ran the original `ddb0b24` tests with unchanged deadlines. The terminal digest (`b6264705478a`) matched before and after the run. Of 541 tests, 539 passed and two skipped in 450.998 seconds. Zsh was unavailable and the Finder check applies only to macOS. The guest reported `PROCESS_SUITE_OK`.

This retry covered only the process suite. The build, sanitizer and package checks came from the earlier runs. The causes of the three unsuccessful process runs remain unconfirmed.

**Checking when Mermaid has rendered.** All 18 unchanged Mac trials at `ddb0b24` showed the diagram. A [simulated missed parse](../tests/markdown-images.k1) showed why checking a node label alone can be misleading. The raw source already contained every label. One idle tick later the editor drew boxes around the labels. Both focused sanitizer checks passed. The original Debian failure remains unexplained.

The test-only change at `bce9c44` makes the [driver](../tests/markdown_test.py) wait for borders around the labels. It keeps the original deadline and checks source visibility, the narrow layout and the saved bytes. All 24 repeats passed on each unchanged Mac executable, `ddb0b24` and `81a0f24`. The frozen `81a0f24` terminal also matched 17 Markdown block screens against isolated Rust `80d78e10`.

**Other platforms at `ddb0b24`.** The Intel Mac terminal and desktop passed static signature checks. Windows x64 passed static checks. Under Wine 8 with Symbola, the first console probe exited with status 1 after reporting mode 152. On the next boot, the same guest image passed the bundled checks, seven language associations and new Lua rule, timeout and `CFG401` checks. Seven input hashes matched on three checks. Both frame hashes and the picture’s pixels passed verification. A separate cleanup check failed. See the [Win64 recovery fix and rerun](#reading-fractional-split-sizes-during-windows-recovery).

At 02:46 UTC on December 24, upstream main still pointed to `7987e073`. The configured registry still lacked Wasmtime 48.0.12 and Vimlet 0.2.2. The full Rust build was blocked at the time.

### Sending edits to every matching language server

At `279f8da` (tree `5d41bb0a`), every enabled server matching the exact filename receives the document and its unsaved changes. If no filename matches, K1 uses all matching extensions. This includes servers from installed language packs. Named servers run in alphabetical order. A selected profile keeps its primary and enabled companions in profile order. Formatting uses the first ready server that supports it. Set `lsp.enabled = false` to disable language servers.

Initially only one of two matching servers received changes. The first revision passed 13 of 14 cases but skipped formatting when only the second server supported it. Another trial saw a duplicate `didOpen` on reload. K1 now preserves each surviving server’s language ID, version, document copy and pending diagnostic requests.

The optimized Mac build ran [22 histories](../tests/parity/multi_servers.py) against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. Each comparison matched 43 attachments, 232 document notifications, six formatting requests and 44 saves. The checks covered a local language pack, aliases, duplicate rules, disabled servers, Save As with both servers and reloads with unsaved edits.

All 66 language, Agent and tool process tests and 67 focused sanitizer checks passed. The [server ownership checks](../tests/companions.k1) included 48 moves between primary and companion roles and verified combined diagnostics.

### Evaluating filetype rules in isolated Lua states

At `a63fa3f` (tree `c951b813`), a configured `[[filetypes.rules]]` callback can choose a filetype from the normalized path, the first 16 pattern captures and up to 100 lines or 16 KiB of text, whichever comes first. Returning `true` selects the rule’s filetype. A valid name selects that filetype directly. Other results and runtime errors let detection continue.

K1 compiles rules when validating settings. Each invocation gets a [fresh Lua state](../services/filetype-lua.k1) with a 1 MiB heap and a 50,000-instruction limit. The available utilities exclude file, process, network, module loading and editor APIs. A [worker](../services/filetype-worker.k1) runs off the input thread, with a 2 MiB request limit and a 1.5-second deadline per batch.

In the [editing checks](../tests/parity/filetype_callbacks.py), changing `kind=toml` to `kind=lua` in `build.settings` changed the detected language. Undo restored TOML. An explicit Rust selection stayed active while the syntax picker showed the cached automatic choice. [Lifecycle tests](../tests/filetype-callbacks.k1) covered 32 pairs of fresh states and stale replies after edits, manual selection, reload and closure.

The optimized Mac candidate matched 74 CLI reports, eight expected validation failures, 45 styled screens and ten saves against each of isolated Rust `80d78e10` and the published 0.17.0 terminal. It passed 99 focused sanitizer checks. The process run had 56 passes and two skips. An earlier development build separately checked 6,428 CLI reports and 3,352 standard-input reports.

The frozen Apple Silicon archive at `a63fa3f` (terminal digest prefix `86288e888e27`) passed `make check verify sanitize desktop bench` with a Debian guest active. The self-check, 856 tests per runtime configuration, 22 keyboard cases and 63 terminal replays passed. The 538 process tests took 162.499 seconds, with 535 passes and three skips. The desktop build passed strict signature verification and the hidden AppKit check with a 1080 × 680 capture.

### Keeping the newest 20 recovery snapshots

At `a8e4202` (tree `4324b345`), a background worker checks ordinary K1 recovery folders at startup. It always keeps the 20 most recently written snapshots. Outside that set, a folder without an ownership file gets a 30-day grace period. A clean folder with an ownership file can be removed sooner if the editor can acquire its lock.

The [cleanup code](../sessions/cleanup.k1) checks ownership, links, the latest snapshot and any previous generation before removing files. It preserves unsaved work, active or detached sessions, damaged or unfamiliar folders and imported Rust data.

The [startup comparison](../tests/parity/session_cleanup.py) used 32 disposable folders per editor. K1 initially retained them all. After the change, K1 and isolated Rust `80d78e10` removed the same three folders and left the others’ contents unchanged. Both removed a previously locked folder on the next start after its owner released it. The [ownership check](../tests/parity/ownership.py) confirmed that the imported Rust store stayed unchanged.

The Mac development build passed 41 session and cleanup process tests and 13 focused sanitizer checks. The [boundary tests](../tests/cleanup.k1) included 32 attempts while a lock was held, a replacement with identical bytes and a one-nanosecond difference at the grace period boundary.

The frozen Apple Silicon archive (`afec06f4a3fd`) passed `make check verify sanitize desktop bench`, its self-check, 22 keyboard cases, 63 terminal replays and 852 tests per runtime configuration. The 537 process tests took 281.922 seconds, with 534 passes and three skips. Strict signature verification and the hidden AppKit check passed with a 1080 × 680 capture. A guest and other host activity overlapped the trials.

**Reference check on December 24.** At 01:46 UTC upstream main had reached `7987e073` (#571), five commits and eight files beyond `df7fd7f5`. At 01:49 UTC the unmodified locked build still needed Wasmtime 48.0.12. The isolated build of `df7fd7f5` still needed Vimlet 0.2.2. The comparison target remained `80d78e10`.

### Waiting for the editor to finish a command

In the first Mac comparison of frozen K1 `d75eddc` with isolated Rust `80d78e10`, 111 of 118 core groups and 26 of 27 theme groups passed. Some captures showed earlier syntax, preferences, register contents or pasted text. One Rust `ChangeToLineEnd` case read the previous save a second time.

A separate diagnostic delayed one terminal input by 285 ms in each of six histories. All six produced different screens despite identical saved bytes. Two still differed after the first timing adjustments. Once the driver waited for the editor’s replies, all six matched. This experiment leaves the original causes open, including two color differences during long input.

The test-only changes at `71428b3` wait for picker transitions, register output, formatted text and completed writes. They keep the original input batches, the first-frame modeline check and the file comparisons. The pseudoterminal tests saved files in private temporary directories and used a local language server for formatting. They left the system clipboard untouched.

- On the same executable, seven focused groups passed across 52 histories, with 24 syntax, 20 mapped edit and eight theme workflows.
- In a wider [theme retry](../tests/parity/theme_picker.py), the driver waited for another picker when Enter toggled a setting. Limiting the wait to the light and dark theme rows gave 78 matching screens and 78 matching configuration states across 11 cases.
- The [paste formatting checks](../tests/parity/paste_format.py) covered 47 histories, 307 screens, 141 saves and 43 requests, including two independent ordering checks.
- The [register checks](../tests/parity/mapped_registers.py) caught two more early captures before all 27 histories matched, including 189 screens and 81 saves.

### Keeping whole lines and the paste cursor together

At `8e277c4`, a linewise register and its clipboard write carry the same text. K1 keeps an existing LF or CRLF and adds one LF when a nonempty line lacks a terminator. Before the change, seven of 15 clipboard writes and three `DeleteCurrentLine` key states differed. At `e6dd997`, blank rows still affected 15 motion states and 65 prose states. At `d75eddc`, changing a blank row keeps the separator, while a direct copy of an empty range stays empty.

At `f0ddcf1`, K1 compensates for indentation changes when placing the caret on pasted text. In the `3jyy3jVp` case, the caret moved from row 8, column 3 to the intended row 7, column 5. Five of nine probes matched initially. All nine matched after the fix.

The frozen Apple Silicon build at `d75eddc` ran against isolated Rust `80d78e10`.

- The [paste cursor tests](../tests/parity/paste_cursor.py) covered eight histories, 64 matching screens and 32 saves. They tried `p` and `P` with LF and CRLF, deleted the character under the caret and undid each change.
- The [linewise register tests](../tests/parity/line_registers.py) covered 18 histories, 197 direct screen matches and 19 separately checked edit targets. The 36 saves included three checks that `ChangeCurrentLine` kept text on the intended final row. All 18 clipboard writes went to an in-memory client.

The blank-row fix passed 70 focused checks and 16 register, clipboard and paste groups. Thirteen suites compared the state after each key against the `80d78e10` reference driver, with 28,382 direct matches and 116 separate checks.

### Distinguishing editor rows from language server positions

At `64fbbf8`, editing, highlighting and filetype detection share an index of LF boundaries. CRLF stays together. A lone carriage return stays visible inside the editor row. K1 translates positions separately for language servers, which treat that character as a line break. The first run passed 834 of 839 tests. Five older CR expectations were replaced with checks that distinguish embedded controls from LF boundaries.

The frozen `d75eddc` comparisons against `80d78e10` covered three paths.

| Check | Direct matches | Independently checked | Saved data |
| --- | ---: | --- | --- |
| [Line endings](../tests/parity/line_endings.py), 32 histories | 99 screens | 93 screens | 64 saves, including one visible CRLF target for #549 |
| [Visible control characters](../tests/parity/control_targets.py) | 52 screens | 208 screens | 104 saves |
| [Language server positions](../tests/parity/line_sync.py) | 14 histories | Two histories with a lone CR | 32 `didChange` and 32 `didSave` messages per editor |

The local server test replayed the changes independently and compared the reconstructed document with the saved bytes after editing and undo.

### Reading tmux configuration and backup names

At `e6dd997`, K1 follows quotes, comments and format expressions across lines in tmux settings. Three filenames initially opened as plain text. The [scanner checks](../tests/tmux.k1) covered 143 Neovim ranges with LF and CRLF. The first 12 RPM backup and XHTML filetype cases had seven mismatches. All 12 then matched.

Against isolated Rust `80d78e10`, the frozen `d75eddc` terminal matched 141 screens and four saves across 25 [tmux histories](../tests/parity/tmux_syntax.py), including picker and preview cases. The [filetype comparison](../tests/parity/filetype_reports.py) matched 6,428 CLI reports and 3,352 standard-input reports. Separate settings runs covered 370, 628 and 134 checks. The [CLI checks](../tests/parity/cli_reports.py) covered 125 help routes, 101 argument lists and 108 stream and environment cases. The [key checks](../tests/parity/key_reports.py) covered 46 terminal streams and 148 reports.

At `81ed6e3`, invalid foreground and background colors identify the bad value and leave the current theme in place. Seven of nine initial probes differed. Three isolated groups then matched 45 screens and 45 configuration states with no writes. Eight process tests passed.

### Verifying the December 24 builds

The updated reference checks covered 396 public actions, including 238 unit action names, and 199 runtime assets. Both Apple Silicon archives passed their self-checks, 22 keyboard cases and 63 terminal replays.

| Apple Silicon revision | Tests per runtime configuration | Process suite |
| --- | ---: | --- |
| `e6dd997`, before the blank-row fix | 849 | 531 passed and three skipped in 180.041 seconds |
| `d75eddc`, digest prefix `a6902da9e05e` | 850 | 531 passed and three skipped in 191.519 seconds |

The first desktop check at `d75eddc` ran before the bundle existed. Both packaged apps passed strict signature verification and hidden AppKit checks with 1080 × 680 captures. The `d75eddc` benchmark ran alongside a guest and other checks.

**Earlier Debian build at `17c85be`.** The QEMU guest had loopback enabled and no external network interface. It passed its self-check, 22 keyboard cases and 838 tests per runtime configuration. Of 533 process tests, 531 passed and two skipped in 390.758 seconds. Package checks passed for archive `91bdd0d2878b`. The built and packaged terminals had the same digest prefix (`ae2ce3849b51`) and each passed all 63 replays.

**Debian x86-64 at `d75eddc`.** All 1,692 source files matched the frozen export. The QEMU guest used loopback with no external network interface. It passed its self-check, 22 keyboard cases and 849 tests in each of the ordinary, optimized and sanitized runs. The process suite took 435.914 seconds, with 532 passes and two skips out of 534. Zsh was unavailable and the Trash restore check applies only to macOS.

ELF and package checks passed. The exported executable (`cd17818d1bfc`) matched the copy in the verified archive (`e1b7b4ad5c7a`). Both the built and installed terminals passed all 63 replays.

## 23 December 2026

### Blending custom themes across text, selections and previews

At `dbdec44` (tree `c28f9ef3`), K1 keeps the theme’s declared background separate from the color visible after blending. The [custom theme tests](../tests/parity/theme_canvas.py) follow the cursor into a comment, select text and leave the selection in Vim and Helix. They cover translucent backgrounds, missing colors, copied scopes, scope arrays and comma-separated strings. The [picker tests](../tests/parity/theme_picker.py) check the saved choice during previews, cancellation and acceptance.

Initially, 32 of 40 histories differed. An intermediate build passed 54 of 58 groups. Differences included transparent tokens on the active row in both modes, a tinted split and a stale message in the driver. The final Mac development build passed `make check`, 839 sanitizer tests and 79 process tests. Lifetime checks covered 32 theme replacements.

| Reference | Comparison groups | Custom screens | Picker screens and saved states | Setting updates | Divider checks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Isolated Rust `a9af0d1f` | 59 of 59 | 504 across 126 histories | 380 of each | 28 | 438 columns across 146 themes |
| Published 0.17.0, focused run | 12 of 12 | 160 | 80 of each | 10 | 36 |

The isolated run also covered 268 bracket checks, 90 custom highlight screens, 255 Lua replies, 21 screens and 15 settings and event checks. A separate earlier candidate matched all 504 custom screens against the release.

The frozen Apple Silicon archive at `dbdec44` (terminal digest prefix `a2df9136612d`) passed its self-check, 22 keyboard cases, 63 terminal replays and 839 tests in each of the ordinary, optimized and sanitized runs. The process suite took 148.112 seconds, with 530 passes and three skips. The desktop build passed strict signature verification and hidden AppKit input, tree and capture checks.

The typing benchmark ran with a guest active. Each sample covered 64 keystrokes and measured time to pseudoterminal output, excluding display time.

| File size | Terminal | Median | 95th percentile |
| --- | ---: | ---: | ---: |
| 1 MiB | 80 × 24 | 0.075 ms | 0.112 ms |
| 1 MiB | 160 × 50 | 0.123 ms | 0.144 ms |
| 10 MiB | 80 × 24 | 0.074 ms | 0.100 ms |
| 10 MiB | 160 × 50 | 0.157 ms | 0.197 ms |

The Intel Mac and Windows x64 builds at `dbdec44` passed static checks. Under Wine 8 with Symbola, all six file hashes matched. The Windows smoke test passed, including the private console, Helix pipe, Lua file operations and sessions. The exported frame (`f6656ca16073`) and picture (`6cd401f44256`) were verified, including the picture’s colors, orientation, transparency and seams. The tools checks and seven filetype reports passed. Neither Intel Mac nor Windows had a native run.

### Running a declared Lua command during startup

At `e4aca1f`, K1 gives priority to a plugin that is ready to handle a command. If a configured Lua worker has declared the command during its handshake and is still starting, K1 can queue the command. The [ownership tests](../tests/plugin-requests.k1) check that failed workers and replacement candidates cannot take the command and that a document change cancels it before dispatch.

In a Mac test copy of `2d46c8a`, delaying the test plugin by 550 ms reproduced the unknown `NotesOpen` command in three of three trials. Waiting for the plugin to store its `editor:ready` flag still failed nine times in ten. The revised test also waits for the panel to have focus before typing. With the queue change, all 16 delayed trials passed. This experiment leaves the cause of the original Debian failure open.

The Mac candidate (`06b7014aec2d`) included the `53199a2` polling changes. It passed `make check`, its self-check, 69 sanitizer tests and 54 process tests.

The same development candidate passed 19 of 19 comparison groups against isolated Rust `a9af0d1f`. Coverage included 86 command screens and four replies, 133 status screens, 148 reload screens and 86 snapshots, and 256 dependency screens. The [failure tests](../tests/parity/plugin_failures.py) still matched 42 of 46 screens directly. Four host tracebacks differed and all 11 source jumps matched. The macro protection check passed.

### Checking Tree-sitter conditions before selecting an edit

At `ac54375` (tree `e26d8fad`), structural editing, indentation and highlighting share the [Tree-sitter predicate checks](../services/syntax-predicates.k1). K1 validates arguments and regular expressions before adopting a grammar. It compares captured text in pairs. An `any-` condition requires at least one qualifying capture. Custom highlight names use the active theme.

The Mac development build passed `make check`, all 834 sanitizer tests and eight focused grammar tests. Against each of isolated Rust `a9af0d1f` and the published 0.17.0 terminal, it matched 114 configuration checks, 456 filetype reports, 114 indentation reports and 15 additional conditional indentation cases. All 90 [custom highlight screens](../tests/parity/query_highlights.py) matched across three themes. The initial explicit style had differed on all six screens.

The [custom text object tests](../tests/parity/query_predicates.py) covered 108 screens and 54 file comparisons per reference. Eighteen cases matched directly. Nine used a second Rust query to check the intended range. Without those controls, `--strict` against isolated Rust reported 22 differing screens and nine differing first saves. All nine undo results matched.

Both references matched 103 [structural editing histories](../tests/parity/vim_structure.py), 591 screens and 206 saves. All 19 groups covering those histories and the custom predicates passed against the release. The wider isolated run passed 46 groups, including 973 source screens.

**Waiting for a fresh save.** The first release comparison passed 25 of 26 groups. One Rust capture still showed the previous call list. After waiting for the modified marker, 18 of 19 groups passed, with one K1 read of the previous save after undo. Delaying the client reproduced that stale read six times in six attempts per editor, compared with zero of six at normal speed. This did not establish the cause of the original misses.

At `9f9e3db`, the driver checks for a completed edit and waits for a new save notice and changed bytes on disk. All 24 delayed and ordinary checks passed. The [mouse drag checks](../tests/parity/mouse_scroll.py) using the same wait matched 36 screens and 24 saves.

### Draining plugin output between input checks

**First frozen Mac run at `ac54375`.** The terminal (`016f25d4000c`) passed 834 ordinary and 834 optimized tests. The 533 process tests took 259.969 seconds, with 529 passes, three skips and one failure in [`test_raw_output_overflow`](../tests/plugin_process_test.py). The run stopped before the sanitizer suite.

The same executable failed four of eight isolated repeats under load. With a 20-second observation window instead of the usual four seconds, all 14 diagnostic trials received the expected warning about raw output exceeding 2,097,152 bytes. The cause remains open.

All 12 instrumented Mac trials received the full 2,400,001 bytes. In one slow trial the writer took 4.26 seconds. The editor received data in 4,030 polls of at most 4,096 bytes each. Fast trials took 37 polls of up to 65,536 bytes each.

At `53199a2`, the [event loop](../services/loop.k1) remembers whether the last read or write moved data. It checks input between chunks and briefly waits if the producer stalls. Paused workers and full queues keep the normal idle wait. Five sanitizer checks, 33 process tests and 20 repeats of the overflow test passed with its original four-second deadline.

In 16 alternating Mac pairs, the median elapsed time from submitting `Probe` after the first command frame to observing both the exit status and overflow notice was 100.0 ms at `ac54375` and 85.6 ms on the `53199a2` candidate (`0fbf02b3c0af`). The median decrease within pairs was 12.8 ms. Host load fell and both builds met the deadline in every pair. These trials leave the original timeout unexplained.

**Reference check at 23:46 UTC.** Upstream main had advanced 25 commits to `80d78e10`, with 72 files changed. A separate candidate inventory added 61 normalized test names and removed 12, bringing its editor count to 6,308. The active inventory and comparisons stayed at `a9af0d1f` with 6,259 entries. The full locked builds of both revisions still could not resolve Wasmtime 48.0.12 at 23:46–23:47 UTC.

The separate comparison terminal at `80d78e10` built in 18 minutes 13 seconds and reported version 0.17.0 (digest prefix `a2a0fabe082a`). All 503 retained package identities and checksums matched the 817-entry lockfile. The full locked build was blocked until the [December 24 dependency update](#updated-rust-dependency-check).

### Keeping working language rules after a failed reload

At `2d46c8a` (tree `4246a1c8`), startup skips a bad language definition and keeps valid ones. An invalid replacement during `:languages reload` leaves the previous rules in place. The [reload test](../tests/languages_reload_test.py) checked that a draft kept its comment rules and undo history until a corrected definition took effect. Across 30 rejected reloads, K1 kept one warning and cleared it after repair.

The Mac development build matched all 84 [grammar configuration checks](../tests/parity/grammar_definitions.py), 336 filetype reports and 48 new [diagnostic screens](../tests/parity/config_diagnostics.py) against each of isolated Rust `a9af0d1f` and the published 0.17.0 terminal. The driver compared exit status and both output streams for `--check-config`. It normalized only the configuration root and the executable name in the approval hint. The checks left the files intact and created no grammar approval or cache entry.

The development run passed 16 comparison groups, eight focused grammar tests and 832 sanitizer tests. The process suite had 88 passes and one Linux-only skip.

The frozen Apple Silicon archive at `2d46c8a` (terminal digest prefix `f4c6188f23d0`) passed `make check verify sanitize desktop bench` with a Debian guest active. The terminal passed its self-check, 832 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 154.690 seconds, with 530 passes and three skips. The desktop build passed strict signature verification and hidden AppKit checks for input, menus, saved bytes, undo, drafts, multiple carets, focus and tree navigation, including a 1080 × 680 capture.

**First Debian run at `2d46c8a`.** The guest terminal (`b7077fc24aef`) passed its self-check, 22 keyboard cases, 63 replays and 831 tests each in ordinary and optimized builds. The 533 process tests took 631.882 seconds, with 530 passes, two skips and one failure. Zsh was absent and the restore check applies only to macOS.

The [panel draft test](../tests/panel_draft_test.py) reported `NotesOpen` as an unknown command before the panel opened. Ten isolated repeats in a fresh guest passed on the same executable before any test changes. Host load reached 85 during the guest checks. The cause of the failure remains open.

**Second Debian process run.** The unchanged terminal (`b7077fc24aef`) repeated the checks and 63 replays. The original 533 process tests took 436.105 seconds, with 530 passes, two skips and one cleanup error. The panel test passed. The [wrapped setup footer test](../tests/language_tools_test.py) passed its assertions, then cleanup reported `Directory not empty`.

On the frozen Mac build at `2d46c8a`, the test server wrote its launch marker 145.5–190.7 ms after the test returned in all nine ordinary trials. The marker also arrived late in five delayed trials. The test-only change at `17c85be` checks that **Not now** leaves the server stopped, waits for the launch marker after **Use this server**, and quits before cleanup. All ten repeats, six delayed trials and 28 normal checks passed on Mac. The Debian cleanup error has no confirmed cause.

**Debian recovery at `2d46c8a`.** With the original terminal (`b7077fc24aef`), the retry used only `tests/language_tools_test.py` from `17c85be`. Five focused repeats passed. The full process suite then had 531 passes and two skips in 411.787 seconds. The self-check, 22 keyboard cases and all 831 sanitizer tests passed. The 831 ordinary and 831 optimized passes came from the original run.

The archive checksum matched (`b8ef7031ebf3`). The packaged terminal was byte-identical to the original. Both passed all 63 replays.

### Preserving Markdown line breaks on save

At `6f5b040`, K1 checks `formatting.trim_trailing_whitespace_exclude` against the destination filename. An ordinary save uses the name opened, including a symbolic link’s name. Save As uses the new name. If the name has no registered language, K1 falls back to the buffer’s editing language. With Markdown excluded, saving `sample.md` preserves the two trailing spaces that create a hard line break, even after `:syntax off`.

The first [save comparison](../tests/parity/trim_save.py) differed in eight of 13 cases against each Rust reference. The Mac development build (tree `de27c32c`, executable digest prefix `9673955812c2`) then matched all 96 byte checks in 40 workflows per reference against isolated Rust `a9af0d1f` and the published 0.17.0 terminal. The cases covered symbolic links, Save As, mixed LF and CRLF endings, and undo. The build passed 831 sanitizer tests and 71 process tests.

The same development executable passed all 47 groups against isolated Rust. These included 35 format-on-save workflows, 14 two-file workflows and 83 syntax picker workflows with 772 matching screens and 129 saves. A separate check of the modeline on line 2,201 matched ten screens and two saves against each Rust reference.

The frozen Apple Silicon archive at `6f5b040` (terminal digest prefix `00d453fde9d7`) passed `make check verify sanitize desktop bench`, its self-check, 831 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 167.429 seconds, with 526 passes and three skips. The signed AppKit build passed hidden-window checks for input, undo, Save All, multiple carets, drafts and focus, including a 1080 × 680 capture. The guest ran during the early checks and finished before the benchmark.

Both Windows x64 builds passed static DLL and resource checks. The Intel Mac build passed architecture and signature checks.

**Windows x64 under Wine 8 at `6f5b040`.** All six input hashes matched on three checks with Symbola in the guest. The smoke run covered files, private state, self-check, workers, console and Ex commands, Helix pipes, Lua file operations and session shutdown. Desktop settings, input, save, undo and tree checks passed. Verification covered the 1072 × 634 capture and a 160 × 168 picture’s orientation, colors, seams and transparency.

Ten additional CLI calls included an integrity check on a 131,333-byte tool and seven filetype reports with exact inputs. The final case used a 2,201-line file with CRLF endings and a Lua hint. Native Windows execution remains unverified.

Upstream main still pointed to `a9af0d1f` at 22:45:58 UTC. At 22:46 UTC the locked build still could not resolve Wasmtime 48.0.12.

### Showing the new language on the first redraw

In five trials at `cdfdc5c`, the first frame showing a complete Lua modeline on line 2,201 still showed the previous language. At `6bad55d` (tree `ed3af1fc`), K1 checks the [first and last lines](../services/live-filetype.k1) before painting the edit when the filetype depends only on those lines and they fit within 16 KiB. Larger reads and full scans of large documents wait for idle time.

K1 and isolated Rust `a9af0d1f` both showed Lua immediately in all five trials. Saves and undo matched. The [regression test](../tests/parity/syntax_picker.py) inspects the first complete frame even if the next redraw arrives in the same terminal read. It failed all three times on the earlier build and passed three times against each Rust reference after the fix.

An earlier run against the published 0.17.0 terminal passed four of five groups. One color differed after Escape. The difference recurred once in six retries. Forcing a 1 µs parser deadline colored `fn` purple in Lua in all four diagnostic trials. After the fix, all four default trials showed plain text and all four with `k1_lexical_highlighting = true` showed purple. The original color difference has no confirmed cause.

The optimized Mac candidate (`f768ae916760`) passed 829 sanitizer tests and nine process tests. Before the color fix, 9,768 filetype reports matched each reference. The final candidate passed 13 of 13 groups against isolated Rust, including 443 styled picker screens, 108 saves and 139 source screens. It passed eight of eight groups against the published terminal, including 377 picker screens and 88 saves. Both runs included language reloads.

**Detection cost on 100,001 lines.** After a warm-up, 14 alternating pairs timed 500 lookups in a 1,000,020-byte document. The median fell from 6.871 ms at `cdfdc5c` to 1.736 ms at `6bad55d`. The median saving within pairs was 5.135 ms. Scratch use per lookup fell from 33,328 to 688 bytes. This optimized test timed only the detector, with a guest running.

**Typing with the same two revisions.** The [typing test](../tools/latency.py) measured time from each keystroke to pseudoterminal output, excluding display time. Each run sent 64 keys and verified the saved bytes. The figures are the medians of the runs’ 50th and 95th percentiles in milliseconds.

| File | Terminal | Guest | `cdfdc5c` p50 | `cdfdc5c` p95 | `6bad55d` p50 | `6bad55d` p95 |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| Rust, 1 MiB | 80 × 24 | Active | 0.405 | 0.491 | 0.398 | 0.515 |
| Rust, 1 MiB | 80 × 24 | Off | 0.317 | 0.352 | 0.328 | 0.364 |
| Rust, 1 MiB | 160 × 50 | Active | 0.712 | 0.836 | 0.774 | 0.935 |
| Rust, 1 MiB | 160 × 50 | Off | 0.618 | 0.683 | 0.616 | 0.663 |
| Plain text, 10 MiB | 80 × 24 | Active | 0.129 | 0.196 | 0.112 | 0.146 |
| Plain text, 10 MiB | 80 × 24 | Off | 0.080 | 0.105 | 0.079 | 0.097 |
| Plain text, 10 MiB | 160 × 50 | Active | 0.178 | 0.377 | 0.188 | 0.243 |
| Plain text, 10 MiB | 160 × 50 | Off | 0.128 | 0.174 | 0.134 | 0.176 |

With the guest active, each row covered three alternating pairs of optimized runs, 24 runs in total. Host load fell from 20.06 to 17.19. The repeat without a guest or concurrent build used five alternating pairs per row, 40 runs in total. Load fell from 9.46 to 7.24. Neither sample showed a consistent change in typing time across the two revisions.

### Applying filetype overrides to reports and live edits

At `cdfdc5c`, K1 distinguishes explicit filename, extension and interpreter rules from language pack defaults. The [live language tests](../tests/parity/languages.py) remove and restore the `.sh` association while an unsaved first line names Lua. They also check comment edits and undo under built-in rules, a local pack, a user override and a manual syntax choice.

The optimized Mac candidate (tree `06144a95`, executable digest prefix `0973dfc8f00a`) matched **9,768 [filetype reports](../tests/parity/filetype_reports.py) per reference** against isolated Rust `a9af0d1f` and the published 0.17.0 terminal. It passed 825 sanitizer tests.

| Inputs | Reports per reference |
| --- | ---: |
| Earlier configured cases | 1,639 |
| Standard input | 3,352 |
| Overrides, rule priority and shell detection | 4,243 |
| Language pack | 420 |
| Rejected definitions and optional servers | 114 |

The first isolated run passed 58 of 60 groups. One capture lacked row 27 and two comparisons caught incomplete Insert input. The driver now waits for the requested screen dimensions and the full text sent. On the same binary, 26 workflows matched 276 screens and 40 saves per reference. The language reload checks also passed. A separate delay in updating the language after an edit on line 2,201 was [fixed at `6bad55d`](#showing-the-new-language-on-the-first-redraw).

The frozen Apple Silicon archive at `cdfdc5c` (terminal digest prefix `86714b68956b`) passed `make check verify sanitize desktop bench`, its self-check, 825 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 213.035 seconds, with 526 passes and three skips. The signature check and hidden AppKit checks passed, including saving, menus, editing, undo, directory input, two carets, late paste, focus and a 1080 × 680 capture. High host load and an active guest limit the usefulness of the benchmark for speed comparisons.

### Choosing which files reach a language server

At `d56c896`, Python and Blood keep their default extensions when only the server command changes. If the language specifies filenames or extensions, those rules replace the defaults. For example, a server configured for the exact filename `Program` no longer opens `doc.py` just because it was registered for Python. Formatters select files independently.

At `1cf05b2`, pressing Escape or choosing **Not now** hides the server setup link. Running `:LspSetup` later still finds the failed server through its notice until the problem is resolved or the notice is dismissed.

The two changes were tested separately on Mac against the same base, `ffdd2ec`. Each candidate ran against isolated Rust `a9af0d1f` and the published 0.17.0 terminal.

| Change and executable digest prefix | Matched per Rust reference | Local checks |
| --- | --- | --- |
| [File selection](../tests/parity/tool_selection.py), `f07832c1a115` | 56 workflows including 12 new cases, 37 formatter calls and 17 server opens | Check, build, eight sanitizer tests and 63 process tests |
| [Server setup](../tests/parity/language_tool_setup.py), `59ca38a76e72` | 29 CLI reports and 52 setup screens | Six sanitizer tests and 27 process tests |

**Debian x86-64 at `1cf05b2`.** All 1,670 source files matched the frozen export. The guest used only private loopback networking. The terminal passed its self-check, 22 keyboard cases and 821 tests per runtime configuration. The process suite took 476.121 seconds, with 526 passes and two skips. Zsh was absent and the Trash check applies only to macOS. Both the built and installed terminals passed all 63 replays. The archive checksum matched (`a1d6c1d8a58b`), and the packaged executable matched the original byte for byte (`73225fd81431`).

### Keeping editing rules when highlighting changes

At `03bf849` (tree `b4d715b2`), `:ft` opens the [syntax picker](../tests/parity/syntax_picker.py) with the detected filetype. In a Rust file, a `syn=toml` modeline changes the highlighter while comments and indentation still follow Rust rules. `:syntax off` keeps those editing rules too. Use `:syntax auto` to restore automatic highlighting.

The CLI and editor share a filetype detector. [Live checks](../services/live-filetype.k1) reuse the document’s line index. When the filename alone determines the language, K1 can check the first and last lines for possible modelines and skip a full scan. The two input paths were compared on 3,352 inputs. Helix takes its first indentation cues from the original document.

The first picker comparison matched 261 of 287 screens. Differences included grammar selection, configuration colors and F1 help. Before the editing rules changed, [INI and configuration highlighting](../tests/parity/config_highlights.py) improved from 878 to 938 matching screens out of 938 across 134 themes against isolated Rust `a9af0d1f`. In 12 early Vim editing workflows, 22 of 152 screens and nine of 48 saves differed. The first Helix run differed on 19 of 42 indentation choices.

The Mac development build matched all 72 picker and editing workflows against the published 0.17.0 terminal, including 638 styled screens and 107 saves. The isolated Rust comparison covered the 38 new histories, with 351 matching screens and 100 saves. All 49 [Helix indentation and undo cases](../tests/parity/helix_indent.py) matched each reference. The build passed `make check` and 820 sanitizer tests. Thirteen key suites matched 28,382 states directly and checked 116 separately.

**Cost of rechecking a filetype.** One optimized Mac binary alternated full detection with the check for modelines. Each file had one inserted `Z` and no modeline. After a warm-up, nine pairs of 1,000 lookups produced these median times. The text and number of live arenas stayed the same.

| File | Full detection per 1,000 lookups | Check first and last lines per 1,000 lookups |
| --- | ---: | ---: |
| Plain text, 2 KiB | 66.2614 ms | 0.0340 ms |
| Rust, 6 KiB | 76.8659 ms | 0.1848 ms |
| Markdown, 8 KiB | 86.9339 ms | 0.0165 ms |

Only the detector was timed. A Linux guest was running, and typing samples varied too much to establish a trend. At 21:46 UTC, upstream main still pointed to `a9af0d1f`. The locked build still could not resolve Wasmtime 48.0.12.

The frozen Apple Silicon archive at `03bf849` (terminal digest prefix `d332c5988a08`) passed `make check verify sanitize desktop bench`, including its self-check, 820 tests per configuration, 22 keyboard cases and 63 replays. Of 528 process tests, 525 passed and three skipped in 154.355 seconds. The signed AppKit build passed hidden-window checks for input, menus, two carets, undo, directory and tree navigation, saving, focus and drafts, with a 1080 × 680 capture. A guest and other comparisons ran during part of the validation.

A wider run used the Mac development executable built before the last test and documentation additions. All 122 groups passed against isolated Rust `a9af0d1f`. This covered all 72 picker workflows, 638 styled screens and 107 saves, as well as 44 tool workflows and Helix reflow with ten separate checks for visible control markers.

### Checking saved language tool choices

At `2c55ce3`, K1 checks the executable digest for individual tools and profiles. Use `--locate` to select a tool again if an older K1 record stored only its path. The [selection tests](../tests/parity/tool_choices.py) used inert local files. They checked a missing digest, a change to the last byte with the file size unchanged, restoring the original bytes and a path-only record.

An optional helper selection required an explicit profile. In the fixture, `--optional helper --yes` left the profile unchanged until the command also specified `--profile other`. An unmarked subdirectory shared the working directory’s language server. A project marker isolated the nested workspace. Two older test expectations were updated.

The final Mac candidate (tree `45c256f8`, executable digest prefix `d85a1dd10151`) ran separately against isolated Rust `a9af0d1f` and the published 0.17.0 release. Each comparison used temporary settings and local fixtures.

| Check | Coverage per reference |
| --- | --- |
| [Language commands](../tests/parity/language_commands.py) | 144 argument lists and 277 reports |
| Language tool commands | 212 argument lists and 424 reports |
| Configuration and standard input | 59 reports |
| [Indentation](../tests/parity/indent_commands.py) | 114 inputs with unchanged bytes |
| Tool choices | 62 reports |
| [Setup](../tests/parity/language_tool_setup.py) | 29 reports and 52 screens |
| Help and diagnostics | 125 terminal help routes, 101 argument lists with both pipes and terminals, 108 stream and environment checks |

For a filename containing `e` followed by U+0301, K1 and isolated Rust printed the combining accent literally. The published release escaped it in plain text. The structured JSON matched both references.

An earlier exploratory run matched 40 of 219 tool argument cases directly and found 160 status differences. Before cleanup, all 219 matched in pipes and terminals. This run predates the 212-list comparison above. The final candidate passed `make check`, its self-check, 30 focused sanitizer checks and 86 process tests, with one platform skip.

The Intel Mac build passed architecture and local signature checks. The Windows x64 build passed static checks and ran under Wine 8 with Symbola installed in the guest. The smoke test verified six input hashes, Vim and Helix filters in a private console, Lua file operations, session ownership and both desktop captures. Neither platform had a native run.

A separate Wine trial installed a local language pack and checked nine CLI calls, including a valid `language check-indent` and invalid arguments. The selected `tool.exe` contained 131,333 inert bytes. K1 recorded their SHA-256, flagged a last-byte replacement and recognized the restored file. Selecting a missing path left the saved choice unchanged.

### Choosing a language server or formatter independently of highlighting

At `1b68c28`, language servers use registered filenames or extensions. A modeline or content rule can change highlighting without starting a server. Python and Blood retain default file associations when only the server command is configured. The repository’s `tools/edit` helper explicitly enables the K1 server.

An external formatter first looks for a registered filename or extension. If neither matches, it checks a manual syntax choice and then a registered interpreter on the first line. The [interpreter check](../services/language-selectors.k1) accepts up to 512 Unicode scalars, including the line ending.

The initial `1f637d9` build differed on 257 of 1,639 [filetype reports](../tests/parity/filetype_reports.py). Before tool selection changed, a development build matched all 1,639 reports and two additional standard-input sets of 2,751 and 601 reports against both Rust references.

The final combined Mac candidate (tree `acf966b5`, executable digest prefix `7a90b146f20c`) matched the 1,639 reports against each of isolated Rust `a9af0d1f` and the published 0.17.0 release. This included 25 settings across 29 files, six across 72, two across 218 and 46 other reports. The [44 tool workflows](../tests/parity/tool_selection.py) checked edits, saves, undo and forced writes, with 29 formatter calls and 13 server opens per editor. The [reload checks](../tests/parity/languages.py) covered unsaved text, rejected rules and undoing a comment change.

An earlier sweep passed 32 of 34 groups. Running Vim search with the correct state driver matched 1,259 states directly and verified eight separately. Another check initially missed `+hidden` on one of 44 screens. All 44 matched unchanged on retry. The cause remains unknown. The combined candidate passed `make check`, its self-check and 32 focused sanitizer checks.

The same Mac development binary at `1b68c28` also passed [formatting checks](../tests/parity/servers.py) with installed Taplo and clangd servers. Both workflows verified formatting, undo, redo and the bytes written to disk.

The fresh Apple Silicon archive at `1b68c28` (digest prefix `70f8283a323b`) passed its self-check, 815 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 190.808 seconds, with 522 passes and three skips. The signed desktop build passed hidden AppKit checks for text, selection, bounds, focus, Save All, directory input, drafts and undo, including a 1080 × 680 capture. Benchmarks ran with a Debian guest active.

The same archive matched all 4,991 [filetype reports](../tests/parity/filetype_reports.py) per reference against isolated Rust `a9af0d1f` and the published 0.17.0 terminal. These totals include 1,639 configured reports and 3,352 standard-input reports for each reference.

**Debian x86-64 under QEMU at `1b68c28`.** The frozen terminal build passed its self-check, 22 keyboard cases and all 814 tests in each of the ordinary, optimized and sanitized runs. The process suite took 380.372 seconds, with 523 passes and two skips. Zsh was unavailable and the Trash check applies only to macOS. Both the built and installed executables passed all 63 terminal replays. ELF checks passed, the archive checksum matched (`44c80d6c89a1`) and the packaged executable matched the original byte for byte (`6ecb1c114365`).

### Checking terminal key reports and help colors

At `1f637d9`, the standalone `keys` diagnostic waits up to two seconds for the terminal’s response. Editor startup keeps its 180 ms negotiation window and continues handling input. The [key tests](../tests/parity/key_reports.py) cover Ctrl-J, Enter, Backspace, Escape, Shift with Unicode text and Enter before the Kitty response, including `--count 0`.

The optimized Mac candidate (tree `b6a00622`) ran against isolated Rust `a9af0d1f` and the published 0.17.0 release separately. Each comparison matched 46 paired terminal trials and 148 redacted event reports. The driver checked the complete negotiation bytes and verified that the original terminal settings were restored.

Initially 19 of 34 plain command checks differed. After all 34 matched, terminal output still differed in 23 cases until K1 added colors. The [command-line tests](../tests/parity/cli_reports.py) read both output streams while the child runs and keep the terminal open through the final read.

Each reference matched 125 terminal help routes across 44 editor topics, 101 sets of `keys` arguments through both pipes and terminals, and 108 stream and environment checks. The help comparison accounted for the executable name and explicit grammar approval. All 82 direct launch comparisons and the separate completion checks passed.

The candidate also passed `make check`, 811 sanitizer checks, 22 protocol cases and 125 plain help pages. The focused process suite had 138 passes and one Linux-only skip.

The frozen Apple Silicon archive at `1f637d9` (digest prefix `fd330c116760`) passed its self-check, 811 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 167.063 seconds, with 522 passes and three skips. The signed desktop build, hidden AppKit checks and benchmarks passed.

The Intel Mac and Windows x64 builds passed static checks. At `08a1d55`, a fresh Windows cross-build verified the cleanup of an unused argument in the key diagnostic.

**Windows x64 at `08a1d55`.** Under Wine 8 with Symbola in the guest, the first console probe exited with status 1 after reporting mode 152. On an unchanged retry the Vim Ex check passed, but the Helix test stopped after the pipe-to action. A helper with extra failure reporting passed. A fresh boot of the original guest image then passed with all six original hashes verified. The causes of the two earlier failures remain unknown.

The passing run covered Unicode and CRLF, Ex commands, filters, Lua file operations, session ownership and the desktop. Verification included the exported frame and a 160 × 168 picture’s corner colors, seams, orientation and transparency. This run used Wine, without native Windows execution.

### Reconnecting without replaying a partial paste

At `b409895`, the session owner keeps one screen cache. A heartbeat or an unfinished paste can receive a reply without changing the screen revision. Disconnecting clears partial input. A 13-message probe that had ended at revision 14 now ended at 7 in both editors. Across 64 height changes, the [cache test](../sessions/frame.k1) kept one live cache, reused the same space at the smaller size and returned to baseline on teardown.

The [session comparison](../tests/parity/session_updates.py) matched 188 frames directly, 15 in-memory clipboard chunks and 26 saves against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. One copy-refusal notice had a separate check. The `--strict` comparison reports that difference. The tests did not access the system clipboard.

A 1 MiB plain text copy used eight chunks. Placing an emoji across the first chunk boundary required nine to keep each UTF-8 character intact. One byte over the limit, the client received no clipboard packet. Pasting from the local register produced 2,097,154 bytes, and undo restored the original 1,048,577 bytes.

The [Rust protocol client](../tools/wire-check.rs) built against the isolated editor checked incomplete paste, resize, heartbeat and reconnect with current and stale revisions on both Rust binaries and K1. The [two-way comparison](../tests/parity/wire.py) against isolated Rust included both mouse header cases.

The Mac development tree `c086510e` passed all 42 comparison groups against the isolated terminal, `make check`, 809 sanitizer checks and 72 process tests. All 63 terminal replays passed separately on this K1 build, the isolated Rust terminal and the published Rust release.

The clean Apple Silicon archive at `b409895` (digest prefix `92beee8b3658`) passed its self-check, 809 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 145.841 seconds, with 522 passes and three platform skips. The signed hidden AppKit test passed. Benchmarks ran with a guest active.

The same archive passed 17 additional groups against isolated Rust `a9af0d1f`. The full protocol v5 comparison used the published Rust owner and a Rust client compiled against the isolated reference. Both mouse header cases passed.

The first Debian run at `b409895` passed 808 ordinary tests and 805 of 808 optimized tests. The three failures concerned Explore, a late Markdown syntax tree and an image crop. Each of those optimized tests passed six repeats on Mac.

A Mac diagnostic on the same source set a one-microsecond foreground limit. Explore was empty and the image offset stayed at zero without a syntax tree. After a second one-microsecond step, the deferred parse was still pending. In six trials it finished in four to six ordinary idle steps. This does not establish the cause of the Debian failures.

At `d124108`, only the tests changed. They allow the parser to finish pending work before checking the published index. Each optimized test passed six repeats even with a one-microsecond default. At the original limits, `make check` and 51 focused sanitizer checks passed.

The Debian QEMU retry used the original `b409895` terminal (digest prefix `b4064217ba0d`) and only the three test files from `d124108`. Each focused check passed five repeats. All 808 ordinary tests, 808 optimized tests and 63 replays passed. The process suite took 816.348 seconds, with 516 passes, two skips and seven timeouts across one companion server test, five conversation tests and one draft panel test.

A fresh guest used the same executable, test files and deadlines. All seven timed-out checks passed in 15.145 seconds. The full process suite then took 594.559 seconds, with 523 passes and two skips for Zsh and Finder. Both retries passed the self-check and 22 keyboard cases. The final run passed all 808 sanitizer checks and 63 terminal replays before and after installation. The verified archive (digest prefix `a46c2ab47bca`) contained a byte-identical executable. The cause of the earlier timeouts remains unknown.

### Undoing prompt text and detaching a session

At `237a590`, interactive `--detach` checks that both input and output are terminals before launching. The client waits for the owner to accept the connection before switching screens. Ctrl-Z reaches the focused prompt. Use Ctrl-4 or Ctrl-\\ to detach.

Four of the first six key probes differed. All six matched after the fix. The optimized Mac candidate (tree `0cdd1f22`) matched 40 [attachment screens](../tests/parity/detach.py), 74 diagnostics and five saves against each Rust reference. Only the executable name in the reconnect hint was normalized.

The run passed 14 comparison groups against isolated Rust `a9af0d1f`, including 27 shutdown records, and four groups against the published 0.17.0 release. Both [tree comparisons](../tests/parity/tree_panel.py) matched 109 screens and 100 events. Ctrl-Z produced the same payloads through the attached client as in the standalone editors.

One resize test reached 72 × 18 but timed out waiting for the process to exit. Draining the terminal output let the same binary pass ten repeats. Two additional trials dropped a local terminal connection during work with a fixture provider and a shell filter. The candidate passed `make check`, 807 sanitizer checks and 120 process tests, with one skip.

### Checking clipboard reports and complete terminal writes

At `f2ef510`, the command line and attached client both end OSC 52 clipboard writes with BEL (`0x07`). The tests compared the destination, Base64 payload and final byte. They used private terminals and in-memory clients without accessing the system clipboard.

The initial [command-line check](../tests/parity/clipboard_report.py) found 74 differences in 102 reports. All 102 matched after correction. The expanded run matched 148 reports across 24 fixtures, including 12 captured writes. The driver normalized the executable name in the invalid configuration hint.

The Mac development build (tree `472b3c66`) passed 14 groups against each of the isolated Rust `a9af0d1f` terminal and published 0.17.0 release. The 89 Vim histories covered 1,020 screens, 91 clipboard operations and 178 saves, including separate checks for empty replies and visible selections. RPC checks matched 15 transfers and verified seven blocked writes.

The [38 Helix histories](../tests/parity/helix_clipboard.py) matched 315 screens and 135 ordered clipboard operations. For each reference, the terminal test ran both editors with their own clients and K1’s client with the Rust owner. Each of the three pairings matched 15 frames, four complete OSC 52 writes and two saves.

One of the first 97 RPC and related tests failed when a new command-line error replaced an editor message. Restoring the editor’s separate message brought the focused run to 97 passes with one Linux-only helper skipped. The build passed `make check` and 807 sanitizer tests.

The frozen Apple Silicon build at `f2ef510` (terminal digest prefix `c70b6633f49a`) passed its self-check, 807 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 171.146 seconds, with 519 passes and three skips. The signed desktop build and hidden AppKit test passed. Benchmarks ran with a guest active.

The frozen binary passed all 47 groups against isolated Rust `a9af0d1f`, covering clipboard behavior, options, Ex commands, search, messages and shell checks. It also matched 82 launch cases and passed the separate completion script checks.

At `f2ef510`, the Intel Mac build passed architecture and signature checks. Windows x64 passed static checks and the Wine 8 smoke test. Verification covered six input hashes and both transferred captures. Tests exercised the console, Ex commands, a Helix pipe, Lua file operations, authenticated session ownership, desktop text and input, and picture colors, orientation, seams and transparency. They did not use the system clipboard or run on native Windows or Intel Mac hardware.

### Checking Agent readiness offline

At `ddfd09a`, `--agent-check` uses the shared semantic version parser. The [offline comparison](../tests/parity/agent_check.py) checks command selection, Unicode output, directories, exit status and colors. Standard output and standard error were independently connected to pipes or terminals. The local programs received only `--version`.

An early run with the corrected terminal driver found 63 differences in 118 reports, including 12 readiness decisions. The final comparison matched 298 reports across 74 fixtures per reference. The development build ran against isolated Rust `a9af0d1f` and the optimized build against the published 0.17.0 release. The run passed 805 sanitizer checks and 89 process tests.

The frozen Apple Silicon archive at `ddfd09a` (digest prefix `9ea0ea2dd948`) passed 805 ordinary and 805 optimized tests. The first process run took 287.444 seconds, with 518 passes, two skips and one cleanup error. The linter recreated its log while processing the undo notification for document version 3.

A test copy with a 180 ms linter delay wrote version 3 after editor shutdown in all three trials. At `1cf6662`, only the [companion server test](../tests/companion_servers_test.py) changed. It waits for both servers to receive versions 2 and 3 before quitting gracefully. The original binary passed six delayed and six ordinary repeats.

The full rerun with only that test file replaced took 208.275 seconds, with 519 passes and two skips. The terminal digest stayed unchanged. The archive passed all 805 sanitizer checks, the self-check, 22 keyboard cases and 63 terminal replays. The signed desktop build and hidden AppKit test passed. Benchmarks ran alongside other builds and a guest.

At `944eb0a`, the [readiness driver](../tests/parity/agent_check.py) added a case with a missing theme and a missing log directory. It checked that the probe created no unrelated files. The unchanged `f2ef510` terminal matched 306 reports across 75 fixtures against each of the isolated and published Rust references.

### Reusing colors on a Markdown page

At `b5c99b9`, K1 [retains one complete page of color ranges](../screen/query.k1) for the same document revision and source bounds. It skips pages over 4 KiB, literal blocks, partial parse trees and captures over 64 KiB. A timed-out query can trigger one redraw during idle time.

The Mac development build (tree `9fb6367e`) passed 59 focused checks, 802 sanitizer checks and six comparison groups against the published Rust 0.17.0 release. Before the final change to how ranges are retained, the nested, unsupported and control-tag cases each matched eight paired reruns against the isolated terminal.

**Color lookups only.** An optimized test used a 178-byte document with start and stop offsets of 0 and 177. Over nine alternating pairs in one process, the median time for 240 warm lookups was 42.133916 ms without the cache and 2,083 ns with it. All cached lookups hit. The cache held 51 spans with a 1,224-byte payload. Scratch use fell from 8,832 bytes to zero. A guest was active. The test excluded painting and display time.

**A wider check caught a color regression.** The frozen Apple Silicon archive at `b5c99b9` (digest prefix `d6bf9f048fc5`) passed its self-check, 802 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 206.237 seconds, with 519 passes and two skips. The desktop build and benchmarks passed with a guest active. Only 49 of 78 broader comparison groups passed.

On a cache hit, the painter lacked the syntax tree and applied lexical colors to plain text in tables and headings. At `818738a`, the painter borrows the current tree for one frame. All 16 table groups passed, with 630 direct screens, 39 separate checks and 40 saves. After 60 focused checks and 803 sanitizer checks, the optimized build passed all 78 groups against the isolated Rust terminal.

At `f3d2485`, ten additional cases checked named marks, Unicode substitutions and undo on the optimized `818738a` build. All 82 histories matched 431 screens and 164 saves against isolated Rust. The ten new cases matched 76 screens and 20 saves against the published 0.17.0 release.

### Running an Ex command across open buffers

At `1505460`, `:1,3bufdo %s/old/new/ge` runs the substitution in order on open buffers with IDs 1 through 3. Without `e`, a missing match stops the command on that buffer. Earlier edits remain unsaved and each buffer keeps its own undo history. Rejecting a shell command leaves shell history unchanged.

The first 106 [batch workflows](../tests/parity/buffer_do.py) matched 434 of 483 screens and all checked file bytes. Another 59 covered abbreviated ranges, numeric limits, Visual joins and invalid nested commands. The final Mac development tree `1cef7943` matched 722 screens across all 165 workflows and 2,166 file checks per editor against both isolated Rust `a9af0d1f` and the published 0.17.0 release. All 28 isolated batch groups and the 38-group published comparison passed. The build passed 47 focused checks, 800 sanitizer checks and 111 process tests.

**Separate Ex prompt check.** The [earlier Ex driver](../tests/parity/ex_commands.py) matched all 87 screens on one run, then 85 after capturing two old notices. Four isolated repeats matched. Two revised waits still matched only 85 and 86 screens at different steps, including a still-open `:vnew` prompt.

That driver now waits for the echoed command before sending Enter and for Normal mode afterward. All 87 screens matched on the same binaries. The batch driver continues to send each whole command at once.

### Keeping the final page full after a Markdown jump

In seven of eight early `G` or `qG` trials on the optimized `951578f` Mac build, the first jump placed the cursor differently from a second jump. All four trials after Markdown was ready agreed. A [forced raw-source test](../tests/scroll.k1) exposed the change from row 24 to 14 and back to 24.

At `b8709d0`, K1 adjusts the last page when delayed Markdown wrapping finishes. The cursor stayed on row 24 at all three checkpoints. The comparison driver waits for the welcome screen to close and tests an early jump separately.

The development build included other edits in progress. It matched all 15 focused checks against isolated Rust `a9af0d1f`, passed 51 sanitizer checks and passed four groups against the published 0.17.0 release. A separate isolated run passed seven of eight groups. One nested style difference remained.

### Finishing a Markdown paragraph after a parsing timeout

At `951578f`, K1 [resumes unfinished paragraphs](../services/markdown-inline.k1) in source order during idle time. The current paragraph keeps a stable copy of its input and one parser until parsing finishes or the document changes.

The Mac development build from tree `931e0c32` passed 34 focused checks, 796 sanitizer checks, seven local server tests and 19 comparison groups against the published Rust 0.17.0 release.

The Debian QEMU trial verified 1,645 input paths and used a loopback server with no external network interface. Across five runs with 42, 12, 42, 65 and 42 images, the development binary (digest prefix `9696aa26f6f8`) requested each URL exactly once while navigating from the beginning to the end and back. All seven network process tests and eight focused sanitizer checks passed.

The wider Mac development run against isolated Rust `a9af0d1f` passed 75 of 78 groups. All three remaining groups passed on unchanged reruns. A later trial reproduced an [early `G` jump](#keeping-the-final-page-full-after-a-markdown-jump) after a raw Markdown frame appeared. Two short styling differences did not recur in eight repeats each.

The frozen Apple Silicon build at `951578f` (digest prefix `fb740879d9d5`) passed its self-check, 796 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 175.670 seconds, with 519 passes and two skips. The signed hidden AppKit test passed with a 1080 × 680 capture. Benchmarks ran with a guest active.

**Debian retry.** The first run at `951578f` stopped at 794 of 795 ordinary tests. The test saw zero of 256 expected formulas. A diagnostic with a one-microsecond inline parse limit saw zero and then all 256 after one idle interval in each of eight trials. At 10 ms and one second, all eight trials per setting showed the formulas immediately. The diagnostic does not establish the cause of the original failure.

At `3e11f9d`, the [test](../tests/markdown.k1) waits for the index to finish before checking the layout. Five rounds of six focused checks passed.

The Debian retry at `951578f` kept the original terminal executable (digest prefix `3f75c881d37e`) and replaced only `tests/markdown.k1` and `tests/markdown-images.k1` from `3e11f9d`. The run passed 795 ordinary tests, 795 optimized tests, 22 keyboard checks and 63 replays.

In 1,001.397 seconds, the 521 process tests recorded 472 passes, two skips and 47 distinct failing methods. There were 49 timeouts across these methods, including 47 test or subtest assertions and two subprocess errors. All 47 methods passed separately in 113.482 seconds. The executable digest, fixtures and deadlines stayed unchanged. The cause remains unknown.

**Two failures remained in the second full process run.** It took 508.635 seconds, with 517 passes and two skips. Two different checks, Agent Follow with a temporary supporting file and mixed-language refresh, failed while waiting for the Agent prompt.

All 795 sanitizer checks passed. The original binary digest and package checksum (prefix `68aa8e84c064`) were verified. Both the built and the installed terminal passed all 63 replays.

The two failing Agent checks from the second run each passed three unchanged retries on the same `951578f` binary. A separate diagnostic allowed ten seconds to observe the prompt. In all ten trials it appeared within the normal four-second deadline, taking 0.737 to 0.924 seconds, with a median of 0.818 seconds. These isolated results did not establish the cause of the timeouts.

**Independent process rerun.** A fresh Debian guest without a network interface ran the full process suite on the same `951578f` executable and the same two Markdown test files from `3e11f9d`. The digest matched before and after the run. With unchanged test deadlines, 519 tests passed in 357.997 seconds. Two checks were skipped because Zsh was unavailable and Trash restore required macOS.

This rerun covered process tests only. The sanitizer and package results came from the preceding run. The cause of the earlier timeouts remains unconfirmed.

### Reviewing and repeating Vim substitutions

At `d98e1c4`, use `:%s/pattern/replacement/gc` to review each match across a file. The command leaves the current search unchanged. Pressing `.` after a confirmed change asks for confirmation again. One undo restores the accepted changes together. Set `k1_substitute_options = true` for additional options such as `n` to count matches.

The optimized Mac development tree `54ad5e3e` ran against isolated Rust `a9af0d1f` and the published 0.17.0 release separately. Each [72-case comparison](../tests/parity/substitute.py) matched 355 screens and 144 saves. Nine [local server workflows](../tests/parity/substitute_language.py) checked 37 messages and 18 saves. Another 35 callback histories covered 255 events.

Seven [dot-repeat trials](../tests/parity/substitute_repeat.py) matched 31 of 58 screens directly. Reissuing the same command with fresh confirmation supplied the control for all 58 screens and 14 saves per reference. All 32 groups against the published release passed.

The build passed `make check`, 794 sanitizer checks and [48 confirmation cycles](../tests/substitute.k1). After correcting a nonexistent module name in the first invocation, 144 process tests passed. Across 13 per-key suites against the isolated terminal, 28,382 states matched directly and 116 corrections were verified separately.

**Memory for one substitution plan.** A separate helper test replaced 4,096 adjacent bytes on a single line. Sharing the literal replacement reduced the combined reservation for the plan and document edits from 383,280 to 326,944 bytes. History stayed at 336,198 bytes. Scratch space used after planning was 112 bytes. This check did not measure time or total process memory.

All 71 groups in the full comparison against isolated Rust `a9af0d1f` passed. The frozen Apple Silicon build at `d98e1c4` (digest prefix `070bb62b54d0`) passed its self-check, 794 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 144.301 seconds, with 519 passes and two skips. The desktop build and signed AppKit hidden-window checks passed. Benchmarks ran with a guest active.

### Checking a file before applying shell output

At `397cffd`, K1 checks for changes on disk before applying a completed filter to the original document revision. When the filter returns its input byte for byte, K1 preserves mixed line endings and adds no undo step or change notification. Both [regression tests](../tests/shell.k1) failed before the fix.

The Mac development build (tree `f1a7d170`) passed `make check`, 786 sanitizer checks, 133 process tests and 13 focused groups against the published 0.17.0 release. The [15 shell I/O histories](../tests/parity/shell_io.py) ran against both that release and isolated Rust `a9af0d1f`. Each run matched 37 screens directly and checked 12 read-only or quoted-path screens separately, with ten filter saves and two argument captures.

In a [local language server test](../tests/language_test.py), typing, echoing, saving, undoing and saving again produced exactly two change notifications and two save notifications in alternating order. Before the final ordering cleanup, the isolated comparison also verified filtering and undo on 9,009,000-byte and 36,036,000-byte files.

The final Mac development run passed all 66 groups against isolated Rust `a9af0d1f`. File events matched 680 screens, 1,306 callbacks and ten saves. History matched 392 screens with three register saves. The Helix shell comparison matched 525 screens and 80 saves. Ex filters matched 285 screens and 107 saves with 13 separate cursor checks. Six language server cases matched 23 messages and ten saves.

The frozen Apple Silicon build at `397cffd` (digest prefix `c94b113018cf`) passed its self-check, 786 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 179.075 seconds, with 518 passes and two skips. The desktop build and signed hidden AppKit test passed with a 1080 × 680 capture. Benchmarks ran with a guest active.

Renaming a line-ending test broke three historical evidence links. At `4dc5310`, a separate [filter output test](../tests/jobs_test.py) restored the check. The Jobs view hides terminal escape sequences. Saving the filtered text preserves those bytes and CRLF endings. All 11 Jobs tests passed.

The same frozen `397cffd` binary passed all 18 comparison groups against the published Rust 0.17.0 release.

### Making job age and input timing explicit in tests

The first Mac sanitizer run passed 784 of 786 checks. Filling the job history took 6.55 seconds, beyond the four-second retention window. Of 1,024 entries, 357 expired and 667 remained. A forced 4.1-second pause after entry 357 reproduced the count.

A separate diagnostic checked a Markdown paragraph with 65 image references. The initial parse missed the image rows in 16 of 16 trials at a one-microsecond deadline, three of 16 at 10 ms and zero of 16 at one second. Every missed parse recovered on retry.

At `2f3ed40`, the job fixture assigns retained entries a common timestamp, and the image tests use the replay parsing budget. Production behavior stayed unchanged. The 38 focused checks and all 786 sanitizer checks passed.

The earlier isolated comparison passed 65 of 66 groups. A separate capture showed Insert mode at column 192 before the cursor reached column 300 and all 300 callbacks arrived. After the [driver](../tests/parity/file_events.py) waited for Normal mode at the target column, the same binary matched 16 screens and 366 callbacks in the affected group.

### Filtering an Ex range through a shell command

At `4d153be`, Ex filters accept a whole file, numbered lines or the last Visual selection in the active buffer. Set `k1_filter_addresses = true` to use `.` and `$` as line addresses. The editor checks that the document is still current, restores line boundaries using the first line ending and applies the result as one undoable edit. A shell command can also write files directly.

The first 48 probes found 15 different saves. All 48 matched after the fix. The final Mac development build (tree `66bc5c53`) matched 285 of 298 screens directly across [52 workflows](../tests/parity/shell_filters.py) against isolated Rust `a9af0d1f`. It verified 13 cursor positions separately and matched all 107 saves. A strict four-case sample matched 32 of 36 screens and all 12 saves.

Six [local language server cases](../tests/parity/shell_language.py) matched 23 messages and ten saves. The same shell and language server totals matched the published 0.17.0 release before the final ownership cleanup.

K1 initially refused a 9,009,000-byte filter. The input and output limits are now 64 MiB each. Both editors filtered and restored files of 9,009,000 and 36,036,000 bytes exactly.

During development, fixed storage for command text caused five failures in 105 tests. Letting each job grow its own storage brought the result to 105 of 105. Eight cycles alternating long and short commands, `make check` and 784 sanitizer checks passed. Separately, a Jobs test missed the opening of Messages in Rust. It passed unchanged on retry. The driver now waits for result lines. The original cause remains unknown.

The final development run passed 44 comparison groups against isolated Rust `a9af0d1f`, including Jobs and the language server checks. The frozen Apple Silicon build at `4d153be` (terminal digest prefix `9daf84a4a8e8`) passed its self-check, 784 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 163.084 seconds, with 517 passes and two skips.

The signed hidden AppKit test passed text, accessibility, save and undo checks and captured a 1080 × 680 frame. Benchmarks ran with a Debian guest active.

The first Debian run at `4d153be` stopped at 782 of 783 ordinary tests. The image index contained zero rows where the fixture expected 42. With only the image and job fixture changes from `2f3ed40`, the same terminal binary (digest prefix `a4dbf7bf215d`) passed five runs of seven focused checks, 783 ordinary and 783 optimized tests and 63 terminal replays. The original cause remains unconfirmed.

The `4d153be` Debian retry then stopped in the [42-image test](../tests/picture_network_test.py). The process suite took 401.171 seconds, with 516 passes, two skips and one failure. On the same binary, a local test server received all 12 expected requests in a smaller trial. It received none in three 42-image trials and one 65-image trial. Editing the document did not restore the requests. The [later development checks](#finishing-a-markdown-paragraph-after-a-parsing-timeout) repeated those input sizes after the parser change.

### Reflowing Helix selections in one undo step

At `599c68d`, `:reflow` wraps each selection independently. Use `:reflow 80` to override the configured comment width. Helix infers indentation from the selection, splits long words and uses LF between output lines. The limit is 1,048,576 possible breaks per selection. If a selection exceeds the limit, the entire edit stays unapplied.

The [36 live histories](../tests/parity/helix_reflow.py) matched 170 of 180 screens directly and all 72 saves against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. Ten screens checked [visible markers](#seeing-which-control-byte-an-edit-will-change) separately. In a strict sample, all ten raw screens differed while all four saves matched.

A direct comparison with the isolated build’s `textwrap` 0.16.1 dependency initially matched 36,137 of 36,160 cases. Sharing escape handling with messages brought both the optimized and sanitized comparisons to 36,160 matches. The build also passed `make check`, 779 sanitizer checks and 38 process tests.

**Formatting time only.** The optimized helper wrapped 1,050,000 bytes of repeated prose at width 80. After one warmup, seven alternating pairs produced identical output bytes. Median time fell from 15.213 ms with a wider search to 4.025 ms with the final implementation. The median saving per pair was 11.188 ms. Each version reserved 6,027,306 bytes in a fresh scratch arena. A guest was running. This measured the helper alone and excluded total process memory.

The final run passed 49 groups against isolated Rust `a9af0d1f`. The frozen Apple Silicon build at `599c68d` (digest prefix `5343b74a1242`) passed its self-check, 779 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 161.909 seconds, with 513 passes and two skips. Signed hidden AppKit checks passed. Benchmarks ran with a guest active.

### Sorting Helix selections and moving through edit history

At `1424113`, `:sort` reorders selected fragments and preserves the separators between them. Use `-i` to ignore case and `-r` for descending order. Equal keys retain their relative order. The [focused tests](../tests/helix-commands.k1) include 64 case-insensitive ties and edits on sibling undo branches.

In Helix, `:goto 35`, `:g 35` and `:35` jump to line 35 and keep the previous selection available to Ctrl-O. In the past-end test, the first visible row moved from 37 to 47 during development. The final view started at row 48 with the selection on row 59, and the saved file matched.

The [43 typed workflows](../tests/parity/helix_typed.py) matched 252 styled screens and 86 saves against isolated Rust `a9af0d1f`. The Mac development build matched the same totals against the published 0.17.0 release before the final flag whitespace cleanup.

Use `:earlier` or `:ear` to move backward through edits in time order, and `:later` or `:lat` to move forward. A count follows the same path as separate steps. The [12 counted histories](../tests/parity/helix_history_steps.py) checked 102 screens and 24 saves against those steps. The strict sample flagged both cases. All 52 development groups against the isolated terminal passed, along with `make check` and 775 sanitizer tests.

### Loading Markdown images over HTTP and HTTPS

At `76562d3`, opening a Markdown file can start requests for standalone images immediately, even during the welcome screen or when the terminal displays only labels. The default is `markdown_images = "auto"`. **Set `markdown_images = "off"` before opening the file to prevent these requests.** For one launch, use `red-k1 -c markdown_images=off notes.md`.

K1 uses system curl with a five-second timeout, certificate validation for HTTPS, up to four active requests and an 8 MiB limit per image. Views sharing a URL share one request. Removing the last reference cancels it. The adjacent-image check improved from 37 to all 42 declarations, each fetched once and visible after scrolling. The split and edit check went from two requests to one.

The Mac development build (tree `378c6ca6`) matched 130 styled screens and 21 saves against isolated Rust `a9af0d1f` with image loading enabled. The standalone terminal tests checked Kitty uploads and iTerm2 and Sixel output across six stages per protocol, including two resizes. Four signed hidden AppKit captures checked the pixels and HTTP request counts.

All 772 sanitizer checks and 21 process tests passed. The [K1 tests](../tests/picture_network_test.py) included HTTPS with a temporary certificate authority, timeouts and redirect handling.

The wider development run against `a9af0d1f` passed 57 of 59 groups. Two status cursor comparisons differed, at step 10 of `jump` and step 2 of `meta-count`. The same executable and drivers matched all 131 and 79 frames in the respective reruns. Sixteen repeats of each move in each editor also matched at 150 ms. The original cause remains unknown.

The first frozen Apple Silicon process run at `76562d3` had 512 passes, two skips and one Agent test failure.

The draft had become `-- hiA` while the editor was still in Insert mode. Eighteen normal retries passed, but forcing an early frame around Escape reproduced the failure three times out of three. At `46f8710`, the [Agent plugin test](../tests/agent_plugins_test.py) waits for both the draft and Normal mode before sending the shortcut. All eight forced and 15 ordinary retries passed.

With only the test file replaced, the verified original binary (digest prefix `60d56865f16e`) passed 513 process tests with two skips in 189.017 seconds. The archive passed its self-check, 772 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The signed hidden AppKit HTTP test passed with four captures. Benchmarks ran with a guest active.

The unchanged frozen Mac binary at `76562d3` passed all 21 enabled HTTP image histories against the published Rust 0.17.0 terminal. All 130 styled screens and 21 saved sources matched. Kitty, iTerm2 and Sixel each matched six standalone stages, including the transmitted data and two resizes.

The Windows x64 and Intel Mac builds at `76562d3` passed static checks, including Intel Mac signature verification. These checks did not run either application.

### Running shell filters and draining active pipes

At `0d7ffeb`, Ex and Helix share a Windows adapter that passes typed commands to the command interpreter. The first combined [console test](../tests/windows_console.c) stopped before its Ex checkpoint. With the same editor executable (digest prefix `468ae915959d`), the test helper waited 250 ms between Escape and the colon. Both the standard and new smoke checks then passed under Wine 8 with Symbola.

The checks covered paths containing `&`, a failed filter and CRLF output. All six hashes and the host-side picture check passed. This Windows build predates the pipe change below. Native Windows remains untested.

**Oversized filter test.** An earlier run passed 37 of 38 process tests. One filter exceeded 20 seconds. On retry the command was still active at 40 seconds and Ctrl-C cancelled it. The cause of the initial timeout remains unknown.

At `5702b02`, the editor drains active shell pipes between keyboard polls. Ten runs of the oversized filter test took 0.410 to 0.713 seconds each while a guest was running. All 38 process tests, 769 sanitizer checks and `make check` passed. The build with the shared adapter passed 11 comparison groups against isolated Rust.

**Debian run at `0d7ffeb`.** The guest verified 1,621 inputs and passed 768 ordinary and 768 optimized tests, 22 keyboard cases and 63 terminal replays. The process suite took 439.658 seconds, with 506 passes and two skips. The sanitizer run stopped at 767 of 768 checks. The [image scroll test](../tests/scroll.k1) expected a positive row offset at line 115.

In a separate Mac diagnostic on the same revision, forcing a one-microsecond parse limit produced a zero offset in 12 of 12 attempts. One idle retry restored a positive offset each time. All 12 runs at 10 ms and all 12 at one second showed the expected offset immediately. Cursor placement and undo stayed correct throughout. The cause of the Debian failure remains unconfirmed.

At `c8a7108`, only the scroll test changed to use the replay fixture’s parsing deadline. Four focused Mac checks passed.

The full Debian retry used the original `0d7ffeb` terminal (digest prefix `08f836146547` verified before and after) with only `tests/scroll.k1` from `c8a7108`. Four focused sanitizer checks passed five times. The full run passed 768 tests per runtime configuration, the self-check and 22 keyboard cases. The process suite took 395.487 seconds, with 506 passes and two skips. The archive checksum matched (prefix `e88b3ddcbdd4`). The packaged executable was byte-identical to the original. Both passed all 63 replays.

### Completing Helix shell prompts

At `9ca91ff`, K1 supports five Helix shell actions, Tab completion, quoted paths, register input and command history. Ctrl-C cancels an active prompt first. A failed filter leaves the edit unapplied.

The first Mac comparison matched 35 of 159 prompt screens against isolated Rust `a9af0d1f`. The optimized development build (tree `6e0238f2`) then matched 525 styled screens and 80 saves across [85 workflows](../tests/parity/helix_shell.py) against each of the isolated terminal and published 0.17.0 release. Ten K1 safeguards were checked separately with each reference. A strict sample flagged all five intentional differences.

The first sanitizer run passed 768 of 769 checks. Two checkpoints in one Felix test differed. The test kept the original fixtures, ten cases and 99 keys, with three corrected fields on two Enter events. The final run passed `make check`, all 769 sanitizer checks including 64 prompt cycles, and 31 workspace process tests covering output limits and prior undo history.

The frozen Apple Silicon build at `9ca91ff` (digest prefix `dfdc96e9dc46`) passed its self-check, 769 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 140.700 seconds, with 506 passes and two skips. The signed desktop build and hidden AppKit test passed. Benchmarks ran with a guest active.

The Windows x64 and Intel Mac builds passed static checks. Under Wine 8 with Symbola, the standard smoke test and both exported capture checks passed. A separate Helix filter test at `9ca91ff` stopped before its first checkpoint. A direct check of the command adapter returned status 9009 even for `echo hello`. The [later Windows adapter checks](#running-shell-filters-and-draining-active-pipes) covered both Ex and Helix.

### Checking Helix window commands under both prefixes

At `eb2f04d`, the [window comparison](../tests/parity/helix_windows.py) ran the same actions under Ctrl-W and Space followed by `w`. It checked focus through pane swaps, transposes, moves to an edge, closing a pane and opening local files. After each edit, it checked the intended file, all sibling files and a second save after undo.

The first version of the test expected the wrong file after a rotation. The driver was corrected after observing `beta.txt` in the active pane. One intermediate screen still differed on each reference, involving focus in a four-sided layout and closing a horizontal split. Neither difference recurred in six isolated repeats per case. The cause remains unknown.

After the driver began waiting for the expected pane count and focus, the same frozen `3dff23c` binary passed 18 groups against isolated Rust `a9af0d1f` and 15 groups against the published 0.17.0 release. Each reference matched 88 histories, 1,024 styled screens and 172 exact saves.

An earlier development build passed all 29 Helix view and binding groups against the isolated terminal. It matched 488 view screens with four shared selection saves, plus 769 binding screens and 136 saves.

### Showing the source of a partially selected formula

At `3dff23c`, K1 reveals the source when a Helix selection ends inside a Markdown formula. The [selection comparison](../tests/parity/markdown_wrap.py) checks wrapping, tabs, the selected text and undo. Against the published Rust 0.17.0 release, 239 of 251 screens matched directly. The remaining 12 matched a control with math rendering disabled. All eight saves matched.

The [long-line test](../tests/parity/markdown_math.py) uses a single 140,000-byte line. K1 can initially show plain text and resume parsing during idle time. An early comparison went from 13 to 71 matches out of 72. Waiting for the actual `G` destination brought the result to 72 of 72. One observed Rust jump took 165 ms.

Two of 108 repeated checks on dense text missed. After distinguishing a parser timeout from plain text, 180 of 180 passed. An intermediate broader run passed 27 of 31 groups. The final tree `f64a1215` passed `make check` and 766 sanitizer checks.

Before the final idle scheduling and test changes, all 73 development groups passed against isolated Rust `a9af0d1f`. The wrapping suite matched 450 of 462 screens directly, with 12 literal-source checks and 32 saves. A strict sample matched 16 of 28 screens directly and all eight saves.

The same run matched 517 formula screens and 14 saves, excluding the independently tested 10,000-formula line. Markdown blocks matched 898 screens with 28 separate checks. Scrolling matched 971 screens with three separate checks.

**Temporary memory for styled rows.** An optimized [layout test](../tests/markdown.k1) measured a 140,000-byte line at a content width of 92 cells and a row radius of 65. The test recorded the following values before the print statement became an assertion. No sample needed an additional block of scratch memory.

| Byte position | Retained rows | Scratch space used |
| ---: | ---: | ---: |
| 0 | 66 | 422,912 bytes |
| 70,000 | 166 | 1,054,720 bytes |
| 140,000 | 71 | 467,968 bytes |

These measurements cover row construction only. They exclude parsing, the initial style mask, 10,000 formula replacements, display and overall process memory.

The frozen Apple Silicon build at `3dff23c` (binary digest prefix `1cb326acb128`) passed its self-check, 766 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 139.171 seconds, with 504 passes and two skips. The signed hidden AppKit test passed with a 1080 × 680 capture. The benchmark took 2,174 ms while a guest was running.

The Debian x86-64 run under QEMU at `3dff23c` verified all 1,617 tracked files in the export. It passed the self-check, 22 keyboard cases and 765 tests per runtime configuration. The process suite took 393.250 seconds, with 504 passes and two skips. ELF and archive checksum checks passed. The exported executable (digest prefix `27cb1e5246cf`) was byte-identical to the one in the archive (prefix `0cdcbff8a1e8`). All 63 terminal replays passed before and after installation.

### Keeping formulas and link commands out of code examples

At `7e3e362`, rendering, formula detection and link navigation share the same Markdown code ranges. Dollar signs in a multiline code example stay literal, and pressing `gx` on a link example leaves the editor in place.

The first 15 histories matched 91 of 134 screens. The development build from tree `be3f1637` then matched 451 styled screens and 14 saves across [70 histories](../tests/parity/markdown_math.py) against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. The histories included 12 `gx` cases. All 536 bracket checks matched across the bundled themes against the isolated reference.

All 764 sanitizer checks passed. Separate scanner tests rejected 12,000 nested square roots and checked 10,000 replacements in mixed code and math. These tested scanning only.

The related comparison run passed 79 of 80 groups. During a drag and undo case, the Rust test read the same 853 bytes twice. An isolated rerun without changes matched all 17 screens and ten saves. The failure did not recur in 24 further trials. Its cause remains unknown.

At `baacbb9`, the [drag test](../tests/parity/mouse_scroll.py) began waiting for both the save notice and changed bytes on disk. The revised driver matched 109 screens and 66 saves against isolated Rust. The affected group matched 17 screens and ten saves against the published release.

The frozen Apple Silicon build at `7e3e362` (digest prefix `aace53c4a49d`) passed its self-check, 764 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 142.903 seconds, with 504 passes and two skips. The desktop build passed. The benchmark took 2,069 ms with a guest active.

The Linux GTK run at `7e3e362` verified 1,616 inputs, linked the desktop app and checked the ELF executable. Under Xvfb, both the original and installed builds passed resize, input, clipboard, save, undo, redo and quit checks with 1080 × 655 captures. Each build also passed the 160 × 168 image checks for orientation, seams, corner colors and a transparent center.

The package checksum matched (prefix `700e8258e34e`). The original and packaged desktop executables were byte-identical (digest prefix `6bd0e2b81663`).

### Reusing Mermaid diagram rows

At `2c924df`, K1 [retains rows](../services/markdown-blocks.k1) for the first width and border style used to draw each diagram. A document revision can retain up to 256 KiB of rows, glyphs and text, excluding allocator overhead. Other sizes and rows beyond the budget use temporary frame storage. The [tests](../tests/markdown.k1) check that the limit does not hide rows and that edits and undo refresh the text.

The development build passed `make check`, 761 sanitizer checks and all 48 comparison groups against isolated Rust `a9af0d1f`. Across 85 histories, 898 of 926 screens matched directly. The remaining 28 had separate first-row checks. All 40 saves matched. Four cross-editor exchanges matched 18 screens. All 536 theme screens matched the published Rust 0.17.0 release.

**Layout timing and memory.** Eleven alternating pairs compared optimized builds before the temporary timing helper was replaced by two regression tests. Each trial switched between the first two lines above four left-to-right diagrams at 104 × 30. Both builds visited 564,000 glyphs across 1,000 warm layout calls.

| Measurement | `08e225f` | `2c924df` |
| --- | ---: | ---: |
| Median time for 1,000 calls | 21.329 ms | 0.544 ms |
| Peak scratch space | 54,696 bytes | 2,184 bytes |
| Reserved index memory | 4,096 bytes | 48,360 bytes |

The median saving within each pair was 20.773 ms per 1,000 calls. A guest was active. This test excluded drawing, terminal output and total process memory.

**Platform checks at `2c924df`.** The frozen Apple Silicon binary (digest prefix `83544ceb64b6`) passed its self-check, 761 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 141.573 seconds, with 504 passes and two skips. The desktop build passed. The benchmark took 2,222 ms with a Linux guest running. The Intel Mac and Windows x64 builds passed static checks.

The first Debian run used 1,615 files and stopped at 759 of 760 ordinary tests. The [inline HTML edit and undo check](../tests/markdown.k1) failed at line 181. At `a6bcea3`, only that test switched to the longer parsing deadline used for replay fixtures. A Mac rerun with that change passed all 761 sanitizer checks.

Five instrumented Mac runs at `2c924df` forced a one-microsecond inline parse deadline. All 80 iterations lost their inline tags while the outer tree stayed valid. All 80 recovered on one explicit retry with the full fixture budget. Each refused a second retry. The original Debian assertion had no instrumentation, so this demonstrates a possible cause only.

The Debian retry verified the inputs and used the original `2c924df` binary (digest prefix `ea47335e619e`) with only `tests/markdown.k1` from `a6bcea3` replaced. Fifteen focused test executions passed. The full run passed 760 tests per runtime configuration, the self-check and 22 keyboard cases. The process suite took 330.894 seconds, with 504 passes and two skips.

The archive checksum matched (prefix `90f77a7773fc`). The ELF executable in the package was byte-identical to the original. Both passed all 63 replays. The cause of the original failure remains open.

The Windows x64 binaries at `2c924df` passed the Wine 8 smoke test in a guest with Symbola. Six checksums matched. The run covered the console, files, plugins and desktop input, paste and undo. Host verification covered the frame (digest prefix `14b65d70a7ed`) and a 160 × 168 picture (`63ceb90256f3`), including seams, corner colors, orientation and a transparent center. These results cover Wine only.

### Showing the lines below a collapsed Markdown block

At `08e225f`, K1 keeps reading source lines until it has filled the space below a collapsed block. Previously the view could go blank below 40 collapsed lines. The [eight new cases](../tests/parity/markdown_blocks.py) check the diagram limits of 8,192 bytes, 128 lines and 64 diagrams. One case verifies that the Rust `fn` keywords above and below a diagram have the same color and differ from plain text.

The new cases went from 60 of 61 matching screens to all 61 against both Rust references. Before the final adjustment, 44 of 45 focused sanitizer checks passed. Preserving explicitly cropped views brought that to 45 of 45. The final build passed `make check` and all 759 sanitizer checks.

On each reference, 27 selected histories matched 259 screens and ten saves directly, with 25 corrected first rows checked separately. The 18-screen cross-editor restore comparison also passed.

### Keeping Markdown blocks in place during movement and restore

At `1d36324`, K1 tracks the visible part of a tall diagram or image separately from the source byte position. The [restore checks](../tests/parity/markdown_restore.py) exchanged both kinds of sessions between K1 and Rust in both directions. All 18 screens and four exchanges matched, including a view starting 17 rows into a diagram. The source and original snapshot bytes stayed unchanged.

The final Mac development build (tree `2cce9444`) ran 77 [Markdown block histories](../tests/parity/markdown_blocks.py) against isolated Rust `a9af0d1f`. It matched 837 styled screens directly and all 40 saves across wrapping, horizontal scrolling, resizing, editing and undo. For 28 more screens, the [shared comparison](../tests/parity/terminal_views.py) added at `5da3876` checked the expected text in the first row, the cursor and all styles separately. A strict subset matched 32 of 60 screens and all ten saves.

Before the final viewport refactor, [short-page checks](../tests/parity/scrolling.py) against both Rust references matched 505 screens and two saves, with three separate first-row checks. A final strict sample matched 30 of 33 screens against the isolated terminal. The earlier theme run matched all 536 block screens before the last adjustments.

An earlier development sweep passed 82 of 85 groups. Three groups failed on long lines. Six focused histories passed after the fix. The final long-line comparison matched 254 screens and 26 saves, with seven viewport and nine wheel corrections checked separately. The build passed `make check` and 759 sanitizer checks. Across 13 per-key suites, 28,382 states matched directly and 116 had independent checks.

**Layout memory.** In an optimized [front matter test](../tests/markdown.k1), temporary storage fell from 5,949,816 bytes to 168,336 bytes. Both runs used 1,201 fields and displayed the last 14 rows starting at offset 2,390. The measurement excluded parsing.

The final development run passed all 115 groups against isolated Rust `a9af0d1f`. Scrolling matched 971 screens and 24 saves, with three first-row checks counted separately. All 18 groups against the published 0.17.0 release passed. They repeated the 837 shared and 28 separately checked block screens and 40 saves, 18 restore screens and four exchanges, and 254 long-line screens with 16 corrections and 26 saves.

The frozen Apple Silicon archive at `1d36324` (digest prefix `c088f176f4b4`) passed its self-check, 759 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 142.472 seconds, with 504 passes and two skips. The signed hidden AppKit test passed with a 1080 × 680 capture. With other work running, the benchmark completed 100,000 moves and redraws in 2,340 ms.

### Recognizing Markdown alerts inside quotes

At `6e1a2e3`, a tag such as `[!NOTE]` starts an alert only at the beginning of a block quote. A nested warning keeps its own label and marker color. The [editing test](../tests/markdown.k1) checks the markers through 12 changes to the header.

The initial [13 alert cases](../tests/parity/markdown_rich.py) matched seven of 94 screens against isolated Rust `a9af0d1f`. After the first fix, all 94 matched. Handling transparency and falling back to the quote color brought the theme comparison from 348 to 536 matches out of 536.

The Mac development build then matched 94 screens and two saves against the published 0.17.0 release. It passed 41 groups against the isolated terminal, including 265 rich Markdown screens and four saves. These comparisons preceded a formatting cleanup and the test timing change below.

### Testing syntax availability in nested Markdown

The first Mac sanitizer run passed 756 of 757 checks. A Helix completion preview expected 27 live arenas and found 26. The same executable (digest prefix `b46d41baf4eb`) then passed all 757 checks six times.

A diagnostic with a one-microsecond limit for parsing a fragment reproduced both a missing link style and fewer live arenas for embedded parsers. It does not establish what caused the original Mac or Debian failures.

At `c428446`, the test deadline also applies to partial parses and nested highlighting queries. Interactive deadlines stayed unchanged. Both focused checks passed, followed by all 756 sanitizer checks on the isolated change and all 757 on the integrated build.

The frozen Apple Silicon archive at `6e1a2e3` (digest prefix `a22ce8180806`) passed its self-check, 757 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 148.893 seconds, with 504 passes and two skips.

The signed hidden AppKit test passed input, Visual selection, menu, paste, bounds, project tree, save and undo checks and captured a 1080 × 680 frame. The benchmark completed 100,000 moves and redraws in 2,276 ms while a Debian guest and other checks ran.

The same frozen build passed 26 comparison groups against the published Rust 0.17.0 release. Rich Markdown matched 265 screens and inline styling matched 42. Source views matched 105 screens with three separate style checks. Image views matched 575 screens with 12 separate checks. All 17 block screens matched.

The Debian run at `6e1a2e3` verified 1,613 files and passed its self-check, 756 tests per runtime configuration and 22 keyboard cases. The process suite took 344.868 seconds, with 504 passes and two skips. The ELF and package checksum checks passed (archive digest prefix `785e65874330`). The built and installed executables were identical (digest prefix `81cd0a40f5c3`) and both passed all 63 terminal replays.

### Stopping a macro when a pane move fails

At `03fdcd0`, a failed pane move reports the missing direction and stops the remaining keys in a macro or mapping. The [terminal test](../tests/terminal_test.py) checks that a delete meant for the pane below leaves the original file alone. Once the pane exists, the macro edits the intended file.

The initial [pane comparison](../tests/parity/windows.py) found four differences in a single window and 18 with navigation wrapping disabled. All 410 screens in 38 workflows matched the isolated Rust `a9af0d1f` terminal after the fix. The 16 added workflows also matched all 171 screens on the published 0.17.0 release. Two [macro and mapping safeguards](../tests/parity/sequence_failures.py) were checked separately against each reference. The development build passed 33 process tests and 756 sanitizer checks.

### Styling inline Markdown and nested HTML

At `63fc607`, K1 resolves inline styles at their original source positions. The [rich Markdown comparison](../tests/parity/markdown_rich.py) checked keyboard labels, escaped tags, accents, nested emphasis and links, code fences, search and undo. Against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release, all 20 histories matched 171 styled screens and two saves. The other Markdown checks matched 42 inline screens and 105 source screens directly, with three restored styles checked separately.

The Mac development build from tree `8adc2e8c` passed all 58 groups against the isolated terminal, including 973 syntax screens. It also passed `make check` and 756 sanitizer checks. Before the final change to a single pass over the text, successive theme runs matched 244, then 440, then all 536 screens across 134 themes.

**Nested underlines.** One optimized test ran the helper 20 times over 1,400 nested pairs of underline tags. Across three trials, median time for the 20 calls fell from 73.4 ms to 0.3 ms. The test excluded parsing and painting. QEMU and other tests were running.

The frozen Apple Silicon build at `63fc607` (digest prefix `1290d3548b21`) passed its self-check, 756 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 150.081 seconds, with 503 passes and two skips. The signed hidden AppKit test passed. Benchmarks ran with a guest active. This frozen binary matched all 536 theme screens against the published 0.17.0 release. Intel Mac and Windows x64 builds passed static checks.

The Windows x64 build at `63fc607` also passed the Wine 8 smoke test with Symbola installed in the guest. All six input hashes matched. Verification covered the 1072 × 634 frame (digest prefix `c634f0d3d3f0`) and a separate picture capture (`c61ca0fc90bb`). The 160 × 168 image region passed checks for opaque corners, row seams, orientation and a transparent center.

### Closing a pane and keeping unsaved edits

At `e12c4bc`, `:close`, Ctrl-W c and Ctrl-W q close one pane. The last pane stays open and hidden buffers keep their edits. The `:q` command checks the whole editor. Even `:q!` and `:wq!` stop when another buffer has unsaved changes. Use `:wqa` to save all files and quit. A failed link, buffer lookup or quit stops the remaining commands in a mapping or macro.

The Mac development build from tree `cc4c0fde` ran separately against isolated Rust `a9af0d1f` and the published 0.17.0 release. Each [quit comparison](../tests/parity/quit.py) matched 119 session screens and 11 standalone exits. Four additional checks verified that both files could still be saved after a refused quit. Each [sequence comparison](../tests/parity/sequence_failures.py) matched 14 screens directly and verified seven stops and 22 file checks.

Before the final change to how a command reports refusal, 54 groups passed. These included 239 pane screens, 680 file screens with 1,306 events, 35 formatting runs, 14 two-file saves, 64 mapped saves and 56 Lua buffer histories.

After the change, checks against both references passed for 50 link screens, 87 Ex cases and the [plugin macro tests](../tests/parity/macro_plugins.py), which check denial separately. The final development run passed 77 process tests and 753 sanitizer checks.

Another 11 selected groups passed on the development build after the refusal change. The frozen Apple Silicon build at `e12c4bc` (digest prefix `ca08ca56bc86`) passed the self-check, 753 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 142.042 seconds, with 503 passes and two skips. The desktop build and signed AppKit hidden-window checks passed. Benchmarks ran with a guest active.

The same frozen binary passed all 13 groups against the published Rust 0.17.0 release, covering quit, failed command sequences, links, Ex commands and plugin macros. It also passed a full rerun of the earlier 54 groups against isolated Rust `a9af0d1f`.

The first Debian x86-64 run at `e12c4bc` (binary digest prefix `6028427d74a1`) passed all 752 ordinary tests and 751 of 752 optimized tests. The [source rendering check](../tests/source-render.k1) stopped at line 176 when the Markdown token lacked the expected link color. A [later diagnostic](#testing-syntax-availability-in-nested-markdown) reproduced a similar symptom with a forced timeout.

The full Debian retry used the verified `e12c4bc` sources with only the four files from `c428446` replaced. The terminal executable retained its original SHA-256 digest. Both focused optimized tests passed five times. The full run passed 752 tests per runtime configuration, the self-check and 22 keyboard cases. The process suite took 346.984 seconds, with 503 passes and two skips.

The ELF and package checksum checks passed (archive digest prefix `386ad9619bdc`). The packaged executable matched the original. Both passed all 63 terminal replays. A parser timeout remains a possible explanation for the original failure, but the rerun did not establish its cause.

### Editing wrapped Markdown tables

At `c40e3a2`, the editor maps wrapped table cells back to editable source positions. The [table comparison](../tests/parity/markdown_tables.py) covered Unicode, paragraphs beside tables, wrapped rows, keyboard selection, mouse targeting and drag release.

The development build from tree `412de9d0` ran 92 histories against each of the isolated Rust `a9af0d1f` terminal and published Mac 0.17.0 release. All 40 saves matched each reference. Of 669 styled screens, 630 matched directly. The other 39 used three checks.

- For 22 screens, the driver compared the edit target against a Rust view with source text visible.
- For six screens, it checked the alignment colon under the cursor and compared every other character.
- For 11 screens, it checked the colors of the active Visual endpoint and compared the remaining cells.

In a strict four-history sample against the isolated reference, 19 of 37 screens and all eight saves matched directly. An earlier [markup comparison](../tests/parity/markup.py) matched 22 states and seven of 13 table screens directly, with six alignment checks. Before the final anchor and paragraph changes, all 536 theme screens matched across 134 bundled themes.

The integrated tree passed the local build check, 46 focused checks and 752 sanitizer checks in total. Across 13 per-key suites, 28,382 states matched directly and 116 corrections were verified separately.

An earlier development sweep against isolated Rust `a9af0d1f` passed all 50 groups, including source styling, inline markup, links, blocks, images and tables. Insert selections matched 87 screens and 39 saves, drag scrolling matched 109 screens and 66 saves, and mouse selection matched 187 screens and 82 saves.

The frozen Apple Silicon build at `c40e3a2` (terminal digest prefix `502e879e60a4`) passed its self-check, 752 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 139.867 seconds, with 497 passes and two skips. The signed desktop build and hidden AppKit test passed. Benchmarks ran alongside other comparisons.

The frozen `c40e3a2` binary matched all 536 table theme screens in a separate rerun against the published Rust 0.17.0 release.

The Debian x86-64 terminal run under QEMU at `c40e3a2` verified 1,608 source files and passed the self-check, 751 tests per runtime configuration and 22 keyboard cases. The process suite took 327.512 seconds, with 497 passes and two skips. The archive checksum matched (prefix `8ff6e13b28e5`). The original and packaged executables had the same digest prefix `f2f281585fbb` and passed all 63 terminal replays.

### Leaving a mapped Insert command without typing

At `f887c1a`, Escape preserves the entry character after a direct `EnterMode` mapping to Insert when no text was typed. Ordinary Vim `i` still steps left. For example, starting on `b` in `a🌊bla`, the mapped command followed by Escape and `x` previously deleted the wave. It now deletes `b` and leaves `a🌊la`.

The Mac candidate (digest prefix `2fefba78c910`) passed `make check` and 749 sanitizer checks. The [12 new histories](../tests/parity/mapped_navigation.py) matched 84 screens and 24 saves against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release.

The same `f887c1a` candidate passed 42 comparison groups against the isolated terminal, covering mapped navigation, input, edits, history and selected position cases.

### Showing the current Markdown link destination

At `baee2f6`, the status line follows the destination when a pane moves. Closing the pane or clearing the destination updates the display. A missing file produces a temporary notice. An early trial without `482fb52` lacked the link underline. The first combined build displayed the missing file as a warning.

The combined Mac build (`454e58b41472`) passed `make check` and 13 Markdown process tests. The [link comparison](../tests/parity/links.py) matched the original workflow and six additional histories with 50 styled screens against both isolated Rust `a9af0d1f` and the published 0.17.0 release.

### Restoring Markdown source styles after undo

At `482fb52`, the [source comparison](../tests/parity/markdown_source.py) checked lists, emphasis, code, links, HTML and headings with markup visible. Across 14 histories, 105 of 108 styled screens matched directly. Three checks compared the restored row to its original styles, including italic code and two muted delimiters. Eight saves and all 42 inline screens matched against both Rust references.

The Mac candidate (`f4d59c57d3f3`) passed `make check` and 748 sanitizer checks. The initial broader run against the isolated terminal passed 32 of 38 groups. The block group and five image groups showed earlier frames. An image subset passed 40 of 43 groups, then all 43.

The unchanged full rerun passed all 38 groups. It included 973 syntax screens, 575 direct image matches and 12 separate checks, 16 saves, 17 block screens and two cross-editor restores. The cause of the earlier captures remains unknown.

### Wrapping Unicode text in prompts and dialogs

At `d5a7cd3`, prompts, annotations, confirmations and diagnostic details share the [Unicode wrapping code](../document/word-wrap.k1). Each displayed row retains its position in the source text, including spaces at a wrap. The [boundary tests](../tests/word-wrap.k1) check those positions for indentation, tabs, nonbreaking spaces and combined characters.

The development build passed 19 comparison groups against the isolated Rust `a9af0d1f` terminal. These covered 145 prompt screens and 12 style checks, 109 Lua composer screens, 96 annotation screens, 205 dialog screens and 42 diagnostic screens. The focused run passed 31 sanitizer checks.

### Retrying an incomplete Markdown parse

At `39104e5`, K1 retries a missed Markdown parse once when the editor is idle. In a forced timeout test, the raw declaration previously remained visible for four ticks. The image now appears on the next idle tick. The [regression tests](../tests/markdown-images.k1) also check that a later edit invalidates a pending retry and that a missed inline parse can recover independently.

The run passed 44 focused checks, then all 747 sanitizer checks and 17 comparison groups against isolated Rust `a9af0d1f`. The native layout comparison matched 232 frames directly and checked ten split placements separately. Four AppKit captures passed. The forced timeout test does not establish the cause of the earlier GTK result.

The Debian QEMU run at `39104e5` verified 1,605 files and the init entry. Under Xvfb, the built and packaged GTK applications passed editing and clipboard checks with 1080 × 655 captures. Both passed the extra 160 × 168 local picture checks for corner colors, seams and the transparent center.

The package checksum matched (prefix `4d13c369b983`). The original and packaged executables were identical (digest prefix `8c378098c4af`). All 16 additional capture trials passed, eight per location. The earlier isolated GTK failure remains unexplained.

### Drawing local Markdown images in a desktop window

At `00613cc`, a [native layout comparison](../tests/parity/desktop_images.py) used the Rust editor libraries and test helpers from the isolated `a9af0d1f` build. Across 28 histories, the driver checked dimensions, RGBA digests, cell rectangles and normalized texture coordinates for 227 reference image pieces.

An early run matched 231 of 242 frames directly. After resolving a short search difference, 232 matched directly. Five vertical and five stacked split frames had independent placement checks for each pane. The `--strict` comparison reports all ten differences.

The first AppKit build read blue as alpha. Fixing byte order corrected the image. A color profile change then exposed clipping when the test converted captured colors back to the original space. The [pixel test](../tests/desktop_picture_pixels.py) now converts the expected colors into the capture’s color space and allows a difference of two per channel. All four hidden-window Mac fixtures and 744 development sanitizer checks passed. These checks do not establish identical GPU rendering.

The first development run passed 75 of 77 jobs. Two per-key scripts had been given the wrong driver. A separate run of all 13 state comparison suites matched 28,382 states directly and checked 116 corrections separately.

The frozen Apple Silicon archive at `00613cc` (digest prefix `a398c7786ab3`) passed its self-check, 744 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 143.355 seconds, with 497 passes and two skips. The signed hidden AppKit test repeated the four image captures. Benchmarks ran with a guest active. The Windows x64 and Intel Mac builds passed static checks without the earlier Windows warnings.

On that archive all 75 live comparison groups passed. The movement and Vim search state suites ran separately again. All seven Markdown, large search and terminal graphics groups also passed.

**Temporary memory.** The [field log](../meta/k1_fieldlog) at `225cb83` records a [sampler test](../tests/native-images.k1) on Apple Silicon. Preparing the three background color channels once per strip reduced the scratch arena reservation for a single 201 × 24 strip from 149,028 to 32,332 bytes in the same sanitizer build. The test checked the resulting pixels against a continuous 201 × 95 surface. This measures one operation’s temporary allocation, excluding the rest of the process.

**GTK 3.24.38 at `00613cc`.** The Debian QEMU run verified 1,605 files. Both the built and installed applications passed editing, input and clipboard checks under Xvfb, with 1080 × 655 captures. The package checksum matched (prefix `87a5ad4356f4`). The two desktop executables were byte-identical (digest prefix `024236ef1094`).

An additional 160 × 168 image check passed on the built application. The installed application initially showed raw Markdown. All 16 alternating repeats passed, eight per application. The cause of the first difference remains unknown.

**Windows x64 under Wine 8.** The smoke test ran with Symbola installed in the guest. All six hashes matched. A second local Markdown capture passed host-side checks for colors, seams and transparency over a 160 × 168 region. Native Windows remains untested.

**Debian terminal at `00613cc`.** The QEMU run verified 1,605 files and passed the self-check, 743 tests per runtime configuration and 22 keyboard cases. The process suite took 320.495 seconds, with 497 passes and two skips. The archive checksum matched (prefix `f6269405ddef`). The packaged executable was byte-identical to the original (digest prefix `5a96dcc58afe`). Both passed all 63 terminal replays.

### Finding text and undoing edits below a Markdown image

At `176a9fe`, search and undo keep the edit target visible below a tall image. Two of seven initial search cases passed. The [driver](../tests/parity/markdown_images.py) also corrected an expected cursor column from eight to seven after observing Insert undo.

The optimized Mac development build included desktop work in progress. It ran separately against isolated Rust `a9af0d1f` and the published 0.17.0 release. Across 64 histories, 575 of 587 styled screens matched directly and all 16 saves matched. The 12 separate first-row checks covered 11 restores and the earlier `20j` case. Both references also passed the separate restore suite. In a strict undo sample against the isolated build, six of nine screens matched and both saves were exact.

### Sending local Markdown images to a terminal

At `97a1b91`, standalone terminals can display local Markdown images using Kitty, Sixel or iTerm2 graphics. With `markdown_images = "auto"`, K1 checks terminal support. The [protocol comparison](../tests/parity/terminal_graphics.py) inspected what the editor sent. The final appearance still depends on the terminal emulator.

The optimized Mac development build ran separately against isolated Rust `a9af0d1f` and the published Rust 0.17.0 release. Each comparison produced these results.

| Protocol | Checks per reference |
| --- | --- |
| Kitty | 59 of 60 stages matched directly. One separate check verified placement in both split panes. |
| Sixel | 50 positions and complete payloads matched. |
| iTerm2 | 50 positions and decoded RGBA images matched. |

Each run also matched 13 protocol choice and shutdown sequences. Three invalid inputs sent no pixels. Four cell-size cases and three startup input trials passed, including two separately checked input corrections, six saves and six undos. The development build passed 739 sanitizer checks and 22 keyboard protocol cases.

**Before the final encoder error check**, an attached tmux 3.8 session in a private terminal matched 24 stages against isolated Rust `a9af0d1f`. The trial covered all three protocols with 16- and 128-pixel PNGs at startup, after `j` and `k`, and at quit. It compared records after tmux without checking screen coordinates or displayed pixels.

**Kitty memory trial.** Five alternating Mac trials displayed four copies of `red-k1-1024.png` at 80 × 80 cells with 64 × 64 pixels per cell. Median peak resident memory for the child process, measured by `wait4`, fell from 163.8 MiB to 19.8 MiB with streaming. Rust used 92.3 MiB in the same trial. All 60 decoded uploads had the same checksum. A guest was active.

Against both Rust references, the development build matched 468 of 469 Markdown screens directly, verified one [top row separately](#resuming-partway-through-a-tall-markdown-image) and matched ten saves. The restore runs matched nine frames and checked four layouts.

The clean Apple Silicon archive at `97a1b91` (binary digest prefix `5a4b60b75433`) passed its self-check, 739 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 142.008 seconds, with 497 passes and two skips. The signed desktop build and hidden AppKit test passed. Benchmarks ran with a guest active.

The Windows x64 and Intel Mac builds passed static checks. At `b3bc6a2`, compiling the image query only on Unix addressed two unused Windows parameters. The Mac build check and seven sanitizer checks passed after this change.

The frozen Mac terminal at `97a1b91` passed 22 comparison groups against isolated Rust `a9af0d1f`. These covered terminal graphics, Markdown and 466 scrolling frames with 22 saves. The archive also passed the separate [graphics comparison](../tests/parity/terminal_graphics.py) against the published Rust 0.17.0 release.

The Windows x64 binaries at `97a1b91` passed under Wine 8 in a guest with Symbola. All five payload hashes matched. The smoke test covered private files, plugin workers, Lua file operations, console input, authenticated session ownership, desktop input, undo and the project tree, with a 1072 × 634 capture. This test did not cover Markdown image rendering.

### Preserving typed input during terminal startup

At `5748ca5`, K1 keeps typed input available while checking terminal capabilities. Each [startup comparison](../tests/parity/terminal_graphics.py) covered three input timings, two separately verified corrections, six saves, six exact undos and four cell-size cases. The checks ran against both the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release.

Before the timing helper was added, the Mac development build passed 734 sanitizer checks and 40 terminal, theme and first-run tests. The final focused run passed 12 sanitizer checks and 22 keyboard protocol cases.

The frozen `5748ca5` run on Debian x86-64 under QEMU verified 1,592 tracked files. It passed the self-check, 733 tests per runtime configuration and 22 keyboard cases. The process suite took 349.053 seconds, with 497 passes and two skips for unavailable Zsh and macOS Trash. The archive checksum matched (prefix `6ad29487c61b`). The exported and packaged binaries were byte-identical (digest prefix `a217c635af38`), and both passed all 63 replays.

### Resuming partway through a tall Markdown image

At `db948ce`, each pane keeps its own offset into a tall image. The first scrolling trial improved from 41 of 84 matching screens to 67, then 74 and finally all 84. In the [expanded comparison](../tests/parity/markdown_images.py), 14 histories matched 177 of 178 screens directly and both saves against each of isolated Rust `a9af0d1f` and the published 0.17.0 release.

After `20j`, Rust displayed line number 14 without its source text. K1 displayed the five missing characters. The test checked those cells independently and required every other cell, style and cursor to match. The `--strict` comparison still reports this difference.

Before K1 saved the image offset, the 39-group isolated run covered 51 image histories with 468 direct screen matches, one separate check and ten saves. It also covered 466 scrolling screens and 254 long-line screens with 16 separate checks.

The [session comparison](../tests/parity/markdown_restore.py) found that a 40-row image had a saved `skipcol` of zero in K1 and 18 in Rust. K1 now stores this offset in image rows. Nine screens matched, with two cross-editor restores and four layout checks against each reference. The source and original snapshot bytes stayed unchanged.

After cleanup, all 11 focused groups passed against the isolated terminal, including 239 matching screens and one separate check across 20 histories. All 731 sanitizer checks passed, including 32 search and cancel cycles.

The frozen Apple Silicon build at `db948ce` (digest prefix `f288a1df238f`) passed 731 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 137.472 seconds, with 497 passes and two skips. The signed AppKit hidden-window test passed, including a 1080 × 680 capture. Benchmarks ran with a guest active.

### Drawing local Markdown images in terminal cells

At `614324f`, the [terminal renderer](../screen/picture-cells.k1) chooses a block character and two colors for each group of four pixels. The [cell comparison](../tests/parity/markdown_images.py) checks the character, foreground and background.

The Mac development run against isolated Rust `a9af0d1f` matched 291 screens and eight saves across 37 workflows. Before the final cache fix, a separate run against the published 0.17.0 release matched 287 screens and eight saves in 36 workflows. A case with 42 different files initially lost six to ten thumbnails. All four screens in that case matched after the fix. The development build passed 730 sanitizer checks.

**Decoding and scaling.** For three PNG files, Wuffs and Rust’s `image` 0.25.10 produced identical pixels before resizing and at all 16 sizes per file. For the Markdown documentation JPEG, 4,492 of 5,779,200 channel bytes differed by at most three. Eight of its 16 resized outputs differed. With identical starting pixels, all 64 [scaled RGBA outputs](../tests/pictures.k1) matched byte for byte.

A separate scrolling trial with 16 image rows and 11 visible rows matched only 41 of 84 screens. The [later scrolling checks](#resuming-partway-through-a-tall-markdown-image) repeated this case and tested session restore.

The frozen Apple Silicon archive at `614324f` (digest prefix `85a54eae45a0`) passed its self-check, 730 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 143.172 seconds, with 497 passes and two skips. The signed hidden AppKit test passed with a 1080 × 680 capture. The benchmark overlapped a cross-build and a guest run.

The Intel Mac and Windows x64 builds passed static checks. The Windows smoke test under Wine 8 used a guest with Symbola and verified all five payload hashes. It checked the console, private files, workers, Lua operations, authenticated sessions and the desktop at 1072 × 634. It did not exercise image rendering on Windows.

The Debian run at `614324f` verified 1,587 files and passed its self-check, 729 tests per runtime configuration and 22 keyboard cases. The process suite took 329.155 seconds, with 497 passes and two skips. The package and binary digest prefixes were `540c48151837` and `a623e9c5ab98`. All 63 replays passed before and after installation.

### Navigating local image labels in Markdown

At `2258950`, the Markdown index recognizes a standalone image, an HTML `<img>` tag or a single image inside a `<p>` element. Literal text and code regions keep their source. Fifteen sanitizer checks passed, including [16 rounds of rebuilding and releasing the index](../tests/markdown-images.k1).

At `f964cb0`, the [Mac development comparison](../tests/parity/markdown_images.py) against the isolated Rust `a9af0d1f` terminal covered local file checks, label styling, CSS sizes, revealed source and wrapped movement with `j`, `k`, `gj` and `gk`. At 34 columns, `3j` followed by `x` deleted the `t` in `alt`. The test widened the terminal, checked the saved file, undid the edit and verified the next save.

The first run matched 83 of 86 screens. The expanded 19 histories matched 148 styled screens and six saves. A separate label comparison checked three screens per theme across all 134 bundled themes. Matches rose from 267 to 389 and then all 402. The development build passed 727 sanitizer checks.

All 105 development comparison groups passed against isolated Rust `a9af0d1f`. They included the 148 label screens, 42 additional Markdown screens, 973 syntax screens, 488 Helix views, 198 status lines and 187 mouse screens with 82 saves. The run checked mapped selections and Helix wheel behavior separately, with 209 shared wheel screens, 61 verified corrections and 64 saves.

The frozen Apple Silicon archive at `f964cb0` (terminal digest prefix `ef2cdcc77ede`) passed its self-check, 727 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 135.043 seconds, with 497 passes and two skips. The signed hidden AppKit test passed with a 1080 × 680 capture. Benchmarks ran while a guest and a separate comparison were active.

### Decoding local image data in memory

At `afe469f`, the [standalone decoder](../services/picture.k1) uses a pinned version of Wuffs and stores decoded pixels in K1-owned memory. Three [focused tests](../tests/pictures.k1) passed in optimized and sanitized builds. They checked a 16 × 16 PNG, a one-pixel GIF and rejection of invalid or oversized data.

A separate sanitizer test decoded the 1,600 × 903 JPEG from Rust Red’s Markdown documentation into exactly 5,779,200 RGBA bytes. The Windows x64 and Intel Mac builds passed static checks.

The Debian run at `afe469f` verified 1,579 files and passed its self-check, 720 tests per runtime configuration and 22 keyboard cases. The process suite took 330.519 seconds, with 497 passes and two skips. The archive checksum matched (prefix `af7243f64893`). The original and packaged executables were identical (digest prefix `d7fa5a57e834`), and both passed 63 terminal replays.

### Previewing a match on a line over 2 MiB

At `e28183a`, a search preview on an oversized line can find the next hit before building a full match index. The [terminal test](../tests/parity/search_large.py) uses the default status line, deletes the second character, checks the saved file and verifies undo.

In a separate timing trial, a file contained 2,097,153 copies of `x` followed by a newline. The timer started with `/.` and stopped when the terminal reported line 1, column 2. Across three fresh sessions, median time fell from 53.88 ms at `c374626` to 0.30 ms at `e28183a`. The isolated Rust reference measured 1.18 ms in both comparisons.

The Mac development build passed 718 sanitizer checks. It matched 54 screens and 12 saves against both isolated Rust `a9af0d1f` and the published 0.17.0 release. The release checks combined 45 earlier screens with nine preview screens. Another 21 groups included 90 highlight screens, 517 edit screens, 134 saves and 144 events.

The frozen Apple Silicon build at `e28183a` (binary digest prefix `3d3c9df35bb5`) passed its self-check, 718 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 137.572 seconds, with 497 passes and two skips. The signed desktop build and AppKit hidden-window test passed with a 1080 × 680 capture. Benchmarks ran with a guest active.

The frozen Debian desktop run at `e28183a` verified 1,576 source files. Under QEMU and Xvfb, both the original and installed GTK builds passed checks for resize, input, virtual clipboard, save, undo, redo and quit, including a 1080 × 655 capture. The archive checksum matched (prefix `8ba69ff6fc18`). The original and packaged binaries were byte-identical (digest prefix `79390203405d`).

### Reusing recent results while editing a search

At `c374626`, K1 can restore one of six recent search results when the query changes. Before reuse it checks the document, revision and case settings. It discards a result with more than 16,384 matches when another query replaces it.

The [query edit benchmark](../tests/parity/search_large.py) used a 5,554,179-byte file. Seven fresh pairs alternated the two builds with a guest running. The timer stopped when the attached terminal showed the expected query, mode and match count. These medians exclude display time and precede the final simplification of how K1 chooses a result to replace.

| Build | `/[a-z]+der` | Add `s` | Backspace | Add `s` again |
| --- | ---: | ---: | ---: | ---: |
| Isolated Rust `a9af0d1f` | 145.83 ms | 2.16 ms | 0.26 ms | 0.25 ms |
| K1 development | 488.43 ms | 106.98 ms | 0.33 ms | 0.26 ms |

The initial search processes intermediate prefixes. K1 still took longer on the first query and the first added letter. The final development build passed `make check`, 716 sanitizer checks and all 27 comparison groups, including five large-file cases, 21 event histories and search and status line checks.

### Searching large files and frequent matches

At `23da570`, the Vim preview for `/zebra` reached line 123,458 of a 2,222,237-byte file where K1 had stayed on line 1. A search for `/x` that previously failed now found 250,052 matches in 275,076 bytes.

For frequent matches, the [search index](../modal/search-index.k1) stores the first and last byte of each hit in two bitmaps. A case-sensitive search for one ASCII byte can compare multiple bytes in parallel. K1 skips highlighting on individual lines longer than 512 KiB, including the line ending.

On Apple Silicon, all 37 development comparison groups passed against the isolated Rust `a9af0d1f` terminal. The [large-file checks](../tests/parity/search_large.py) matched 45 screens and ten saves. The 67 edit histories matched 517 screens and 134 saves. Other checks covered 21 histories with 144 callbacks, 90 highlight screens, 198 status lines and 46 expressions with ten separate caret checks and 25 saves. All 713 sanitizer checks passed. Across 13 per-key suites, 28,382 states matched directly and 116 were checked separately.

**Search timings.** Seven pairs of fresh launches alternated the two builds on each 10,485,766-byte input. A Debian guest was running. Each median measures time from the keystrokes to the expected mode and match count in the attached terminal. It excludes physical display time.

| Matches | Build | `/x` preview | Enter | `n` next match |
| ---: | --- | ---: | ---: | ---: |
| 524,288 | Rust `a9af0d1f` | 13.72 ms | 0.50 ms | 0.36 ms |
| 524,288 | K1 development | 7.02 ms | 1.05 ms | 0.23 ms |
| 10,354,688 | Rust `a9af0d1f` | 149.65 ms | 0.59 ms | 0.42 ms |
| 10,354,688 | K1 development | 6.71 ms | 1.05 ms | 0.22 ms |

The Mac development build also passed all 26 groups against the published Rust 0.17.0 release. The run matched 45 large-file screens and ten saves, 90 highlight screens, 517 edit screens and 134 saves, and 144 callbacks across 21 searches. Long lines matched 254 screens and 26 saves, with seven viewport and nine wheel corrections checked separately. The Markdown draft check also passed.

The fresh Apple Silicon archive at `23da570` (executable digest prefix `515420faba0b`) passed its self-check, 713 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 139.391 seconds, with 497 passes and two skips. The signed AppKit hidden-window test passed with a 1080 × 680 capture. Benchmarks ran with a guest active.

### Which Vim keys carry over to Visual mode

At `ce4e158`, Visual mode inherits Normal-mode movements and `:`. Character selections also inherit Ctrl-N. A binding such as `keys.normal.Q = "DeleteCurrentLine"` stays in Normal mode. Use `keys.visual.Q` to assign the key during a selection.

An unbound key preserves the selection and count. Set `vim_extra_keys = true` to restore the earlier Backspace motion and additional Visual shortcuts, including `s`, `S`, `C`, `X` and `Y`.

The preliminary terminal probes improved from 21 matches out of 79 to all 79. In development, the [Vim key suite](../tests/parity/vim_keys.py) matched 4,563 states directly and checked 12 shift carets separately. Across all 13 suites, 28,382 states matched directly and 116 were checked separately. The two Ctrl-P cases ran in live editors because the state driver has no file picker. Another 75 command-line, workspace and terminal tests passed.

The frozen Apple Silicon binary passed 33 comparison groups against the published Rust 0.17.0 release. The [152 Visual histories](../tests/parity/visual_keys.py) matched 956 screens and 304 exact saves. Find Files matched seven screens and two preference checks. Search covered 46 expressions, ten separate caret checks and 25 saves.

The Intel Mac and Windows x64 binaries passed static checks. The Windows build also passed under Wine 8 in a guest with Symbola. All payload hashes and the 1072 × 634 capture were verified.

The frozen Apple Silicon build at `ce4e158` (binary digest prefix `120989c6c8d4`) passed its self-check, 710 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 141.773 seconds, with 497 passes and two skips. The signed AppKit hidden-window test passed, including a 1080 × 680 capture. The benchmark ran with a guest active.

**Frozen rerun against isolated Rust `a9af0d1f`.** All 93 comparison groups passed at `ce4e158`. The Visual key suite repeated its 956 screens and 304 saves. Search covered 46 expressions, ten separate caret checks and 25 saves. Find Files matched 419 screens and 68 preference states. Key hints matched 61 screens, including 44 style checks.

| Editing workflow | Matching screens | Matching saves |
| --- | ---: | ---: |
| Multiple cursors | 594 | 136 |
| Undo branches | 231 | 50 |
| Number edits | 127 | 46 |
| Repeat | 467 | 220 |
| Visual paste | 1,204 | 344 |
| Linewise paste | 207 | 58 |
| Transformations | 676 | 196 |

The paste comparison checked four CRLF byte counts separately. A separate [plugin failure rerun](../tests/parity/plugin_failures.py) matched 42 of 46 styled screens exactly. The same four host traceback differences remained, and all 11 source jumps reached the expected lines.

### Restoring a Vim selection after commenting or joining

At `4794cbc`, Vim keeps both ends of the selection at their grapheme columns through comment changes, reversed selections, mapped deletion and undo. A raw join with `gJ` preserves the previous selection. Pressing `J` with just one row selected leaves the following line intact.

On Apple Silicon, the [76 restoration histories](../tests/parity/visual_restore.py) matched 652 screens and 156 saves against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. Six more screens checked [Rust #550 highlights](#matching-visual-block-highlights-to-edits) separately.

An interim run passed 79 of 80 groups, with two block highlight differences. All 106 existing comment histories and 295 mapped selection workflows passed. The final comparison against the published release passed all 60 groups, including the comment and block cell checks. The run also passed 706 sanitizer checks.

### Checking mixed editor actions against Rust test assertions

At `f7f903e`, the [action comparison](../tests/parity/source_actions.py) used [374 histories](../tests/parity/source_actions.json) drawn from 210 Rust editing and movement test functions. The driver first checked 769 source assertions covering 986 fields. A deliberately changed expectation failed as intended. The histories cover the portable parts of those tests and exclude cases requiring live services or a simulated clipboard.

Of 1,802 complete states, 1,798 matched directly. Two [Rust #549 line endings](#editing-the-last-visible-character) and two Insert caret positions were checked against the actual edit targets. Across all 12 suites, 23,819 states matched directly and 104 had separate checks.

The frozen Apple Silicon build at `f7f903e` (digest prefix `76c29e8ee616`) passed its self-check, 706 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 137.385 seconds, with 496 passes and two skips. Benchmarks and the signed hidden AppKit test passed with a 1080 × 680 capture. The same binary passed 94 comparison groups against isolated Rust `a9af0d1f`, including the 76 Visual restoration histories and all [Rust #550 controls](#matching-visual-block-highlights-to-edits).

### Moving with arrow keys in Insert mode

At `8bc62ec`, Left and Right stop at the current line’s boundaries. Up and Down resolve the destination cell on each line. The [arrow tests](../tests/insert-arrows.k1) cover ordinary keys, mapped keys and cursor placement after undo.

Across 280 [per-key histories](../tests/parity/insert_arrows.py), the first run matched 1,525 of 1,904 states. The final run matched 1,899 directly and checked five CRLF positions separately. Across all 11 suites against isolated Rust `a9af0d1f`, 22,021 states matched directly and 100 had separate checks.

The Mac development build passed 43 groups against the published Rust 0.17.0 release. The 140 physical-key histories matched 972 screens and 280 saves, plus eight separate CRLF status checks. The 160 mapped navigation histories matched 1,106 screens and 320 saves, with 24 positions checked separately.

An earlier run against the isolated reference passed 48 of 51 groups before those eight status checks were added. A separate CRLF prose rerun passed six of seven groups. One capture came before Visual mode was active. Five isolated repeats matched. After the driver waited for Visual mode, all eight groups in the combined rerun passed.

The frozen Apple Silicon build (digest prefix `a759129ac5ca`) passed its self-check, 702 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 139.096 seconds, with 496 passes and two skips. The signed AppKit hidden-window checks passed, including a 1080 × 680 capture. Benchmarks ran with a guest active.

The frozen `8bc62ec` binary then passed 133 groups against isolated Rust `a9af0d1f`. The 140 Insert arrow histories matched 972 screens and 280 saves, with eight [Rust #549](https://github.com/codersauce/red/issues/549) columns checked separately. The 160 mapped navigation histories used the same controls as the published release. The 74 prose cases matched 538 screens and 148 saves with 33 additional line-end checks. The run included 361 local paste cases with the earlier controls and 188 mapped input cases.

The Debian x86-64 run under QEMU at `8bc62ec` verified 1,567 exported files. It passed the self-check, 701 tests per runtime configuration and 22 keyboard cases. The process suite took 321.124 seconds, with 496 passes and two skips for Zsh and macOS. The ELF and package checks passed. The archive checksum began with `6cc8852724b1`. The original and installed executables were identical (digest prefix `a61ae59e0aa1`) and both passed all 63 terminal replays.

### Editing to a Vim search result

At `00720c3`, `d/` and `c?` wait for Enter to apply the edit. Escape cancels it. A change to the source or the owning split invalidates the pending edit. The `.` command repeats the accepted query. The `*` key searches for the keyword under the cursor, including inside longer words. Set `vim_backward_word_search = true` to bind `#`.

At `b46906f`, document and workspace searches began sharing the expression parser. The Rust workspace search tool built with Cargo’s `--frozen` flag matched K1 on all 162 [content cases](../tests/parity/workspace_content.py). The Mac development [Vim search comparison](../tests/parity/vim_search.py) matched 1,259 key states and verified eight separately. Across all ten suites, 20,122 matched directly and 95 had separate checks.

Against both isolated Rust `a9af0d1f` and the published 0.17.0 release, the [67 live search histories](../tests/parity/search_edits.py) matched 517 styled screens and 134 saves per reference. The [status checks](../tests/parity/search_status.py) covered 46 patterns, four separately verified caret positions and ten exact saves including undo. The test now checks both changed cells and asserts the full save count after an earlier version reused a comparison variable.

**Search and resize events.** All 15 original histories matched 106 callbacks, but the five new operator cases initially failed. After correction, both development runs matched 20 histories and 139 callbacks. The broader comparison then passed 58 of 60 groups. K1 missed a resize during attachment, and one Rust capture preceded prompt closure even though the saved bytes matched.

At `0a7d055`, K1 queues resizes while Lua listeners register. A [startup fixture](../tests/parity/search_events.py) made 48 local storage writes during registration. The first run passed zero of ten attempts in K1 and two of two in Rust. The rerun passed 20 of 20 in K1 and four of four in Rust. The Vim driver also waits for the document cursor before taking its next capture.

**Frozen Apple Silicon run.** At `00720c3`, all 60 groups passed against the isolated reference, including 21 event histories with 144 callbacks. The archive repeated the 517 search screens and 134 saves, 46 expressions and four two-cell cursor checks with ten saves. Other checks covered 90 search highlights, 304 Find in Files screens and nine saves, 680 file event screens with 1,306 callbacks and 239 window screens.

The frozen build (digest prefix `caa2ac4eea98`) passed the self-check, 696 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 141.055 seconds, with 496 passes and two skips. The signed desktop build, hidden AppKit checks and benchmarks passed.

The Debian x86-64 run under QEMU at `00720c3` verified 1,565 source files. It passed 695 tests per runtime configuration, both self-checks and 22 keyboard cases. The process suite took 328.259 seconds, with 496 passes and two skips. The archive checksum matched (prefix `590d08bd872d`). The original and packaged executables were identical (digest prefix `e7a9e753a7e1`). Both passed all 63 replays.

### Preserving Vim registers during mapped edits

On the frozen `eec573c` build, 22 of 27 [mapped edit histories](../tests/parity/mapped_registers.py) differed even though the saved bytes matched. Differences in 21 register screens and 12 undo tree labels overlapped. The test starts with known values in the small-delete, numbered and yank registers. It checks `:registers`, `:undotree` and the file after editing, undo and redo.

The first development run passed six of seven groups. The Rust undo tree was still open when the driver sent `:w`. The driver now waits for the picker to close and checks the starting register values. Before the final Insert helper cleanup, all 27 histories matched 189 styled screens and 81 saves against each of the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release.

At `4716dcc`, all 120 comparison groups passed against the isolated terminal. The run included those 27 histories plus 188 mapped input cases, 295 selection cases, 165 range edits, 18 undo and redo histories, 146 position cases and 89 clipboard histories. All 687 sanitizer checks passed.

The frozen Apple Silicon build at `4716dcc` (digest prefix `2e809f245ddd`) passed the self-check, 687 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.739 seconds, with 496 passes and two skips. The signed desktop build and hidden AppKit test passed, including a 1080 × 680 capture. Benchmarks ran with a guest active.

The frozen binary also repeated the comparison against the published Rust 0.17.0 release. All 27 histories, 189 styled screens and 81 saves matched.

The Debian run at `4716dcc` verified 1,560 files and passed 686 tests per runtime configuration and 22 keyboard cases. The process suite took 327.621 seconds, with 496 passes and two skips. The archive checksum matched (prefix `00a9a120fc7c`). The original and packaged executables were byte-identical (digest prefix `956006193671`), and both passed all 63 terminal replays.

### Formatting a paste with an attached language server

At `eec573c`, Vim sends the updated document before requesting formatting of the pasted range. This requires `formatting.on_paste` and an attached, enabled server that supports document synchronization and range formatting. Choosing an external formatter disables this request. K1 ignores superseded or stale replies, replies from detached servers and invalid or overlapping edits.

**Undo runs in two steps when the server changes the text.** The first undo reverses the server’s formatting. The second reverses the paste and its local indentation. A late reply cannot save the file.

The [Mac development comparison](../tests/parity/paste_format.py) checked the text seen by a local formatter. The first 42 histories passed, then three of five additional cases passed. The final run covered positions inside a UTF-16 character and obsolete success replies.

The isolated Rust `a9af0d1f` terminal and the published 0.17.0 release were tested separately. Each run covered 47 histories, 43 requests, 307 screens and 141 saves. The totals include two independent checks of request order. Exact `--strict` agreement remains unverified.

The focused run passed 83 process tests and 686 sanitizer checks. For one [document snapshot](../tests/format-paste.k1) spanning the editing gap in a 1,048,577-byte document, temporary storage fell from 2,097,168 to 1,048,584 bytes.

The frozen Apple Silicon build at `eec573c` (digest prefix `a433a591f0fc`) passed its self-check, 686 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 137.919 seconds, with 496 passes and two skips. The desktop build, benchmarks and signed AppKit hidden-window test passed, including a 1080 × 680 capture.

The same archive repeated all 47 workflows against the published Rust 0.17.0 release. It confirmed the 43 requests, 307 screens and 141 saves, including both ordering controls.

The Windows x64 and Intel Mac builds at `eec573c` passed static checks. The Windows build also passed under Wine 8 in a guest with Symbola installed. Checks covered private console input, session ownership, files, Lua and desktop behavior. All hashes and the 1072 × 634 capture were verified.

The frozen Debian x86-64 run under QEMU at `eec573c` verified 1,559 exported files. It passed 685 tests per runtime configuration and 22 keyboard checks. The process suite took 326.189 seconds, with 496 passes and two skips. The archive checksum matched (prefix `20339f425082`). The packaged and original executables were byte-identical (digest prefix `56bdbd3cc9ee`). The installed self-check and all 63 terminal replays before and after installation passed.

### Indenting pasted Vim code in one undo step

At `85d3395`, `formatting.on_paste` aligns multiline code with the surrounding block while preserving relative indentation. Set it to `false` to keep the pasted indentation. Undo reverses the paste and its indentation together. Tabs and spaces inside multiline strings keep their original bytes, even when they occupy the same display width.

The [local formatting pass](../tests/paste-indent.k1) skips input over 512 lines or 256 KiB and files larger than 2 MiB. These limits do not truncate the paste. Only incoming bracketed terminal paste converts CR and CRLF to LF. Existing line breaks stay intact.

The Apple Silicon [paste comparison](../tests/parity/paste_indent.py) against isolated Rust `a9af0d1f` covered 361 scenarios, 4,069 screens including four selection controls, 184 in-memory clipboard events and 722 saves including 12 literal-byte checks. The frozen K1 terminal also passed this suite and all 89 clipboard histories against the published 0.17.0 release.

The development run passed 681 sanitizer checks. Per-key comparisons matched 18,863 states directly and checked 87 corrections separately.

The frozen Apple Silicon build at `85d3395` (digest prefix `5cfb119028f6`) passed its self-check, 681 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.275 seconds, with 496 passes and two skips. The desktop build and benchmarks passed.

**Debian paste test.** The first `85d3395` guest run stopped at 679 of 680 tests. A separate QEMU diagnostic showed that a 512-line paste retained all 2,560 input bytes even when the parser had no tree after 10 ms. With the existing one-second test budget, it produced 1,027 syntax events and the expected 4,637-byte formatted document. Both byte checks passed in the diagnostic.

Only the [tests](../tests/paste-indent.k1) changed at `b805d91`. One checks the size limits with a complete tree. A separate test verifies the entire unformatted paste and undo when no tree is available. Nine focused Mac sanitizer checks passed, including three language server checks.

The Debian x86-64 retry under QEMU used the original `85d3395` executable with the revised tests from `b805d91`. It passed 681 tests per runtime configuration, the self-check and 22 keyboard cases. The process suite took 335.581 seconds, with 496 passes and two skips. The archive checksum matched (prefix `e272c1b29298`). The installed executable was byte-identical to the original (digest prefix `991b36867876`), and both passed all 63 terminal replays.

### Highlighting JavaScript, TypeScript, JSX, TSX, YAML and Fish

At `f03265d`, K1 uses Rust Red’s highlighting queries for these six languages. The [importer](../tools/highlights.py) checks the query sources and license notices against the pinned grammar revisions. The [replacement test](../tests/source-render.k1) switched grammars 24 times, checked the parameter and built-in name colors and verified that the live arena count returned to its starting value.

The [syntax comparison](../tests/parity/syntax_views.py) went from no matching screens out of 240 to 200, then all 240 against both the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. The full run against the isolated terminal matched all 973 screens. These comparisons used a development build and cover the tested syntax inputs.

The frozen Apple Silicon build at `f03265d` (digest prefix `94fa0718eea2`) passed its self-check, 676 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 137.869 seconds, with 496 passes and two skips. The desktop build and benchmarks passed with a guest active.

### Selecting sentences and paragraphs with Vim counts

At `447ddaf`, Vim accounts for the spaces between sentences when a count changes the selection. Visual paragraph selections cover whole lines. The [per-key comparison](../tests/parity/prose.py) also checked operators ending at `ge` or `gE`, undo and redo.

Across 1,078 histories against isolated Rust `a9af0d1f`, the first run matched 4,806 of 7,824 states. The final run matched 7,780 directly and checked 44 carriage-return positions separately under the [Rust #549 decision](#editing-the-last-visible-character).

The first live run missed counted Visual prefixes and line-end status columns. The final [67 live histories](../tests/parity/prose_writes.py) matched 488 screens and 134 saves on each of the isolated terminal and the published 0.17.0 release. Another 33 screens checked the corrected status separately. Seven additional count cases matched 50 screens and 14 saves per reference.

Selecting the last sentence in a [65,537-sentence paragraph](../tests/prose.k1) used zero additional bytes in the event arena in that test. The measurement began after constructing the document.

The frozen Apple Silicon build (digest prefix `fce4dba3bc4d`) passed its self-check, 675 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 137.419 seconds, with 496 passes and two skips. The desktop build and benchmarks passed.

### Keeping Vim shortcuts out of Helix editing

An F6 binding for Vim’s `ForceSave` could write a Helix draft in Normal, Select or Insert mode. At `59331ce`, Vim bindings no longer intercept Helix file editing. Splitting a view or cycling windows keeps Select mode and each pane’s own ranges. Moving between buffers with `gn` or `gp` ends Select mode.

The first fix matched all 45 file pairs and 383 of 385 screens. After corrections to warning colors and Select mode during navigation, the [93 input histories](../tests/parity/helix_bindings.py) matched 769 styled screens and 136 explicit saves against each of the isolated Rust `a9af0d1f` terminal and published 0.17.0 release. The driver checked both files after every step, including before any intentional save.

The 26 isolated comparison groups included 61 hint screens and 162 command screens. Another 62 groups included 488 Helix view screens, 442 completion screens and 209 wheel screens with 61 separate cursor checks and 64 saves. Split reloads matched 116 screens and 28 saves, with three cursor corrections checked separately.

Nine of ten [window tests](../tests/helix-views.k1) passed before the fixture initialized its layout. All ten passed with the original assertion after setup was corrected. The frozen Apple Silicon build (digest prefix `f70b4a9d400b`) passed its self-check, 670 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 141.454 seconds, with 496 passes and two skips. The desktop build, benchmarks and static checks for Windows x64 and Intel Mac passed.

The signed AppKit build at `59331ce` passed its hidden-window checks. The Windows x64 build passed under Wine 8 in a QEMU guest with Symbola installed. All five payload hashes matched. Tests covered the console and editor, plugin workers, Lua file operations, authenticated shutdown, desktop input, undo, the project tree and frame capture (digest prefix `de365ad85566`). Native Windows remains untested.

The `59331ce` Debian terminal run verified 1,542 files and passed its self-check, 669 tests per runtime configuration and 22 keyboard cases. The process suite took 329.445 seconds, with 496 passes and two skips. The package checksum (prefix `182a9abcb035`) and ELF executable (digest prefix `d4a6961b5dae`) were verified. All 63 replays passed before and after installation.

### Keeping mapped Vim actions inside the selection

At `19146ad`, Vim runs a mapped selection action directly. A paste or deletion keeps the full Visual target visible, including a selected newline. Block paste follows display columns at wide characters. Dismissing an automatic suggestion finishes the change on every selected row.

An earlier run passed 47 of 49 groups across 291 histories. Two controls used incorrect test names. The focused rerun passed all five groups, including four completion cases.

The final Mac development run (tree `f1f47e3c`) passed all 77 groups against the isolated Rust `a9af0d1f` terminal. The [295 selection workflows](../tests/parity/mapped_selection.py) matched 2,231 screens and 872 saves directly. Another 56 screens and 13 saves used separate checks for the intended selection and edit.

The [in-memory protocol v5 client](../tests/parity/vim_clipboard.py) covered 89 clipboard histories, 1,020 screens including controls, 91 clipboard operations and 178 saves. The system clipboard stayed untouched. All 666 sanitizer checks passed.

The frozen Apple Silicon build from tree `f1f47e3c` (binary digest prefix `30fd571a7f07`) passed its self-check, 666 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.166 seconds, with 496 passes and two skips. The signed desktop build and hidden AppKit test passed. Benchmarks ran with a guest active.

The same binary passed all 65 comparison groups against the published Rust Red 0.17.0 release. The 295 selection workflows and 89 attached clipboard histories reproduced the development run’s exact matches and separate control checks.

The Debian run at `19146ad` verified 1,541 files, the ELF executable (digest prefix `d6b9f3b474dc`) and the package checksum (prefix `a6988b9ea0a9`). The self-check, 665 tests per runtime configuration and 22 keyboard checks passed. The process suite took 322.361 seconds, with 496 passes and two skips. All 63 terminal replays passed before and after installation.

### Running mapped cursor edits in Vim and Learn

At `ebbae10`, a mapped key can delete a character or word, backspace, insert a tab or newline, or open a line above or below. The physical Delete key remains unbound by default in Normal and Visual modes. An explicit binding can delete a character.

The first 35 F6 workflows matched 97 of 213 screens and 46 of 105 saves against the isolated Rust `a9af0d1f` terminal. The expanded [input comparison](../tests/parity/mapped_input.py) covered 188 histories with seven actions, counts, physical keys and printable bindings. The final development run matched 1,041 screens and 535 saves directly. Another 67 screens and 29 saves used controls for CR and CRLF joins, selected line breaks, and Insert movement or Delete after `DeleteWord`. The published 0.17.0 release gave the same totals just before the final Learn fix.

The first sanitizer run passed 656 of 657 checks. Routing practice actions directly to the lesson buffer fixed the remaining motion check. All 657 then passed, along with 40 process tests, 31 Essentials checkpoints, 22 guided and nine quick-tour states. The per-key suites matched 11,083 states directly and verified 43 corrections separately. The 18 mapped history and 59 clipboard cases also passed.

The frozen Apple Silicon build at `ebbae10` (binary digest prefix `55baf678b762`) passed its self-check, 657 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 141.141 seconds, with 496 passes and two skips. Desktop signature verification and the hidden AppKit smoke test passed. Benchmarks ran while a Debian guest and other terminal tests were active.

That same binary repeated all 188 workflows against the published Rust 0.17.0 release with the same 1,041 direct and 67 separate screen checks, plus 535 direct and 29 separate save checks. A development build passed 75 additional groups against isolated Rust `a9af0d1f`, covering repeat, navigation, text objects, mapped edits, Helix views, Insert mouse input and number edits.

**Offline plugin checks.** The same `ebbae10` Apple Silicon binary passed 67 comparison groups across 16 drivers against the isolated Rust `a9af0d1f` terminal. The run covered 365 named cases plus the [Lua JSON checks](../tests/parity/plugin_json.py).

The comparisons included 256 dependency screens, 187 manifest screens, 133 status screens and 27 shutdown records. They also checked 148 reload screens and 86 snapshots, 85 watch screens, 316 stream events and 205 dialog screens with 51 replies.

The [failure comparison](../tests/parity/plugin_failures.py) matched 42 of 46 screens exactly. Four screens retained the known host traceback differences. All 11 source jumps reached the correct location. The offline fixtures cover only these workflows. Native platform acceptance remains open.

The Debian run at `ebbae10` verified all 1,539 source files and the terminal executable (digest prefix `8a423feee445`). It passed its self-check, 656 tests per runtime configuration and 22 keyboard cases. The process suite took 327.814 seconds, with 496 passes and two skips. The package checksum matched (prefix `2de3498a7cfc`), and all 63 terminal replays passed before and after installation.

### Finishing typed input before a mapped undo or redo

At `7297c2d`, K1 finishes the pending insertion before applying a mapped history command. The [18 history cases](../tests/parity/mapped_history.py) ran separately against the isolated Rust `a9af0d1f` terminal and the published 0.17.0 release. Each run matched 84 screens and 54 saves directly. Another 46 screens and 30 saves matched a control that finished the edit before moving through history. A strict comparison of two cases reported 22 differences.

The wider run passed 54 groups and 651 sanitizer checks. Per-key checks matched 11,083 states directly and verified 43 corrections separately.

The frozen Apple Silicon build at `7297c2d` (binary digest prefix `220e01d0220d`) passed the self-check, 651 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 138.809 seconds, with 496 passes and two skips. The desktop build and signed hidden-window AppKit checks passed, including live settings changes. Benchmarks ran with a guest active.

The Debian x86-64 guest under QEMU at the same revision passed 650 tests per runtime configuration and 22 keyboard cases. The process suite took 325.880 seconds, with 496 passes and two skips. Package and ELF checks passed. All 63 terminal replays passed on both the built and installed executables. The binary and package digest prefixes were `9b710454f4e5` and `39a2f11a28ca` respectively.

### Drawing box and block characters without seams

At `a598764`, the [native drawing code](../desktop/box-drawing.k1) aligns box, block and Powerline edges to physical pixels. Accessibility keeps the original text.

The [geometry comparison](../tests/parity/box_drawing.py) used Revide’s unmodified drawing module from Rust `a9af0d1f`, egui 0.32.3 and 39 locked dependencies. It checked 164 symbols and eight text controls at 16 cell sizes and positions. Both development and optimized builds passed all 2,752 checks covering 13,846 triangles. After accounting for opposite vertex order, the largest coordinate difference was 0.000000477 points.

The [Mac pixel test](../tests/desktop_pixels.py) caught a separate problem. An early build showed ten dim columns at default settings and 13 with fractional settings. The first alignment fix still left 1,020 incorrect pixels across five rows with fractional padding. Aligning the AppKit background fill to the same pixel grid fixed the seams. The test failed on the earlier signed build and passed on the optimized build across solid regions of 222 × 110 and 205 × 105 pixels.

Eleven sanitizer checks passed, including [32 passes over all 164 symbols](../tests/desktop-drawing.k1). The three platform adapters passed strict syntax checks.

The frozen Apple Silicon archive at `a598764` (binary digest prefix `2dddb1f4ea58`) passed its self-check, 649 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.888 seconds, with 496 passes and two skips. The signed desktop build and benchmarks passed with a guest active.

The Windows x64 and Intel Mac builds passed static checks. The Windows builds also ran under Wine 8 in a Debian QEMU guest with Symbola installed. Checks passed for files, private state, plugins, the console, Lua file operations, session ownership, desktop input and undo. Verification covered five digests and the captured frame (prefix `88324efe180a`).

The GTK desktop at `a598764` passed under Xvfb in Debian. Verification included the installed build, package (digest prefix `18aa8811b5e8`) and desktop executable (`7cf98842201d`).

**Two Apple Silicon comparison runs at `a598764`.** Both used local services and the isolated Rust `a9af0d1f` terminal.

- All 78 language and save groups passed. Language checks matched 924 screens, 162 requests and 68 saves, with six [Rust #535](https://github.com/codersauce/red/issues/535) cursor checks counted separately. Helix completion matched 442 screens, 79 requests and 65 saves. References matched 171 screens and 75 messages.
- All 32 Agent and inline groups passed. They included 69 write screens, 135 replies, 18 files and 192 language server tool replies.

### Reloading desktop fonts and padding

At `ebfaf00`, the [desktop window](../desktop/profile.k1) watches both settings files for changes to the font family, size, weight and padding. Invalid settings leave the last valid layout in place. At this revision the box drawing option covered only Powerline separators. The [next drawing update](#drawing-box-and-block-characters-without-seams) extended it to box and block characters.

The comparison with the published Revide executable matched all 258 settings checks across 137 cases, including a symbolic link. Across 48 settings replacements, reserved capacity stayed constant. Sixteen sanitizer tests passed, along with strict C and Objective-C checks for the three desktop adapters.

The first synthetic Option key trial read a pending document-open event. After processing the startup queue first, the signed optimized Mac build passed [hidden-window checks](../desktop/window-check.k1) in four profiles. They covered the default settings, a linked configuration using Courier at 18.5 points with weight 700 and padding 23, and sizes of 8 and 64 points.

Typed `XY` survived an invalid setting and recovery. A synthetic Option-A produced one Alt shortcut or one `å`, depending on configuration. F6 and accessibility checks passed.

The frozen Apple Silicon archive at `ebfaf00` (digest prefix `546195b26013`) passed its self-check, 645 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.941 seconds, with 496 passes and two skips. The signed hidden AppKit test passed. Benchmarks ran with a guest active. Windows x64 and Intel Mac checks at this revision covered static verification only.

### Reading and checking desktop settings

At `a9ae439`, K1 reads `revide.toml` alongside `config.toml`. Entries in `[revide]` override the separate file, followed by command-line overrides and dedicated font or cursor arguments. The native window used only the rounded font size at this revision. A [later update](#reloading-desktop-fonts-and-padding) added live font and padding changes.

The [desktop comparison](../tests/parity/desktop_settings.py) checked exit codes, printed settings, diagnostics and files against the verified Revide 0.17.0 executable (digest prefix `b7062699985e`). The first run matched 40 of 203 checks. After all 203 matched, expanded coverage exposed nine differences in 246 checks. The final development and optimized AppKit builds each matched all 256 checks across 136 cases.

At `3d7fc9a`, the parser reports where an unfinished TOML header needs its missing token. The terminal suite improved from 355 matches out of 356 to all 370 settings checks. It also matched 82 launches directly, with separate checks for intentional differences. The focused runs passed 117 terminal process tests and 15 sanitizer checks. The signed AppKit hidden-window test with default settings passed before the last parser refinement.

The separate Debian terminal run at `a9ae439` verified 1,530 files and passed its self-check, 643 tests per runtime configuration and 22 keyboard cases. The process suite took 344.669 seconds, with 496 passes and two skips. The package checksum matched, and all 63 terminal replays passed before and after installation (binary digest prefix `cbfdbf83e9ce`).

### Checking configuration before first launch

At `784a484`, checking the configuration before first launch can prepare the editor’s settings directory for its log. Validation does not create missing parent directories for custom paths. A relative log path requires a known settings directory. The [first-run tests](../tests/first_run_test.py) cover default and custom logs.

The focused run passed 117 process tests and nine sanitizer checks. Against the isolated Rust `a9af0d1f` terminal, 356 settings checks and 82 launch comparisons matched. Four completion scripts had separate checks for intentional differences.

### Comparing the published Linux terminal

On Debian x86-64 under QEMU, the `823e7d6` K1 executable (`b22fc89b5f06`) was compared with the published Rust Red 0.17.0 Linux release. Verification covered the signed checksum list, archive (`761ef0541b01`) and executable (`b763deb66d6d`).

The first session tests stopped before registration. With a 96 × 26 controlling terminal, both self-checks passed. The comparison matched 48 styled Blood screens, 22 keyboard help screens, 116 split reload screens and 28 saves. Three [Rust #535](https://github.com/codersauce/red/issues/535) cursor corrections were checked separately. Rust Red still emitted a warning about a weak `GLIBC_2.39` dependency. A separate K1 trial verified session registration and shutdown in both directions.

At `2fedbe0`, the [session tests](../tests/session_test.py) start the owner without a controlling terminal and give the attaching client its own terminal. All 35 Mac session tests passed.

The GTK desktop at `823e7d6` passed under Xvfb in the Debian guest, both as built and after extraction from the package. Each run checked a 1080 × 655 capture, resize, input, private clipboard, save, undo, redo and quit. The executable (digest prefix `382e306d6654`) was identical inside the package (prefix `1a7227299f7b`).

### Saving from a Vim mapping without leaving Insert mode

At `b8be538`, a mapped save keeps Insert mode active. A save or successful reload creates an undo boundary. Undo after a forced reload restores the typed text. The `.` command repeats the text without repeating a file operation, even if the write failed.

The [mapping tests](../tests/parity/mapped_saves.py) covered Save, Save As, Save All, forced writes and reloads across Normal, Insert and three Visual modes. Each step checked the cursor, styled screen and three files. A separate Normal-mode control verified the restored text and cursor after undoing a forced reload.

The isolated Rust `a9af0d1f` terminal and the signed Apple Silicon release at `4da31e70` were tested independently. Each run produced the following results.

| Comparison | Result per Rust reference |
| --- | --- |
| 64 mapped workflows | 486 exact screens, one separate undo check and 487 checks of three files |
| [Formatting](../tests/parity/format_save.py) | 35 runs and 251 document messages |
| [Two documents](../tests/parity/write_all.py) | 14 runs and 129 document messages |
| [External formatters](../tests/parity/write_external.py) | Eight groups and 12 calls |

The 50 groups against the isolated terminal included 116 split screens, three separate cursor checks and 28 saves, plus 32 Helix screens and ten saves, 392 message screens and three saves, and job checks. The focused run passed 133 process tests and 640 sanitizer checks.

At `3151614`, the [Save As comparison](../tests/parity/format_save.py) replaced a fixed 450 ms delay with a wait for the server’s document notifications. Six formatting groups had failed under load while Rust’s `didOpen` or `didSave` messages were still pending. The revised driver matched all 29 workflows and 211 reference document messages on the frozen `064ced4` binary against the isolated Rust `a9af0d1f` terminal.

The frozen Apple Silicon archive at `b8be538` (digest prefix `91bf17bd05fb`) passed its self-check, 640 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 134.884 seconds, with 493 passes and two skips. The desktop build and signed hidden-window AppKit checks passed, including saving in Insert mode, independent undo and Save All. The benchmark ran with a guest active.

### Wrapping submitted Agent messages

The first safety comparison at `064ced4` passed 12 of 13 groups. Two of ten [launch policy screens](../tests/parity/agent_policy.py) wrapped the separator before `:AgentHistory` differently. The launch arguments and thread requests matched. At `148d667`, submitted messages wrap at whitespace. The [layout test](../tests/agent-activity.k1) checks that copying a wrapped message preserves the original text.

All 22 optimized Agent comparison groups passed with local providers. They covered all ten launch policies, 12 resize samples across 11 widths from 70 to 155 columns and back to the starting size, and 55 conversation screens. The write checks matched 69 screens, 135 replies and 18 files. Other checks matched 192 language tool replies and 273 other tool replies. The run passed 59 process tests and 639 sanitizer checks.

The frozen Apple Silicon build at `148d667` (digest prefix `ec046c73d522`) passed its self-check, 639 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 138.675 seconds, with 489 passes and two skips. The desktop build and benchmarks passed. A signed AppKit test in a hidden window covered native input, undo, saving during Insert mode, Save All, a rejected clipboard operation, accessibility and frame capture.

### Keeping Lua cursor reads on the original document

Typing a character and switching files in one burst could drop the `InsertCharAtCursorPos` event. At `88e480a`, K1 saves read-only replies for pending callbacks when a file or pane switch occurs, within the queue’s memory limit. It preserves command order, discards reads if the original document changes and prevents a delayed action from moving the new pane’s cursor.

The [switch comparison](../tests/parity/cursor_switch.py) covered 18 histories against the isolated Rust `a9af0d1f` terminal. All 65 cursor events matched, with three matching reads per event. The [lifetime checks](../tests/plugin-changes.k1) repeated 32 transitions. A [process check](../tests/plugin_test.py) switched buffers with `:bn` and verified that a stale action could not move the destination cursor.

All 46 comparison groups passed. The 78 file event histories matched 680 screens, 1,306 callbacks and ten saves. The run also covered 12 movement sequences, 126 Lua navigation screens, 22 event recorder screens and 274 buffer screens with one earlier safeguard checked separately. All 638 sanitizer checks and 137 process tests passed.

### Checking the Red 0.17.0 integration

On Apple Silicon, the frozen `064ced4` build passed 636 ordinary and 636 optimized tests, 22 keyboard protocol cases and 63 terminal replays. The first process run took 141.705 seconds. Among 490 tests, one catalog test failed in five subcases and two tests were skipped.

At `823e7d6`, the isolated Rust terminal regenerated only five [splash screen version strings](../tests/parity/plugins.json) from 0.16.3 to 0.17.0. Both editors then passed 13 plugin scenarios and 39 plugin tests. All 17 K1 catalog tests passed.

With only the fixture file replaced, the same Mac binary (digest prefix `643b2bca2815`) passed the self-check, 63 terminal replays and 488 process tests with two skips in 129.787 seconds. All 636 sanitizer checks, the desktop build, benchmarks and hidden AppKit checks passed.

Eight per-key suites against Rust `a9af0d1f` matched 11,083 states directly and verified 43 deliberate corrections separately. The run included 582 structural editing states.

The Intel Mac and Windows x64 builds at `aec19a4` passed static checks. The same Windows binaries passed two Wine 8 runs. The first capture (`f83101d4585b`) showed missing glyph boxes for the lightbulb emoji. After adding the existing Symbola font only to the guest, the second capture (`668731b97183`) showed the emoji in both the file text and name. Native Windows remains untested.

The first broad terminal comparison on the frozen `064ced4` build passed 269 groups, including 55 file mapping histories and 733 syntax screens. Separate approval and command comparisons passed across all 134 bundled themes.

On Debian x86-64 under QEMU, the `823e7d6` run used 1,524 files. It passed 635 ordinary and 635 optimized tests, 22 keyboard cases and 63 terminal replays. The first process run took 498.646 seconds, with 486 passes, two platform skips and two inline history timeouts. Both timed-out tests passed in isolation on the unchanged binary (digest prefix `b22fc89b5f06`).

The full Debian retry at `823e7d6` used the same source and binary. The process suite took 377.546 seconds, with 488 passes and two skips. Zsh was unavailable and the Finder check applies only to macOS. The self-check, 635 sanitizer checks, package checksum (prefix `4bce0eabbbb2`) and 63 terminal replays before and after installation passed. The two initial timeouts remain unexplained.

### Searching keyboard shortcuts by topic

At `064ced4`, `:help` and `:h` open keyboard shortcuts by default. Try `:h close window` to search across contexts. Tab returns to the current context, where Enter can run a matching action. Set `k1_help_commands = true` to use the K1 guide.

Five alias cases and an F6 startup check failed initially. In the final development run against the isolated Rust `a9af0d1f` terminal, all 16 groups passed. They included 206 [keyboard help screens](../tests/parity/shortcut_help.py) with 17 new topic cases, 23 command screens, 72 syntax screens and 66 structural screens with 26 saves. The structural results include 47 Blood screens and 18 saves.

The run also checked 356 settings launches, 628 catalog cases, 125 help invocations, generated sources and palette metadata. Of 86 launch comparisons, 82 matched directly and four scripts had separate checks.

### Editing Blood files and Markdown code blocks

K1 bundles syntax highlighting, indentation and structural navigation for Blood source files and manifests. When `blood` is available, the default language server command is `blood lsp`. The [local server fixture](../tests/parity/blood.py) improved from six matches out of nine to all nine. The server starts in the editor’s working directory. Its protocol workspace URI still follows markers such as `workspace.blood` and `package.blood`. All 12 workspace checks passed.

Before the grammar was added, none of the initial 48 syntax screens matched. The next run matched 41. Closing the Markdown scanner before parsing embedded code fixed later fences. The expanded cases checked mixed languages across three themes. K1 reuses one bundled parser per language per document and limits viewport work to 16 fences and 64 KiB.

**Typing above fenced code.** The [typing test](../tools/latency.py) used a 3,000-byte Markdown file at 96 × 26. Three alternating trials per build sent 64 keys each and checked the saved bytes. The times below are medians to terminal output and exclude display time.

| Build | Typing p50 | Typing p95 |
| --- | ---: | ---: |
| K1 before parser reuse | 63.781 ms | 68.162 ms |
| K1 with parser reuse | 0.584 ms | 0.775 ms |
| Isolated Rust `a9af0d1f` | 0.548 ms | 0.844 ms |

The precommit run passed 636 sanitizer checks, including 32 edit and undo cycles. At `aec19a4`, 16 grammar archives were verified for offline cross-builds.

### Opening files and locations from Vim mappings

At `895bc61`, a mapping can open a file in the current window or a horizontal or vertical split. The editor resolves positions against the live destination, including unsaved text. `MoveToFilePos` takes a one-based line and a grapheme column. `OpenLocation` takes a zero-based line and a specified column encoding. An invalid byte boundary produces a warning.

The initial six cases failed to open the destination. Before the final fixes, 54 of 55 groups passed against the isolated Rust `ec516f8d` terminal. The 55 [mapping histories](../tests/parity/mapped_files.py) matched 468 screens and 116 saves, with three [Rust #550](https://github.com/codersauce/red/issues/550) highlights checked separately. The remaining group differed in the color of the E37 warning for unsaved changes. All 202 settings checks passed on this build.

After fixing that warning and dot repeat following an empty Insert, all 14 focused groups passed. The 37 mapping histories matched 306 screens and 80 saves. Three additional checks verified that the highlighted block included the `g` that deletion removed. The 14 [file event cases](../tests/parity/file_events.py) matched 108 screens and 120 callbacks.

The run passed 632 sanitizer checks and 92 process tests. The cases covered Insert and Visual mode, UTF-16 and byte positions, per-file undo, Escape and repeat. At `895bc61`, a queued cursor callback could still be stale after typing and immediately switching files. The [later file switch comparison](#keeping-lua-cursor-reads-on-the-original-document) verified the fix.

The frozen Apple Silicon archive at `895bc61` (binary digest prefix `116eddcd7b35`) passed its self-check, 632 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 158.456 seconds, with 488 passes and two skips. The desktop build, signed AppKit hidden-window checks and benchmarks passed.

### Waiting for search results before selecting a row

Under load, 16 of 20 development comparison groups passed. Two Find in Files groups, one Git group and one NeoTree group sampled unfinished work. Both editors can show `No matches` while a search is still running. In the vertical split case the test selected row 1 instead of row 2.

In one timing probe, the old wait ended after 2 ms in K1 and 4 ms in Rust. All rows were visible after 261 ms and 166 ms respectively. At `654e05a`, only the tests changed. They still log pending states and now wait for the [completed query](../tests/parity/project_search.py), the [first child of an expanded folder](../tests/parity/neotree.py) or the [selected Git diff](../tests/parity/git_dashboard.py).

All seven rerun groups passed on the frozen `ebb7f8c` binary against the isolated Rust `ec516f8d` terminal. The 19 search, four NeoTree and two Git cases matched 157 styled screens and eight saves.

### Verifying the Learn fix on Apple Silicon

After the [Learn practice fix](#moving-to-the-right-character-in-learn-practice), the frozen `ebb7f8c` build (digest prefix `f78322abcc92`) passed its self-check, 628 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 162.766 seconds, with 485 passes and two skips.

The signed AppKit build passed a hidden-window test covering saves, splits, directory navigation, multiple carets, drafts, marked text input and frame capture. The benchmark ran with a guest active.

## 22 December 2026

### Moving to the right character in Learn practice

The frozen Apple Silicon archive at `e5f7545` passed 627 ordinary and 627 optimized tests. The process suite took 159.311 seconds, with 484 passes, two skips and one Learn failure. In practice, `$x` deleted the first letter of `let` instead of the extra semicolon. The same executable reproduced the error in all 12 attempts.

At `ebb7f8c`, Learn uses the editor’s navigation handler for permitted lesson actions. The [practice check](../modal/tutorial.k1) verifies that movements affect only the lesson and that an unrelated document stays unchanged. Twelve focused repeats, 28 process tests and five sanitizer checks passed.

To address separate timing differences, the [Essentials comparison](../tests/parity/learn.py) waits for help to close and the third completion ID to be saved. The [tour comparison](../tests/parity/welcome.py) waits for the theme picker to open and close. Three complete runs against the isolated Rust `ec516f8d` terminal each matched 31 Essentials checkpoints, four completions, two practice saves, nine quick-tour states and 22 guided-tour states.

### Moving with custom Vim key bindings

At `e5f7545`, a mapped key can move by word, sentence, paragraph or screen position in Normal, Insert and Visual modes. For example, setting `keys.insert.F6 = "MoveToLineEnd"` moves the insertion point to the end of the line.

None of the first 12 cases matched completely. The expanded [navigation comparison](../tests/parity/mapped_navigation.py) on Apple Silicon against the isolated Rust `ec516f8d` terminal covered 120 Normal, 29 Insert and 11 Visual histories. Across all 160, 1,106 screens and 320 saves matched directly. For 20 additional screens, the driver checked the position and line colors after Rust redrew the view. Four more checked the caret against the actual line-end edit position. A strict sample matched 12 of 14 raw screens and all four saves.

An intermediate Escape change broke 32 repeat states. Limiting the change to mapped movement restored all 1,263 original states. The repeat suite matched 1,629 states directly and checked 27 separately.

The final development run passed 49 groups and 89 focused sanitizer checks. It included 72 Vim navigation histories with 458 screens and 144 saves, and 55 repeat histories with 467 matching screens, one separate cursor check and 220 saves.

### Approving language tools in a terminal

At `a41be45`, the [terminal comparison](../tests/parity/package_terminal.py) on Apple Silicon matched ten plugin command transcripts against isolated Rust `ec516f8d`, including terminal colors. Nine tool selection trials checked the prompts and exit codes. They covered accepting with `y` or `yes`, declining, pressing Enter and reaching the end of input. The candidate program never ran.

The grammar check used plain text and no live catalog. Rust asked for approval on new and changed bytes. Enter declined both prompts. K1 reported that the grammar was inactive and showed how to approve it explicitly. The comparison matched eight stored approval records separately from the prompts. The checks also verified the trusted digest and removal of trust.

The [setup checks](../tests/parity/language_tool_setup.py) matched 27 command-line responses, including the order of JSON fields, and 52 styled screens. The run passed 85 process tests and 16 focused sanitizer checks. Of 86 editor launches, 82 matched directly and four shell scripts had separate checks for the intended differences.

The Debian run at `a41be45` passed 623 ordinary and 623 optimized tests, 22 keyboard cases and 63 terminal replays. The process suite took 628.359 seconds. Of 487 tests, 473 passed, two were skipped and 12 timed out, including a self-check. All 12 passed in isolation on the identical binary (digest prefix `5a3423a6fb58`) in 30.222 seconds.

The full Debian retry used the same binary. The process suite took 337.035 seconds, with 485 passes and two skips because Zsh and Finder were unavailable. The self-check, all 623 sanitizer checks and the package checksum (prefix `8fe2c706bbe9`) passed. All 63 replays passed before and after installation. The cause of the original 12 timeouts remains unknown.

### Recognizing destructive actions before confirming

At `08bc618`, an unselected destructive action uses the theme’s error color against the dialog background. The host API is now 0.24.0. Lua packages can still declare `red_api = "^0.23.0"`. K1 continues to require explicit approval for every new or changed native grammar, including official packages.

The initial Apple Silicon comparison against the isolated Rust `ec516f8d` terminal matched none of seven destructive confirmation cases. An intermediate run passed 24 of 27 groups. Four Git cases ran again after the driver waited for the updated labels.

The [theme comparison](../tests/parity/plugin_dialogs.py) went from 305 of 402 matching screens to all 402 across 134 themes after K1 used the resolved dialog colors. All 134 replies matched. Separate click and default-action checks covered ten screens and four replies.

All 34 groups passed in the final development run. These included 200 Lua dialog screens and 49 replies, 102 Git screens in 19 repositories, 159 NeoTree screens in 33 workspaces, 185 layout screens and eight files, 162 palette screens and 17 discovery checks. Language tool setup matched 27 command-line responses and 52 screens.

The run also passed 93 process tests, 17 focused sanitizer checks, 125 help invocations and 624 configuration checks. Of 86 editor launches, 82 matched directly. Four shell scripts had separate checks for K1’s approval wording and completion behavior.

### Editor inventory at 9aeaae7e

The [catalog and evidence at `cd7c525`](https://github.com/fcoury/red-k1/tree/cd7c5257ba8f78fe316b2b9959102e49c051babb/tests/parity) preserve the results for Rust Red `9aeaae7e`.

| K1 revision | Editor entries | Partial | Unverified | Blocked |
| --- | ---: | ---: | ---: | ---: |
| `cd7c525` | 6,235 | 424 | 5,807 | 4 |

The 137 records include 130 individual partial checks, four blocked checks and three groups. The groups cover five completion shells, 155 settings and 134 themes. All 80 distinct test references resolved at their eight cited K1 revisions.

Four [scope tests](../tests/parity_scope_test.py) and `make check` passed. Reports ran against both Rust checkouts. The `--accept` check failed at this revision. The [historical results](#what-the-comparison-inventory-counts) remained unchanged. Counts for overlapping tests, commands and workflows cannot measure a percentage of the port completed.

### Resuming a draft while another editor is open

At `cbf477a`, K1 [claims a recovery store](../sessions/resume.k1) before opening its workspace and reads it again under the lock. If the newest unsaved draft is in use, K1 can open an older unsaved draft. It refuses to substitute an unrelated clean session. Earlier K1 and Rust `9aeaae7e` could both open an occupied store twice.

**Reference at the time of the test.** Rust `ec516f8d` was four commits and 25 changed files beyond `9aeaae7e`. The locked build still required the unavailable Wasmtime 48.0.12. The isolated terminal comparison used the same omissions as before and retained 492 packages. All 25 changed files matched upstream byte for byte. The inventory stayed at `9aeaae7e` until [the next pin](#editor-inventory-at-ec516f8d).

The [recovery comparison](../tests/parity/ownership.py) matched Rust `ec516f8d` for active and released claims, including a detached session that had yet to publish its process ID. Both launch orders protected the live session. Importing into K1 left the Rust store unchanged.

The protocol v5 checks ran each editor’s client against the other’s session owner. An unsaved edit and its undo survived the round trip. Directory checks matched 67 screens with 16 cross-editor restores. Trials with 502 and 1,024 buffers matched nine screens each.

The run passed 47 process tests, 67 sanitizer tests and nine tutorial checks. The [first-run test](../tests/first_run_test.py) verified that a configuration file created while the welcome screen was open retained its bytes, file identity and modification time.

### Repeating a Visual edit at the end of a line

At `1c842b3`, a repeated single-line Visual edit stays within the current line unless the original selection included a line break. A repeated paste uses the current register. Two of three new [repeat tests](../tests/vim-repeat.k1) failed on the previous build. All ten repeat tests now pass.

The Apple Silicon [repeat comparison](../tests/parity/vim_repeat_writes.py) against the isolated Rust `9aeaae7e` terminal covered 55 histories, 467 matching screens, one separately checked cursor correction and 220 saves. The histories included four wrapped-text controls and 12 Visual controls.

The first run passed four of six groups. Making a fresh selection by hand changed the undo cursor. The revised comparison uses manual input to check only the replacement and its save. It checks both undo positions against the actual `.` command. All six groups passed.

The wider run passed 55 groups on the same editor code before the Zsh update. Visual paste matched 1,204 screens and 344 saves across 172 histories. Block editing covered 109 histories, 791 matching screens, 106 separately checked highlights and 218 saves. Mouse selection matched 187 screens and 82 saves across 41 histories.

Eight per-key suites matched 11,041 states directly and verified 43 separately, including one mode check for a blocked Backspace. After the Zsh update, 90 focused sanitizer checks passed.

The frozen Apple Silicon build at `1c842b3` (digest prefix `4ccc219670d8`) passed its self-check, 624 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 174.360 seconds, with 478 passes and two skips. The desktop build passed strict signature verification and a hidden AppKit test with `document/history.k1` open, including a 1080 × 680 capture. Benchmarks passed while a QEMU guest was running.

### Completing nested commands and filenames in Zsh

At `cccc560`, the first argument to `red-k1` in Zsh can complete either a command or a filename. For example, `language tools --profi` completes to `language tools --profile=`. After `--`, the script continues to suggest filenames even if a name matches a command.

All 17 [catalog tests](../tests/catalog_test.py) passed. Ten Zsh cases checked the actual editing buffer after completion. They first exposed the gap on the older K1 binary. The driver cleared each buffer without executing the suggestion. The run also checked Bash and Fish, generated metadata and Zsh syntax with `zsh -nf`.

Against the isolated Rust `9aeaae7e` terminal, 82 of 86 [editor launches](../tests/parity/launch.py) matched directly. Four separate checks verified the exact K1 grammar approval descriptions, including the Zsh argument layout. The `--strict` comparison still reports all four differences. No live provider was contacted.

### Opening language tools from the command palette

The offline Vim fixture showed 118 entries in K1 and 120 in Rust Red. At `db99bf3`, K1 added **Language tools** and **Set up language server**. The [setup comparison](../tests/parity/language_tool_setup.py) checked both commands and confirmed that cancelling left the server disabled.

The registry exported from the isolated Rust `9aeaae7e` terminal contains 112 built-in commands. With all bundled plugins, the [Vim palette](../tests/parity/palette.json) has 147 rows. Testing 44 queries against every row checked 6,468 match decisions. All 262 shortcuts and 316 action labels stayed unchanged.

The Apple Silicon run passed 15 comparison groups. It matched 162 styled command screens, 17 search and history checks, 27 command-line responses, 52 language setup screens and 185 status line screens with eight exact TOML saves. It also passed 33 process tests and 20 sanitizer checks. A separate run before catalog regeneration matched 627 comment screens and 212 saves.

**Theme rerun.** At `db99bf3`, 267 of 268 palette screens matched. The Rust capture for Gruvbox showed **Disable line wrapping** first. Four isolated pairs matched all eight frames. Replaying the prefixes showed both editors ranked **Disable line wrapping** first for `wr` and **Toggle line wrapping** first for `wrap`.

At `df3fb16`, only the [comparison driver](../tests/parity/command_views.py) changed. It waits for the complete query in both editors before checking order, cell styles, cursor and the view after closing the picker. The same Mac binary matched all 268 screens across 134 themes against the isolated Rust `9aeaae7e` terminal.

The initial Debian process suite at `db99bf3` had 471 passes, one skip and seven timeouts across 479 tests. All seven passed in isolation on the unchanged binary (digest prefix `f96d72ed0b0e`).

The full retry used the same source and binary, with the digest checked before and after. The process suite took 390.722 seconds, with 478 passes and one skip. All 619 sanitizer checks passed. The package checksum matched (prefix `cca3a8f5862e`), and all 63 replays passed before and after installation. The cause of the earlier timeouts remains unknown.

### Keeping status line shortcuts visible while scrolling

At `2c99b3b`, `:statusline` reserves a full row below the columns for actions. The [footer test](../tests/settings_ui_test.py) scrolls the list, clicks F1 in the unchanged footer and cancels without writing settings.

On Apple Silicon, the [layout comparison](../tests/parity/settings_ui.py) against the isolated Rust `9aeaae7e` terminal matched the original 166 styled screens and eight saved layouts. Three new footer histories brought the total to 185 screens. The first run matched 184 because a burst of keystrokes produced a frame before scrolling finished. Both editors reached the same row.

Only the driver changed to wait for that row in both editors. The same K1 binary matched all 185 screens and eight saved TOML files. Both previews and cancellation passed, along with six process tests, nine focused sanitizer checks and `make check`.

### Highlighting the selected picker row

At `4667a46`, the picker blends a translucent row marker with the actual selection background. The theme comparison matched 268 screens and their settings states across all 134 bundled themes.

### Applying an inline edit without saving

At `7ac8c74`, an inline reply can update the buffer immediately if the prompt is still open and the proposed edit stays within the unchanged target. **Saving remains explicit.** Press `v` to review, `u` to undo or `r` to refine. Press Escape while the request is pending to review its reply later. Set `agent.auto_apply_inline_edits = false` to require approval every time.

A wider proposal always requires approval. It must cover the original cursor target in the same file and include the exact original lines. An explicit selection cannot expand. Press `a` to apply without saving, `s` to apply and save or `d` to decline.

The [applied edit comparison](../tests/parity/inline_applied.py) against the isolated Rust `9aeaae7e` terminal matched 54 styled screens across 22 workflows. Each submitted one turn to a local fixture and left the file unchanged on disk.

The first run passed 13 of 15 groups. The history and review tests read the Rust terminal too early. Both passed on the same K1 binary after the tests waited for the expected state. The combined checks covered 156 restored screens, four review saves with neighboring files unchanged, 145 prompt screens with 12 style checks, 25 offline history screens, 96 annotation screens and 53 Agent approval screens with 49 replies.

The frozen Apple Silicon build (digest prefix `4d2b35d26208`) passed its self-check, 619 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 218.849 seconds, with 474 passes and two skips. Benchmarks and the signed AppKit hidden-window test passed.

### Reviewing inline edits and undoing the right change

At `4071461`, Space followed by `v` opens a review of an inline change. The review shows the literal filename and offers undo for that transaction. A newer edit removes the undo action from the review.

The [recovery comparison](../tests/parity/inline_recovery.py) checked 156 restored screens across 13 workflows, including 45 styled history dialogs. Two screens used a separate filename of equal width to check the layout. The [fresh review test](../tests/parity/inline_review.py) verified four saves across two isolated runs and confirmed that the neighboring files stayed unchanged.

Other checks matched 25 offline history screens, 96 annotation screens and 145 inline prompt screens with 12 style checks. The focused run passed 33 sanitizer checks and 31 process tests.

**Apple Silicon retry.** The first Mac run passed 616 ordinary and 616 optimized tests. One draft reuse test failed. It passed 16 isolated repeats, then failed on all three forced resizes. At `db84b62`, the [test](../tests/conversation_test.py) waits for the cursor to return to the last letter after Escape before sending undo. All 18 forced and 12 ordinary repeats passed.

The same binary (digest prefix `136b4060e985`) passed 467 process tests with two skips in 147.047 seconds. All 616 sanitizer checks, package signature verification and benchmarks passed.

### Repeating typed text after automatic wrapping

At `bf587e6`, repeating an insertion after a comment wraps inserts only the text the user typed. A mapped linewise yank keeps all selected characters and line separators, including text on a final line without a newline.

Four [repeat checks](../tests/parity/vim_repeat_writes.py) used retyping as a control. Five [mapped yank checks](../tests/parity/mapped_edits.py) used ordinary `yy`. The tests also verified the original Rust output bytes separately.

The optimized Apple Silicon run against the isolated Rust `9aeaae7e` terminal passed 125 of 131 groups initially. Six groups started before the executable was ready. All six passed on retry with the same binary. Across 643 histories, the comparisons covered 3,955 shared screens and 1,367 shared saves, plus 20 separate marker or cursor checks and three CRLF byte checks. The 106 focused sanitizer checks and all 59 Vim clipboard histories passed.

**Apple Silicon retry at `bf587e6`.** The first process run had 466 passes, two skips and one Learn failure. The test read a stale screen after closing Learn. Thirty isolated retries passed, but a queued resize reproduced the failure in all five attempts. At `a30ea2b`, the [Learn test](../tests/learn_test.py) waits for the restored editor before checking both unsaved panes. All 20 forced retries passed.

Only that test file changed for the full rerun on the same binary (digest prefix `4f07273f324f`). The process suite took 144.853 seconds, with 467 passes and two skips. The build passed 615 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The signed desktop build and benchmarks passed.

The Debian x86-64 guest under QEMU at `a30ea2b` passed 614 tests per runtime configuration and 22 keyboard cases. The process suite took 568.218 seconds, with 468 passes and one skip. The package checksum matched (prefix `0358584dd36d`). All 63 terminal replays passed before and after installation (executable digest prefix `a390ebdf6bce`).

### Protecting Vim selections during clipboard requests

At `635b65c`, a delayed clipboard reply belongs to the selection that requested it. An empty reply leaves the selection and document unchanged. If a read is missing or refused, K1 can use a local register.

With `clipboard.sync_on_yank = true`, the default register also sends text removed by `x`, `dd`, `cw` and lowercase Visual `p`. Uppercase `P` preserves the register. The [port plan](port-plan.md#milestone-2--full-parity-with-rust-red) at `28291ef` records the selection and clipboard rules.

The [Vim comparison](../tests/parity/vim_clipboard.py) on Mac used the isolated Rust `9aeaae7e` terminal and an in-memory clipboard. Across 59 histories it checked 652 styled screens, 67 client operations and 118 saves, including undo. These totals include two empty-paste controls and three separately verified multiline selection highlights.

The Helix comparison checked 315 screens and 135 client operations. A separate terminal run checked 15 screens, four OSC 52 writes and two saves. The RPC tests verified 15 transfers and seven blocked writes. None of these tests accessed the live system clipboard. The focused run passed 23 sanitizer checks and 74 process tests.

The frozen Apple Silicon archive passed its self-check, 612 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 151.523 seconds, with 467 passes and two skips. The signed AppKit build, hidden-window test and benchmarks passed.

### Completing language tool and grammar approval commands

At `ff32657`, the [editor command-line comparison](../tests/parity/launch.py) matched 82 invocations directly. Four additional checks verified K1’s wording for explicit native grammar approval. Three standalone commands were outside the editor comparison. The focused run passed 64 process tests and 18 sanitizer checks.

The [completion tests](../tests/catalog_test.py) found all six expected nested suggestions in both Bash and Fish. Examples included `language tools --profile` and `plugin install --trust-native-grammars`. At `ff32657`, both editors’ scripts in Zsh 5.9 offered only top-level completions unless a filename came before the subcommand. The [later Zsh checks](#completing-nested-commands-and-filenames-in-zsh) verified the K1 fix at `cccc560`. Elvish and PowerShell checks covered script contents only.

### Editing at an explicit position

At `73bcdb0`, mapped actions can delete text at a specified position, type a string or insert pasted text. Deletions count Unicode scalars. Cursor and block positions count graphemes, so a letter with a combining accent occupies one position.

With format-on-paste disabled, the [position comparison](../tests/parity/mapped_positions.py) initially matched 112 of 471 screens and 90 of 170 saves. None of the first 85 histories matched completely. After the fix, all 85 passed.

The expanded suite covered 146 cases. It matched 810 screens and 289 saves directly. In three block cases, K1 kept CRLF pairs intact following the [Rust #549 decision](#editing-the-last-visible-character). Nine screens and three saves were checked separately against the expected results for each editor.

The optimized Mac build passed all 140 groups against the isolated Rust `9aeaae7e` terminal. Across 683 workflows, 4,595 screens and 1,359 saves matched directly, with 129 screens and seven saves checked separately. The run also passed 328 settings cases and 91 focused sanitizer checks.

The frozen Apple Silicon archive used tree `dd50adb9`. It differed from `73bcdb0` only in this log. The archive passed 604 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 129.226 seconds, with 466 passes and two skips. The desktop build, benchmarks and signed AppKit test passed, including a 1080 × 680 capture.

Under Debian x86-64 in QEMU, the `73bcdb0` run verified 1,501 files and passed 603 tests per runtime configuration and 22 keyboard checks. The process suite took 362.970 seconds, with 467 passes and one skip. All 63 terminal replays passed before and after installation. The archive and executable digest prefixes were `c76bfd981730` and `df5f1ec7eed2` respectively.

### Editing a range from a Vim key mapping

At `a6eae8e`, a mapped edit can specify a range using zero-based Unicode scalar positions. The end position is excluded. A count before `DeleteCurrentLines` repeats the command, so undo can restore one deletion at a time.

The [mapped edit comparison](../tests/parity/mapped_edits.py) matched 884 screens and 304 saves across 152 histories, including undo. It covered ranges, joins, indentation and case changes. [Mapped linewise yanks](#repeating-typed-text-after-automatic-wrapping) were checked later.

The optimized Mac run passed 149 groups against the isolated Rust `9aeaae7e` terminal. Across 729 histories, 4,708 screens and 1,530 saves matched directly. Another 131 screens and four saves had separate checks. All 308 settings cases and 89 focused sanitizer checks passed.

Eight per-key comparisons used the [reference driver](../tools/oracle.rs) compiled with the same libraries Cargo selected for the isolated build. Of 11,066 states, 11,024 matched directly. The other 42 verified corrections in repeat (26), number edits (13) and movement (three).

The Apple Silicon archive used tree `6aa2ad76`, the exact tree committed at `a6eae8e`. The binary (digest prefix `943902e0d4c0`) passed its self-check. The run passed 599 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 129.207 seconds, with 466 passes and two skips. The signed desktop build, benchmarks and hidden AppKit test passed, including a 1080 × 680 capture.

### Reflowing comments by hand

At `3837662`, Vim’s `gq` formats text and the `gc` text object selects a comment for an operator. For example, `gqgc` wraps the current comment and `ygc` copies it. The [editing tests](../tests/reflow.k1) check tab indentation, CRLF boundaries, the last newline and undo. The live checks also cover mapped commands and repeat.

The initial direct comparison with Rust’s `reflow_text` found 2,165 differences. Handling trailing hyphens reduced that to 1,168. With the [pinned paragraph widths](#comparing-unicode-widths-for-display-and-paragraph-wrapping), all 66,765 cases matched, including 18,000 paragraphs generated from a fixed seed.

At `89fcdd7`, K1 extended the [visible edit target rule](#seeing-which-control-byte-an-edit-will-change) to soft hyphens. The Vim and Helix fixtures now include U+00AD, U+200B, U+2060 and U+FEFF. Each marker keeps the invisible character distinct from its neighbor.

The optimized Mac run against the isolated Rust `9aeaae7e` terminal passed all 138 groups. Across 541 histories, 3,292 screens matched directly and 155 were checked separately. Those checks covered 144 control and invisible-character screens, ten soft hyphen reflow screens and one [Rust #535](https://github.com/codersauce/red/issues/535) cursor position. The run also matched 1,178 saves, 588 Lua replies and 288 settings cases.

These totals include the [124 comment reflow histories](../tests/parity/comment_reflow.py), with 684 matching screens, ten separately checked markers and 248 saves.

The frozen Apple Silicon build (`4eaf5f79`) passed its self-check, 593 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 129.367 seconds, with 466 passes and two skips. The signed desktop build, benchmark of 100,000 moves and redraws and hidden AppKit test passed. The test captured a 1080 × 680 frame.

The Debian x86-64 guest under QEMU verified 1,495 files at `3837662` and passed 592 tests per runtime configuration and 22 keyboard cases. The process suite took 316.016 seconds, with 467 passes and one skip. The package and executable checksums matched (prefixes `1d288b203424` and `e990ee7fd974`). All 63 terminal replays passed before and after installation.

The Windows x64 and Intel Mac builds passed static checks. After verification of the executable hashes, the Wine 8 smoke test passed. The 1072 × 634 capture (digest prefix `b38f161a783f`) still showed missing glyphs for the lightbulb emoji in the file text and project tree. The saved bytes were correct.

The GTK desktop at `3837662` passed two Xvfb runs, including a 1080 × 655 capture. The executable (digest prefix `47e5b72bb2e4`) matched the copy inside the package (archive digest prefix `eb550f60c351`).

### Comparing Unicode widths for display and paragraph wrapping

The editor uses `unicode-width` 0.2.1 for display. Rust Red’s `textwrap` dependency uses 0.1.12 to fit words into paragraphs. At `452e630`, the [offline exporter](../tools/widths.py) checks both pinned source files before generating the K1 tables.

The comparison covered all 1,112,064 Unicode scalars and 132 possible display transitions per scalar. The previous display widths and transitions stayed unchanged. The paragraph table assigns a different width to 285 scalars.

### Toggling comments in Vim and Helix

At `2f6397a`, Vim applies the configured comment template to a count, motion or Visual selection. For example, `3gcc` toggles comments on three lines. In Helix, Space followed by `c` chooses markers for the language. Space followed by `C` toggles a block comment. The [editing tests](../tests/commenting.k1) cover Unicode indentation and overlapping marker choices.

The first 78 [comment histories](../tests/parity/comments.py) matched 360 of 457 styled screens and 142 of 156 saves. The next run matched all 156 saves while 403 screens matched. The expanded suite matched all 627 screens and 212 saves across 106 histories, including undo. It checked the caret in an empty block, tab colors, CRLF and files without a final newline.

The Apple Silicon development run passed 38 comparison groups against the isolated Rust `9aeaae7e` terminal. The [syntax comparison](../tests/parity/syntax_views.py) matched all 661 screens, including 81 new Python, HTML and PowerShell screens across three themes. Before the commit, `make check` and 587 tests in each of the ordinary, optimized and sanitized builds passed.

The frozen Apple Silicon archive at `2f6397a` (digest prefix `6dd707df149f7e23`) passed the self-check, 587 tests per runtime configuration, 22 keyboard protocol checks and 63 terminal replays. The process suite took 128.790 seconds, with 466 passes and two skips. The desktop build, signature checks and benchmarks passed.

The frozen `2f6397a` run on Debian x86-64 under QEMU verified 1,491 archive files. It passed 586 tests per runtime configuration and 22 keyboard checks. The process suite took 329.392 seconds, with 467 passes and one Mac-only skip. The package checksum (prefix `4c5c737d793b`) and installed executable (digest prefix `28f424b4c8a8`) were verified. All 63 replays passed before and after installation.

### Sending text styles to session clients

At `82edc80`, [protocol v5 render spans](../sessions/frame.k1) include `underline` only when it is true. The editor still sends `bold` and `italic` even when they are false. The [frame test](../tests/vim-multi.k1) checks plain text and underlined links. Eleven focused sanitizer checks and `make check` passed.

At `31924a3`, the Helix and RPC comparisons began sharing an [in-memory session client](../tests/parity/clipboard_session.py). It exercises the clipboard protocol without reading or writing the system clipboard.

### Integrating language tools and confirmation dialogs

At `c027035`, the main branch incorporated seven commits covering [language tool setup, profiles and companion servers](#language-pack-installation-tools-and-profiles) and [shared confirmation dialogs](#shared-confirmation-dialogs). [Rust Red PR #537](https://github.com/codersauce/red/pull/537) brought these features to [`9aeaae7e`](https://github.com/codersauce/red/tree/9aeaae7ec56f4afdb9bc85aa72d62e83cf48cf95), the upstream revision checked on December 22 at 22:11 UTC.

**Grammar approval.** K1 requires explicit approval for each new or changed native grammar, including updates from an interactive terminal. Use `--trust-native-grammars` or a separate `language trust` action. The editor starts on **Skip approval**. Rust Red at this revision grants trust by default in an interactive terminal. The [approval tests](../tests/language_tools_test.py) used inert files.

**Reference scope.** The new catalog contains 6,235 editor entries. Compared with `705bf1bd`, 66 names were added and three removed. No earlier status carried over.

A retry on unmodified `9aeaae7e` at 23:53 UTC on December 22 still stopped because the configured registry lacked the locked Wasmtime version 48.0.12. The isolated reference omitted the desktop, WebAssembly and standalone companion targets, as in the [earlier terminal comparison](#testing-the-updated-rust-editor). It retained 492 packages with unchanged versions and checksums and omitted 320. Full reference verification remains open.

The checks at `c027035` verified 199 runtime assets and 395 public actions. The [action parser check](../tools/actions.py) covered 237 actions that take no arguments and one alias, for 238 spellings. It did not exercise every action. The [command-line help check](../tools/cli_help.py) matched 125 invocations across 44 editor topics after accounting for the executable name and explicit grammar approval.

The [language tool setup comparison](../tests/parity/language_tool_setup.py) on Apple Silicon matched 27 command-line responses and 43 styled screens against the isolated Rust `9aeaae7e` terminal. The driver checked each application’s exact destination before aligning only the application prefix. Inline prompts matched 145 screens and 12 style checks.

The first [Agent approval comparison](../tests/parity/agent_native.py) matched 51 of 53 screens and all 49 replies. At `c027035`, approvals wait for earlier conversation callbacks. Later streamed output cannot delay them. The rerun matched all 53 screens, including 35 styled dialogs, and 49 replies. Conversation and activity checks matched 55 and 63 screens respectively.

The first [restored history comparison](../tests/parity/inline_recovery.py) missed “It is a color.” at step 14 in K1. Repeating the same test without changes matched all 58 screens, including 33 styled dialogs. The cause remains unknown.

Both frozen archives passed self-checks on an Apple M5 Max, 22 keyboard protocol checks and 63 terminal replays. The desktop builds, signature checks and benchmarks passed. Each runtime count applies separately to ordinary, optimized and sanitized builds.

| Revision | Runtime tests per build | Process tests passed | Skipped | Process suite time |
| --- | ---: | ---: | ---: | ---: |
| `4dfcd92` before integration | 577 | 444 | 2 | 118.121 s |
| `c027035` after integration | 584 | 466 | 2 | 159.336 s |

The signed AppKit build at `c027035` passed a hidden-window test covering Save All, undo, directory navigation, Alt-click, paste, text selection, bounds, focus, committed text, native keys and the project tree. The test captured a 1080 × 680 frame.

The Intel Mac terminal and desktop binaries at `c027035` passed x86-64 architecture and signature checks without a runtime test. The Windows x64 builds passed console and GUI subsystem, resource and DLL import checks.

**Windows x64 under Wine 8.** The first [smoke test](../tests/windows_smoke.py) timed out waiting 60 seconds for `io.exe`. The four executables and the test script had identical hashes on retry. A fresh guest ran `wine cmd /c ver` first and used `WINEDEBUG=fixme-all`. Checks passed for private files, workers, console input, Lua file operations, authenticated session startup and shutdown, and the desktop. The initial timeout remains unexplained.

The verified 1072 × 634 capture showed missing glyph boxes for the lightbulb emoji in both the text and the filename. The saved bytes were correct. Native Windows remains untested.

**Debian x86-64 under QEMU.** The integrated `c027035` build passed 583 tests per runtime configuration and 22 keyboard protocol checks. The process suite took 308.820 seconds, with 467 passes and one skip. Verification covered the package, self-check and executable (digest prefix `6e83ec914183`). All 63 terminal replays passed before and after installation.

The GTK 3.24.38 desktop at `c027035` passed strict C compilation and linking on Debian x86-64 under QEMU. Both the built and installed applications passed Xvfb checks for resize, input, private clipboard, save, undo, redo and quit. The 1080 × 655 capture was inspected. The archive checksum matched (prefix `ba392c515487`), and the extracted executable was byte-identical to the tested binary (prefix `92c94d505502`).

### Choosing a branch in Vim undo history

Undo an edit, make a different edit and undo again to return to the fork. At `4dfcd92`, `g-` and `g+` select an earlier or later branch and report its position. A count such as `2g-` moves up to two branches, stopping at the end. Ctrl-R or `U` follows the selected branch.

The `:undotree` picker uses the shared filter and omits file previews and icons. Set `k1_undo_commands = true` to enable `:u`, `:undo`, `:redo`, `:undoprev` and `:undonext`.

On an Apple Silicon development build, the [per-key comparison](../tests/parity/undo_branches.py) against `705bf1bd` improved from 143 matches to all 150. Against the isolated `8d4f5bb0` terminal, no complete workflow matched initially. After 19 of 25 matched, a seven-case rerun passed, bringing combined coverage to all 25 workflows, 231 screens and 50 saves.

The older `705bf1bd` terminal matched 217 of 231 screens and all 50 saves. Picker borders and command error colors differed. Both inspection comparisons passed, along with 49 process tests and 69 focused sanitizer checks.

The first Debian x86-64 run under QEMU at `4dfcd92` passed 576 ordinary and 576 optimized tests. The process suite took 428.924 seconds, with 444 passes, one skip and one timeout. The nested `.ignore` case timed out at `Loading agent…` before the prompt was submitted. Eight isolated repeats passed on the same verified binary (digest prefix `7132ef5df484`) in 45.623 seconds.

The full Debian retry at `4dfcd92` ran without source or test changes. The original terminal binary’s SHA-256 digest matched before and after the run. The process suite took 334.978 seconds, with 445 passes and one skip. All 576 sanitizer checks, 22 keyboard checks, archive verification and both self-checks passed. All 63 terminal replays passed before and after installation. The cause of the first timeout remains unknown.

### Editing several occurrences in Vim

At `adb0577`, Ctrl-N selects the next occurrence. Ctrl-Up and Ctrl-Down add a cursor above or below. Tab toggles extension mode. Shift-Left and Shift-Right extend the selections. The checks cover skipping and removing matches, copying, pasting, deleting, undo, mouse input and remapped keys.

The [per-key comparison](../tests/parity/multi_cursor.py) went from 272 matches out of 403 to all 970 states across 140 histories. With the updated reference driver, all 1,263 original states matched again. The separate movement, repeat and number suites matched 3,520, 1,612 and 1,105 states directly, with three, 26 and 13 cursor corrections checked separately.

The [68 live workflows](../tests/parity/multi_cursor_writes.py) matched 594 screens and 136 saves against each of Rust `705bf1bd` and the isolated `8d4f5bb0` terminal. The current comparison passed 68 groups, including 12 multi-cursor groups, editor mouse input and Helix. Before the archive run, 102 focused sanitizer checks included [16 rounds with 128 selections](../tests/vim-multi.k1).

The frozen Apple Silicon archive passed 577 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 114.294 seconds, with 442 passes and two skips. The desktop build, benchmarks and signed AppKit hidden-window test passed. The latter included a separate Helix Alt-click check.

**Navigation timing.** Seven alternating pairs on an Apple Silicon Mac used a 1 MiB text file with 131,072 matches. A Debian guest was running. Each median measures the time from sending the key until the terminal reported the expected `MULTI` status, excluding display time.

| Key in sequence | MULTI status | Rust `8d4f5bb0` | K1 development |
| --- | --- | ---: | ---: |
| Ctrl-N | 1/1 | 22.15 ms | 0.29 ms |
| `N` | 2/2 | 1.08 ms | 2.93 ms |
| `N` | 2/3 | 0.42 ms | 0.28 ms |
| `N` | 2/4 | 0.41 ms | 0.31 ms |
| `n` | 3/4 | 0.40 ms | 0.26 ms |
| `n` | 4/4 | 0.39 ms | 0.24 ms |
| `n` | 1/4 | 0.89 ms | 2.89 ms |
| `n` | 2/5 | 0.38 ms | 0.24 ms |

K1 reached the initial selection sooner but took longer to wrap between the first and last matches in this sample. Seven separate pairs compared two K1 development builds before final cleanup. Rescanning from the start took 13.54, 11.09 and 11.07 ms for the three `N` steps. Searching chunks of complete rows took 2.99, 0.30 and 0.32 ms.

### Pasting over a Vim character or line selection

At `d2231c9`, Vim can paste characters, whole lines or a rectangular block over selected characters or lines. Use `P` to keep the original register contents. With `p`, the replaced text goes into the register. These results cover the initial paste. [Repeating the paste](#repeating-a-visual-edit-at-the-end-of-a-line) was checked later.

The first comparison matched 1,141 of 1,504 key states. Differences affected 121 of 136 histories. The expanded [Visual paste suite](../tests/parity/vim_visual_put.py) matched all 1,864 states in 172 histories against Rust `705bf1bd`. The same reference matched 1,202 of 1,204 terminal screens. Two warning colors differed when replacing spaces with identical spaces. All 344 saves matched.

All 66 comparison groups against the isolated `8d4f5bb0` terminal passed, including 1,204 Visual paste screens and 344 saves. The separate [linewise paste check](../tests/parity/vim_put.py) matched 207 screens and 58 saves directly. Four byte-count notices and four saves were checked separately for `p` and `P` on CRLF lines in the middle and at an unterminated end of file.

Fifty focused editor sanitizer checks passed. The frozen Apple Silicon archive passed 566 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 115.014 seconds, with 442 passes and two skips. The desktop build and benchmarks passed.

The first Debian x86-64 run under QEMU at `d2231c9` passed 565 tests in each runtime configuration. The process suite took 309.774 seconds, with 443 passes and one skip. The host sent SIGTERM before packaging.

After verification against all 1,453 input files and the init entry, the same boot image ran again. It passed 565 tests per configuration and 22 keyboard protocol checks. The process suite took 335.555 seconds, with 443 passes and one skip. All 63 terminal histories passed on both the development and installed binaries. The self-check and package checksum passed. The verified binary’s SHA-256 digest starts with `b55af5855d4b`.

### Repeating Visual edits and undoing Insert changes

At `6d1b377`, Vim’s `.` repeats the size of a Visual edit. For example, uppercasing two characters selected backward and pressing `.` on a new line uppercases two characters forward. Pressing `gv` still reselects the original range.

The [per-key comparison](../tests/parity/vim_repeat.py) covered 195 histories. It matched 1,612 of 1,638 states directly and checked 26 [Rust #535](https://github.com/codersauce/red/issues/535) cursor positions separately. The [later repeat checks](#repeating-a-visual-edit-at-the-end-of-a-line) covered paste and Backspace.

The initial [live comparison](../tests/parity/vim_repeat_writes.py) passed 28 of 32 histories. The investigation found a previous save notice still visible after a count, a column reset after `:w` and two incorrect expectations involving erasure counts and Unicode.

Before the final refactor, the 32 histories matched 277 screens against each Rust reference, with one additional cursor check. Each history saved the first edit, the follow-up edit and both undo steps. All 128 saves matched each reference. Another 20 notice checks matched the isolated `8d4f5bb0` terminal. The focused run passed 67 sanitizer checks, including [48 replacement cycles](../tests/vim-repeat.k1) with different strings of equal length.

The frozen Apple Silicon archive at `6d1b377` passed 563 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 117.274 seconds, with 442 passes and two skips. The desktop build, benchmarks and signed AppKit hidden-window checks passed, including a visual check of the capture.

The same archive matched all 1,263 original key states. Repeat matched 1,612 states directly with 26 corrections checked separately. Number edits matched 1,105 with 13 separate checks, and movement matched 3,520 with three separate checks.

All 83 comparison groups against the isolated `8d4f5bb0` terminal passed on this archive, before later paste changes. Repeat matched 277 screens and all 128 saves, with one separate cursor check. The [editor views](../tests/parity/editor_views.py) matched 287 screens and three saves, with five [Rust #535](https://github.com/codersauce/red/issues/535) corrections and two startup variations checked separately. The run also covered number edits, paste, block operations, transformations and text objects.

All four Windows x64 binaries were checked byte for byte. The Wine 8 smoke test passed, including Lua file operations and a desktop capture showing the project tree and Unicode text.

The Debian x86-64 guest under QEMU at `6d1b377` passed 562 tests per runtime configuration and 22 keyboard cases. The process suite took 304.070 seconds, with 443 passes and one skip. The package and executable checksums matched (binary digest prefix `2701bcdb1236`). All 63 terminal replays passed before and after installation.

### Changing numbers in Vim

At `266830a`, Ctrl-A and Ctrl-X adjust decimal, binary and hexadecimal numbers. For example, incrementing `0X09` gives `0X0A`. In a Visual selection, `g` before the adjustment increases the step on successive matching rows. The [editing tests](../tests/vim-numbers.k1) cover padding, 64-bit boundaries, mapped keys, repeating with `.`, reselecting with `gv` and undo.

In the first 122 histories, matching key states rose from 383 of 734 to 688 and then all 734. The [expanded comparison](../tests/parity/vim_numbers.py) against Rust `705bf1bd` matched 1,105 of 1,118 states across 180 histories. For the other 13, a second Rust run used `2l` in place of `$` to target the visible digit on CRLF lines, following [Rust #549](https://github.com/codersauce/red/issues/549).

Across 23 [live histories](../tests/parity/vim_number_writes.py), all 127 screens matched the isolated `8d4f5bb0` terminal. On `705bf1bd`, 124 matched and three used a different foreground color for the oldest-change warning. Both references matched all 46 saves, including undo.

All 69 comparison groups against `8d4f5bb0` passed, including text objects, blocks and transformations. Five Rust number tests and 63 focused K1 sanitizer checks passed. The frozen Apple Silicon archive passed 557 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 115.244 seconds, with 442 passes and two skips. The desktop build and benchmarks passed.

The hidden AppKit test at `266830a` passed. The Debian x86-64 guest under QEMU (digest prefix `197cdb43844a`) passed 556 tests per runtime configuration and 22 keyboard cases. The process suite took 308.234 seconds, with 443 passes and one skip. Package verification and 63 replays before and after installation passed.

### Keeping the right turn selected after text wraps

At `1c3e294`, selecting turn 12 returns its own prompt where the editor previously returned turn 10. A space consumed by word wrapping still counts toward the saved position. The [offset test](../tests/agent-activity.k1) checks wrapped text and Markdown list markers. One saved position changed from 107 to the expected 110.

Before the final shared hover adjustment, the Mac development build matched 766 styled screens, 122 reports, 249 events and 52 owner drafts against the isolated Rust `8d4f5bb0` terminal. The run included 21 sanitizer checks and 17 offset probes.

The final focused checks covered six Markdown hover cases, 155 matching hover screens, three [Rust #535](https://github.com/codersauce/red/issues/535) cursor corrections, 44 requests, six saves and 54 process tests. A clean clone passed `make check`.

The frozen Apple Silicon archive at `1c3e294` passed 553 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 111.680 seconds, with 442 passes and two skips. The desktop build and benchmarks passed.

The Windows x64 console and desktop builds passed subsystem, system import and resource checks. The console and I/O test executables matched their copies in the guest. Wine 8 passed file and state checks, plugin workers, private console input and writes, Lua file operations, authenticated session startup and shutdown, desktop editing, undo and project tree capture. The capture was inspected visually.

The Debian x86-64 guest under QEMU at `1c3e294` passed 552 tests per runtime configuration and 22 keyboard cases. The process suite took 312.840 seconds, with 443 passes and one skip. Package verification passed, including the host checksum (prefix `59e1c925826d`) and 63 terminal replays before and after installation.

### Copying or reusing a transcript turn

At `d90c9a5`, press `m` in a transcript to open **Turn actions**. Copy the prompt or the answer’s source text, or load the prompt into the composer. If an unsent draft is present, Enter defaults to **Keep draft**. Pressing `y` replaces it in one undoable edit. Reusing a prompt does not submit it.

The Mac development build was compared with the isolated Rust `8d4f5bb0` terminal. The 26 new [transcript workflows](../tests/parity/lua_transcript.py) matched 244 styled screens and 103 events, including focus and visibility in compact panels. All 48 comparison groups passed. Including the new cases, 111 Lua transcript histories matched 676 screens, 249 events, 111 reports and 50 owner drafts.

Seven related suites matched 95 Lua panel records and 224 screens, 177 dialog screens and 42 replies, 63 activity screens including 50 style checks, 122 history screens, 88 Agent prompt screens, 53 lifecycle screens and 55 conversation screens.

The 70 process tests included [editing and explicitly submitting a reused prompt](../tests/conversation_test.py) with an offline Agent fixture. The 18 sanitizer checks included [32 cycles](../tests/turn-actions.k1) that guarded against replacing a newer draft.

The frozen Apple Silicon archive at `d90c9a5` passed 552 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 116.401 seconds, with 442 passes and two skips. The desktop build and benchmarks passed. A separate signed AppKit test in a hidden window covered input, menus, files, the project tree, two carets and drafts. The capture was inspected visually.

**Separate check against `705bf1bd`.** All 18 keyboard reports matched. Only 63 of 160 styled screens matched exactly. The older menus and shortcuts differed, and a double-click left the picker open. The 18 reports include two interrupted keyboard histories that ran again separately. These results belong to the historical inventory.

### Waiting for an RPC edit before the next Helix command

[Upstream PR #554](https://github.com/codersauce/red/pull/554) advanced Rust Red to `5da5f2e1` by changing one test file. The editor and dependency inputs stayed at `8d4f5bb0`. The [K1 comparison](../tests/parity/rpc_helix.py) at `87efa34` now waits for the RPC command reply after the edit appears.

Against both `705bf1bd` and the isolated `8d4f5bb0` terminal, seven replies and 15 screens matched. One more screen checked the actual edit targets separately. Rust left an extra cursor at the old column. Both editors saved `plugin-hZllZ` after changing the two selected vowels and `plugin-hello` after undo.

After Save As and a switch to another file, the editor rejected a delayed edit with no explicit target. The first test used the old filename. The corrected test looks up the document by ID and checks its new filename. All 16 groups passed against `8d4f5bb0`, including 238 document replies, 282 screens, two saves and 13 events, plus 208 edit replies, 242 screens, three saves and three events.

### Matching diagnostic icons and completion selection colors

An early Mac development run passed 34 of 38 groups and matched 868 of 877 ordinary language screens. The four failing groups involved hint colors, a code action list stuck on loading after filtering, Rename help capitalization and the contrast of selected completion details.

At `ef8dc28`, a frozen Apple Silicon build passed all 33 [language comparison groups](../tests/parity/helix_language.py) against the isolated Rust `8d4f5bb0` terminal. Across 162 histories, 921 screens matched directly, along with 161 requests and 68 saves. Six [Rust #535](https://github.com/codersauce/red/issues/535) cursor corrections were verified separately. Cases covered light mode, ASCII and Unicode icons, icons and colors disabled separately, and code actions with the prompt at the top.

An earlier development build passed 71 sanitizer checks and matched 442 Helix completion screens with 79 requests and 65 saves, plus 117 Vim completion screens.

The full Apple Silicon archive at `ef8dc28` passed 549 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 135.972 seconds, with 441 passes and two skips. The desktop build and benchmarks passed.

### Restoring inline annotations without repeating the edit

At `2e60977`, pressing `p` or `s` in inline history restores a change summary or comment. The [Mac development comparison](../tests/parity/inline_recovery.py) opened the same recorded K1 transaction in both editors, using the isolated Rust `8d4f5bb0` terminal. It checked file bytes, transaction IDs, undo, resolution and session exports. Restoring the annotation made no new calls to the offline provider.

All 58 restored screens matched, including 33 history dialogs. The driver compared each row through its last visible character and ignored foreground color on spaces without underlining. Other checks matched 96 annotation screens, 25 offline history screens and 157 inline prompt checkpoints.

The focused run passed 27 process tests and 16 sanitizer checks. The [lifetime tests](../tests/inline-history.k1) repeated show, dismiss and clear 32 times and checked that editor annotations stayed out of Agent tool state. [Change review](#reviewing-inline-edits-and-undoing-the-right-change) was checked later. Follow-up actions were outside this run.

The Debian x86-64 guest under QEMU at `2e60977` (digest prefix `25f9851390b9`) passed 548 tests per runtime configuration and 22 keyboard cases. The process suite took 335.695 seconds, with 442 passes and one skip. The package checksum and 63 replays before and after installation passed.

### Pasting whole lines over a Vim block

At `6544434`, pasting a linewise register over a block preserves unselected cells when the block cuts through a tab or a wide character. It also keeps CRLF pairs together. The original comparison matched the first save in only one of 36 histories.

On the Mac development build against the isolated Rust `8d4f5bb0` terminal, the [36 linewise histories](../tests/parity/vim_block_lines.py) matched 312 screens and 68 saves, including every undo. Another 14 screens checked selection and padding separately. Four additional saves had explicit byte checks.

All 64 groups across the block and text object suites passed. The totals include the new cases. Across 251 histories, 1,920 screens and 498 saves matched directly. Another 120 screens and four saves had separate checks. The focused run passed 47 sanitizer checks, including counts and tab widths of two, four and eight.

Six cases also ran against the older Rust `705bf1bd` reference. They matched 43 screens and eight saves, with ten screens and four saves checked separately.

The frozen Apple Silicon archive at `6544434` passed 548 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.032 seconds, with 441 passes and two skips. The desktop build and benchmarks passed with a guest running.

A separate signed AppKit smoke test used a hidden window from the same archive. It checked native input, selection, command focus, menus, paste, two carets, directory navigation, a blocked Save As, saving during Insert mode, independent undo and Save All. The capture showed the expected text and project tree.

### Reading restored answers and following source links

At `d6f97b6`, inline history shows linked source locations, status, Markdown, code and both sides of a diff. The [recovery comparison](../tests/parity/inline_recovery.py) used the isolated Rust `8d4f5bb0` terminal on Mac. All 19 restored screens matched, including every styled cell in 16 visible dialogs. The tests checked the resolved flag in the export and confirmed that both editors could undo the same restored transaction without another provider call.

The run also matched 25 offline history screens, 157 prompt checks including styles and 42 styled Markdown screens. Eight focused sanitizer checks passed before the final test rename.

Five of the first six comparison groups passed. The annotation view matched 94 of 96 screens because it omitted `No matches` for an empty filter result. At `ceec7c2`, the shared message restored both screens. All four groups in the final rerun passed, covering 96 annotation screens, inline history, recovery and prompts.

### Reading inline history and diagnostic badges

At `51cc747`, inline history and messages share the layout for selected rows. A pending configuration warning no longer changes the color of the foreground notice. The Apple Silicon development build was compared with the isolated Rust `8d4f5bb0` terminal.

The [history comparison](../tests/parity/inline.py) improved from 12 matching screens out of 25 to all 25. All 19 [restored history](../tests/parity/inline_recovery.py) text screens matched. The [prompt comparison](../tests/parity/inline_prompt.py) improved from 54 of 157 checks to all 157, including 145 prompt screens.

The configuration comparison went from 118 matches to all 122 screens. Message history matched 392 screens. RPC notices matched 75 replies and 94 screens. At `b875916`, diagnostic badges blend with the background of each status line section. The [status line comparison](../tests/parity/statusline.py) improved from 126 of 134 bundled themes to all 134. Fifteen focused sanitizer checks passed.

The GTK desktop at `b875916` passed under Xvfb on Debian x86-64. Checks covered native keys, menus, drafts, directory input, clipboard, save, undo and redo. The 1080 × 655 capture showed the text and project tree. The archive checksum matched and the extracted desktop executable was byte-identical to the tested binary (digest prefix `b1905930fca3`).

The separate `b875916` terminal run under Debian x86-64 in QEMU (digest prefix `791c93ebe879`) passed 544 tests per runtime configuration and 22 keyboard cases. The process suite took 400.206 seconds, with 442 passes and one skip. The package checksum and all 63 terminal replays before and after installation passed.

### Confirming Git changes and creating worktrees

At `053d024`, K1 imported six Git plugin files from [Rust Red’s dialog update](https://github.com/codersauce/red/pull/540). All 199 runtime assets were checked. Discard and `:GitHunkReset` default to **Cancel**. A confirmed discard changes the working file outside the editor’s undo history.

The Apple Silicon development checks used the isolated Rust `8d4f5bb0` terminal and disposable repositories with no remotes. The first 16 cases matched 76 of 90 styled screens. A destructive action lacked its icon. All file and index checks matched. A test reading a file during Git’s replacement briefly found no file. It now waits for the refreshed view before checking final bytes.

The expanded [dialog comparison](../tests/parity/git_dialogs.py) matched 102 screens in 19 repositories. It verified the file, staged index and HEAD at each step, plus branch names, detached worktrees, file bytes and paths containing spaces. Both editors rejected the single added line in the fixture and left the file unchanged. Discarding the two-line selection, the whole hunk or the file succeeded.

**Related checks.** The dashboard matched 208 screens and working files with 205 index checks. One earlier gutter color difference after staging did not recur in three repeats or either later dashboard run. Its cause remains unknown. Hunk navigation matched 58 screens and indexes and two saves. Before the final icon color cleanup, range review matched 527 screens and indexes with 67 HEAD checks.

An earlier combined run passed 22 of 24 groups. The following results came from separate reruns after correcting the test drivers.

- The [commit comparison](../tests/parity/git_commit.py) now checks HEAD before confirmation and waits for **Amend commit** and **Cancel**. The rerun matched 119 screens and index checks and nine local commits, including amends.
- The [draft comparison](../tests/parity/git_generation.py) initially matched 104 of 105 screens. After waiting for the previous success notice to clear before a second draft, it matched 105 screens, 178 local provider records and three disposable commits.

The frozen Apple Silicon archive at `053d024` passed 545 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 119.160 seconds, with 441 passes and two skips. The desktop build and benchmarks passed. Both Windows x64 builds passed static checks and the Wine 8 smoke test. The captured desktop showed the expected text and project tree.

### Picker icons and early plugin replies

At `28a99e1`, one [generated table](../screen/picker-glyphs.k1) covers 85 Rust icon kinds in three styles. Tests matched 41 Lua screens, 32 callbacks and 23 command screens, including Git and status icons in light and dark themes. All 32 focused sanitizer checks passed.

With AI disabled, the Rust fixture saved its plugin result before the first client attached in two of 14 runs and again on follow-up. At `295c9fc`, the test driver accepts an early result only after verifying the expected error and zero provider messages. Sixteen repeats and the enabled startup and command cases passed.

### Reopening NeoTree help and filtering symbols

At `cc1401a`, K1 imported NeoTree, Fidget and LSP Symbols from Rust Red `8d4f5bb0`. The [upstream NeoTree fix](https://github.com/codersauce/red/pull/539) keeps the plugin running when the user presses `?`. The [help test](../tests/parity/neotree.py) selects an entry, cancels a second search, moves in the tree and opens help a third time.

Three of five early histories failed. Icon differences remained in three of seven groups, followed by one filter difference for `/`. The shared matcher now searches the full label as a fallback. Loading and empty results no longer reserve a blank preview.

The final Mac development run against the isolated `8d4f5bb0` terminal passed all 50 groups. These included 815 styled NeoTree screens with 118 unchanged Git indexes, 126 Lua navigation screens, 171 reference screens with 75 protocol messages, and 235 symbol screens with two saves and 147 messages. The run also passed 12 symbol input workflows, 17 discovery checks, 85 process tests and 35 focused sanitizer checks.

An offline catalog check caught two outdated ellipses. After comparing the rendered rows against Rust, `850209f` updated only the [Fidget and NeoTree expectations](../tests/parity/plugins.json). Both executables passed 13 offline scenarios and 39 plugin tests.

### Paging through Find Files with the updated footer

At `6cd00b4`, a failed buffer lookup uses neutral text and still stops the command sequence. At `2cc6787`, Find Files follows the updated progress labels and footer. At 119 × 28, each page moves 16 results. The [comparison](../tests/parity/find_files.py) now checks the exact file after 31 pages (`piece496.txt`) and 32 pages (`piece512.txt`). The tall layout reached `piece559.txt`.

The Mac development comparison against the isolated `8d4f5bb0` terminal matched 412 screens and 66 preference states, including a rerun of 127 screens and eight states. An additional check matched 20 filter screens across 14 launches. All 12 rapid Enter trials reached the same final state. Rust needed a second Enter in 11 trials and K1 needed none.

The [large directory test](../tests/parity/file_picker_large.py) matched six settled screens with 50,001 entries plus two files. One run with other work active measured these times to settled terminal output.

| Build | Scan | Query | Reopen | Refresh |
| --- | ---: | ---: | ---: | ---: |
| Rust `8d4f5bb0` | 141.1 ms | 109.7 ms | 111 ms | 208.7 ms |
| K1 development | 495.8 ms | 8.7 ms | 23 ms | 310.8 ms |

The [refresh test](../tests/parity/file_picker_refresh.py) with 100,001 files matched four settled screens and the query during refresh. Rust had finished when the picker reopened. K1 was still refreshing. Both reached the final row.

### Clicking picker results while the list changes

At `0128141`, a second press accepts a result only if the same item is still selected. A refreshed list can put another item in the same row. Scrolling over the preview moves the preview within its visible bounds. The 26 focused sanitizer checks included [96 rounds of replacing an item between presses](../tests/picker-pointer.k1).

The first comparison matched four of 11 pointer histories. An intermediate fix matched 79 screens and 38 callbacks across 19 cases. The broader Mac development run against the isolated Rust `8d4f5bb0` terminal passed 41 of 42 groups. The [74 Lua histories](../tests/parity/lua_picker.py) matched 265 styled screens and 4,474 callbacks. RPC pickers matched 66 replies, 198 styled screens and 43 events. Other comparisons matched 144 command screens, 54 Buffers screens and 43 Find Files screens.

The theme group showed one mouse difference before a process ID mismatch interrupted attachment to Rust. All 26 isolated checks passed. At `a4b06c7`, only the [test driver](../tests/parity/welcome.py) changed. It waits for the fixture’s exact process ID before attaching. The 11 [theme groups](../tests/parity/theme_picker.py) then matched 300 screens and settings states, plus 18 writes.

The frozen Apple Silicon archive at `0128141` passed 544 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 136.792 seconds, with 440 passes and two skips. The desktop build, benchmarks and static checks of both Windows x64 executables passed.

### Navigating message history

At `036f556`, `g` and Home select the first message, while `G` and End select the last. The development build also updated selection and severity colors. The [message comparison](../tests/parity/messages.py) matched 392 screens and three saves. The [RPC comparison](../tests/parity/rpc_messages.py) matched another 94 screens and 75 replies. All 73 focused sanitizer checks passed.

### Reading a Lua worker’s final reply

The Apple Silicon archive at `0373f39` stopped at 540 of 541 ordinary tests. A worker could exit before the editor read its final reply, leaving a completed request marked pending. The [regression test](../tests/plugin-exit.k1) reproduced that order. At `9f0da78`, K1 reads complete replies left in the pipe and rejects an unfinished frame.

Twelve sanitizer checks passed, followed by 30 repeat runs of all 12 and 36 process tests. All 27 shutdown records matched the isolated Rust terminal at `8d4f5bb0`. The [attached client exit status](#confirming-a-session-close-after-saving) was checked separately.

The frozen Mac archive at `9f0da78` passed 542 ordinary tests, 542 optimized tests, 22 keyboard cases and 63 terminal replays. The process suite had 437 passes, two skips and three failures. Two test files still expected the old query marker and empty theme message.

At `fa59ef9`, only the [palette tests](../tests/palette_test.py) and [theme tests](../tests/theme_test.py) changed. They now expect `/` before a query and `No matches · Ctrl+r shows all` for an empty theme result. After 12 focused checks passed, the same archived binary (digest prefix `c7b530d78978`) passed 440 process tests with two skips in 131.831 seconds. All 542 sanitizer checks, the desktop build and benchmarks passed.

**Debian retry at `9f0da78`.** The first run passed 541 ordinary and 541 optimized tests. The process suite recorded 438 passes, one skip and the same three obsolete assertions. The guest kept its original binary (digest prefix `c2dd63ace3e1`) and used only the two updated test files from `fa59ef9`. All three isolated checks passed. The full process suite took 342.711 seconds, with 441 passes and one skip. All 541 sanitizer checks, the package checksum, the installed self-check and 63 replays before and after installation passed.

### Wrapping dialogs and showing keyboard shortcuts

At `0373f39`, the Mac development build was compared with the [isolated Rust terminal at `8d4f5bb0`](#testing-the-updated-rust-editor). An earlier run passed 28 of 31 groups, with differences in confirmation wrapping, input scrolling and F1 labels. All 21 groups in the focused rerun passed.

The [plugin dialogs](../tests/parity/plugin_dialogs.py) matched 177 styled screens and 42 replies. [F1 help](../tests/parity/shortcut_help.py) matched 136 styled screens, including 20 new checks for paging, Home and End, empty lists and clicks on wrapped entries. Lua pickers matched 219 screens and 4,454 callbacks. All ten Agent launch cases passed. An earlier development build matched 88 draft and 55 conversation screens.

The first sanitizer run passed 79 of 80 checks. The compact picker test expected the caret on row 15. Both running editors placed it on row 14, with Enter and Escape shortcuts on row 15. All 80 checks passed after correcting the assertion.

### Checking the original text before an Agent edit

At `4ba8231`, the Agent’s [edit schema](../runtime/agent-tools.json) requires `old_text` for every replacement. K1 compares the expected text with the selected range before applying the batch. One mismatch rejects the whole batch. Older calls that omit `old_text` or send `null` still get only the revision check for that range.

CRLF and LF compare equal. A bare carriage return separates lines when grouping changes, while the provider’s line numbers advance only on LF. Mismatch reports quote up to 400 Unicode scalars. At `112fd65`, an offline comparison with Rust 1.99.1 and Unicode 17 checked quoted and plain output for all 1,112,064 Unicode scalars.

The Apple Silicon development build used the [terminal reference at `8d4f5bb0`](#testing-the-updated-rust-editor). Before the shared dialog changes at `d5b1d99`, 35 of 50 approval screens matched despite matching all 32 replies and seven files in that subset. The final [write comparison](../tests/parity/agent_writes.py) matched 69 screens, 135 replies and 18 file checks. Cases included the wrong page, a mismatch within a mixed batch, line endings, approval and undo. The final run also passed 54 process tests and 15 focused sanitizer checks. Eight Rust Agent tests, 20 tool schemas and three instructions were checked.

**Other interface checks before the final diagnostic wording change.** All 53 approval screens, including 35 styled dialogs, matched with 49 replies. The session browser matched 54 screens. Tool activity matched all 176 screens after a partial capture in the first run. The shared dialog changes passed 66 sanitizer checks.

At this point, keyboard help and command picker differences remained. Drafts matched 86 of 88 screens, conversation matched 51 of 55 and launch policy matched eight of ten. The [later dialog and shortcut checks](#wrapping-dialogs-and-showing-keyboard-shortcuts) repeated these workflows.

**Apple Silicon archive.** The frozen K1 build at `4ba8231` passed its self-check, 22 keyboard cases, 541 ordinary tests, 541 optimized tests and 63 terminal replays. The process suite had 438 passes, two skips and one error. A synthetic catalog lacked the Rust revision field.

At `f85857a`, only the [inventory tests](../tests/parity_scope_test.py) changed. They now provide the revision and check that repeated test names count separately when line numbers move. All three focused tests passed. The rerun used the original binary (SHA-256 prefix `604446f9a3f7` verified before and after) with just that test file replaced. Of 442 process tests, 440 passed and two were skipped in 119.313 seconds. All 541 sanitizer checks, the desktop build and benchmarks passed.

### Testing the updated Rust editor

Rust Red advanced [ten commits](https://github.com/codersauce/red/compare/705bf1bd203f49d99aeedd9468bad19a1ffa54bd...8d4f5bb0a05c16494cd1f8001247fc011853cbb8) to [`8d4f5bb0`](https://github.com/codersauce/red/tree/8d4f5bb0a05c16494cd1f8001247fc011853cbb8). The [catalog comparison](../tests/parity/README.md#compare-the-updated-editor) at `ca7cf70` found 34 added editor names and three removed after ignoring line-number shifts. This revision had 6,203 editor entries, up from 6,172. The 482 excluded entries stayed outside the count. No earlier evidence carried over.

The configured Cargo registry lacked the locked Wasmtime 48.0.12 dependency. No matching release or Actions build was available for this revision. The comparison used an isolated terminal build without the desktop app, WebAssembly or standalone companion tools. Two conditional compilation guards covered command forwarding and its host adapter. The editor and Agent code stayed unchanged. All 492 retained packages matched the upstream lockfile by name, version, source and checksum.

On December 22 at 19:54 UTC, a retry of `cargo build --release --locked -p red --bin red` on unmodified `8d4f5bb0` still stopped at Wasmtime 48.0.12. These checks establish results for the tested terminal workflows only. Full reference build verification and acceptance remain open.

### Writing to the clipboard from an RPC plugin

At `8bc3061`, a direct user command permits one clipboard write by its plugin before the command replies. A panel action permits one write within three seconds while that panel remains visible. A new key, paste, loss of focus or disconnect revokes the permission.

**RPC v1 limitation.** The protocol carries no parent action ID. Another callback in the same worker can consume that one write.

On the Apple Silicon development build, the [clipboard comparison](../tests/parity/rpc_clipboard.py) matched 15 replies and transfers against Rust `705bf1bd`. Seven blocked writes were checked separately, including six paired permission cases and one K1 reconnect case. An in-memory client checked the transferred text. A [private terminal test](../tests/rpc_clipboard_test.py) decoded OSC 52 output. Neither used the live system clipboard.

The first run passed 32 of 33 comparison groups. The file-open case produced identical final events and passed three isolated retries. After the driver waited for receipt of `file:opened`, all 33 groups passed. All 53 activation histories matched across 135 messages, including the ordered method list with `red/ClipboardWrite`. The run also matched 12 shutdown histories, 75 message replies and 94 screens. It passed 74 sanitizer checks and 78 process tests.

The frozen Apple Silicon archive at `8bc3061` passed 538 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 130.962 seconds, with 436 passes and two skips. The desktop build, hidden AppKit window test, benchmarks and static checks of both Windows x64 binaries passed.

The [Lua read comparison](../tests/parity/lua_reads.py) ran again on the same `8bc3061` binary. It matched 180 screens, 69 live replies and 12 offline fixtures. Ten additional screens checked corrected Visual Block highlights. At `04a0227`, two evidence records were updated to reference this run. The inventory totals stayed unchanged.

The `8bc3061` Windows x64 builds passed under Wine 8.0. Tests covered private console input, writing and exit, Lua file operations, session startup and shutdown, desktop input, undo and project tree capture. The capture was inspected visually.

### Keeping the edit target visible after a resize

At `cec870e`, shrinking the terminal to 35 × 11 with NeoTree above the file keeps the first `t` in `the editor` visible. Both editors placed the cursor at column 5, row 5. Rust showed a blank row there. In both editors, pressing `x` and saving wrote `he editor`. Undo and a second save restored `the editor`. The original scroll position returned when the window grew and the save notice cleared.

The [#553 comparison](../tests/parity/panels.py) passed 16 dock and preference checks. Seven resize screens matched directly. Five corrected screens combined the tree rows from a docked Rust session with the file rows from a second Rust session without the dock.

The strict [RPC panel comparison](../tests/parity/rpc_panels.py) found 19 differences in 39 screens from the five oversized layouts. Across all 74 histories, 362 replies and 80 events matched. Of 578 screens, 559 matched directly. The other 19 were verified against Rust layouts reserving ten columns or five rows for the editor.

An intermediate run passed 43 of 46 groups. The search test now waits for the result before navigating. K1 records a plugin’s explicit row selection immediately, so the plugin can read it back before the first draw. The final development run passed all 51 groups, including 95 Lua panel records and 224 screens, 803 NeoTree screens with 117 unchanged indexes, and 101 custom tree screens with 100 events. All 78 focused sanitizer checks passed.

The frozen Apple Silicon archive at `cec870e` passed 534 tests per runtime configuration and 63 terminal replays. The process suite took 124.471 seconds, with 433 passes and two skips. The desktop build and benchmarks passed.

**Debian refresh test.** The `cec870e` guest run stopped after 532 ordinary tests passed and one failed. The file picker still showed `old` when the test expected `new`. Letting the stand-in worker echo its request before supplying the final page reproduced the failure on a Mac.

At `7c252c2`, only the [file picker test](../tests/file-picker.k1) changed. It now reads and verifies the echoed request before supplying the final page. All eight sanitizer checks passed on Mac, followed by 24 more successful runs of the same eight checks.

The Debian rerun used the same `cec870e` terminal binary (SHA-256 prefix `e3452773bf6e` checked before and after), with only the updated file picker test from `7c252c2`. All eight picker tests passed nine times. The full run passed 533 tests per runtime configuration, both self-checks and 22 keyboard cases. The process suite took 363.817 seconds, with 434 passes and one skip. The package checksum, installed self-check and all 63 replays before and after installation passed.

### Purging one plugin’s saved data

At `33c6e1a`, the [#552 comparison](../tests/parity/rpc_storage.py) installed two plugins and checked files and stored values for both. Normal removal preserved both sets. After `remove --purge` and reinstall, K1 returned `null` for the removed plugin’s `count` and `foo/bar` keys. The other plugin kept its file and the values `72` and `second`.

Of 133 RPC replies, 131 matched directly. Two checks verified that Rust returned `31` and `first` where K1 returned `null`. Every other field matched. The `--strict` comparison reports both differences. The installed-package purge test also passed.

### Confirming a session close after saving

At `a80b7fc`, the [#551 comparison](../tests/parity/plugin_exit.py) repeated `:wq` ten times with each editor’s own attached client. Both saved the same 17 bytes, reported a clean buffer and completed the shutdown hook. Both session owners returned status 0. Rust’s client returned status 1 with `Broken pipe`. K1’s client returned 0 after the owner confirmed shutdown.

In a [separate test](../tests/session_test.py), the connection closed after the save notice without a final acknowledgement. K1 correctly returned status 1. All 27 shutdown histories and 40 session and formatter tests passed.

### Pasting into a Visual Block selection

All 20 initial cases changed extra rows. At `31c13fa`, pasting a character or block register replaces one range per selected row. The [comparison](../tests/parity/vim_block_cells.py) matched 216 screens and 40 saves. Six additional screens checked corrected highlights for [Rust #550](https://github.com/codersauce/red/issues/550). All 48 comparison groups and 58 focused sanitizer checks passed. [Pasting a linewise register](#pasting-whole-lines-over-a-vim-block) was checked later.

### Matching Visual Block highlights to edits

At `db16e30`, Vim uses the same rectangle for highlighting, copying and editing. For example, selecting a four-column tab and extending the block down one line highlights all four columns on the next line. The [cell tests](../tests/editor.k1) checked tab widths of two, four and six. The terminal tests also covered eight-column and variable tab stops, partial tabs, wide characters and combining accents.

In an early 98-workflow sample, 34 saved edits matched. Using display columns brought the count to 96. The last two cases involved `r雪` on a one-column selection. The two-column character cannot fit, so the editor fills the selected cell with a space.

The final [#550 comparison](../tests/parity/vim_block_cells.py) covered 89 histories. It matched 575 screens exactly and verified 100 corrected highlights against independently specified columns. All 178 saves matched, including undo. Lua reads matched 180 shared screens, 69 live replies and 12 offline fixtures. Ten more screens verified the corrected highlights before and after Lua callbacks.

The earlier block suite matched 452 screens and 102 saves. Transformations matched 676 screens and 196 saves. The focused run passed 76 sanitizer checks.

### Helix movement across mixed line endings

The frozen Apple Silicon run at `22f8403` stopped at 529 of 530 ordinary tests. In one Felix motion group, 123 of 137 cases passed. All 14 failures involved mixed line separators. Both Windows x64 builds passed static checks.

At `d90c201`, Helix uses line feeds (LF) to determine logical lines for movements, copies and edits, even when other separators add rows on screen. Five [live workflows](../tests/parity/helix_views.py) checked selection across Unicode line and paragraph separators, copying, Home and End, joining with `J` and opening a line with `o`.

The five workflows went from 15 matching screens out of 52 to 47 and then all 52. The 102 focused sanitizer checks included all 240 [Felix cases](../tests/felix.k1), covering 4,044 motion keys.

All 25 wider development comparison groups passed. Helix matched 488 screens and four split-window saves. Wheel checks matched 209 screens and 64 saves, with 61 verified cursor corrections. Line-ending checks matched 77 screens and 32 saves, with 35 corrected screens checked separately.

The frozen Apple Silicon archive at `d90c201` passed 530 tests per runtime configuration and 63 terminal replays. The process suite took 124.887 seconds, with 432 passes and two skips. The desktop build and benchmarks passed.

### Keeping a scrolled Helix split in place

Editing in one pane pulled a selection on line 7 back into view in the other pane, which had been scrolled to line 10. The problem reproduced in three builds, including one before the half-page changes. It came from the inactive pane adjustment at `890665b`.

At `22f8403`, the [regression test](../tests/scroll.k1) keeps line 10 at the top of the inactive pane after `rZ` and undo in the active pane. Line 7 remains selected offscreen. The first run had reported line 7 at the top.

The focused run passed 74 sanitizer checks and 24 comparison groups. The 31 [Helix wheel histories](../tests/parity/helix_wheel.py) matched 209 screens and 64 saves, with 61 cursor corrections for [Rust #536](https://github.com/codersauce/red/issues/536). The 38 [editor view histories](../tests/parity/editor_views.py) matched 287 styled screens and three saves. Five [Rust #535](https://github.com/codersauce/red/issues/535) cursor checks and two variable startup frames were assessed separately.

The Windows x64 binaries at `22f8403` passed console, Lua file operation, authenticated session and desktop checks under Wine 8. The run included a visual check of the desktop capture.

### Editing the last visible character

At `ee55d4c`, editing and Lua reads share a [line index](../document/line-ranges.k1). Each line start uses eight bytes for the byte and Unicode scalar offsets. In Vim, `$x` deletes the last visible character and leaves the line break intact.

The [#549 comparison](../tests/parity/line_endings.py) covered Vim and Helix with LF, CRLF, CR, vertical tab, form feed, NEL and the Unicode line and paragraph separators. Across 16 cases, 77 screens matched directly. Another 35 Vim screens matched a second Rust run that used `jlx0` to delete the visible letter and return to the start of the line. The test verified all 32 saves, including undo, with formatting disabled.

All 1,263 original key states matched. The movement suite matched 3,520 of 3,523 states directly and verified the three corrected columns in the editor and both session records. The `--strict` comparison still exposes the three Rust column differences.

The development run passed 48 comparison groups. Lua reads matched 184 screens, 69 replies and 12 offline fixtures. Six Visual Block highlights remained open until the [later column checks](#matching-visual-block-highlights-to-edits). Other checks matched 588 coordinate replies and 35 screens, 458 Vim screens and 144 saves, and 436 Helix views. The 120 focused sanitizer checks included 4,000 randomized replacements with undo and redo and a comparison against a fresh parse.

**Typing during a guest run.** Five alternating trials used a 10 MiB file at 80 × 24 with a busy Linux guest. Each sent 64 keys and measured terminal output, excluding physical display time. The table gives the median of each measurement across runs.

| Build | Launch | Typing p50 | Typing p95 |
| --- | ---: | ---: | ---: |
| `853189d` | 22.03 ms | 0.154 ms | 0.686 ms |
| Intermediate | 37.75 ms | 0.157 ms | 0.351 ms |
| `ee55d4c` | 16.45 ms | 0.144 ms | 0.261 ms |

The [field log](../meta/k1_fieldlog) at `7ccc4eb` explains how the scanner finds candidate line breaks in parallel and handles the final bytes individually. Two signed 32-bit offsets per line allow positions on either side of the editing gap. The [boundary tests](../tests/text.k1) move CRLF and multibyte separators through every position in a vector. The [storage test](../tests/lifetimes.k1) checks capacity reuse while repeatedly inserting and removing 16,384 lines.

### Seeing which control byte an edit will change

The [#548 comparison](../tests/parity/control_targets.py) at `65b60c0` checked the existing `853189d` development binary. Vim and Helix both displayed `·` for NUL, bell, Escape, unit separator and DEL. Ten histories edited each control byte and its neighbor. All 40 saves matched exactly, including undo.

Twenty screens matched Rust directly. The other 80 checked the marker against a separate Rust run with a literal middle dot, retaining the actual file’s notice and accounting for the marker’s dim color. The Lua context rerun matched all 34 replies and 33 shared screens. It checked every styled cell in the corrected NUL row separately. All 42 focused sanitizer checks passed.

### Generating commit messages from an enabled Lua plugin

At `853189d`, any enabled Lua plugin can call `agent.generate_commit_message` with its own text when AI is enabled. The request can run at startup and uses the configured Codex provider. Set `disable_ai = true` to block these requests.

The [generation comparison](../tests/parity/git_generation.py) used a local provider fixture. Across 26 workflows, 105 styled screens, 178 provider records and three commits in temporary repositories matched. The separate timeout test matched four screens and nine records. No live provider account was used.

After a transient notice was missed in Rust, the startup, command and disabled cases checked saved callback results across six repeats each. The [ownership tests](../tests/agent-commit.k1) covered two workers using callback number 1. The focused run passed 13 sanitizer checks and 49 process tests. The manual Git comparison matched 119 screens, 119 index checks and nine commits.

The Windows x64 console and desktop builds at `853189d` passed static checks.

### Restoring a panel’s own draft

At `a205dad`, a live Lua panel can capture and restore its own unsent text and cursor position in graphemes. Reopening the panel can restore a draft into an unused composer. Newer edits, clearing the text or submitting the draft take precedence. Layout events carry no draft text.

The [ownership checks](../tests/panel-drafts.k1) covered malformed drafts, replacement workers with the same name and 24 deferred restores with temporary storage reset and released. The focused run passed 88 sanitizer checks.

The final development build passed 39 comparison groups. The 85 [transcript workflows](../tests/parity/lua_transcript.py) matched 432 styled screens, 146 events and all 32 owner drafts. Draft checks now run by default and with `--strict`. All 95 panel records, 224 panel screens and 26 shutdown records matched. Another 22 groups covered Lua state and scrolling.

The frozen Apple Silicon archive at `a205dad` passed 524 tests per runtime configuration and 63 terminal replays. The process suite took 137.428 seconds, with 432 passes and two skips. Benchmarks and the signed AppKit build passed. Hidden-window checks covered Save All, independent undo, two-caret insertion, a rejected cut, late paste into a draft, accessibility, directory listing and frame capture.

### Moving after a Vim half-page scroll

At `df24310`, Ctrl-D and Ctrl-U keep the cursor’s screen row during the scroll. The next action restores the usual margin. The [undo record](../tests/scroll.k1) keeps the previous viewport.

Initially 39 of 54 key states matched. The expanded check matched all 121 across 32 histories. An intermediate build still differed on nine short screens. The final [scrolling comparison](../tests/parity/scrolling.py) matched 466 styled screens and 22 saves. The [Lua state comparison](../tests/parity/lua_state.py) matched 104 replies, 102 screens and eight saves.

All 1,263 original key states matched. The expanded [movement comparison](../tests/parity/movement.py) matched 3,520 of 3,523 states across 936 histories. The three [CRLF cases](https://github.com/codersauce/red/issues/549) remained open at this revision. The focused run passed 88 sanitizer checks.

### Protecting the file when a picker is unavailable

At `f082b91`, if the theme or buffer picker cannot open, K1 blocks input until the user presses Escape. A stopped plugin’s error stays visible until the next input, when K1 shows `Esc to resume`. The editor leaves the settings unchanged.

The [#547 comparison](../tests/parity/unavailable_picker.py) reproduced unintended edits, saves and undo in four Rust cases. Twelve K1 workflows checked disabled plugins, malformed settings, Vim, Helix, remapped keys and paste. Each verified the saved bytes before and after Escape, the first intentional edit and undo. A [separate check](../tests/buffer-picker.k1) confirmed that Escape from a macro or repeated key cannot resume editing.

The first run passed 34 of 35 groups and exposed a hidden plugin error. After the fix, all 38 groups passed, including 293 theme screens and configuration states with 18 updates, 379 buffer screens with 69 histories and eight saves, and 12 Document Symbols histories. The focused run passed 26 sanitizer checks.

**Archive checks.** Both Windows x64 builds at `f082b91` passed static checks. The frozen Apple Silicon run stopped at 518 of 519 ordinary tests. A [scrollback test](../tests/agent-activity.k1) expected a selection without giving the panel focus. At `6ab8526`, the test checks both focused and unfocused states.

The next Mac run passed all 519 ordinary and optimized tests and 63 replays. The process suite took 136.801 seconds, with 430 passes, two skips and one failure. A [plugin test](../tests/plugin_test.py) still expected an unknown command. At `952aac6`, it checks the Escape prompt, sends `dd`, verifies the document stays unmodified and presses Escape before quitting. The updated test passed in isolation on the same binary.

Both changes affected tests only. The frozen Apple Silicon archive at `952aac6` passed 519 tests per runtime configuration and 63 terminal replays. The process suite took 117.982 seconds, with 431 passes and two skips. The desktop build and benchmarks passed.

The Debian run at `f082b91` stopped at 517 of 518 ordinary tests on the same unfocused scrollback assertion. In the first Wine 8 run, file and plugin checks passed before the console helper exited with status 1 in console mode 152. The same binaries and test driver passed on retry, including console I/O, private state, Lua file operations, session ownership, desktop input and capture. The initial console failure remains unexplained.

At `952aac6`, the Debian guest (binary digest prefix `1c4f1a33`) passed 518 ordinary tests, 518 optimized tests and 63 terminal replays. The first process run took 592.886 seconds. Of 433 tests, 412 passed, one was skipped, 19 timed out waiting for assertions and one hit a subprocess timeout. The cause was undetermined.

The 20 timed-out tests passed together in 44.978 seconds on the same Debian binary. The first full retry took 369.400 seconds, with 431 passes, one skip and one timeout. Both full runs timed out at the first `:Report` in the reload test with `Starting old` visible.

At `7bb611d`, the [reload test](../tests/plugin_process_test.py) waits for the plugin’s activation message in place of a fixed 300 ms delay. Only that test file changed in the guest. The original `952aac6` binary’s digest matched before and after the run. Six reload repeats and all 20 focused tests passed. The full process suite then took 503.617 seconds, with 432 passes and one skip.

All 518 sanitizer checks, the package checksum, the installed self-check and all 63 replays before and after installation passed. The activation wait addresses the recurring reload timeout. The other initial timeouts remain unexplained.

### Undoing prompt input and updating Lua text panels

Typing `abc`, then pressing Escape, `u`, `x` and Enter used to submit `a` in K1 and `ab` in Rust. At `70ed8a3`, [prompt history](../tests/conversation.k1) restores the insertion point after the last character. Both editors now submit `ab`. Ten isolated runs matched 82 screens and the submitted text.

At `56996ff`, the [Lua panel comparison](../tests/parity/lua_transcript.py) expanded from 14 matching workflows out of 40 to 85 histories. All 432 styled screens matched. The driver checked 146 reference events and exact local pastes while streaming text, replacing actions, hiding panels and restoring focus. These tests used no live provider or system clipboard.

At `56996ff`, K1 still omitted the panel’s own composer from 32 snapshots. The [later owner checks](#restoring-a-panels-own-draft) cover all 32 drafts.

During development, five Agent shortcut checks failed. After those fixes, one of 53 lifecycle screens still differed until global shortcuts cleared a stale notice. The final focused run passed 15 Agent comparison groups, including 88 prompt and 53 lifecycle screens. It also passed 88 sanitizer checks, including [48 replacements](../tests/plugin-panels.k1) and a rejected action update. An earlier build passed 64 process tests and 69 RPC panel histories, excluding the five oversized layouts.

### Navigating and editing code by syntax in Vim

At `cbade0f`, `]f` jumps to the next function, `dif` deletes its body and `vaf` selects the whole function. Press Space followed by `]a` to swap a parameter with the next one. These commands depend on the active grammar and its queries. They stop above 2 MiB and have time and capture limits. Verification covered 27 [query files and their licenses](../runtime/queries/textobjects/README.md). Queries compiled for 16 language IDs.

The [live comparison](../tests/parity/vim_structure.py) improved from four matching workflows out of 76 to all 76. The expanded run matched 544 screens and 188 saves in 94 workflows. The [per-key comparison](../tests/parity/structure_state.py) matched 540 states across 89 histories with default bindings. The four custom query cases and one remapping ran only in the live editors. Both drivers now open each fixture with its specified filename.

The earlier run passed 113 focused checks before two tests were added. The final [structural tests](../tests/structure.k1) passed all seven sanitizer checks. Ten Rust editing tests and 11 Rust structural tests also passed.

**One counted jump.** In a 21,627-byte Rust file with 801 functions, the benchmark sent `300]f` from line 1 and waited for `301:1` and `fn f0300` in terminal output. Searching at each stop took a median of 346.50 ms, querying once took 21.17 ms and Rust Red took 15.39 ms. The test also checked two Ctrl-O jumps followed by Tab.

Each build ran five times in alternating order from fresh launches on a busy Apple Silicon Mac, before the final parser guard. This measures one navigation command and excludes display time.

The final 62 comparison groups at `cbade0f` included the 544 structural screens and 188 saves, 580 syntax screens and 183 paste screens with 54 saves. The 540 default per-key states matched again.

The frozen Apple Silicon archive passed 516 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 112.297 seconds, with 431 passes and two skips. The signed AppKit build passed hidden-window checks for Insert, Save All, menus, double-clicks, undo, two carets, command focus, literal input and capture. Benchmarks and static checks of both Windows x64 builds passed.

The `cbade0f` Debian x86-64 build under QEMU (digest prefix `c708cef9`) passed 515 tests per runtime configuration and 22 keyboard cases. The process suite took 301.227 seconds, with 432 passes and one skip. The package verified and all 63 replays passed before and after installation.

The Windows x64 builds at `cbade0f` passed the Wine 8 checks for files, console input, Lua, workers, session startup and shutdown, desktop input and undo. The desktop capture was visually checked.

### Highlighting files without a final newline

At `d7b9d27`, syntax colors in the editor stop at the last complete line. Tree-sitter still parses the entire document for structural commands. The [syntax comparison](../tests/parity/syntax_views.py) included 29 new frames across six histories in Rust, JSON, Bash and Lua. All 580 frames matched before the final helper extraction. Fourteen focused sanitizer checks passed afterward.

### Matching nested delimiters and pasting in split windows

At `56044ab`, the [Matchit comparison](../tests/parity/matchit.py) checks where a motion lands and which characters an operator consumes. In `(🌊🌊[x)abc]`, the cursor starts on `x` for the selection. With F6 mapped to `MatchitSelectAround`, Visual mode chooses the range by Unicode scalar positions. Deleting it leaves `abc]`.

The earlier `adb77c0` build matched five of the first 62 workflows. The expanded run covered 92 workflows, matching 563 styled screens and 184 saves including undo. Four additional cases checked [the cursor correction](https://github.com/codersauce/red/issues/535) against the actual edit target. The final development build passed 90 focused sanitizer checks. One [scratch space test](../tests/matchit.k1) used 1,120 additional bytes for 65,536 adjacent pairs.

The [Vim paste comparison](../tests/parity/vim_put.py) matched 183 styled screens and 54 saves across 27 histories, including 12 with shared windows. Five cases involving half-page scrolling and switching back to a split had failed before `890665b`. All 43 screens in the rerun matched.

Four more differences came from measuring the gutter before the first draw. Rendering both initial views before sending keys resolved them. The original 1,263 states still matched. The expanded [movement comparison](../tests/parity/movement.py) matched 3,399 of 3,402 states across 904 histories. The same [three CRLF states](#vim-navigation-and-crlf-line-endings) remained open at this revision.

All 158 development comparison groups passed at `56044ab`. These included 239 pane screens, 466 scrolling screens and 22 saves, 187 selection screens and 82 saves, and 87 Insert selection screens and 39 saves. Long lines matched 254 screens and 26 saves, with seven viewport and nine wheel corrections checked separately.

The frozen Apple Silicon archive at `56044ab` passed 508 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 112.180 seconds, with 431 passes and two skips. Desktop signature verification, benchmarks and static checks of both Windows x64 executables passed.

Both Windows binaries at `56044ab` passed under Wine 8. Checks included console input, private files, plugin workers, Lua file operations, session startup and shutdown, desktop input, undo and project tree capture.

### Restoring Bash colors after undo

Undo restored the original Bash text but changed the colors of `else` and `fi`. At `7fe325c`, replaying one replacement gives Tree-sitter both the old and the new positions. Replaying multiple edits still triggers a fresh parse. The [highlight importer](../tools/highlights.py) verified the Bash query and license against Rust Red’s pinned grammar archive.

None of the first 33 Bash screens matched. The [syntax comparison](../tests/parity/syntax_views.py) then matched all 551 screens, including 33 Bash editing screens across three themes and five with an incomplete conditional. A [multiline UTF-8 test](../tests/project.k1) alternated six undos and six redos. The development build included Matchit changes in progress and passed 43 focused sanitizer checks and 47 process tests.

### Vim navigation and CRLF line endings

At `adb77c0`, counted paragraph and sentence motions preserve intermediate jumps. Word edits distinguish an empty line from a single character. The original 1,263 per-key checks still matched. Across [736 additional histories](../tests/parity/movement.py), 2,750 of 2,753 states matched, including recovery, pending keys, marks and the cursor.

Three states differed in the `crlf-word` cases for `$w` and `$3w`. Rust’s line-end column can include the hidden carriage return. K1 puts the cursor on the last visible character. The [later line-ending comparison](#editing-the-last-visible-character) checked these corrections explicitly.

The [terminal comparison](../tests/parity/vim_navigation.py) matched 458 styled screens and 144 exact saves across 72 workflows, including undo. The focused runs passed 147 Rust movement tests and 70 K1 sanitizer checks.

An earlier `76j` test at 54 × 12 differed in three frames. After adjusting the viewport margins, 41 groups passed on a development build before the last register message fix. These included 466 scrolling screens and 22 saves.

The final development build at `adb77c0` passed all 70 regression groups. Scrolling matched 466 screens and 22 saves. The run repeated all 458 navigation screens and 144 saves, plus 452 block selection screens with 102 saves, 365 text object screens with 110 saves and 676 transformation screens with 196 saves.

The frozen Apple Silicon archive passed 500 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 112.125 seconds, with 431 passes and two platform skips for filesystem and freedesktop Trash cases. The desktop build passed strict signature verification. Benchmarks and static checks of both Windows x64 executables passed.

Both Windows binaries passed the Wine 8 smoke test. Checks covered private files and state, self-check, workers, the console, Lua file operations, authenticated session startup and shutdown, desktop input, undo and project tree capture.

GTK at `adb77c0` passed under Xvfb in QEMU. The test covered native typing, directory and project tree input, Save All, independent undo, two carets, draft controls, resize, clipboard, quit and a 1080 × 655 capture. The package checksum matched. The extracted executable was byte-identical to the tested build (digest prefix `ccf3dc17`).

The `adb77c0` terminal build under Debian x86-64 in QEMU (digest prefix `6bd12a17`) passed 499 tests per runtime configuration and 22 keyboard cases. The process suite took 289.699 seconds, with 432 passes and the Finder test skipped. The package verified and all 63 replays passed before and after installation.

### Opening logs and checking language packs

At `0ad50f7`, the [log and language pack comparison](../tests/parity/lua_surfaces.py) exercised Lua’s `ctx.ui.view_logs()` and `ctx.ui.list_plugins()`, F6 mapped to `ViewLogs`, Space P and `:plugins`. An intermediate width calculation failed the duplicate version check. The picker now measures new rows with the loading footer, then uses the final status on the next resize.

The comparison went from seven matching workflows out of 15 to all 37. It matched 193 styled screens with cursor positions and 35 checks of active text and window layout. Editing a copy of a temporary UTF-8 log left the original bytes intact. The run passed 51 process tests, 17 sanitizer checks and 58 comparison groups, including the offline language pack lifecycle.

At `cc18d5c`, the manager explains when a pack requires a different platform or Red API version. It lists missing required and optional tools without running them and warns when an install would replace a custom package.

Five [catalog checks](../tests/package_test.py) failed before the change and passed afterward. The run passed 53 process tests and 14 sanitizer checks. All 37 comparisons and the offline lifecycle passed again. Eight related Rust tests passed across the two changes. The fixtures used a local sample pack, an invalid catalog URL and a stand-in for `curl`. Live downloads remain untested here.

The frozen Apple Silicon archive at `cc18d5c` passed 496 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 113.271 seconds, with 431 passes and two skips. The signed desktop build and benchmarks passed.

The Debian x86-64 guest under QEMU at `cc18d5c` (binary digest prefix `721c2d37`) passed 495 tests per runtime configuration and 22 keyboard cases. The process suite took 287.801 seconds, with 432 passes and one Mac-specific skip. Package and checksum verification passed, along with all 63 terminal replays before and after installation.

### Starting RPC plugins on a command or file event

At `e5d0937`, a native plugin starts on its first declared command or event. Supported events are `editor:ready`, `file:opened` and `file:saved`. The editor starts one worker per manifest and checks that the plugin reports the commands and events it declared.

While the worker starts, the [activation queue](../services/rpc-activation.k1) holds up to 64 events within 16 MiB. A command that started the worker runs before queued file events. The 65th event stops only that worker.

The initial [comparison](../tests/parity/rpc_activation.py) matched two of 32 histories. The final run at `e5d0937` matched 52 of 53 across 135 reference messages. K1 did not advertise `red/ClipboardWrite` at that revision. The [later clipboard comparison](#writing-to-the-clipboard-from-an-rpc-plugin) verified the complete method list at `8bc3061`.

An older [package test](../tests/package_test.py) waited for a startup notice before the first trigger. It now checks the stored count, saves the file and verifies the delivered event. The focused run passed 64 process tests with one skip, 33 sanitizer checks and 55 comparison groups.

The frozen Apple Silicon archive passed 496 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 110.221 seconds, with 429 passes and two skips. The signed desktop build, benchmarks and static Windows x64 checks passed.

The Windows builds at `e5d0937` passed console, authentication, Lua and desktop checks under Wine 8, including a visual check of the capture.

### Shutting down RPC plugins together

At `dfa0efd`, the editor [waits for plugins concurrently](../services/rpc-exit.k1). Each active plugin has two seconds to acknowledge shutdown and another two seconds to exit after acknowledgement. Only a matching acknowledgement triggers the exit request. A retiring worker can no longer change the document or stored values.

The [shutdown comparison](../tests/parity/rpc_lifecycle.py) went from two matches in 12 histories to all 12. It checked a pending command, a stale reply, a late storage write and a rejected shutdown that received no exit request.

Two unresponsive plugins shared each trial. When neither answered, Rust took 2.130 seconds and K1 took 2.111 seconds. When both acknowledged shutdown but stayed alive, Rust took 2.151 seconds and K1 took 2.136 seconds. Each result came from one local run.

The focused run passed 33 comparison groups, 74 process tests and 19 sanitizer checks, including [16 replacements](../tests/rpc-exit.k1). The frozen Apple Silicon archive passed 493 tests per runtime configuration, 22 keyboard cases and 63 replays. The process suite took 109.930 seconds, with 429 passes and two skips. The signed desktop build and benchmarks passed.

The Debian x86-64 guest under QEMU at `dfa0efd` (digest prefix `7401309e`) passed 492 tests per runtime configuration and 22 keyboard cases. The process suite took 294.548 seconds, with 430 passes and one skip. Package and installation checks passed, including 63 terminal replays before and after installation.

### Validating RPC messages and late replies

At `7c06d22`, K1 checks each [RPC message](../services/rpc-wire.k1) before dispatch. The 8 MiB limit includes the final newline. The editor matches pending commands by their exact string IDs and ignores valid replies to retired requests. Internal Lua workers still use numeric IDs.

All 45 [live RPC histories](../tests/parity/rpc_protocol.py) matched, including the [16 unchanged Rust v1 fixtures](../tests/parity/rpc_v1_envelopes.jsonl). They covered unknown methods, invalid messages, late replies, subsequent commands and why a worker stopped. These checks do not guarantee that a departing worker receives a final error response.

The focused run passed 49 process tests and 24 sanitizer checks. In [64 rounds](../tests/rpc-wire.k1), a numeric ID and a previous string ID both left the current call pending. Only the matching string ID completed it.

### Sending a picker choice to the right plugin

At `adeee85`, `PickerOpen` accepts up to 4,096 items. K1 checks the entire request before replacing a list. Enter sends the selection to the connection that opened the picker. Escape and Ctrl-C send a cancellation without the highlighted item. Replacing a picker sends neither event.

None of the first 37 workflows matched completely. The [expanded comparison](../tests/parity/rpc_picker.py) matched all 56, with 64 replies, 192 styled screens and 42 events. Two plugins reused the same local ID. Other cases covered object and array rows, filtering, 4,096 and 4,097 items, replacement, F1 and disconnects.

The run passed 72 process tests and 29 sanitizer checks. The [host tests](../tests/rpc-ui.k1) covered 64 successive replacements, stale shortcuts and reloading a plugin from the same path.

The 50 development comparison groups included RPC edits, macros, 219 Lua picker screens with 4,454 callbacks and 224 Lua panel screens with 95 records. The [five oversized layouts](#docked-text-panels-from-rpc-plugins) remained open at this revision in a separate rerun of 74 RPC text panel histories.

The frozen Apple Silicon archive at `adeee85` passed 488 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 110.583 seconds, with 429 passes and two skips. The signed desktop build and benchmarks passed. Both Windows x64 builds passed static checks and the Wine 8 smoke test, including console input, Lua operations, authenticated sessions, desktop input, undo and capture.

### Finding the reason a plugin stopped

The frozen Apple Silicon run at `82a36e6` passed 485 ordinary and 485 optimized tests, 22 keyboard cases and 63 terminal replays. The 431 process tests included two skips and one failing test. Its exit and invalid-result cases both waited for the old `Stopped rpc-document` notice. The file bytes stayed unchanged in both cases. The run stopped before sanitizer verification.

At `c203077`, `:messages` preserves the plugin name, failure stage, source and reason, even if another notice occupies the last line. A disconnect with a pending command reports that the plugin closed its output. An idle disconnect reports a closed connection.

The [macro comparison](../tests/parity/macro_plugins.py) now checks the recorded reason in both editors. It passed along with 34 process tests and 13 sanitizer checks. K1 still stops macro playback on denial or a busy command.

The frozen Apple Silicon archive at `c203077` passed 485 tests in each of the ordinary, optimized and sanitized builds, 22 keyboard cases and 63 terminal replays. The process suite took 112.977 seconds, with 429 passes and two skips. The signed AppKit build and benchmarks passed.

The hidden AppKit window test checked Save during Insert, Save All, directory double-clicks, Alt-click and multi-caret undo, late paste, committed text, literal input, accessibility bounds, command focus and frame capture.

All 13 shared comparison groups passed under their existing criteria. Status line checks matched 42 replies and 50 lines. Message checks matched 75 replies and 94 screens. The [plugin failure comparison](../tests/parity/plugin_failures.py) still matched 42 of 46 screens exactly, with the same four host traceback differences.

The `c203077` Debian x86-64 build under QEMU (digest prefix `048ef9f0`) passed 484 tests per runtime configuration and 22 keyboard cases. The process suite took 289.234 seconds, with 430 passes and one Mac-only skip. Package and installation checks passed, including 63 replays before and after installation.

### Docked text panels from RPC plugins

At `82a36e6`, two plugins can use the same panel ID without sharing actions. Each connection can own up to 16 panels. Pressing `q` sends the owner a close request. The plugin decides when to dispose of the panel.

The [strict comparison](../tests/parity/rpc_panels.py) passed 69 of 74 histories on the optimized Mac development build. All 362 replies and 80 events matched, along with 559 of 578 styled screens. The cases covered F1, clicks on the footer, syntax colors and tabs in code blocks.

**Oversized panels.** All 19 screen differences came from `overwide`, `overhigh`, `oversize`, `opposite` and `limit`. The [resize test](../tests/panel_layout_test.py) checks the cursor and saved bytes before and after undo. The [later comparison](#keeping-the-edit-target-visible-after-a-resize) verified all 19 corrected layouts against separate Rust runs.

An early run passed 37 of 38 process tests. After removing an experimental layout change, all 82 process tests and 30 targeted sanitizer checks passed. The [panel tests](../tests/rpc-panels.k1) covered 48 replacements, duplicate IDs across owners, stale F1 actions and the panel limit. Hover checks matched 155 screens and six saves, with three cursor corrections checked separately.

The 53 shared comparison groups ran on an earlier development build before the final pointer focus change. The Windows x64 builds at `82a36e6` passed static checks and the Wine 8 smoke test, including console input, Lua, authenticated sessions and desktop capture.

### Applying and undoing edits from RPC plugins

At `6db2fc6`, `DocumentApply` checks the expected revision and the [entire edit list](../services/rpc-edits.k1) before changing text. Up to 10,000 edits form one unsaved transaction. `DocumentUndo` can reverse only the latest transaction, and only for the plugin that made it. Requests with an unknown field or a missing tuple member previously changed text. K1 now rejects them.

If the user switches documents during a request with no explicit target, K1 rejects the request. A plugin can name another open file by path. Targeting a background document by ID also requires `allow_inactive: true`. The current pane keeps focus.

The Mac development build matched 208 replies, 242 styled screens, three saves and three watch events in [36 workflows](../tests/parity/rpc_edits.py), including eight delayed commands. The fixture sent real transaction IDs back to the editor. Only the comparison step checked uniqueness and replaced IDs with the steps that produced them.

The 39 regression groups included the earlier macro safety exception for denied or busy plugin commands. The run passed 127 process tests and 23 sanitizer checks after the stale transaction test was updated to expect the actual error wording.

The frozen Apple Silicon archive at `6db2fc6` passed 482 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 429 passes and two skips. The signed desktop build and benchmarks passed.

The Debian x86-64 guest under QEMU at `6db2fc6` (binary digest prefix `bc094cb4`) passed 481 tests per runtime configuration, 22 keyboard cases and 430 process tests, with one Mac-only skip. Package and installation checks passed, including 63 terminal replays before and after installation.

### Creating and watching documents from RPC plugins

At `36f3762`, `DocumentCreate` creates an editable buffer without changing focus. `DocumentShow` opens it. The editor keeps the document, its syntax and the initial undo entry after the creating plugin disconnects. Plugins can request snapshots by ID or path, including selections.

Each connection can watch two documents. Within a 50 ms window, the [watch](../services/rpc-document-editor.k1) keeps the latest revision and the first notification deadline. Closing the document replaces any pending change with a close event. `DocumentUnwatch` ends the subscription.

All 19 initial workflows failed with 166 differences. The [expanded comparison](../tests/parity/rpc_documents.py) used two isolated local packages. Across 33 workflows it matched 238 document replies, 282 styled screens, 13 events and two exact saves. Cases included aliases, CRLF, splits, renames, invalid requests and separate event streams for each plugin.

The 26 sanitizer checks included [tests](../tests/rpc-documents.k1) for 1,024 revisions on one watch and the 8 MiB response limit. At this revision the test counted the encoded request ID and string quotes. A response exactly at the limit succeeded and one extra byte produced an error. The [later framing check](#validating-rpc-messages-and-late-replies) also counts the final newline. Another 73 process tests and 11 pinned Rust tests passed at `36f3762`.

The frozen Apple Silicon archive at `36f3762` passed 480 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 429 passes and two skips. The desktop build and benchmarks passed.

Both Windows x64 cross-builds passed static checks and a Wine 8 smoke test. Checks covered console input, Lua file operations, authenticated sessions, desktop editing, undo and a visual check of the capture.

### JSON highlighting and built-in shortcuts

At `791b76e`, JSON and JSONC share a Tree-sitter query verified against Rust Red’s locked dependency by the [highlight importer](../tools/highlights.py). The same seven cases went from zero matches to 87 of 87 styled screens. All 513 screens in the [full syntax comparison](../tests/parity/syntax_views.py) matched.

After correcting an escaped newline in the test input, eight focused sanitizer checks passed. The [replacement test](../tests/source-render.k1) switched between JSON and JSONC 24 times and checked the same highlight ranges for a key, an escape and a Boolean.

The `791b76e` build on Debian x86-64 under QEMU (digest prefix `f38a4d57`) passed 476 tests per runtime configuration, 22 keyboard cases and 429 process tests, with one Mac-only skip. Package and installation checks passed, including all 63 replays before and after installation.

Installing a package without key bindings had also broken built-in key sequences. The [regression test](../tests/package_test.py) timed out switching to the first pane. At `fa4e4b8`, all 14 package tests passed. The new case switched panes with Ctrl-W h and Ctrl-W l, checked `G` and `gg`, and confirmed that only the intended file changed after saving. The development build included other RPC changes in progress.

### Saving all modified files before quitting

At `b129ec7`, `:wa` and `:wa!` both format modified files when formatting is enabled. The same holds for `:wall` and `:wall!`. Use `:wqa!` to force the writes and skip formatting. Ordinary `:wqa` waits for outstanding saves. A failed write or a new unsaved edit keeps the editor open.

The first [two-file comparison](../tests/parity/write_all.py) matched ten of 11 workflows. A conflict preserved the file bytes but sent `didChange` out of order. After the fix, all 11 matched across 104 document messages. The tests checked both files before releasing the first reply and again after completion. Forced writes were checked only after completion.

All 24 comparison groups passed on the optimized build. Six [external formatter workflows](../tests/parity/write_external.py) checked ten process calls. The 29 Save As workflows matched all 211 messages again. The 124 process tests included [editing the second document](../tests/formatter_test.py) while the first formatter waited. The second file stayed unchanged on disk until the user explicitly saved it. Twenty sanitizer checks included 64 rounds of releasing pending quit requests.

A signed Mac development build exercised the menu handlers in a hidden window. It saved during Insert mode, tested undo and ran Save All after the test placed the cursor in column one before `x`. This check did not exercise native file dialogs.

The frozen Apple Silicon archive at `b129ec7` passed 476 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 428 passes and two skips. Benchmarks and the signed hidden-window test passed, including Save and undo.

The Windows x64 builds passed static checks, but the first Wine 8 desktop run failed when recovery rejected the temporary directory. At `f25fd61`, only the [Save test](../desktop/bridge.k1) changed. It lets recovery create a private subdirectory. AppKit and the rebuilt Windows app under Wine then passed. The Windows run included a visual check of the capture.

The frozen `f25fd61` GTK build passed under Xvfb on Debian x86-64 in QEMU. Two menu tests covered saving during Insert, independent undo and Save All. Native resize, clipboard, save, undo, redo and quit also passed. Verification included a 1080 × 655 capture, the package checksum and the extracted executable (digest prefix `ef3339e9`).

### Formatting a file under its new name

At `be522be`, Save As uses the destination’s language server and indentation settings. Each document can have one [pending save](../services/format-save.k1). Editing the text again cancels that write. A server error saves unformatted text with a warning. A malformed reply cancels Save As. External formatter behavior stayed unchanged.

The first [comparison](../tests/parity/format_save.py) matched five of 23 workflows. The final development build matched all 29, including `:enew`, `:saveas`, ordinary saves, `:wq` and undo. The driver compared 211 `textDocument` messages across local Rust and Python server fixtures, checking versions, paths, edits and formatting options. When another process created the destination first, its bytes stayed intact. A subsequent `:w!` confirmed that the buffer still pointed to the original file.

The servers share a one-second shutdown window. Both replied after a 350 ms delay without receiving an early exit. The [lifetime test](../tests/lsp-save.k1) repeated rejection and cancellation across 48 rounds after resetting temporary storage. The first assertion counted retained warnings, so the test now releases message history before checking the pending saves and checks full teardown separately.

The focused run passed 18 sanitizer checks, 103 process tests and 20 pinned Rust tests. The frozen Apple Silicon archive at `be522be` passed 474 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The signed app build and benchmarks passed.

### Separating workspace history and sharing checkout filters

At `c83b5c8`, Agent transcripts and prompt histories follow both the workspace and the provider. K1 leaves older unscoped Agent files untouched and does not load them. Session restore checks the saved working directory before applying an older snapshot.

Eight of 15 stored values initially differed. The [expanded comparison](../tests/parity/storage_scope.py) matched all 26 across launches, including malformed preferences and a symlink whose target stayed unchanged. The test used a local script with both provider executables disabled.

Find Files and Find in Files keep separate filters. Subdirectories share the checkout’s filters. A linked worktree has its own settings. The [filter comparison](../tests/parity/file_picker_filters.py) covered 14 launches and four settings files. All 20 screens with at most one result matched exactly.

**Result order varied.** All six multi-file searches returned the same paths and details. Five listed them in a different order in the final run, up from four earlier. Repeating one query produced four orders in five Rust runs and one order in three K1 runs. Each editor’s preview matched its selected row. Saved bytes confirmed the edit and undo in the selected file.

The first Find Files run matched 376 of 377 screens. Five repeats of the Helix `main:2` case matched all 20 screens. The optimized Mac build passed 57 comparison groups, including 377 Find Files screens, 304 Find in Files screens with nine saves, 121 RPC replies outside the purge case and 38 storage histories. Eight focused sanitizer checks, 77 process tests and 11 pinned Rust tests passed.

The frozen Apple Silicon archive at `c83b5c8` passed 473 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The desktop build and benchmarks passed. Windows x64 verification at this revision covered static checks only.

Under Debian x86-64 in QEMU, `c83b5c8` passed 472 tests per runtime configuration, 22 keyboard cases and 428 process tests, with one Mac-only skip. Package verification and all 63 replays before and after installation passed. The verified export had SHA-256 prefix `a80e8bcf`.

### Which writes survive a failed Lua command

K1 used to save pending plugin writes even when the command failed before Rust would have processed them. At `07320fb`, reads can see pending updates. Each reply commits writes up to that request’s sequence number. Successful completion commits the rest. Failure or cancellation discards writes still pending. Each [batch](../services/plugin-writes.k1) holds up to 4,096 writes and 8 MiB of keys and values.

Initially seven of 24 histories matched. The [expanded comparison](../tests/parity/storage_order.py) matched all 38, including nested callbacks, delayed reads and cancelled searches. Every case began with an existing value so the comparison could distinguish a discarded write from deletion.

Before cleanup, 113 comparison groups passed. The final optimized build passed 43 focused groups, including the 38 histories and 121 RPC replies outside the purge case. Six sanitizer checks included 32 cycles of 64 pending writes. The plugin process suite had 54 passes and two skips.

The frozen Apple Silicon archive passed 471 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 429 process tests, 427 passed and two were skipped. The signed desktop build passed. One benchmark completed 100,000 moves and redraws in 1,965 ms, with 70,336 bytes of peak sampled scratch space and a 3,641-byte retained frame. A guest and other comparisons ran concurrently, so this single result cannot establish a performance trend.

### Plugin settings and storage across restarts

At `130f479`, each RPC plugin reads its own configuration and stored values. Keys that differ only in case or Unicode spelling stay distinct. The [Lua comparison](../tests/parity/lua_storage.py) recovered all 16 keys after restart, including an empty string, path separators and embedded NULs. Four malformed calls were rejected both live and offline.

The initial [RPC comparison](../tests/parity/rpc_storage.py) matched 37 of 122 replies. After adding rejected writes and testing purge separately, all 121 replies outside the purge case matched. The run passed 36 comparison groups outside that case. A [unit test](../tests/plugin-storage.k1) now expects a read with an extra value to be rejected.

**Initial purge comparison.** Five of six replies matched when removing and reinstalling a plugin. Rust reported a successful purge and removed the plugin data directory, but after reinstall the plugin could still read its old value from preferences. K1 returned `null`. Two repeats with the key `count` reproduced the difference. The other plugin retained its value of `72`. The [expanded checks](#purging-one-plugins-saved-data) verified both owners’ files and values.

The frozen Apple Silicon archive at `130f479` passed 469 tests per runtime configuration and 63 terminal replays. The process suite had 427 passes and two skips. The AppKit build, benchmarks and Windows x64 cross-build passed.

Wine 8 exercised the same `130f479` Windows terminal and desktop binaries after their hashes were verified. Console, file and state checks passed, along with Lua file operations, authenticated session ownership, desktop input, undo and project tree capture.

### Protecting active messages and keeping plugin issues separate

Publishing a 1,025th Lua issue used to displace an active one. At `59adcff`, all 1,024 active entries survive. A new plugin issue appears briefly when history is full. Dismissing an entry frees its slot. The editor keeps its own latest error separately.

The [message comparison](../tests/parity/messages.py) matched 381 screens and three exact saves across 49 histories, including 27 screens with a full history. A [K1 test](../tests/messages.k1) kept a job running alongside 1,023 issues while replacing the editor’s latest error 32 times. The run passed 23 comparison groups, 12 sanitizer checks and 71 process tests.

At `04d118a`, [two installed RPC plugins](../tests/parity/rpc_messages.py) both published an issue named `build`. Each could update or resolve only its own issue. An invalid update preserved the existing remedy. The editor advertises `red/MessageShow`, `red/IssuePublish` and `red/IssueResolve`.

The first comparison found 117 differences, including the advertised methods. The final run matched 75 replies and 94 screens. Status line checks matched another 42 replies and 50 lines. The macro check, 79 sanitizer checks and 63 process tests passed. The [ownership test](../tests/rpc-messages.k1) verified that the issue stayed active through 64 attempts by the other plugin to resolve it.

The frozen Apple Silicon archive at `04d118a` passed 467 tests per runtime configuration and 63 terminal replays. The process suite had 427 passes and two skips. The AppKit build and benchmarks passed. Both Windows builds passed the Wine 8 smoke test, including desktop capture.

### Resizing splits and releasing an interrupted drag

At `60abffe`, losing focus ends a resize gesture. A later drag or release can no longer move the old divider. The [window comparison](../tests/parity/windows.py) went from 144 matching screens out of 231 to all 239 across 22 workflows, including an interrupted drag.

The [theme comparison](../tests/parity/divider_themes.py) checked every cell in the split divider at rest, during keyboard resize and after release. All 438 columns matched across 134 bundled themes and 12 custom themes. Three fixes covered a cursor with only a background color, an invisible foreground and a translucent editor background. This comparison covered split dividers only.

Nine Rust tests, 13 focused K1 sanitizer checks and 87 process tests passed. The frozen Apple Silicon archive passed 465 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The signed AppKit build and benchmarks passed.

Under Debian x86-64 in QEMU, `60abffe` passed 464 tests per runtime configuration, 22 keyboard cases and 428 process tests, with one Mac-only skip. Package and installation checks passed, including 63 replays before and after installation. The verified export had SHA-256 prefix `18ce98cd`.

### Reporting pane divider actions to Lua

At `bf0b650`, Lua receives a named action for each keyboard move of a pane divider and for leaving resize mode. Switching focus between identical views still reports the focus change and skips a duplicate `viewport:changed` event.

Six of ten new histories matched initially. The expanded [file and window comparison](../tests/parity/file_events.py) matched 570 screens, 1,107 events and ten saves. The split reload checks matched another 116 screens and 28 saves, with three cursor corrections checked separately. The focused run passed 94 sanitizer checks and 80 process tests.

### Searching messages and reviewing shell jobs

At `370af60`, open `:messages` or click the notification line to review issues. Use `:jobs` for shell output. In either view, `/` searches summaries and details, `f` cycles filters and `y` copies the details to the default register. On a running job, `d` marks the item read and leaves the job running. Press Ctrl-C to cancel it.

In 31 initial workflows on a development build of `b72ca36`, 184 of 259 screens differed and all three copy checks saved the wrong bytes. The [expanded comparison](../tests/parity/messages.py) matched 354 styled screens across 47 histories. All three files saved after pasting matched exactly, including multiline text, emoji and tabs. The system clipboard was disabled. The driver checked timestamps against each run’s clock, then masked only time digits and the running job’s spinner phase.

The cases covered F1 help, dismissal, cancellation and returning to Insert or Visual mode after a mouse click. The [job tests](../tests/jobs_test.py) changed in three places after comparison with Rust. Ordinary command errors stay out of history. The search test now uses Alt-Backspace in place of Ctrl-W to delete a word. Page Down advances five rows of details.

All 25 comparison groups passed, including concurrent cancellation, a lost session connection and undo after a filter. The run passed 58 Rust tests. The Mac development build passed 117 sanitizer checks and 139 process tests, with one Linux-only skip. The Windows x64 console and desktop executables passed static checks.

Wine 8 also checked the `370af60` Windows terminal and desktop binaries (digest prefixes `520ac627` and `a693beed`). The Lua, session owner, console and desktop checks passed, including a project tree capture.

**Full Mac run.** At `370af60`, the archive stopped at 463 of 464 tests. Rejecting a shortcut after the picker changed added an unwanted history record. At `7b130dd`, warnings about a changed picker or prompt still appear but stay out of `:messages`. The [regression test](../tests/content-search.k1) checks both the visible notice and the empty history.

Eighteen focused sanitizer checks and the paired job tests passed. The message comparison matched 354 screens and three saves again. Search matched 28 screens and 34 replies. The frozen Apple Silicon archive at `7b130dd` then passed 464 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two platform skips. The signed AppKit build and benchmarks passed.

The Debian x86-64 guest at `7b130dd` passed 463 tests per runtime configuration. The process suite took 283.734 seconds, with 428 passes and one skip. The export and package verified, and all 63 terminal replays passed before and after installation.

### Ordering Lua requests across workers

At `b72ca36`, the [editor assigns request IDs](../services/plugin-requests.k1) in registration order during activation, then handles `editor:ready` and replies. Only the issuing worker can complete or cancel a request. The bundled symbol listener now starts at launch and reports a missing `lsp_symbols` entry when a replacement `plugin_config` omits it. Other on-demand plugins keep their existing startup behavior.

An intermediate build passed 72 of 73 groups, missing one settings case. Running the listener removed the need to reserve an ID for it. The first configuration request took ID 1 and the test plugin received IDs 2, 3 and 4.

All 88 groups passed on the final development build. The [request comparison](../tests/parity/plugin_requests.py) matched 16 histories and 54 styled screens, including three delayed-reply trials with six language server requests. All 14 settings histories, the offline and restore trials and symbol input checks passed. The focused run passed 92 sanitizer tests, 149 process tests with two skips and four final unit checks.

**Timing with bundled plugins enabled.** Twelve pairs alternated the reservation prototype and the final development build. Each trial used 64 keys in a 1 MiB plain text file at 96 × 26 and checked the saved bytes. Language servers and providers were off. A Debian guest was running. The timer measured terminal output and excluded display time.

| Metric | Prototype median | Final median | Median change within each pair |
| --- | ---: | ---: | ---: |
| Startup | 9.05 ms | 9.765 ms | +0.515 ms |
| Typing p50 | 0.107 ms | 0.119 ms | +0.017 ms |
| Typing p95 | 0.160 ms | 0.196 ms | +0.026 ms |

The frozen Apple Silicon archive at `b72ca36` passed 461 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The AppKit build passed strict signature verification. The benchmark completed 100,000 moves and redraws in 1,972 ms.

The Windows x64 terminal and desktop cross-builds (digest prefixes `ef382944` and `11ea8258`) passed under Wine 8. Checks included writing from a private console, session ownership, desktop input, undo and project tree capture.

The Debian x86-64 guest at `b72ca36` passed 460 tests per runtime configuration and 22 keyboard cases. The process suite had 428 passes and one skip. The export and package verified, and all 63 terminal replays passed before and after installation.

### Checking plugin prerelease versions

At `b7cd4f2`, the [version check](../services/semver.k1) compares the major, minor and patch numbers together. A [small reproducer](../meta/k1_wishlist.md#language-gaps) shows why K1 first binds both arrays to local variables. On Apple Silicon, K1 v2026.12.02 accepted a comparison using spans taken directly from array parameters, then panicked during code generation.

Using local variables worked in both optimized and sanitized builds. Each matched all 10,788 reference results from Rust Red’s `semver` library. All 179 plugin manifest screens and 256 dependency screens also matched.

### Which settings Lua plugins can read

At `c442c48`, [Lua configuration reads](../services/plugin-config.k1) expose the same 14 public fields as Rust Red. A plugin must ask for `file_workspace` by name to get the active file’s workspace. An empty key and private settings such as `plugin_permissions`, `lsp` and `agent` return `null`.

The [configuration comparison](../tests/parity/plugin_config.py) matched replies and styled screens for all 14 histories. Two offline trials, automatic reopen and `--resume` also matched. The driver verified the executable and log paths before comparing the other fields.

Opening another file preserved the launch count. The reply reflected `:set rnu` and `:set nornu`, while previewing a theme left the saved theme unchanged. The tests at `c442c48` disabled the bundled symbol listener to isolate callback order. The [later comparison](#ordering-lua-requests-across-workers) kept it enabled.

Before the final whitespace change, the Mac development run passed 82 sanitizer checks and 94 process tests with two skips. Ten additional checks covered settings inspection. The 26 comparison groups included 256 dependency screens, 48 workspace screens with 12 replies and 26 shutdown records. The final compiler check passed.

The frozen Apple Silicon archive at `c442c48` passed 459 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two platform skips. The signed AppKit build and benchmarks passed.

The benchmark completed 100,000 moves and redraws in 2,100 ms, using 70,336 bytes of scratch space and retaining 3,641 bytes. With a guest running, a 64-key sample on a 10 MiB file measured median and 95th percentile times of 0.094 and 0.139 ms at 80 × 24, and 0.143 and 0.203 ms at 160 × 50. These measure time to terminal output and exclude physical display time.

**Debian retry at `c442c48`.** The first guest run passed 458 ordinary and 458 optimized tests and 63 replays. The process suite had 427 passes, one skip and one failure. After accepting a Copilot suggestion, the test read a pending repaint before Escape took effect. It sent `:wq` while still in Insert mode. The screen showed `nextwq` and the original CRLF bytes on disk remained intact.

Holding that repaint reproduced the failure four times on Debian and three times on a Mac development build. At `33c2458`, five [Copilot tests](../tests/copilot_test.py) began waiting for Normal mode before saving. The frozen Mac binary passed eight forced trials and all 14 Copilot tests. The same Debian binary (digest prefix `95bd1362`) passed eight forced and eight ordinary trials with exact file bytes.

The full Debian rerun used that same binary, verified against the export, with only `tests/copilot_test.py` from `33c2458`. The process suite took 278.631 seconds, with 428 passes and one skip. All 458 sanitizer checks, the package checksum and 63 terminal replays both before and after installation passed.

### Saving Lua plugin state on exit

At `a4f0a0c`, active workers run [`before_exit` hooks](../services/plugin-exit.k1) in order by configured plugin name. Each plugin writes to its own storage. K1 checkpoints the session and then deactivates the workers. All workers share a 750 ms deadline for each phase. A [protocol test](../tests/plugin-exit.k1) confirmed that a worker still deactivated after a hook failed and that a late write could not replace the saved value.

The [storage comparison](../tests/parity/plugin_exit.py) matched 26 final results, including 23 standalone runs and three session stop or detach cases. These covered hooks that crashed, blocked or suspended. The driver checked each snapshot timestamp against that run’s clock and compared the remaining fields. Fourteen immediate-quit checks ran before the final cleanup. The Mac development build passed 37 comparison groups, 77 sanitizer checks and 98 process tests, with two skips.

**Initial exit status comparison.** In three trials with `--attach` and `:wq`, both editors saved the same 17 bytes. Rust reported `Broken pipe` and exited with status 1. K1 received a stop acknowledgement and exited with status 0. The [expanded checks](#confirming-a-session-close-after-saving) also covered a dropped connection.

### Keeping split windows on the same text after a reload

All five early Vim split tests scrolled differently. Rewriting 120 rows moved the other pane from line 56 to line 120. At `901c39b`, the focused pane keeps its row and grapheme column when possible. Other panes follow surviving text. For a dense rewrite with the same number of lines, K1 compares the affected rows when a character comparison would exceed its budget.

The [14 split histories](../tests/parity/split_reload.py) matched 116 screens exactly and all 28 saves after deletion and undo. Three additional screens checked [Rust #535](https://github.com/codersauce/red/issues/535) separately. Rust highlighted `e`, `o` and `👩‍💻` in the plain text, tab and emoji cases. K1 highlighted `l`, `g` and `o`, the characters that `x` actually deleted in both editors. The `--strict` comparison reports all three differences.

The expanded file and window tests matched 460 screens, 962 callbacks and ten saves. These totals include 52 new screens, 49 callbacks and six saves. The language server comparison matched 877 screens, 160 requests and 68 saves, with six cursor corrections checked separately.

The frozen Apple Silicon archive passed 457 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The desktop build and benchmarks passed. Both Windows x64 binaries passed cross-build and executable format checks.

The frozen `901c39b` build under Debian x86-64 in QEMU passed 456 tests per runtime configuration and 22 keyboard cases. The process suite had 428 passes and one skip. The guest binary matched the export (SHA-256 prefix `174f5dfd`). The package checksum and all 63 terminal replays before and after installation passed.

Wine 8 tested the original Windows terminal and desktop builds. Checks passed for files, private state, plugin workers, console input, writes and exit, Lua file operations, authenticated session startup and shutdown, desktop editing, undo and project tree capture.

### Reporting window and viewport changes to Lua

At `98c4149`, [window notifications](../services/plugin-events.k1) report which action changed the layout, focus or visible rows. For an Ex command, plugins receive both the inner actions and the enclosing command. The [file and window comparison](../tests/parity/file_events.py) matched 408 screens, 913 ordered event payloads and four saves, including the earlier file cases. The focused run passed 140 sanitizer checks and 100 process tests, with one skip.

The broader run passed 71 of 74 groups. Two invocations passed unsupported arguments to the Helix reload driver. A Rust Find Files check timed out. All 14 focused groups passed on the same revision after running the reload driver as a whole and repeating all Lua navigation groups. No assertions changed. The rerun matched 126 navigation screens, 39 histories, five list replies, 32 reload screens and ten saves.

The frozen Apple Silicon archive passed 456 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. Desktop verification and benchmarks passed. GTK under Xvfb passed its smoke test with a 1080 × 655 capture. The extracted application passed SHA-256 verification (digest prefix `ce1f097b`).

### Delivering each edit to Lua and undoing a whole insertion

In a 300-character typing burst, Lua initially received 132 changes. A 256-byte buffer limit split the insertion and undo reached revision 302. At `24b302f`, K1 grows the buffer as needed. Lua saw all 300 changes in order, and one undo restored the original text at revision 301.

Vim now keeps the cursor’s row and grapheme column across a reload and redo when the new text allows it. The [file event comparison](../tests/parity/file_events.py) matched 144 screens, 430 events and four saves. A [queue test](../tests/plugin-changes.k1) held the worker busy while K1 queued 512 edits in eight packets. Every edit retained its revision and cursor column. The run passed 140 sanitizer tests, 78 process tests and 26 lifetime and queue checks.

**Typing with plugins enabled.** Five alternating trials before and after `24b302f` used a 1 MiB text file on Mac with `barbecue`, `indent_guides` and `inlay_hints` enabled. Each trial sent 64 keys and checked the saved bytes. The median of the per-run medians went from 0.110 to 0.106 ms at 80 × 24 and from 0.146 to 0.147 ms at 160 × 50. A Debian guest was running. These times end at terminal output and exclude display time.

The [Helix reload test](../tests/parity/helix_reload.py) initially expected a final LF where Rust had preserved CRLF. At `c372bfd`, the test keeps the original line endings in its final byte check. All 32 screens and ten saves matched.

### Sharing Lua dialog and watch IDs across workers

At `409ab7b`, two live Lua workers shared one sequence for pickers, confirmations and directory watches. Input fields used a separate sequence. All ten IDs matched, including watches `-5` and `-6`, picker `7` and watch `-8`. Closing a watch releases its listener.

The [watch comparison](../tests/parity/plugin_watches.py) matched 85 screens and 26 records, including rejection of an offline subscription. The [process stream comparison](../tests/parity/plugin_streams.py) matched 22 screens, 316 live events and one offline fixture. The run covered 63 comparison groups and passed 120 sanitizer tests and 85 process tests, with two skips. Eleven final checks included reserving an ID during activation.

### Reloading plugins that depend on each other

At `d0ae8a7`, K1 [starts each dependency](../services/plugin-dependencies.k1) before the plugins that need it. When a script changes, the editor uses the last accepted dependencies to decide which plugins to restart. If a replacement fails, it restores the previous declarations.

The [comparison](../tests/parity/plugin_dependencies.py) registered three plugins in reverse order. It checked status, command results and the scripts and package files after each change. Cases included missing dependencies, cycles, incompatible versions and recovery after a broken edit.

Initially 58 of 128 screens matched across 12 histories. Before the cycle handling cleanup, 127 matched. After the driver waited for each command’s reply, all 256 screens matched across 24 histories. The [lifetime test](../tests/plugin-metadata.k1) alternated accepting and rejecting 64 replacements, then released a pending one and verified that the live allocation count returned to its starting value.

The focused run passed 119 sanitizer checks and 109 process tests, with one filesystem skip. The 51 comparison groups included the earlier Lua reload cases. Four wide error previews still differed in the host tracebacks.

The frozen Apple Silicon archive at `d0ae8a7` passed 454 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite had 427 passes and two skips. The desktop build and benchmarks passed.

**Debian filesystem timing.** At `d0ae8a7`, the Debian x86-64 guest stopped at 452 of 453 ordinary tests. In 43 of 48 instrumented trials, the first two metadata writes had the same inode, timestamps and 96-byte length. Vim repeat counts of zero and one both meant one space. The watcher could not distinguish the two writes using that metadata.

At `573863d`, only the test changed to give all 48 replacements distinct lengths. Both focused tests passed in the guest. The editor binaries from the two runs were byte-identical (SHA-256 prefix `809e312e`).

The full Debian retry under QEMU passed 453 tests per runtime configuration, 22 keyboard cases and 428 process tests, with one Mac-specific skip. Package verification passed, along with all 63 terminal replays before and after installation.

### Starting a plugin on its first command or event

At `c2da8ff`, a local Lua plugin can start when a user types a command or an event such as cursor movement occurs. A declared command can start the plugin before the command appears in the palette or Tab completion. The editor watches `red-plugin.toml` and adjacent `package.json` files for changes.

The [manifest comparison](../tests/parity/plugin_manifests.py) went from eight matching checkpoints out of 42 to all 42. The expanded comparison matched 179 styled screens, including 84 in six first-use cases and 11 notice screens. The focused runs passed 115 sanitizer checks and 87 process tests, plus eight checks covering 48 resets. After `34a9394` shared command titles between the palette and shortcut help, five sanitizer checks passed and 42 first-use screens matched again.

At `437a427`, all 10,788 [version comparisons](../tests/plugin-versions.k1) under the sanitizer agreed with Rust Red’s locked `semver` 1.0.28 library. These checked API version ranges, prereleases and malformed input. The focused run passed 53 sanitizer checks and 96 process tests.

At `4753698`, plugins could supply `:help` and `:h` by default and `k1_help_commands = true` enabled the K1 guide. The checks matched 18 screens and two callbacks. The [later topic help update](#searching-keyboard-shortcuts-by-topic) changed the default.

### Reloading Lua plugins and opening errors at their source

At `3990594`, editing a local Lua plugin or one of its imports starts a replacement worker. The [activation code](../services/plugin-activation.k1) keeps the old worker available until the replacement starts and accepts its state. If that fails, the editor discards the replacement’s pending actions. The focused run passed 117 sanitizer checks and 98 process tests, with two platform skips.

After the final changes to cancel stale callbacks and reorganize the files, the integrated run passed all 65 comparison groups with the traceback exception below. The [35 reload histories](../tests/parity/plugin_reload.py) again matched 148 screens and 86 saved snapshots. They checked commands, timers, file creation and picker callbacks after successful and rejected reloads. Another 133 status screens, 68 command screens with four replies, 163 dialog screens with 40 replies, 17 live timer screens and 42 offline timer transcripts matched.

The [failure comparison](../tests/parity/plugin_failures.py) opened the correct source line from `:plugin-status` in all 11 cases. **42 of 46 screens matched exactly.** Four wide previews showed different host stack frames for a command error or a missing module. The plugin source locations and surrounding styled cells matched. The `--strict` comparison still fails.

The frozen Apple Silicon archive at `3990594` passed 449 tests in each runtime configuration, 22 keyboard protocol cases and 63 terminal replays. Of 428 process tests, 426 passed and two were skipped. Desktop verification and benchmarks passed. The Windows x64 terminal and desktop builds passed resource and import checks at this revision.

The Debian x86-64 guest at `3990594` (binary digest prefix `7b489fa9`) passed 448 tests per runtime configuration, 22 keyboard cases and 427 process tests, with one Mac-specific skip. The package verified and all 63 terminal replays passed before and after installation.

Wine 8 exercised the same Windows builds. Checks passed for files, private state, Lua, console input, workers, authenticated session ownership, desktop input, undo and project tree capture.

The [field log](../meta/k1_fieldlog) explains why the loader sends each file stamp as JSON text. K1 reads the fields as integers without passing them through Lua numbers.

**Unicode test data.** In K1 v2026.12.02 the literal `"\u{a0}"` produced six bytes starting with a backslash. Writing the Unicode code point directly produced the intended two-byte nonbreaking space. The [word object test](../tests/editor.k1) checks the length before editing.

### Vim notices during unfinished commands

At `e1b524d`, a Normal-mode notice stays visible while the user enters a count or a key sequence, or presses an unbound key. The next action clears it. This fixed 16 differences in 29 new screens.

The development build also contained Lua changes in progress. It matched all 68 [command screens](../tests/parity/plugin_commands.py) and four stored replies, 22 Vim and Helix notice screens, 1,263 per-key states and 365 Vim text object screens with 110 saves.

### Lua highlighting across themes

At `41fefe6`, the [highlight importer](../tools/highlights.py) uses the query from `tree-sitter-lua` 0.5.0. The renderer resolves nested scope names against the active theme, falls back when styles are missing and supports the query’s `any-of?` conditions.

Initially five of 38 Lua screens matched. The final [source comparison](../tests/parity/syntax_views.py) matched all 426 styled screens, including all 38 Lua screens. They covered calls, keywords, table literals, incomplete code and overlapping captures across three themes. Nineteen focused sanitizer checks passed. The Apple Silicon development build also contained diagnostic changes in progress.

The frozen `41fefe6` archive passed 445 tests in each of the ordinary, optimized and sanitized builds under Debian x86-64 in QEMU. It passed 22 keyboard cases and 426 process tests, with one Mac-only skip. The package verified and all 63 terminal replays passed before and after installation.

GTK under Xvfb passed input, clipboard, save, undo, resize and project tree checks with a 1080 × 655 capture. The package checksum matched and the extracted desktop executable was byte-identical to the tested build.

### Plugin status and startup

At `6517dcf`, `:plugin-status` uses the same registrations as commands, key hints and completion. Persistent window features start immediately. Other workers start when a command or event needs them. An active command can therefore appear before its worker starts.

An experiment that started every bundled worker at launch failed seven of 427 process tests, including rapid file-tree input. All seven passed three times each on the first build that registered commands separately from starting their workers.

The final focused run matched 133 [plugin status screens](../tests/parity/plugin_status.py), 122 configuration screens and 39 plugin command screens with four stored replies. It passed 106 sanitizer checks and 138 process tests.

Before the last cleanup of the plugin state enum, 31 comparison groups passed. They included 379 Buffers screens, 69 histories and eight saves, 289 theme screens and configuration states with 18 updates, 144 command screens and 57 keymap screens including 40 styled popups.

**Full Mac run.** Two palette tests failed at `6517dcf`. An editor with no running workers listed only 109 of 145 commands. At `48e6f6e`, the [shared lookup](../services/plugin-editor.k1) reads the configured catalog even when no plugin is running. Both original tests passed unchanged.

The fresh Apple Silicon archive at `48e6f6e` passed 445 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 104.514 seconds, with 425 passes and two skips. The desktop build, benchmarks and Windows x64 cross-build passed. Wine checked private files and state, workers, console input and saves, Lua file operations, session ownership, desktop editing, undo and project tree capture.

### Lua timers and plugin command names

At `5629d9e`, each plugin worker owns its timers. Cancelling one timer preserves the order of the others. Starting a replacement Git status request stops the previous child process. The [offline comparison](../tests/parity/lua_timers.py) matched 42 `plugin try` transcripts. The [live comparison](../tests/parity/lua_timer_live.py) matched 17 event histories and styled screens, including a burst of 160 callbacks and a case with 80 cancellations.

The [lifetime checks](../tests/plugin-timers.k1) repeated 160 callbacks across 32 cycles. Git status matched 24 screens and 21 replies, and plugin dialogs matched 163 screens and 40 replies. The focused run passed 65 sanitizer checks and 60 process tests with two skips.

At `e2c1727`, Lua plugins can define their own commands named `:Plugins`, `:PluginLoad`, `:PluginUnload` and `:RpcLoad`. Set `k1_plugin_commands = true` to enable K1’s versions. Before the final configuration schema formatting change, the [command comparison](../tests/parity/plugin_commands.py) matched 39 screens and four Lua overrides. Afterward, 81 sanitizer checks and 137 process tests passed, with two skips.

The full Apple Silicon archive at `e2c1727` passed 443 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 113.070 seconds, with 425 passes and two skips. The desktop build and benchmarks passed.

**Debian retry at `e2c1727`.** The first process run had 425 passes, one skip and one plugin reload failure. A forced resize put the next command into the still-open filter as `exampleExampleCommand` in both attempts on Mac and both in the guest. At `7f253b9`, the [test](../tests/plugin_test.py) checks the exact title and waits for the picker to close.

The updated check passed 16 times on the original Mac build and 12 on a newer build. The same Debian binary (digest prefix `d0fe7e1e`) passed 12 forced and eight ordinary retries. The full rerun took 273.590 seconds, with 426 process passes and one skip. All 442 sanitizer checks, package verification, the installed self-check and 63 terminal replays before and after installation passed.

### Rectangular edits and Unicode case changes

At `bae52e8`, Vim block Insert and Change skip short lines that end before the left edge. Append pads those lines. Copy and paste preserve spaces beyond the line ends. The first comparison found differences in 12 of 48 cases. After the fix, all 430 frames and 96 saves matched. The focused run passed 41 sanitizer checks and 23 process tests.

The Mac development build at `baaaaa1` applied case changes and replacements to complete graphemes. The initial transformation check found 30 differences in 56 cases. The expanded runs matched the following results against Rust Red.

| Workflow | Cases | Styled screens | Exact saves including undo |
| --- | ---: | ---: | ---: |
| [Word objects](../tests/parity/vim_objects.py) | 55 | 365 | 110 |
| [Rectangular selections](../tests/parity/vim_blocks.py) | 51 | 452 | 102 |
| [Case changes and replacements](../tests/parity/vim_transform.py), including six Helix cases | 98 | 676 | 196 |
| **Total** | **204** | **1,493** | **408** |

The bundled utf8proc data differed from Rust’s Unicode 17 case tables on 143 mappings. With the [K1 corrections](../services/case-data.k1), uppercase, lowercase and toggle output matched byte for byte for all 1,112,064 Unicode scalars. Rectangles crossing tabs or wide source characters still need separate checks.

**Large selections.** Local edits no longer inherit the language server’s 10,000-edit limit. Changes and undo matched the expected bytes at 9,999, 10,001 and 12,001 rows. The [server limit](../tests/unicode-case.k1) remains in place. The focused run passed 1,263 per-key comparisons, 76 sanitizer checks and 79 process tests. Pointer comparisons matched 274 screens and 121 saves.

The Windows x64 build at `bae52e8` passed under Wine 8. The checks covered private files and state, workers, console input and saving, Lua file operations, authenticated sessions, desktop input, undo and a project tree capture.

**Apple Silicon at `baaaaa1`.** The frozen archive passed 441 tests per build mode, 22 keyboard cases and 63 terminal replays. The process suite took 107.755 seconds, with 422 passes and two skips. The desktop build and benchmarks passed.

**Debian at `bae52e8`.** The first process run had 422 passes, one skip and one guided-tour failure. The [test](../tests/first_run_test.py) accepted `work untouched` while waiting for `untouched`. At `5adf47e`, the driver waits for the exact restored row and checks that the modified marker is gone.

Forcing a resize before undo reproduced the stale frame three times on Mac. The revised test passed 20 repeats and all 11 first-run checks. On the unchanged Debian binary (digest prefix `f855f480`), three failures showed the correct text one frame later. The new driver passed 12 trials including nine forced resizes, then eight more retries.

The full Debian rerun used the same binary with only the `5adf47e` test update. The process suite took 264.778 seconds, with 423 passes and one skip. All 436 sanitizer tests passed. The package checksum matched and the installed self-check passed. The build and installed terminal each passed 63 replays.

### Reading text and selections from Lua

At `66f926e`, `ctx.buffers.text` uses zero-based line numbers, includes the starting line, excludes the ending line and preserves line endings. For example, `ctx.buffers.text(1, 3)` reads the second and third lines. `ctx.editor.selection()` reports inclusive endpoints in grapheme columns or JSON `null` when there is no selection.

The Mac development build combined `66f926e` with `8d53d5e`. Its 38 [Lua read workflows](../tests/parity/lua_reads.py) matched 181 styled screens, 68 live replies and 11 offline fixtures. Eight display differences remained at this revision. Two views contained a bare carriage return or Unicode separator, later covered by the [shared line index](#editing-the-last-visible-character). Six involved Visual Block highlighting.

Two pinned Rust tests and 19 sanitizer checks passed, including 80 edit, undo and redo sequences and a file with 65,536 carriage returns. All 74 regression groups passed, including 588 coordinate replies. The existing control-byte display and cursor exceptions remained separate checks.

The frozen Apple Silicon archive at `66f926e` passed 436 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 103.586 seconds, with 422 passes and two skips. The desktop build and benchmark passed. Under load, 100,000 redraws took 2,718 ms.

### Vim word edits and window-local columns

At `8d53d5e`, counted word edits respect indentation and Unicode word boundaries. Each window remembers its own column after `$` or End. Visual `o` and `O` are unbound by default. Set `vim_visual_swap = true` to enable `o` for swapping the cursor and anchor. Helix returns to Select mode after an Ex command.

Initially 23 of 33 [Vim workflows](../tests/parity/vim_objects.py) differed. All 47 expanded workflows then matched on 316 styled screens and 94 saves, including undo. The rerun matched 441 scrolling screens and 22 saves, 436 Helix views and 254 long-line screens with 26 saves. Seven viewport and nine wheel corrections were checked separately.

After the new test fixtures were corrected to use Unicode scalars, 65 sanitizer checks and 41 process tests passed.

### Lua return values and plugin test memory

At `c575c49`, Lua helpers preserve the number of returned values. The [Mac development comparison](../tests/parity/lua_values.py) went from 12 matches in 17 cases to all 19 expanded cases, checking offline replies, stored values and styled screens. All 406 [plugin author checks](../tests/parity/plugin_author.py) matched, including 24 cases comparing `check`, `test` and `try`.

Each test can yield up to 63 fixtures and use its 64th resume to return. The [limit check](../tests/catalog_test.py) ran two tests with 63 fixtures each and verified that a 64th fixture in one test was rejected. K1 now releases editor scratch storage between fixture runs.

Three runs of each development build on the same Mac measured peak resident memory for 126 small fixtures through `plugin test`. The median fell from 17,694,720 bytes to 7,421,952 bytes. The focused run also passed 51 comparison groups, 28 sanitizer checks and 78 process tests with two skips.

The frozen Apple Silicon archive at `c575c49` passed 427 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 101.798 seconds, with 422 passes and two skips. Desktop signing and benchmarks passed.

The Debian x86-64 guest at `c575c49` (binary digest prefix `a736a4db`) passed 426 tests per configuration and 22 keyboard cases. The process suite took 276.366 seconds, with 423 passes and one skip. The archive checksum and installed self-check passed. Both the build and installed terminal passed all 63 replays.

### Inlay hints and files without a syntax provider

At `608b9b9`, the bundled plugin displays type hints at line ends. To show parameter names, set `parameter_hints = true` under `[plugin_config.inlay_hints]`. Hints stay out of saved text. Rendering a hint never executes a command or applies an edit contained in its metadata.

The Mac development build matched 55 screens, 31 callbacks and 40 language-server requests across 35 [local fixture cases](../tests/parity/inlay_hints.py), including 512 hints and outdated replies. A separate timed case checked the 30-second deadline and matched one additional screen, callback and request.

With [Apple clangd 21.0.0](../tests/parity/clang_inlay.py), both default asynchronous mode and `--sync` matched all 13 screens and four saves each. The test changed a call from two arguments to one and checked formatting and undo. The focused run passed 36 sanitizer checks, 113 process tests and 32 cleanup cycles.

**Files without a syntax provider.** At `ed33c26`, files keep their language services but display plain text by default. Set `k1_lexical_highlighting = true` for K1’s extra keyword and string colors. The first 40 C, header and C++ screens differed from Rust. The integrated development build matched all 388 [syntax screens](../tests/parity/syntax_views.py), including 140 new cases. The checks also covered trusted grammars.

The frozen Apple Silicon archive at `608b9b9` passed 427 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 105.996 seconds, with 420 passes and two skips. Desktop signature verification and benchmarks passed.

The Debian x86-64 guest at `608b9b9` (binary digest prefix `431e8e33`) passed 426 tests per runtime configuration and 22 keyboard cases. The process suite took 282.492 seconds, with 421 passes and one skip. Package checksum verification, the installed self-check and all 63 replays before and after installation passed.

### Lua decorations and inline Markdown

At `007eff4`, plugins can anchor decorations at a column, at the end of a line or against the right edge. The Apple Silicon development comparison moved from 15 to all 71 matching [mark replies](../tests/parity/lua_mark_args.py), including 55 rejections. The first 155 [decoration screens](../tests/parity/lua_decorations.py) improved from 47 matches to 148. The expanded run matched all 173 across 38 workflows, plus 103 gutter screens.

The [inline Markdown check](../tests/parity/markdown_inline.py) improved from zero matches to 42 across six themes. The broader sweep went from 108 to all 134 bundled themes, covering 268 active and inactive views. This comparison covers bold, italics, links and inline code. [Language-server inlay hints](#inlay-hints-and-files-without-a-syntax-provider) have their own comparison.

All 44 final comparison groups passed, including 87 window-bar screens, 248 syntax screens, 42 diagnostic screens, 17 Markdown block screens and 255 Lua theme replies. The [lifetime check](../tests/plugin-gutter.k1) replaced decorations 48 times. The 42 focused sanitizer checks and 98 process tests ran before the final theme styling cleanup.

The frozen Apple Silicon archive at `007eff4` passed 425 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 108.721 seconds, with 418 passes and two skips. Desktop signing and benchmarks passed.

### Gutter signs and jumps to the top of a wrapped file

At `7c0bcfa`, K1 resolves signs by line and priority. When a plugin gives two signs equal priority in the same namespace, the first wins. The [Mac comparison](../tests/parity/lua_gutter.py) improved from 26 to 91 and then all 93 original grids. Ten more screens with two plugins also matched, bringing the total to 103 across 26 cases. The [lifetime test](../tests/plugin-gutter.k1) replaced 400 indexed positions across two buffers 48 times.

The editor keeps the destination visible after `gg` and preserves the grapheme column for a custom `MoveToTop` binding. The four new [jump cases](../tests/parity/scrolling.py) improved from 14 of 18 matching frames and six of eight saves to all 18 frames and eight saves. One mapped `Ctrl-X` to jump from column 43 on a wrapped line.

The integrated run matched 441 scrolling screens and 22 saves, 42 diagnostic screens, and 58 Git hunk screens with their index checks and two saves. Long-line tests matched 254 screens and 26 saves, with seven Vim and nine Helix corrections checked separately. Forty-seven sanitizer checks and 78 process tests passed.

At `7c0bcfa`, Debian x86-64 under QEMU passed 422 tests per runtime configuration and 22 keyboard cases. The process suite took 283.727 seconds, with 419 passes and one skip. The package checksum and self-check passed. The build and the installed terminal each passed all 63 replays.

### Reviewing a generated Git commit message

At `c1a234a`, press `c` in the bundled Git dashboard. **Write message** opens a local draft. **Generate message** sends the branch name, staged diff and up to 20 recent commit messages to the configured Codex provider by default. Review the staged diff for secrets first. Set `history_count = 0` under `[plugin_config.git.commit_generation]` to omit history.

The provider uses a separate read-only thread with tools disabled. Review the returned draft, then use `:w` to commit or `:q` to cancel. The [comparison](../tests/parity/git_generation.py) used disposable local repositories and a simulated provider. Live accounts and third-party plugin access remained outside this trial. The [later Lua comparison](#generating-commit-messages-from-an-enabled-lua-plugin) included a separate plugin.

The first K1 attempt returned an error and a blank draft. A later run matched 95 of 96 screens. Both editors shared the Git plugin’s color state between staged and unstaged changes. Twelve trials controlling the order of the two replies matched.

The final Apple Silicon development run matched 102 styled screens, 162 provider records and three local commit IDs in 23 cases. A separate 45-second timeout trial matched four screens and nine records. The driver fixed Git timestamps, ignored connection-local request IDs and verified each reported client version against its own executable.

The rerun matched 119 manual commit screens and 273 Agent tool replies with 18 final screens. Startup policy, model and lifecycle checks passed, along with 45 sanitizer checks and 67 process tests. The [ownership checks](../tests/agent-commit.k1) exercised 32 concurrent draft cycles and interruption during a plugin reload.

**Snapshot test correction.** On the first Mac archive run at `c1a234a`, 421 of 422 checks passed. The privacy test mistook the word `draft` in the working directory for leaked buffer text. The same executable passed all 422 checks in the primary checkout. At `4ec2ffd`, only the [test](../tests/plugin-state.k1) changed. It checks the directory separately and looks for distinct text from each buffer.

The fresh Apple Silicon archive passed all 422 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 105.471 seconds, with 418 passes and two skips. Desktop signing and benchmarks passed. At `c1a234a`, the Windows x64 executables passed static checks and Wine 8 smoke tests covering private state, files, self-check, plugins, console input, Lua file operations, session startup and shutdown, desktop input, undo and an inspected tree capture.

### Returning Lua prompt replies to the plugin that opened them

At `2d82cf3`, submitting or cancelling a composer sends the reply to the original Lua worker. A second listener did not receive the draft. In the [history check](../tests/parity/lua_composer.py), clearing the reserved picker ID `802` preserved the previous query for `301`. Numeric pickers and composers also matched Rust Red’s rejection behavior outside a live editor.

None of 18 initial workflows matched completely. After the opening, rendering and ownership fixes, 19 matched. Three of six added ID cases then exposed routing differences. The final Mac development build matched all 25 workflows, 109 styled screens, 26 replies and 25 history checks. The [worker test](../tests/plugin-dialog.k1) repeated replacement 32 times.

All 50 paired groups passed, including 219 picker screens with 4,454 callbacks, 163 dialog screens with 40 replies, 88 Agent draft screens and 77 Follow screens. The build check, self-check, 48 focused sanitizer checks and 90 process tests passed.

At `2d82cf3`, the frozen Apple Silicon archive passed 417 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 107.622 seconds, with 418 passes and two skips. Desktop signature verification and the 100,000-event benchmark passed.

### Checking the full source before truncating Agent context

At `3e79ea7`, a local Lua plugin can read filtered context with `ctx.agent.context()`. K1 checks the entire selected source for a NUL byte before applying the 40,000-scalar limit. A NUL beyond the limit still causes omission. In a block selection, only the selected columns count. For omitted content, local plugins retain the filename they can already see. The [provider payload](../services/agent-context.k1) uses a null file label.

The [local comparison](../tests/parity/lua_context.py) started no provider. All 34 Lua replies and 33 of 34 styled screens matched. Rust hid the NUL byte where K1 showed a dot. The [later marker check](#seeing-which-control-byte-an-edit-will-change) verified this row separately. The replies also included two diagnostics that began on lines 5 and 29 but extended into the excerpt on lines 30–110. The run matched 42 diagnostic screens and 12 event histories and passed 84 sanitizer checks and 59 process tests.

**Platform checks at `3e79ea7`.** The Apple Silicon archive passed 416 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 117.087 seconds, with 418 passes and two skips. Desktop signature verification and benchmarks passed.

The GTK app passed under Xvfb before and after package extraction. The screenshot was inspected, the checksum matched and both executables were identical (digest prefix `d7971ac9`). The Windows x64 console and desktop builds passed under Wine 8, including file, Lua, console, session owner, desktop input and capture checks.

**Debian at `3e79ea7`.** The ordinary and optimized builds each passed 415 tests and all 63 terminal replays passed. The first process run had 418 passes, one skip and one timeout on quit after a tree drag. The unchanged guest binary (digest prefix `e677c6d0fe6b`) passed 20 isolated retries. Queuing a resize reproduced the timeout in Visual mode on both Mac and Debian.

At `828e782`, only the [test](../tests/workspace_test.py) changed. It waits for Normal mode before sending `:qa!`. All 20 forced retries passed on each platform, along with 20 additional ordinary retries in the guest.

The full Debian rerun on the unchanged `3e79ea7` binary recorded 419 process passes and one skip in 269.146 seconds. All 415 sanitized tests passed. The package checksum matched, the installed self-check passed and the build and installed terminal each passed 63 replays.

### Keeping the edit target visible on long wrapped lines

At `817d914`, the [long-line comparison](../tests/parity/long_lines.py) expanded from 35 matching screens out of 152 and six of eight saves to 40 cases with 254 identical screens and 26 matching saves. Sixteen additional frames checked deliberate display corrections separately.

- **Seven Vim frames.** After `2G$` on a 36,000-column line, Rust Red could show an earlier row while `x` deleted the final `Z`. K1 showed the target. The driver approached the same byte from below in Rust with `G0kgkg$` and compared the full revealed grid, including the state after undo.
- **Nine Helix frames.** The [wheel correction](#where-helix-edits-after-wheel-scrolling) kept the displayed selection consistent with replacement and insertion at byte offset 92.

The 79 development groups passed, including 423 Vim scrolling screens, 436 Helix screens, 109 drag screens and 119 Git commit screens. The long-line rerun preceded the later diagnostic end-line change.

### Plugin author commands and API examples

The first literal comparison matched 61 of 82 commands. Ten differences came from examples and usage text naming the installed executable. The [driver](../tests/parity/plugin_author.py) now accounts for that name and temporary paths, then compares standard output, standard error, exit status and generated files. Project files must match byte for byte.

The expanded suite went from 77 of 110 matches to 91 at `385a08e`, then 117 of 121. At `d2fd367`, all 124 author commands matched. A separate sweep matched all 258 API symbol and event descriptions. Thirty-five sanitizer checks passed. The process run had 38 passes and one skip.

In a separate Agent rerun, all 52 replies and three of four final screens matched. The plugin command case repeatedly differed on the elapsed-time label (`Worked for 1s` and `Worked for <1s`).

### Timing 17 Agent plugin calls

At `f564f53`, the editor immediately resumes partial provider writes and checks workers while their pipes are active. It waits 1 ms between polls during provider activity or tool startup. The [local fixture](../tests/parity/agent_tools.py) measured from receipt of `turn/start` to sending `turn/completed`. The `--timings` option excludes startup and rendering.

| Optimized build | Median for 17 calls, five interleaved runs per build |
| --- | ---: |
| K1 development build equivalent to `d2fd367` | 1,685.1 ms |
| Rust Red `705bf1bd` | 215.7 ms |
| K1 `f564f53` | 160.0 ms |

An intermediate build measured 139.1 ms and matched all 273 replies and 18 final screens. Five of 57 conversation tests still timed out because very fast turns lost their elapsed-time labels. The final build passed 20 retries, 46 sanitizer checks and 57 process tests. All 273 replies and 18 final screens matched again, including the durations shown to the user.

At `f564f53`, Debian x86-64 under QEMU passed 412 runtime tests per build mode and 22 keyboard cases. The process suite took 272.906 seconds, with 419 passes and one skip. Package checks and export digest verification (prefix `3c22292d`) passed. The build and installed terminal each passed all 63 replays.

### Lua event recorders and command arguments

At `f281c6d`, the [event recorder comparison](../tests/parity/lua_records.py) improved from five matching screens out of 22 to all 22. It checked the messages shown for cursor movement, mode changes and searches. For eight offline rejections, both editors returned the same JSON, standard error and exit code. The run passed 20 comparison groups, 33 sanitizer checks and 36 process tests.

At `385a08e`, K1 validates Lua command arguments before dispatch from the editor, test fixtures or the Agent. The [live comparison](../tests/parity/lua_arguments.py) improved from 13 of 25 matching screens to all 25. It checked duplicate, missing and mistyped arguments and the next valid command after rejection.

All 36 comparison groups and 41 sanitizer checks passed at `385a08e`. Of 54 process tests, 53 passed and one was skipped. The Windows x64 build passed under Wine 8, including file, Lua, private console, authenticated session and desktop capture checks. Both milestones repeated the 13 bundled scenarios and 39 plugin tests in each editor.

### Lua picker selections, previews and callbacks

In the initial 28 cases, 72 of 96 screens and four callback histories matched. At `f43ae11`, the [expanded comparison](../tests/parity/lua_picker.py) matched all 201 styled screens and 143 callbacks across 56 cases. One picker selected row 601 from 610 items. Other cases checked icons, clipped and filtered paths, supplied previews, marks and delivery of numeric events to the plugin that opened the picker.

The focused run passed 22 sanitizer checks, including 32 [preview replacements](../tests/plugin-dialog.k1). Of 48 process tests, 47 passed and one was skipped. All 74 regression groups matched, including Buffers, project search, symbols, Git commits, dialogs, themes and configuration screens.

The frozen Apple Silicon archive passed 411 runtime tests per mode, 22 keyboard cases and 63 terminal replays. Of 420 process tests, 418 passed and two were skipped. Desktop signing and benchmarks passed. GTK passed under Xvfb and the extracted executable matched the tested binary (digest prefix `ab9340e7`). The Windows x64 cross-build passed executable checks. Wine 8 covered console, Lua file operations, session ownership, desktop input, tree, undo and capture.

**Rapid input.** Earlier trials delivered 130 of 192 notifications and 135 of 512. An intermediate build delivered 4,066 of 4,096. At `205d3ef`, K1 shares the common prefixes of queued queries. One long write blocked in the test driver, so it now drains terminal output while sending the remaining input. Three consecutive runs each matched ten screens and 4,308 callbacks.

The expanded 60 workflows matched all 211 screens and 4,451 callbacks. The 47 regression groups included 304 project search screens, 235 symbol screens and 163 dialog screens. All 41 sanitizer checks passed. Of 54 process tests, 52 passed and two were skipped.

At `205d3ef`, Debian x86-64 under QEMU passed 410 tests per runtime configuration and 22 keyboard cases. The process suite took 273.634 seconds, with 419 passes and one skip. The package checksum and exported binary digest (prefix `d6fc27e3`) matched. The build and installed terminal each passed all 63 replays.

**Large menus.** The original Lua encoder opened 10,000 rows but exhausted its instruction budget at 20,000 and 52,000. At `56ea234`, [K1 encodes plain requests](../services/lua-frame.k1) through Lua’s raw API without extra C code or a higher instruction limit. Lua still handles floating-point formatting and malformed or unsupported values.

The three additional cases checked which ID reached the plugin. The initial selection returned `52000` from 52,000 rows. Filtering 21,000 choices returned `20555`. Replacing the list returned `21000`. All 63 cases matched 219 screens and 4,454 callbacks.

The paired rerun passed 90 groups including 75 JSON checks. On Mac, 44 focused sanitizer checks passed, including 32 [JSON fallback cycles](../tests/plugin-json.k1). Of 52 process tests, 50 passed and two were skipped.

The full Apple Silicon archive at `56ea234` passed 412 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 143.95 seconds, with 418 passes and two skips. Desktop signature verification and benchmarks passed.

### Writing and amending a Git commit

At `870b01f`, press `c` in the Git dashboard to open the commit menu. The [local comparison](../tests/parity/git_commit.py) used 19 disposable repositories without remotes. It exercised Unicode messages, an unsaved buffer, unstaged changes, undo and an amend that kept the original message. It did not generate commit messages.

The initial 80 matches in 117 screens rose to 109. The expanded run matched all 119 styled screens and checked the index and working files after every step. Seven commits and two amends matched on tree, parent, subject, body and staged bytes. The driver waited for the dashboard and staged marker before sampling. It checked the final tree afterward because `git write-tree` can trigger another refresh.

Fifty comparison groups passed, including 208 dashboard screens, 58 hunk screens, 379 buffer screens, 255 Lua theme replies, 21 theme screens, 64 overlay screens and 163 dialog screens. Seven sanitizer checks passed.

**Long labels.** The first process run passed 27 of 28 tests. Both editors clipped the right edge of a long path but could still filter on its hidden filename. After the [test](../tests/plugin_test.py) checked both the clipping and the selected result, all 28 passed with the same binary.

**Frozen Apple Silicon archive at `870b01f`.** The ordinary and optimized builds each passed 409 runtime tests. All 22 keyboard cases and 63 terminal replays passed. In the process suite, 417 passed, two were skipped and another picker test expected a filename beyond the clipped edge of the temporary path.

At `d41c612`, only the test changed to size its window for the full path. The unchanged `870b01f` executable (digest prefix `a1575d17`) passed 16 isolated retries, then 418 process tests with two skips in 140.076 seconds. All 409 sanitizer tests, desktop signature verification and benchmarks passed.

### Highlighting changed words

At `0f2a0df`, press `H` in a range diff to toggle Smart Words. The renderer compares words in aligned lines and falls back to line colors for [oversized comparisons](../tests/workspace-words.k1). The first 150 screens improved from 35 matches to 142, then all 150 after a tab fix. Five more cases exposed a tab wrapping error.

The final [range suite](../tests/parity/git_range.py) matched 527 styled screens in 67 repositories. This includes 200 screens in 20 Smart Words cases. Each step checked index and working files, and every case checked `HEAD`. All 1,944 Unicode 17 word-boundary examples and 25 sanitizer checks passed. Fifteen regression groups included the dashboard, hunks, edit history and Agent writes.

**Process retry.** The initial run passed 62 of 63 tests. One test sent undo before Helix left Insert mode. The old check passed 24 isolated repeats. At `5ca750e`, the [driver](../tests/plugin_git_test.py) waits for Insert, then Normal, then a clean buffer after undo. The same development binary passed 32 repeats and all 63 process tests.

**Frozen Apple Silicon archive.** At `0f2a0df`, 409 tests passed per runtime configuration, along with 22 keyboard cases and 63 terminal replays. Of 420 process tests, 418 passed and two were skipped. Desktop signing and benchmarks passed. The Windows x64 build passed under Wine 8, including private state, console, Lua files, session ownership, desktop input, undo, tree and capture.

**Debian x86-64 under QEMU.** At `0f2a0df`, each build passed 408 runtime tests and all 22 keyboard cases passed. The process suite took 272.279 seconds, with 419 passes and one skip. The export digest (prefix `1461e343`), package checksum and self-checks passed. Both the build and the installed terminal passed all 63 replays.

### Reviewing both sides of a Git change

At `27512e9`, run `:GitDiff HEAD`, `:GitDiff staged` or `:GitDiff working`. Press `Tab` to focus the patch, use `h` and `l` to choose a side, then `p` to preview that revision. Mouse selection and keyboard navigation now open the same original line even when rows wrap.

The [local range comparison](../tests/parity/git_range.py) improved from 18 to 215 matches on the first 216 screens. The remaining mismatch was a repeated newline marker. The expanded run initially passed 40 of 47 cases. Pointer and wrapping cases exposed a preview opening on the wrong side. The final Mac development build matched all 327 styled screens in 47 cases, including `old()` and `fresh()` in their respective previews. The driver verified the index and working files after each step and checked that all 47 repositories kept their original `HEAD`.

Eight sanitizer checks, including 48 [model replacements](../tests/workspace-pairs.k1), and 16 regression groups passed. The rerun included 208 dashboard screens and 205 index comparisons, 58 hunk screens and 58 indexes, and 122 history screens plus the two separately checked preview corrections. Seventeen pinned Rust tests passed.

### Refreshing a read-only Lua preview

At `b8134da`, a Lua plugin can open a read-only split and keep focus on either the source or the preview. Refreshing the preview reuses its document. Two workers can use the same preview key independently. Closing the last view returns to the previous workspace.

The first [preview comparison](../tests/parity/lua_buffers.py) matched seven of 21 cases. One screen still differed after expansion. The final Apple Silicon development run matched all 183 styled screens, 83 Lua replies and two source saves across 36 preview cases. The [lifetime checks](../tests/plugin-previews.k1) exercised 48 replacements without retaining earlier text.

The focused run passed 82 sanitizer checks and 90 process tests. All 57 paired regression groups passed, including directory buffers, scrolling, Helix and Lua state.

The Apple Silicon archive at `b8134da` passed 403 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 420 process tests, 418 passed and two were skipped. Desktop signing and benchmarks passed. The Windows x64 build passed under Wine 8, including desktop capture.

Debian x86-64 under QEMU passed 402 tests per runtime configuration, 22 keyboard cases and 419 of 420 process tests with one skip. Package verification and the installed self-check passed. Both the build and the installed terminal passed all 63 replays.

### Submitting and cancelling Lua scratch buffers

At `1cf7888`, a scratch buffer routes its local commands to the plugin instance that opened it. With submit and cancel callbacks configured, `:w` sends the draft to the plugin and `:q` cancels. The [comparison](../tests/parity/lua_buffers.py) exercised six submit and four cancel spellings across 20 workflows. It matched 46 Lua replies and 91 styled screens.

**One cursor correction.** On returning to line 2, column 3, Rust Red placed the block over the `s` in `second`. K1 placed it on the `c` that `x` actually deleted. Both editors saved `seond` and restored `second` on undo. This display difference was checked separately, following the [Rust #535 decision](https://github.com/codersauce/red/issues/535).

The new Git syntax cases improved from zero to 77 matches. The final [syntax suite](../tests/parity/syntax_views.py) included those cases in 248 matching screens. Across 29 comparison groups, the rerun also matched 102 Lua state screens and 126 navigation screens. The focused run passed 70 sanitizer checks, 99 process tests, 32 [ownership cycles](../tests/plugin-buffers.k1) and a [clean restart](../tests/session_test.py) with a plugin draft. The [read-only preview comparison](#refreshing-a-read-only-lua-preview) followed separately.

The Apple Silicon archive at `1cf7888` passed 401 tests per runtime configuration, 22 keyboard protocol cases and 63 terminal replays. Of 420 process tests, 418 passed and two were skipped. Desktop signature verification and benchmarks passed.

## 21 December 2026

### Shared confirmation dialogs

The language tools branch after `0cb8ad2` uses a common layout for setup, package approvals, Agent decisions, Copilot sign-in, disk review, plugin confirmations and inline history. The footer draws each shortcut separately from its label and uses the same cells for clicks. Clicking an unbound trust, save or execution choice selects it. Enter still confirms the decision.

- On Apple Silicon macOS, the K1 setup screens matched Rust Red `9b987adf` at 72 and 36 columns. In temporary profiles, Esc left the server unconfigured, Tab opened more options and Enter enabled the installed K1 server. Clicking the actions after resizing produced the same results. Hover and go-to-definition worked in both editors.
- `tests/parity/agent_native.py` matched all 53 screens, including 35 styled dialogs, and all 49 replies. `tests/parity/conversation.py` matched all 55 screens. The disk review and offline Copilot comparisons passed.
- During integration, `make verify` passed 309 runtime tests in both configurations, 63 terminal replays and 409 process tests. After adjusting selected colors and preserving final blank lines, all 309 sanitized tests and 32 package and language tool tests passed. The benchmark took 3,110 ms for 100,000 moves and redraws with a 68,784-byte scratch peak and 3,641 retained frame bytes.

### Language pack installation, tools and profiles

The language tools branch starting at `a90ce0f` initially added interactive approval of exact grammar bytes and optional tool setup in `851e1c9`, profiles in `092cba4`, companion server routing in `082ce7f` and review checks in `9a6ef52`. These features track the concurrent Rust Red language tools branch based on `705bf1bd`. They extend the shipped Red 0.16.3 interface. The [integration decision](port-plan.md#december-22-update) keeps new and changed grammars disabled until explicit approval, including in an interactive terminal.

- On Apple Silicon, a clean profile found K1 outside the search path, selected it, checked the upstream release and installed the official distribution. The downloaded server compiled a test file with zero errors. Hover and go-to-definition worked after excluding AppleDouble files from the extracted bundle. CSS and JSON shared one managed Prettier 3.10.3 installation.
- Both development editors reported the same states when selecting and forgetting K1 and disabling and restoring Rust. The host tested a managed Glancer 0.5.3 download and LSP initialization. A fake rustup installation covered project-specific `rust-src` repair without changing the developer's toolchains. A [two-server test](../tests/companion_servers_test.py) exercised ordered hover, fallback navigation, independent diagnostics, code actions and undo.
- During integration, `make verify` passed both configurations of 308 runtime tests, all 63 terminal replays and 404 process tests. The final focused run included the additional optional-companion case. All 29 tool, companion and package tests passed. All 308 sanitized runtime tests passed. In `make bench`, 100,000 moves and redraws took 2,888 ms with peak scratch usage of 68,784 bytes and 3,641 retained frame bytes.
- Linux, Intel Macs, Windows and other real toolchains still need integration tests. Unsupported tools show setup instructions. Downloading and checking upstream versions requires Python 3.9+ on the machine running the editor. Forced termination of a worker may leave a staging directory, and external rustup changes cannot be rolled back.

**Server setup after `8600e38`.** In a temporary Apple Silicon profile with the K1 0.2.0 pack, `:LspSetup` identified the external `k1lsp` v2026.12.02 by digest. One Enter activated it and returned to the file. `K` showed the function signature and `gd` jumped to its declaration. The focused run passed 50 package, tool, companion and language tests, including the footer click, Tab for advanced options, Escape, changed executables and download review. All 308 sanitized runtime tests passed. During integration the benchmark completed 100,000 moves and redraws in 2,268 ms.

**Scope change.** Standalone Husk and legacy Husk plugins are outside the remaining parity work. At `560a4bc`, the [inventory](../tests/parity/README.md) separated 482 dedicated entries from the 6,172 editor entries. The earlier evidence stays in the catalog without counting toward acceptance.

### Waiting for approval choices to appear

At `9716c21`, approval input could become active while a resize hid the choices or terminal output was blocked. In the Mac run, 413 process tests passed, two were skipped and one failed. A local fixture reproduced the problem again after 20 isolated passes. One trace showed a 421 ms terminal write followed by queued input.

At `c7ff8db`, the [approval delay](architecture.md#memory-ownership) starts after the frontend presents a frame with the choices. Acceptance requires 350 ms and then an input check with no keys waiting. Hiding the choices or detaching resets the selection and timer. Escape can still cancel immediately.

The three focused checks passed 24 rounds each. Reattachment passed four times. Eight of 65 process tests had failed while clients blocked output. After the clients resumed reading frames normally, all 15 affected tests passed twice. A separate [blocked-output test](../tests/conversation_test.py) still verifies that queued input cannot grant workspace trust.

Five paired groups passed, including 53 approval screens with 35 styled dialogs and 49 replies. The write checks matched 58 screens, 103 replies and 15 sets of file bytes and permissions. The Windows x64 build completed.

**Platform follow-up at `c7ff8db`.** A fresh Apple Silicon archive passed 399 tests in each runtime configuration, 22 keyboard cases and 63 terminal replays. Of 419 process tests, 417 passed and two were skipped. Desktop signing and benchmarks passed. Under Xvfb on Debian, the GTK 3 smoke and package checks passed. The extracted binary matched the tested build (digest prefix `f10bccbb`).

The Windows build passed file, Lua, private console, worker, session owner and desktop input checks under Wine 8, including undo and an inspected tree capture. Debian x86-64 under QEMU passed 398 tests per runtime configuration, 22 keyboard cases and 418 of 419 process tests with one skip. The checksum and installed self-check passed. Both the build and installed terminal passed all 63 replays.

### Restoring Lua panels after their rows arrive

At `9716c21`, a restored panel can wait for its selected row to appear. The layout keeps hidden panels in order and can reopen a closed tree. Transcript positions use selectable graphemes, including Unicode text and Markdown headings. The [panel comparison](../tests/parity/lua_panels.py) excluded unsent composer drafts.

The initial run matched one of 20 workflows. The focused Mac development build matched all 37 expanded workflows, 95 panel records and 224 styled screens. Two [lifetime tests](../tests/plugin-panels.k1) ran 48 cycles each, covering delayed rows, focus and replacement.

Two of 111 process tests initially expected no cursor in a focused text panel. Adding the [sample panel](../tests/panel.lua) to the paired comparison also exposed heading and title styling differences. The corrected tests wait for the first selectable character. Three affected tests passed seven times each on the preceding development build. The final focused build passed 40 sanitizer checks and 124 process tests.

All 27 comparison groups passed, including 101 tree screens, 100 tree events and 16 dock checks. The Agent runs matched 88 draft, 55 conversation, 54 session, 63 activity, 176 tool and 77 Follow screens. The Lua state comparison matched 102 screens.

### Capturing the editor state from Lua

At `b91a2c3`, `ctx.editor.state()` reports file and window metadata, including cursor positions and the top row of a hidden viewport. The [live comparison](../tests/parity/lua_state.py) improved from 16 mismatches to 16 matching snapshots and 16 matching styled screens. It covered unsaved text, unnamed buffers, splits and the project tree. The checks validated each capture time against the corresponding editor’s clock. The focused run passed 33 sanitizer checks and 72 process tests.

**Restoring a live layout.** At `be85cab`, `ctx.editor.restore()` preserves open drafts and their undo history. It skips missing files and cannot reconstruct a closed draft from disk. Multiple links to the same open file share one buffer. K1 refuses to open an unseen file outside the workspace and rejects a late restore after further input.

All 30 added restore cases failed at `b91a2c3`. During development, 17 mismatched window IDs in restore events were corrected. The final 37 groups matched 104 Lua snapshots, replies and events, 102 styled screens and eight saves. These counts include the 16 original captures.

The rerun matched 126 navigation screens, 39 history checks, five list replies, 12 movement histories and 87 window-bar screens. Forty-seven sanitizer checks and 91 process tests passed, with two skips. The [ownership test](../tests/plugin-state.k1) repeated 48 restores. Two [guard checks](../tests/plugin_test.py) passed five times each.

The Apple Silicon archive at `be85cab` passed 396 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 416 process tests, 414 passed and two were skipped. Desktop signature verification and benchmarks passed. The Windows x64 console and desktop passed under Wine 8, including private state, console input and save, workers, Lua file operations, session ownership, editing, undo and tree capture.

**Debian retry at `be85cab`.** The ordinary and optimized builds each passed 395 runtime tests. All 22 keyboard cases and 63 terminal replays passed. The process suite recorded 414 passes, one skip and one timeout while quitting after a theme change. Six of 16 repeats timed out. Normal mode was visible behind the picker even though it was still open.

At `78d4c36`, only the [session test](../tests/session_test.py) changed. It now waits for the document cursor before quitting. The same Debian binary (digest prefix `d98445b4`) passed 16 isolated retries, then 415 process tests with one skip in 262.663 seconds. All 395 sanitizer tests, package checks and 63 replays before and after installation passed. Mac passed 12 isolated retries.

### Theme previews and saved preferences

At `77ecdbf`, a theme must supply both `colors` and `tokenColors` after inheritance. At `3ccfdcb`, the theme picker and its preferences share the compact layout and error handling. Set `k1_theme_commands = true` to enable `:theme`, `:themes` and `:colorscheme`.

The frozen Apple Silicon development build at `3ccfdcb` passed two sets of comparisons.

| Comparison | Selected cases | All 134 bundled themes |
| --- | --- | --- |
| [Theme browser](../tests/parity/theme_picker.py) | 52 histories, 289 styled grids, 289 configuration states and 18 updates | 268 matching grids and configuration states |
| [Lua theme API](../tests/parity/lua_theme.py) | 255 replies, 21 styled grids and 15 settings and event checks | 3,618 replies, 134 grids and 134 settings and event checks |

**Mac archive retry.** At `3ccfdcb`, 410 process tests passed, two were skipped and two failed. The grammar fixture omitted `tokenColors` and an inspection test expected fixed spacing between aligned columns. At `95aee5d`, only the tests changed. Each passed four times on the unchanged binary (digest prefix `0d6a3fcf`). Reopening diagnostics also matched 13 paired screens in two cases.

The fresh Apple Silicon archive at `95aee5d` passed 393 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 414 process tests, 412 passed and two were skipped. Desktop signature verification and benchmarks passed. The Windows x64 terminal and desktop builds at `3ccfdcb` passed packaging and resource checks.

The same Windows builds at `3ccfdcb` passed under Wine 8. The console and desktop checks covered files and private state, plugin workers, Lua file operations, authenticated session ownership, input, undo and a capture of the project tree. Native Windows remains unverified.

### Lua navigation and diagnostic refresh

At `3ff61fa`, Lua plugins can open Find Files, switch buffers by name and request diagnostics, hover help or a definition. To enable the additional `:find` and `:FilePicker` commands, set `k1_file_picker_commands = true` at the top of the configuration.

Each document tracks [requested diagnostics](../services/lsp-pull.k1) separately from reports the server sends on its own. Edits and saves restart a 250 ms timer. Repeated requests can queue one refresh. K1 checks the server and document version before replacing the results.

The optimized Mac comparison used local fixtures. All 39 [navigation cases](../tests/parity/lua_navigation.py) matched across 126 grids, 39 data and history checks and five buffer-list replies. The 18 [language-server workflows](../tests/parity/lua_language.py) matched 56 styled screens and 51 records of the method, parameters and input step. Two saves checked the edit and undo. The focused run passed 59 sanitizer checks and 120 process tests.

The frozen Apple Silicon build at `3ff61fa` passed 392 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 145.401 seconds, with 410 passes and two skips. Desktop signing and benchmarks passed. The Windows x64 executables passed format checks and Wine smoke tests for the console, Lua, session owner and desktop capture.

On Debian x86-64 under QEMU, `3ff61fa` passed 391 tests per runtime configuration, 22 keyboard cases and 63 replays before and after installation. The package checksums matched. The process suite took 270.526 seconds, with 411 passes and one skip.

### Lua character counts and terminal cells

At `fbfc761`, Lua character indices count Unicode scalars. The editor cursor counts graphemes, and its display column accounts for tab stops and the width of joined emoji. The [width calculation](../document/display-width.k1) uses Unicode 16 data exported offline. Helix now paints the cursor and secondary selections across the cells of a joined emoji.

None of the first 215 new API calls matched. The expanded [comparison](../tests/parity/lua_coordinates.py) matched all 588 direct and callback replies and 35 styled screens. The focused runs covered 37 sanitizer checks, 48 process tests and 36 comparison groups before the last simplification of the width loop.

**Debian retry at `fbfc761`.** On Debian x86-64, the ordinary and optimized builds each passed 390 runtime tests. All 22 keyboard cases and 63 terminal replays passed. The first process run had 409 passes, one skip and one timeout at “Loading agent” before the conversation reset ran. The same test passed eight isolated retries.

The full retry used the original guest and unchanged binary (SHA-256 prefix `735bca41`). All 63 terminal replays passed again. The process suite took 307.521 seconds, with 410 passes and one skip. All 390 sanitizer checks, the package checksum, installed self-check and 63 installed replays passed.

### Switching buffers and reopening a split

At `389ed22`, press `Space b` in Vim or Helix, `Ctrl-J` in Vim, or run `:BufferPicker`. Recent visits come first. Unvisited files keep their argument order. Press `Ctrl-S` or `Ctrl-V` to open a saved file in a horizontal or vertical split at its remembered position. Set `k1_buffer_picker = true` for K1’s original shortcuts.

The initial run matched 40 of 113 screens and 15 of 24 histories. The expanded [Buffers comparison](../tests/parity/buffer_picker.py) matched all 379 styled screens, 69 histories and eight saves. It covered starting with 502 files, the 500-result limit and cursor positions in visible splits with UTF-8 text. After two startup races, the driver waited for Lua readiness while still sending burst keys together.

**Known failure.** Pressing `Ctrl-V` with no matches caused the bundled Lua worker to fail in both editors. Both isolated the failing worker. The [runtime checks](../tests/buffer-picker.k1) also verify that Agent exclusions follow stable buffer IDs as the visible order changes.

The focused run passed 78 sanitizer checks and 133 process tests. The 12 rapid Document Symbols cases repeated 13 K1 saves and four Rust saves.

**Mac development build.** After unifying shortcut dispatch and preallocating editor information, the optimized build for `389ed22` (digest prefix `fbc7387c`) passed all 72 comparison groups. These included 803 NeoTree screens, 436 Helix screens, 216 directory screens and 117 completion screens. An earlier run showed two caret color differences on ignored paths. Ten focused retries on the same code matched 60 screens. The cause remains unknown.

**Frozen Mac export.** The separate `389ed22` build (digest prefix `9716bacc`) passed 388 ordinary tests, 388 optimized tests and 63 terminal replays. The 410 process tests included 407 passes, two skips and one failure. Long labels hid filenames in a plugin picker. At `7055e9d`, [pickers without a preview](../tests/plugin_test.py) use the full list width, keep the filename visible and rank filename matches ahead of shared directory names. The focused run passed 29 sanitizer checks and 54 process tests.

The frozen Apple Silicon build at `7055e9d` passed 388 tests in each runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 163.748 seconds, with 409 passes and two skips. The desktop signature check passed. The benchmark took 3,050 ms for 100,000 movement and redraw events while a Linux guest was running.

**Debian at `389ed22`.** The ordinary and optimized builds each passed 387 runtime tests and all 63 terminal replays passed. Of 410 process tests, 405 passed, one was skipped and four failed. The long-filename case failed here too. Three Agent startup tests timed out or stayed on “Loading agent”. All three passed six isolated retries each on the original guest binary (SHA-256 prefix `c9dc5aa9`). The full run still had four failures.

**Windows at `389ed22`.** Wine 8 passed file, self-check, plugin worker, Lua file operation and authenticated session checks. Console and desktop input, undo and project tree capture also passed. Native Windows remains unverified.

### Reopening large sessions and preserving the last split

K1’s former 256-buffer limit prevented it from reopening a Rust session with 502 buffers and an unsaved edit in the last split. At `6e29536`, the encoded snapshot and the storage for K1 buffer records have separate 256 MiB limits.

The [Mac comparison](../tests/parity/large_session.py) started with a four-buffer control. At both 502 and 1,024 buffers, each editor resumed the other editor’s snapshot. Nine terminal frames matched at each size. The checks covered the active split and cursor, every buffer index and dirty flag, undo and redo, and the exact bytes of all files and original snapshots.

In a separate [260-file test](../tests/session_test.py), both `--session` and `--resume` restored the last file’s draft. An ordinary project reopen after deleting file 125 used saved disk contents and kept both windows. The last file moved from buffer index 259 to 258 and stayed in the right split.

### Vim jumps across tabs and wide characters

At `dfff585`, `G` and `gg` carry the grapheme column across lines containing tabs, emoji and combining marks. The seven added cases went from 29 of 56 matching screens to 56 of 56. Both editors produced the same bytes in 14 saves after replacement and undo.

The integrated Mac rerun passed 22 groups, including all 423 [scrolling screens](../tests/parity/scrolling.py), 109 drag screens and 66 drag saves. Eleven focused sanitizer checks passed. The session and scrolling comparisons used a development build that included other picker work in progress.

### Finding files by name or path

At `1a348ac`, use `Ctrl-P` in Vim or `Space f` in Helix. Add `:42` to a filename to jump to line 42. `Ctrl-E` shows hidden and ignored files, `F6` resets filters and `Ctrl-R` refreshes the list. Helix opens splits with `Ctrl-S` and `Ctrl-V`. To use those keys in Vim, set `vim_file_picker_splits = true`.

On Apple Silicon, optimized builds matched 377 [styled screens](../tests/parity/find_files.py) and 65 preference checks across 65 cases. The [checkout filter comparison](../tests/parity/file_picker_filters.py) matched nine screens and two preference files across six launches. In 12 [rapid Enter trials](../tests/parity/file_picker_race.py), both editors ended on the same file with the same screen and history. Rust needed a second Enter twice. K1 accepted the first Enter in all 12 trials.

**Large folders.** At 2,050, 50,003 and 100,003 files, the [large-project check](../tests/parity/file_picker_large.py) matched six screens per size, including a line jump, reopening and a refresh. The table shows one run at 100,003 files with a Debian guest active. Times are milliseconds to terminal output and include polling. They exclude physical display latency.

| Editor | First complete list | Query | Reopen | Refresh |
| --- | ---: | ---: | ---: | ---: |
| Rust Red `705bf1bd` | 206.8 | 103.2 | 103.5 | 205.0 |
| K1 | 361.4 | 22.0 | 27.0 | 376.9 |

In this sample K1 took longer to build and refresh the list and less time to query and reopen it. The focused run passed 20 sanitizer checks, the build check and self-check. Of 92 process tests, 91 passed and one was skipped. The Rust run passed 41 tests and skipped two manual benchmarks.

**Filtering during refresh.** At `1a348ac`, K1 could not filter the previous list during a refresh. At `a161e47`, the picker keeps the last complete index searchable until its replacement succeeds. The [refresh trial](../tests/parity/file_picker_refresh.py) added 100,001 filler files and a target. Both editors filtered the old list, closed on Escape, reopened during another refresh and jumped to line 3 of the new target. Four settled screens matched. A faster scan can finish before reopening.

Across 16 new rapid input trials, Rust needed a second Enter five times. K1 needed none. Both ended with the same query, selection and history. The focused run passed 48 sanitizer checks and 91 process tests with one skip. The Windows x64 console and desktop builds passed executable checks.

All 47 comparison groups passed at `a161e47`, including nine checkout filter screens and the following reruns.

| Workflow | Matching screens | Other checks that matched |
| --- | ---: | --- |
| Find Files | 377 | 65 preferences |
| Changed files | 346 | 341 Git index snapshots |
| Symbols | 235 | 147 messages and two saves |
| References | 171 | 75 messages |

The frozen Apple Silicon build at `a161e47` passed 383 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite recorded 407 passes and two skips. Desktop signature verification passed. Other workloads were active during the redraw and typing benchmarks.

The frozen Debian x86-64 export at `a161e47` (SHA-256 prefix `0f3c8a8d`) passed 382 tests per runtime configuration and 22 keyboard cases. The process suite took 311.162 seconds, with 408 passes and one skip. Package checksum verification passed, and both the build and the installed terminal passed all 63 replays.

At `a161e47`, the Windows x64 smoke test passed under Wine 8, including desktop undo and an inspected project tree capture.

### Keeping Document Symbols input out of the file

At `5261bb7`, Vim’s `Ctrl-T` and `:LspDocumentSymbols` reserve typed input for the picker while the language server is working. Pressing `Esc` discards the filter and cancels only that request. A late reply cannot reopen the picker.

The [held-response comparison](../tests/parity/symbol_input.py) reproduced [Rust Red #546](https://github.com/codersauce/red/issues/546) with both shortcuts. In Rust, typing `dd` before the response deleted a line. The saved copy shrank from 108 to 91 bytes, then undo restored all 108. K1 displayed `dd` as the filter when the response arrived. It left the file unchanged and sent no document change.

All 12 K1 workflows passed with 13 verified saves. The cancellation test allows Escape to arrive before the request starts. If it has started, the test checks the cancellation ID before releasing the late reply. Fourteen repeats passed.

All 25 paired groups passed, including 235 symbol screens with 147 protocol messages and 171 reference screens with 75 messages. Seven sanitizer checks, including 40 stale reply cycles, and 55 process tests passed.

**Apple Silicon at `5261bb7`.** The ordinary and optimized builds each passed 375 runtime tests. All 22 keyboard cases and 63 terminal replays passed. Of 409 process tests, 406 passed, two were skipped and one assumed the startup diagnostics picker was closed.

At `424d874`, the [theme test](../tests/theme_test.py) dismisses diagnostics before checking recovery. Six paired retries passed. The same terminal binary (SHA-256 prefix `d10ac5ae8f58`) then passed 407 process tests with two skips in 158.536 seconds. All 375 sanitizer tests, desktop signature verification and the benchmark passed. A Linux guest was running during the benchmark. The Windows x64 cross-build also passed at `5261bb7`.

**Debian x86-64 under QEMU.** The verified `424d874` export passed 374 tests per runtime configuration and 22 keyboard cases. The process suite took 296.473 seconds, with 408 passes and one skip. Package checksum verification and the installed self-check passed. The terminal passed 63 replays both before and after installation.

**Wine 8 at `5261bb7`.** The unchanged console and desktop executables passed the updated `424d874` smoke tests in Debian. The checks included private files, plugins, Lua file operations, authenticated session startup and shutdown, console writes, desktop input, undo and a capture showing the tree, Unicode draft and status line. Native Windows remains unverified.

### Following symbolic links in Find in Files

At `529b13f`, **following links is off by default**. Press `Alt-F` to toggle it in the picker, which remembers the choice. Any Lua plugin can request `follow = true` for a search. This can include files outside the workspace. K1 [rechecks the linked target](../services/search-links.k1) before previewing or opening a result.

The [content scanner](../tests/parity/workspace_content.py) now matched all 162 Rust cases, including the 12 external-link cases that differed at `928293e`. The picker matched 304 screens and nine saves. The Lua API matched 28 screens, 34 callbacks and 28 first-match events. Nine sanitizer checks passed. The process suite included 74 tests with two platform skips.

### Configuration warnings and TOML previews

At `f54d102`, opening `:config-diagnostics` cleared the warning in K1. A live comparison showed that Rust Red marks diagnostics as viewed while leaving the notice visible. At `60e60c5`, K1 follows that behavior. A malformed file that requires falling back to the entire default configuration opens the diagnostics picker automatically.

The [configuration comparison](../tests/parity/config_diagnostics.py) improved from 21 of 116 matching screens to all 116. All 171 syntax screens matched, including 42 TOML cases. The [bracket comparison](../tests/parity/bracket_themes.py) matched 268 active and inactive examples across 134 themes. The 64 related process tests and eight focused sanitizer checks ran before the final bracket fallback change.

### Typing into Find in Files

At `44ec59e`, use `Space g` in Vim or `:ProjectSearch` in either mode. In Helix, `Space g` opens changed files. A query sent together with the search shortcut now goes into the picker and leaves the document untouched.

The first [picker comparison](../tests/parity/project_search.py) matched two of 14 screens, both after dismissal. The expanded run matched all 286 styled screens and nine exact saves, including undo. It covered pointer controls, preview paging, badges, export and opening a split. The [keyboard help comparison](../tests/parity/shortcut_help.py) matched 116 screens for the active context and the read-only **All** catalog.

The broad run passed 87 of 90 groups. After adjusting the symbol queue, all 48 focused groups passed. Alongside the picker and help cases, these checks covered 235 symbol screens, 147 messages and two saves, 171 reference screens and 75 messages, and the content API cases below. The 25 sanitizer checks and 107 process tests ran before the queue adjustment.

The separate [Document Symbols check](#keeping-document-symbols-input-out-of-the-file) at `5261bb7` covers typing immediately after `Ctrl-T` while the server is still working.

At `201a8df`, the [rapid query check](../tests/parity/project_search.py) records searches still running at the original sample time and waits for the current query’s results before comparing the screen.

The Apple Silicon archive at `44ec59e` passed 373 runtime tests per configuration, 22 keyboard cases and 63 terminal replays. The process suite took 157.952 seconds, with 407 passes and two skips. Desktop signature verification passed. The benchmark recorded 100,000 moves and redraws in 2,134 ms. Both Windows x64 binaries passed resource and DLL checks.

**Wine 8 retry at `44ec59e`.** The guest initially failed to start. Once it started, the first console probe exited with status 1 and no output. At `424d874`, the [test driver](../tests/windows_smoke.py) retained more diagnostic output. The unchanged Windows executables passed all checks on retry, including desktop capture. The original exit remains unexplained.

### Find in Files backend

At `928293e`, a worker searches file contents and sends the first match before the full result. Both messages carry the same request ID. The earlier [workspace path index](#searching-workspace-paths-from-lua) ranks filenames. These checks covered the content scanner and Lua API. The [picker comparison](#typing-into-find-in-files) followed separately.

On Apple Silicon at `928293e`, the [scanner comparison](../tests/parity/workspace_content.py) matched **150 of 162 cases** against Rust Red’s search engine. All 12 differences involved symlinks outside the workspace. K1 kept the search inside the project until the [explicit link-following change](#following-symbolic-links-in-find-in-files).

| Test set | Matches |
| --- | ---: |
| Pinned Rust cases | 63 of 75, up from 24 |
| Additional queries | 76 of 76 |
| Limits | 11 of 11 |

The worker caps results at 500 matching lines, 256 spans per line and 2 MiB of serialized items. At `05254e0`, delivery to Lua also accounts for free memory while retaining the original count. In the dense fixture, both editors delivered 161 rows with previews and 240 without after the test driver released unused objects.

The [live Lua comparison](../tests/parity/content_requests.py) matched 24 styled screens, 28 replies and 25 first-match events. Eleven focused sanitizer checks and 44 plugin, workspace and session process tests passed.

| Revision and platform | Runtime tests per configuration | Process tests | Keyboard | Terminal replays |
| --- | ---: | --- | ---: | ---: |
| `928293e` Apple Silicon | 371 | 407 passed, 2 skipped in 133.800 s | 22 | 63 |
| `928293e` Debian x86-64 under QEMU | 370 | 408 passed, 1 skipped in 273.152 s | 22 | 63 |
| `9750c1f` Debian x86-64 under QEMU | 365 | 408 passed, 1 skipped in 258.859 s | 22 | 63 |

Both Linux runs verified the package checksum, passed the installed self-check and repeated all 63 replays after installation. The frozen Mac build passed strict signature checks. Its benchmark took 1,971 ms for 100,000 movement and redraw events while a QEMU guest was running.

### Filtering files for content searches

At `9750c1f`, content search and the project tree share directory traversal but apply different ignore rules. In the [regression test](../tests/path-search.k1), a root `.rgignore` and a nested `.ignore` disagreed. Content search returned `kept.txt` and the tree still listed `hidden.txt`. Across 32 iterations, including early stops, live arena counts returned to baseline. Fifteen live test groups passed.

### Scrolling a selection beyond a window

At `1a24b0e`, dragging across a divider keeps the selection in its original window. Holding the pointer outside the window scrolls the selection until release. A Visual selection started in Vim Normal mode can include the final newline. A selection started while typing preserves that newline.

The final focused Mac run compared settled frames because the two editors draw intermediate frames on different schedules.

| Comparison | Matching screens | Matching saves |
| --- | ---: | ---: |
| [Drag, release and reconnect](../tests/parity/mouse_scroll.py) | 109 | 66 |
| [Vim mouse selections](../tests/parity/mouse_selection.py) | 187 | 82 |
| [Selections during Insert](../tests/parity/mouse_insert.py) | 87 | 39 |

The focused run also passed 49 sanitizer checks and 90 process tests. The first broader run passed 35 of 36 groups. Wheel scrolling reset on an eight-line file. Limiting the reset to cases where the old top row disappeared fixed that regression. All 41 groups in the broader rerun passed before the final pointer-coordinate cleanup.

Independent Rust checks passed 26 filtered editing tests, 31 detached mouse-selection cases including helpers, and one wrapped-search movement case.

A frozen Apple Silicon archive at `1a24b0e` passed 365 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 138.448 seconds, with 407 passes and two platform skips. The desktop app passed signing checks and the benchmark completed 100,000 redraws in 2,064 ms.

At `3242917`, the [disconnect check](../tests/text-mouse.k1) began constructing the session owner with a live editor. Ten sanitizer checks and 27 session process tests passed without the earlier compiler warning.

### Selecting text with the mouse while typing

At `635f67b`, pressing Escape, yanking or deleting a mouse selection returns to Insert mode. Typing afterward starts a separate undo step. With `c`, the replacement and the change stay together. A drag past the end of the last nonempty line preserves its newline.

The [Insert-mode comparison](../tests/parity/mouse_insert.py) matched 87 styled screens and 39 exact saves, including saves after each undo. The original mouse suite again matched 147 screens and 66 saves. The focused run passed 46 sanitizer checks and 68 process tests.

### Opening a directory and selecting text by mouse

At `ffac9b4`, running `red-k1 .` in a terminal opens a read-only directory buffer. In Vim mode, press `Enter` or double-click a row to open it, `-` to go up and `R` to refresh. A single directory passed to the desktop app sets the workspace root. The original K1 sidebar behavior remains available with `k1_file_tree = true`.

- **Directories.** The first basic run matched none of nine screens. The updated [terminal comparison](../tests/parity/directory_buffers.py) matched 216 styled screens across 35 workflows. A separate case with 50,001 files matched four screens. The [standalone session comparison](../tests/parity/directory_restore.py) matched 67 frames and reopened 16 snapshots across editors.
- **Vim mouse selection.** Double-click a word, triple-click a line or Alt-drag a block. The [mouse comparison](../tests/parity/mouse_selection.py) matched 147 screens and 66 saves after paste and undo. Save-time formatting was disabled to preserve spaces at the selection boundaries.
- **Related checks.** All 29 groups passed, including 107 NeoTree screens and 87 window-bar screens. An earlier AppKit event smoke test and 22 focused sanitizer checks passed. They included 48 directory reloads and 32 interrupted mouse presses. The Windows x64 cross-build passed executable checks. In an offline Linux guest, Wine 8 passed console, Lua file operation, session owner and desktop smoke tests.

### Scrolling in short windows and wrapping a search

At `1e42d3c`, Vim paging handles windows where the top and bottom scroll margins overlap. A clean archive matched all 367 scrolling screens, including 34 new short-window cases, plus 144 command screens and 90 search screens. At `54e5575`, the wrapped-search warning comparison improved from three of six matching screens to all six.

The first Mac archive run at `ffac9b4` stopped at 362 of 363 tests. An older test expected the warning without the `!` marker. At `d7944c9`, only the [test](../tests/editor.k1) changed to check both marker and style. Eight focused sanitizer checks passed.

A fresh Apple Silicon archive at `d7944c9` passed 363 tests per build mode, 22 keyboard cases and 63 terminal replays. The process suite took 144.688 seconds, with 407 passes and two Linux-only skips. The desktop build and benchmarks passed. The native smoke test injected a directory open and two clicks and checked a rejected Save As action.

The GTK build at `d7944c9` passed the injected directory-open, input, menu, clipboard and undo checks under Xvfb. The extracted package executable matched the tested binary byte for byte and by SHA-256 (prefix `33dff1b1e5ca`).

**Debian terminal retry.** The first `d7944c9` process run passed 407 of 409 tests, with one platform skip and one timeout saving after a late shell filter. The unchanged binary (SHA-256 prefix `6e15feb1ac6a`) passed 25 isolated retries. At `924da5a`, only the [test](../tests/workspace_test.py) changed. It now waits for Jobs to close and Normal mode to return and checks the file bytes before and after saving.

The updated check passed 25 times on Mac and 25 times on the same Debian binary. The full Debian retry took 267.565 seconds for 408 process passes and one skip. It also passed 362 sanitizer tests, 63 terminal replays, package checksum verification, the installed self-check and 63 installed replays.

### Restoring NeoTree across editors

At `53edb4b`, NeoTree keeps expanded workspace folders when a filter is active and includes any changes to marked paths in the next checkpoint. The [restore code](../sessions/tree.k1) holds the selected row while directory replies arrive. New input cancels a pending focus change.

On Mac, the [schema 2 comparison](../tests/parity/neotree_restore.py) matched 107 screens, cursor positions and saved panel data across 21 workspaces. Sixteen snapshots opened directly in the other editor. A fresh filter and legacy-state pair passed 16 repeats. These runs preceded the final private field renames. At `53edb4b`, eight tree sanitizer checks passed, including 48 state replacements.

**Which workspace opens.** At `2bef61f`, Lua and NeoTree use the nearest Git checkout or a containing language root. The [workspace comparison](../tests/parity/file_workspace.py) matched 12 Lua replies and 48 styled screens, including a checkout with a `.git` file. To check Git badges reliably, the fixture now tracks a descendant and waits for the untracked sibling’s marker. At `e4d6c69`, automatic Pyright selection requires an available executable and respects an explicitly configured Python server.

**Other focused checks before the renames.** The Mac run matched 258 settings cases, 192 Agent language replies, 20 screens, 43 rename messages and 19 inline restores. Language reload, both directions of the session protocol and undo and redo of unsaved text passed. The process suite ran 113 tests with one Linux-only skip. Twelve focused sanitizer checks and seven Rust tests passed.

**Frozen Apple Silicon archive at `53edb4b`.** All 360 runtime tests passed in each build mode, along with 22 keyboard cases and 63 terminal replays. The process suite took 131.920 seconds, with 403 passes and two Linux-only skips. The desktop build, benchmarks and hidden AppKit checks for input, undo, selection, commands, tree and frame capture passed.

**Debian x86-64 at `53edb4b`.** Under QEMU, each build mode passed 359 runtime tests. The process suite took 287.342 seconds, with 404 passes and one Mac-only skip. All 22 keyboard cases, package verification and 63 terminal replays before and after installation passed.

**Timing in the combined tree comparison.** The initial run passed 65 of 67 groups. K1’s README search result and Rust Red’s deletion badge arrived after their checks. The affected groups passed six and five isolated retries respectively. At `b11cfdd`, the driver waits for the actual [search result](../tests/parity/neotree.py) and [deletion badge](../tests/parity/neotree_files.py) before comparing screens.

The updated driver passed all 31 groups from those two suites against the frozen `53edb4b` Mac archive. It matched 803 styled tree screens, 117 unchanged Git indexes and 159 file operation screens with disk snapshots across 33 workspaces. At `7e0b897`, the [shared standalone driver](../tests/parity/standalone.py) also matched all 107 recovery screens.

### Commands typed while a panel is opening

At `3b7f623`, NeoTree keeps the rest of a command typed during opening, navigation or filter submission. The initial comparison matched six of 15 screens. The expanded [panel run](../tests/parity/neotree.py) matched all 28 styled screens across five cases. The [command suite](../tests/parity/command_views.py) matched 138 screens. All 101 prompt drafts and both command and search histories matched. Seven sanitizer checks passed, including integer limit cases.

At `18c1635`, the [theme comparison](../tests/parity/themes.py) used two custom themes with the `tokenColors` field required by Rust Red. Both command rows and carets matched, as did light and dark switching and three TOML saves. K1 still accepted a theme missing that field until the [inheritance check](#theme-previews-and-saved-preferences) at `77ecdbf`. These focused checks used a build with session changes in progress.

### Moving files to the system Trash

At `f0bd7d1`, **`T` requests the system Trash and `d` requests permanent deletion** in NeoTree. Both default to Cancel. For files moved to Trash, use Finder’s Put Back on macOS. On Linux and Windows, `u` requests restoration of the last batch. The restore operation refuses to overwrite a new file at the original path.

- **Apple Silicon.** The [file comparison](../tests/parity/file_operations.py) matched 47 styled screens and 92 replies in 41 private workspaces, including the unsupported restore response. Nine focused sanitizer checks passed, including [isolated freedesktop Trash tests](../tests/file-trash.k1). The Finder script passed a syntax check only. No live Finder action ran.
- **Windows under Wine 8.** After correcting the test plugin directory, the console, authenticated owner and desktop checks passed. The Lua fixture created, copied, renamed, inspected and permanently removed test files. A separate Recycle Bin probe failed on unsupported shell operations and left the original file intact. Recycling and restoration remain unverified on native Windows.
- **Debian x86-64 under QEMU.** A [private freedesktop Trash test](../tests/plugin_files_test.py) verified that a restore collision preserved both files. Each runtime configuration passed 354 tests. The process suite took 269.557 seconds, with 402 passes and one Mac-only skip. The run passed 22 keyboard cases, package verification, the installed self-check and 63 terminal replays both before and after installation.

### Confirming file operations in NeoTree

At `69d8195`, plugin confirmations default to **Cancel**. Pressing Enter without changing the selection left the file intact. So did pasting `y` into the confirmation and pressing Enter. The [dialog comparison](../tests/parity/plugin_dialogs.py) matched 163 styled screens and 40 complete replies across 40 cases. Replies stay tied to the plugin instance that opened the dialog.

The [NeoTree file comparison](../tests/parity/neotree_files.py) matched 159 screens and disk snapshots across 33 temporary workspaces. It exercised creation, renaming, copying, moving, cancellation and deliberate deletion. The only system trash case cancelled the request. The run also checked 100 tree events, 24 focused sanitizer cases, 13 plugin scenarios with 39 bundled tests, and 44 process tests.

The first full Mac run passed 351 of 352 tests. The symbol picker lost its branch guides after callback ownership changed. At `50cfe32`, the [picker](../services/picker-symbols.k1) tracks the list type separately from the callback owner. All 30 integrated comparison groups then passed.

| Rerun at `50cfe32` | Matching screens | Other checks that matched |
| --- | ---: | --- |
| Symbols | 231 | 142 messages and two saves |
| Find References | 167 | 73 messages |
| Plugin dialogs | 163 | 40 replies |
| Custom trees | 101 | 100 events |
| Symbol rename | 122 | 10 requests and 16 saves |

**Language pack picker timing.** At `50cfe32`, both ordinary and optimized builds passed 352 runtime tests each and all 63 terminal replays passed. One process test timed out when the picker received `qa!` before it closed. The failure recurred on the 15th repeat. At `c5b60a6`, only the [test](../tests/package_test.py) changed. It now waits for the picker to close and Normal mode to return before sending `:qa!`.

The same `50cfe32` binary passed 40 consecutive repeats and three runs of all 13 package tests. A frozen Apple Silicon export at `c5b60a6` passed 352 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 400 process tests, 399 passed and the invalid filename test was skipped. The desktop build, hidden AppKit smoke test and benchmarks passed.

**Debian at `50cfe32`.** Before the picker test changed, Debian x86-64 under QEMU passed 352 tests per runtime configuration, 22 keyboard cases and all 400 process tests in 272.233 seconds. The package checksum and installed self-check passed. The build and installed terminal each passed all 63 replays.

### Creating, inspecting and moving files from Lua

At `b421345` and `9c51c6b`, the Lua file operation API supports nested creation patterns, file metadata and moves. The [comparison](../tests/parity/file_operations.py) matched 60 replies and 27 styled screens across 23 temporary workspaces. It checked file bytes, permissions, timestamps and symlink targets. Two cases moved an edited document, saved at its new path and checked undo. The directory outside the workspace stayed unchanged.

Eight pinned Rust filesystem tests and five focused sanitizer checks passed. Copying and deleting files were outside this run.

**Debian at `9c51c6b`.** Under x86-64 QEMU, each runtime configuration passed 348 tests. The run also passed 22 keyboard cases, 63 terminal replays and all 400 process tests in 276.430 seconds. Package checksum verification, the installed self-check and all 63 installed replays passed.

**Windows test correction.** The x64 binaries passed executable checks. The first Wine run timed out after 60 seconds in `io.exe`, whose test declaration lacked the new metadata argument. At `32245da`, the [test](../tests/windows_io.c) uses the shared header and checks creation time and write permissions. Only `io.exe` was rebuilt against the same `9c51c6b` sources. The terminal, desktop and console helper stayed unchanged. The standard Wine run then passed. It did not exercise the Lua file operations.

### Copying and permanently removing workspace entries

At `73568ae`, a plugin can copy a directory tree or permanently remove selected entries. The [race test](../tests/file-operations.k1) created the destination after the initial check and verified that the competing file survived and no partial copy remained. Removing a file with unsaved edits kept its buffer open. Saving under another name and undoing the edit still worked.

The expanded [Lua comparison](../tests/parity/file_operations.py) matched 46 styled screens and 91 complete replies in 40 workspaces, including the original 23. It checked exact bytes, permissions, a symlink loop, an alias outside the workspace, two hard links, and selecting a parent with its children. The tests covered permanent removal. Confirmation dialogs and system trash were outside this run.

All 35 retest groups passed, including 44 path search screens and replies, 25 directory screens and 26 directory replies. Twelve focused sanitizer checks passed. Both Windows x64 binaries passed executable checks. Under Wine 8, the console, authenticated owner and desktop passed. The separate I/O test covered exclusive copy and move, read-back, rejection of the wrong file type and removal.

### Searching NeoTree without editing the file

At `a0c1b7b`, use `/` to jump to a path, `D` to search directories and `f` to keep a filter visible while navigating. The search field has its own undo history. Cancelling restores the previous selection. Typing the query together with `Ctrl-E` also restores the original root on cancellation.

The [NeoTree comparison](../tests/parity/neotree.py) matched 775 styled screens and both cursor positions across 112 cases. All 112 Git indexes stayed unchanged. [Custom Lua trees](../tests/parity/tree_panel.py) matched 101 screens and 100 complete callback events. The undo case ran directly in both editors because the attached client reserved Ctrl-Z for detaching at that revision. The [later attachment checks](#undoing-prompt-text-and-detaching-a-session) verified prompt undo through the client.

The first run captured loading rows. Waiting for the selected file and Git badges fixed the settled views, but two aliases never opened the tree. After correcting the wait, the six cases in the affected groups matched all 37 screens. The totals above include those reruns. The two startup tests still sent keys immediately. Each preserved file bytes across eight repeats.

The run also passed 16 panel checks, 21 focused sanitizer checks, 75 process tests and 38 pinned Rust prompt and panel tests. Desktop input routing was tested in K1 only. A [later comparison](#creating-inspecting-and-moving-files-from-lua) exercised the Lua file operations.

The frozen Apple Silicon build at `a0c1b7b` passed 343 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. Of 400 process tests, 399 passed and one was skipped. The desktop build and benchmarks passed.

### Typing in a 10 MiB text file

The [typing test](../tools/latency.py) ran on an idle Mac with background services disabled, no guests and no other tests running. For each build and terminal size, seven alternating runs typed 64 characters each and checked the exact saved bytes. The values below are the medians of the per-run 50th and 95th percentiles, in milliseconds.

| Build | 80×24 p50 | 80×24 p95 | 160×50 p50 | 160×50 p95 |
| --- | ---: | ---: | ---: | ---: |
| Rust Red `705bf1bd` | 0.567 | 0.715 | 0.567 | 0.818 |
| K1 `00f2044` | 0.122 | 0.175 | 0.166 | 0.331 |
| K1 `2871ec8` | 0.120 | 0.165 | 0.140 | 0.223 |
| K1 `a0c1b7b` | 0.095 | 0.158 | 0.168 | 0.282 |

The timer stopped when the glyph reached the terminal stream. These results exclude startup and physical display time. The earlier timing variation under load did not recur in this sample.

### Undoing text in a new prompt

Typing `x`, then `y`, then `Ctrl-Z` in a fresh prompt used to erase both characters in K1. At `8f0c229`, it leaves `x`, matching Rust Red. Explicit Vim insert and change operations still form a single undo group.

The [offline prompt comparison](../tests/parity/agent_prompt.py) initially tried to remove the temporary home while the editor was still writing its final checkpoint. After the driver waited for the pane process to exit, all 88 draft frames matched, including 11 new undo and redo steps.

Seventeen sanitizer checks passed. The repeat comparisons matched 54 session browser screens, 53 lifecycle screens, 145 inline prompt screens and 12 inline style checks. History matched on 122 screens with the two corrected previews checked separately.

### Searching workspace paths from Lua

At `2871ec8`, Lua plugins share an index of up to 100,000 eligible paths. A worker ranks matches outside the editor loop and returns up to 48 results plus their ancestors. The [API comparison](../tests/parity/workspace_paths.py) covered 35 cases. It matched 44 replies saved and read back by Lua, along with their styled screens. The [later NeoTree comparison](#searching-neotree-without-editing-the-file) exercised the search field.

An intermediate helper build processed 100,001 disposable files, indexed 100,000 and returned 48 results marked as truncated. The first file query took 674 ms and the repeat took 58 ms. This trial also checked resets and empty results. It excluded editor and display time.

- At `4d4b485`, Lua preserved large nested values while [RPC storage](../tests/plugin-storage.k1) enforced a 1 MiB limit on each serialized value.
- At `ccfb603`, files with ignore rules use plain text when no highlighting query is available. This fixed 14 differences. All 129 syntax screens matched.
- The focused run matched 25 directory screens, 26 Lua replies and 13 plugin scenarios with 39 bundled tests. Ten sanitizer checks passed. Of 44 process tests, 43 passed and one was skipped. Eleven pinned Rust workspace path tests and the RPC storage test passed.

**Apple Silicon at `2871ec8`.** The frozen build passed 340 tests per runtime configuration, 22 keyboard cases and 63 terminal replays. The process suite took 161.715 seconds, with 396 passes and one Linux-only skip. The desktop build and benchmarks passed.

A 100,000-event redraw run took 4,814 ms with 68,784 scratch bytes and 3,641 retained frame bytes. Two QEMU guests were running and timing varied considerably. This sample cannot establish a change in performance under idle conditions.

### Opening the bundled NeoTree sidebar

At `00f2044`, Vim’s `Ctrl-E` and `:NeoTree` open the bundled Lua tree. Press `Enter` to open a path, `Esc` to return to the editor or `q` to hide the tree. Set `k1_file_tree = true` to use the original K1 sidebar with `Ctrl-E` and `:tree`.

**Input during startup.** In Vim, `x` deletes a character. In NeoTree, it marks a path. The [startup test](../tests/workspace_test.py) sent `Ctrl-E` and `x` together, returned to the editor and saved. All eight repeats preserved the original file bytes.

**Debian at `00f2044`.** The first process run passed 398 of 399 tests. The startup test saw a root warning where it expected the save notice. Ten isolated repeats on the same binary (SHA-256 prefix `260d5ef0`) all changed the modification time and preserved the exact file bytes. Seven displayed the save notice before the warning. Three displayed only the warning.

At `9c51c6b`, ten isolated repeats on the Debian binary (SHA-256 prefix `484ead05c2e0`) showed the warning when the tree revealed the file, then the save notice after `:w`. Each save changed the modification time and preserved the exact bytes.

All 39 comparison groups passed. The 76 [NeoTree cases](../tests/parity/neotree.py) matched 498 styled screens and checked the Git index and both source files. Seven [custom Lua tree cases](../tests/parity/tree_panel.py) matched 36 screens and 29 complete events. The run also covered 16 panel checks, 75 JSON cases, 25 directory cases with 26 replies, 115 syntax screens and 18 pinned Rust tree tests.

**Limits at this revision.** The bundled help picker failed on `?` in both editors. K1 isolated the failure to the plugin. The [updated NeoTree comparison](#reopening-neotree-help-and-filtering-symbols) verified the later help fix. Tree search and file operations still needed separate checks at this revision.

**Apple Silicon.** A frozen build passed 335 runtime tests per configuration, 22 keyboard cases and 63 terminal replays. Of 399 process tests, 398 passed and the Linux-only invalid filename case was skipped. The AppKit smoke test covered input, undo, accessibility and frame capture. Its tree check used the native toggle. The Lua tree comparisons ran in the terminal.

The CLI benchmark completed 100,000 movement and redraw events in 2,685 ms with 68,784 scratch bytes and 3,641 retained frame bytes. In one 64-key terminal run per viewport on a 10 MiB file, the 95th percentile was 0.164 ms at 80×24 and 0.247 ms at 160×50. These times exclude physical display latency.

**Windows at `00f2044`.** The console and desktop cross-builds passed executable format, subsystem, resource and system DLL checks. Wine 8 passed private state, plugin worker, console write, authenticated session, desktop input, undo and capture checks. Native Windows remains unverified.

**GTK at `00f2044`.** Both the build and the installed app passed under Xvfb. The checks covered Alt-click, menu undo, a late paste, native input and tree, resize, clipboard, save, undo, redo, quit and a 1080×655 capture. The packaged executable matched the build byte for byte and by SHA-256.

### Rust colors during typing and paste

At `61b2ce2`, K1 reuses colors for some edits inside a Rust token. Structural commands still request an up-to-date parse. A [regression check](../tests/project.k1) inserted `界` into a function name, verified the parser returned `de界mo`, then undid the edit and verified `demo`.

The [source comparison](../tests/parity/syntax_views.py) resolved seven differences and matched all 115 styled screens. It tested individual keystrokes, a burst of text and bracketed paste with automatic completion disabled so the popup could not hide the source. Seven pinned Rust tests passed.

### Listing and watching directories in Lua

At `03dc752`, directory listings and nonrecursive watches share filtering, ordering and file types. When a plugin watches a directory through a symlink, callbacks keep the path the plugin used. Each worker starts at most four scans at a time.

On Apple Silicon, 25 [directory cases](../tests/parity/plugin_directory.py) matched Rust Red on 26 Lua replies. One reply summarized 12 simultaneous requests. Thirteen focused sanitizer checks and 57 process tests passed. The [invalid filename test](../tests/plugin_directory_test.py) was skipped on Mac because the APFS volume rejected the invalid UTF-8 name at creation.

The Apple Silicon archive at `03dc752` passed 330 tests per runtime configuration, 22 keyboard cases, 63 terminal replays, the desktop build and benchmarks. Of 397 process tests, 396 passed and the Linux-only test was skipped.

**Debian x86-64 under QEMU.** The invalid filename case passed. Both ordinary and optimized builds passed 330 runtime tests. All 63 terminal replays passed. The first process run passed 395 of 397 tests. Two timed out at “Loading agent” before any provider activity.

Six traced runs of the same binary (SHA-256 prefix `94b0c0c5`) measured startup between 1.216 and 3.217 seconds. At `91dbda4`, only the [activity test](../tests/agent_activity_test.py) changed. It now waits for the first prompt or an explicit worker failure. All three focused tests passed four times each on Mac and Debian.

The full Debian retry used the same binary and passed all 397 process tests in 272.273 seconds, 330 sanitized tests and 63 terminal replays. The package checksum and installed smoke test passed. The installed terminal repeated all 63 replays successfully.

### Git status in Lua plugins

At `dd41f27`, a Lua worker owns each Git status request. A separate helper indexes the result. Cancelling a request or reloading the plugin stops both the helper and Git. After rechecking the checkout and index, K1 can reuse up to 16 successful listings for 250 ms. Large checkouts skip the cache.

On Apple Silicon, 17 [Git status cases](../tests/parity/git_status.py) matched Rust Red on 23 styled screens and 20 Lua results. They covered linked checkouts, ignored paths, cancellation, failures and replies arriving out of order. The 13 plugin scenarios and 39 bundled tests passed. Process runs covered 42 tests and a focused set of 35. Twelve sanitizer checks passed.

**Time to display a 1,200-file summary.** Seven runs per build alternated order while a Debian guest was running. Timing started with `:ChangesSummary` input and stopped at “summary ready” in the terminal stream. The median was 7,903.18 ms on the K1 development build before the pipe change, 249.11 ms afterward and 306.99 ms on Rust Red.

Each run checked the 1,200 file and index key counts, the first and last paths, one middle entry’s status and the use of a single Git process. This measures the local fixture only. Physical display time and the full NeoTree workflow remain outside this comparison.

**Platform checks at `dd41f27`.** Apple Silicon passed 328 tests per runtime configuration, 395 process tests, 22 keyboard cases, 63 terminal replays, the desktop build and benchmarks. The hidden AppKit test checked the caret, draft, undo, accessibility and a 1080×680 frame. The Windows x64 build passed file, worker, private console, authenticated session and desktop checks under Wine 8, including undo, the project tree and a 1072×634 frame. Separately, 31 pinned Rust tests passed for Git status, Lua JSON and location previews.

The packaged GTK app passed under Xvfb in Debian x86-64 under QEMU. The run checked the packaged binary against the build (SHA-256 prefix `c54bdf1d`), then exercised input, clipboard, save, resize, undo, redo and frame capture.

### Preserving JSON values in Lua plugins

At `ae9d285`, K1’s [standard JSON decoder](../services/lua-json.k1) places values directly on the Lua stack without new native C code. Lua plugins can distinguish `null`, an empty array and an empty object. The [comparison](../tests/parity/plugin_json.py) matched Rust Red on 18 round trips, 43 decoder errors and 14 Lua value checks. Cases included large integers, decimal rounding, Unicode escapes, sparse tables and source locations in errors.

Four helper cases, 12 event histories and 87 styled window-bar screens also matched. An Apple Silicon archive at this revision passed 324 tests in each ordinary, optimized and sanitized build, 393 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed.

### Opening changed files in Helix

At `0cf81d3`, press `Space g` to list tracked changes and untracked files. Type to filter, use `Ctrl-F` and `Ctrl-B` to page the preview, then press `Enter` to open a file. `Ctrl-O` returns to the previous selection. A preview scans up to 8 MiB to locate its starting line.

The [changed-file comparison](../tests/parity/changed_files.py) matched 346 styled screens, 341 Git index snapshots and 346 working-tree checks across 51 cases. It verified two saves through edit and undo, ignored a delayed scan after cancellation and reached entry 549 where navigation had previously stopped at 499.

An earlier run matched 339 of 340 screens. Random parent directory names changed which paths matched the filter. The final run used separate fresh repositories at the same path and normalized only the spinner phase. Eight sanitizer checks and 29 workspace and prompt process tests passed.

The frozen build also matched 42 diagnostic screens, 167 reference screens and 73 messages, 231 symbol screens and 142 messages, and both symbol saves. The language-server suite matched 877 screens, 160 requests and 68 saves, with six cursor corrections checked separately. Git checks repeated 208 dashboard screens, 205 index comparisons, 58 hunk screens and indexes, and two saves.

**Apple Silicon at `0cf81d3`.** The frozen build passed 323 runtime tests per configuration, 393 process tests in 138.433 seconds, 22 keyboard cases and 63 terminal replays. The desktop build passed. The CLI completed 100,000 movement and redraw events in 2,101 ms, with 68,784 peak scratch bytes and 3,641 retained frame bytes.

One [terminal run](testing.md#measure-interactive-work) per viewport typed 64 characters into a 10 MiB file. At 80×24 the median was 0.120 ms and the 95th percentile was 0.191 ms. At 160×50 they were 0.168 ms and 0.207 ms. Timing stopped at terminal output and excluded physical display time.

**Debian at `0cf81d3`.** The first process run passed 392 of 393 tests. One timed out at “Loading agent” before sending events. The same binary (SHA-256 prefix `91f73478`) passed eight unchanged retries on Debian. The case also passed 12 times on Mac.

The Agent check passed on the first full retry. A separate release-notes test read the mock browser’s log before it had written the URL. At `6daae0e`, only the [test](../tests/release_notes_test.py) changed. It now waits for the complete line. Two release checks passed eight times on Mac and four times on Debian.

The second full Debian retry used the same `0cf81d3` binary and only that updated test file. After four repetitions of the two release checks, it passed 63 terminal replays, all 393 process tests in 297.805 seconds and 323 sanitized tests. Package verification and all 63 installed replays passed.

### Waiting for the RPC picker to finish

On Debian under QEMU at `a7b25c8`, the ordinary and optimized builds each passed 318 runtime tests. The process run passed 391 of 392. The test queried `RpcLastEvent` while the picker was still busy.

At `376d5db`, the [test](../tests/plugin_test.py) waits for the [plugin fixture](../tests/rpc-hello/plugin.py) to acknowledge the request and checks the selected Beta item ID before reading storage. Both focused RPC checks passed eight times on Mac and four times in the same Debian guest.

**Full Debian retry.** Both runs used the same `a7b25c8` binary (SHA-256 prefix `a8a1ac8e48ab`). Only those two test files changed. All 392 process tests then passed in 257.9 seconds, along with 318 sanitized runtime tests and 63 terminal replays. The package passed verification and its installed terminal repeated all 63 replays successfully.

### Default options and palette shortcuts

At `ec9f40a`, `:set rnu` and `:set nornu` toggle relative line numbers. Use `:wrap` and `:nowrap` for wrapping. To enable extra forms such as `:set wrap?`, `:set ro` and `:set tabstop=2`, add `k1_set_options = true` at the top of the configuration. The [option comparison](../tests/parity/set_options.py) matched 64 styled screens and four saves. Rejected commands left the editor settings unchanged. The 87 existing Ex checks passed again.

At `fe83d8c`, the Helix palette shows native Helix bindings while keyboard help retains configured shortcuts. The renderer now handles translucent colors and missing theme values. Before the fix, the filtered palette matched Rust Red in two of 134 themes. The [expanded comparison](../tests/parity/command_views.py) matched all 268 full screens across the 134 themes, one with the palette open and one after Escape. A separate run matched 120 styled command, search and shortcut screens.

The focused checks covered 24 palette replacements and 50 previews. Nine sanitizer checks, 51 process tests and 173 pinned Rust tests passed.

### Vim and Helix notices

At `a7b25c8`, the [notice comparison](../tests/parity/helix_views.py) matched 112 additional screens, including empty selections, invalid searches, unbound keys, macro feedback and Escape. All 14 groups in the combined editor and [wheel](../tests/parity/helix_wheel.py) rerun passed. The focused run passed 26 sanitizer checks and 36 process tests.

### Finding references while the language server is busy

At `48a54af`, subscribed Lua workers receive progress grouped by server and token. At `28d432e`, Vim’s `Space k` opens Find References in the bundled Lua picker. The [local comparison](../tests/parity/references.py) matched 167 styled screens and 73 protocol messages against Rust Red. It covered cross-file jumps, filtering, including or omitting declarations, two simultaneous progress tokens, cancellation and retries.

**An intermittent third request.** All 231 [symbol screens](../tests/parity/symbols.py) matched, but after an invalid response Rust sometimes issued three requests where K1 issued two. When the client attached immediately, the first movement could trigger an extra window layout event. At `6073788`, the driver waits for both startup requests before attaching and still compares the complete protocol log.

With that driver and the frozen `28d432e` build, the 28-screen, 13-message group passed five times. All 16 symbol, reference and event groups then matched at `fe83d8c`. The Apple Silicon run at `6073788` passed 320 tests per runtime configuration, 393 process tests, 22 keyboard cases and 63 terminal replays, plus the desktop build and benchmarks.

**Desktop checks.** The frozen `6073788` AppKit build passed native text input, Alt-click with two carets, undo, rejected cut, draft editing, late paste, accessibility bounds, command focus, project tree and a 1080×680 capture.

**Windows under Wine.** The x64 cross-build at `4d3221a` used the editor code from `fe83d8c`. The checks verified DLLs, resources and executable subsystems. Under Wine 8 in the Debian guest, the console and desktop passed private file, input, write, exit, self-check, plugin, authenticated session, undo and 1072×634 capture checks. Native Windows execution remains open.

**Opening the picker.** Two development builds differed only in whether they used the worker-local helpers from `92eeb2e`. The local fixture returned 100 references and 99 after filtering. The trial used 12 opens per build and reversed the order for the second round. The median time to the complete terminal grid with the spinner gone was 168.28 ms before the change, 62.76 ms with local helpers and 103.99 ms in Rust Red. This measures terminal output for this fixture and excludes physical display time.

The frozen Apple Silicon build at `28d432e` passed 318 tests per runtime configuration, 392 process tests, 22 keyboard cases and 63 terminal replays, plus the desktop build and benchmarks.

### Lua text helpers and overlays

At `92eeb2e`, the plugin worker handles text helpers locally. In the [worker test](../tests/catalog_test.py), 512 calls to lowercase text left only three operations for the editor, in order. The plugin read a buffer, moved the cursor and displayed a message. Local calls still count toward the limit. The worker rejected call 4,097. The initial 54 process tests passed, followed by three focused checks including the new limit case and the stale handler guard.

At `ac967f5`, four [Lua text cases](../tests/parity/plugin_helpers.py) matched Rust Red on return values, call histories and four styled terminal screens. They covered trimming Unicode whitespace, context-sensitive lowercase and byte offsets inside a UTF-8 character. Five sanitizer checks and 34 process tests passed.

At `36a9a55`, overlays and window bars share color and text styling. The [overlay comparison](../tests/parity/overlays.py) matched 64 screens across clipping, alignment, resizing, themes and spinner phases. Replacing an overlay kept its drawing order. A late update could not reopen a removed overlay. The shared rendering check also matched 87 window bar screens. The [lifetime test](../tests/plugin-overlays.k1) ran 32 cycles. Twelve sanitizer checks and 57 process tests passed.

### Sharing a language server across subdirectories

At `f8acebc`, a file in an unmarked subdirectory reuses the workspace language server when no project marker matches. External formatters still fall back to the file’s parent directory. The [regression test](../tests/language_test.py) previously started two servers. It now records one initialization and two document opens. Ten sanitizer checks and 27 language and formatter process tests passed.

### Where Helix edits after wheel scrolling

At `970cb6e`, wheel scrolling preserves an existing Helix selection. The cursor and status line identify the text that the next key will edit. When the target scrolls offscreen, K1 hides the cursor.

In the [Rust #536 reproduction](https://github.com/codersauce/red/issues/536), `6j` selected line 7. After two wheel notches, Rust Red displayed a second cursor on line 10. Both editors edited line 7. In a fresh file with no selection, the same wheel input moved the edit target to line 10 in both editors.

The [29 development cases](../tests/parity/helix_wheel.py) matched 193 screens and checked 57 intentional display corrections separately. All 60 saves matched byte for byte, including undo and redo. Twelve sanitizer checks and 37 Python tests passed.

A fresh Apple Silicon build at `970cb6e` repeated the same 193 matches, 57 corrections and 60 saves. It passed 311 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed.

**Debian x86-64 under QEMU.** At `970cb6e`, the ordinary and optimized builds each passed 311 runtime tests. The run also passed 389 process tests, 63 terminal replays and 22 keyboard checks. The first sanitizer run passed 310 of 311. The two-window completion test had compared a parsed preview with one that timed out.

The [revised test](../tests/helix-completion.k1) at `092e089` holds parser availability constant within each run. Two, one and zero Markdown indexes yielded 26, 25 and 24 live arenas respectively. With only this test updated on the frozen Linux snapshot, all 311 sanitizer tests passed. Package verification, the installed self-check and all 63 installed replays passed.

**Gutter width.** At `9f615f2`, eight lines with a final newline and nine lines without one reserve the same width for line numbers. The [gutter test](../tests/scroll.k1) checks when adding a digit widens the gutter and how undo restores it. Two extra cases matched 16 Vim and 16 Helix screens, with four separate Helix cursor corrections and four matching saves. The focused run passed 21 sanitizer checks including Felix and 49 process tests.

### Vim scrolling in split windows

At `6a2a677`, all 317 [styled Vim screens](../tests/parity/scrolling.py) matched Rust Red across 36 cases. The comparison covered line and page counts, margins, wrapping, wide characters, jump history and mouse-wheel input. It also checked that pressing an unbound Page key leaves a pending count intact.

Four focused sanitizer checks, 62 process tests, all 1,263 per-key states and version 5 session checks passed. A frozen Apple Silicon export passed 308 runtime tests per build mode, 389 process tests, 22 keyboard cases and 63 terminal replays, plus the desktop build and benchmarks.

**Detached sessions.** At `e26c0e6`, the [reconnect check](../tests/parity/ssh_loss.py) waits for the provider’s reply and child process exit before attaching again. A [draft check](../tests/agent_prompt_test.py) waits for the complete prompt and draft in the same frame. Three focused tests passed six times each on Mac against `728b7c7`.

**Debian retry at `728b7c7`.** After two stalls and nine Agent timeouts, the retry used the same guest binary and three updated test files from `e26c0e6`. All nine cases passed twice in isolation. With the original timeouts, the final run passed four repetitions of the early prompt and disconnect pair, 63 terminal replays, 389 process tests and 302 sanitized runtime tests. Package verification passed and the installed terminal passed all 63 replays.

### Cursor positions in queued Lua callbacks

At `c70e391`, a Lua callback sees the cursor position for its own movement even when several keys arrive together. In `é🌊wave`, the accent is a separate code point. Just before the `w`, the editor counts two graphemes, the language server counts four UTF-16 units and the buffer counts seven UTF-8 bytes.

On Apple Silicon, the [plugin comparison](../tests/parity/plugin_events.py) matched 12 movement histories and 24 styled screens. It checked three snapshots during each callback, then queried the live cursor, viewport and windows. Seven sanitizer checks and 57 process tests passed. The editor rerun matched 251 screens and checked two startup frames and five cursor corrections separately. Both directions of the version 5 session protocol passed.

A frozen Apple Silicon export at `c70e391` passed 305 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed. The Windows x64 console and desktop cross-builds passed under Wine, including private console input, file writes, worker startup, authenticated session shutdown and undo.

### Navigating symbols from the window bar and pickers

At `aedd6c1`, a [local symbol server](../tests/symbol_lsp_fixture.py) held and reversed replies after an edit. Both editors matched on 98 styled breadcrumb screens and 64 ordered protocol messages after initialization. A jump beyond an emoji used the server’s UTF-16 position. Replacement and undo produced two identical saves across editors.

The focused run passed 20 process tests and five sanitizer checks, including 40 [stale server and revision cycles](../tests/plugin-symbols.k1). An earlier build passed 29 Rust reference tests and 56 service and plugin tests before the final refactor.

At `5507844`, use `Space s` in Helix for document symbols or `Space S` for workspace symbols. The [picker comparison](../tests/parity/symbols.py) matched 133 additional screens and 78 messages across filters, nested guides, split previews and jumps. It accounted for temporary paths and connection-specific request IDs. Another 53 process tests and four sanitizer checks passed.

A frozen Apple Silicon export at `5507844` passed 304 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed.

### Breadcrumbs, indent guides and split windows

At `01948f5`, the [editor comparison](../tests/parity/editor_views.py) ran with the bundled Lua breadcrumb and indent guide plugins. Both editors matched on 251 full styled screens and three saves. A replacement after shifting indentation and two successive undos produced identical bytes.

Seven more screens had separate checks. Five verified the [Vim cursor correction](https://github.com/codersauce/red/issues/535) after an indentation shift. In nine launches the last visible guide row varied on first attachment in Rust Red. For those two startup screens, K1 had to match the entire Rust grid at the same position after scrolling away and back.

The focused checks also passed 1,263 per-key states, 117 Vim completion screens, 442 Helix completion screens, 79 requests and 65 saves. The Git hunk comparison repeated all 58 screens and index checks plus two saves. Eight sanitizer checks passed.

**Full Mac run.** Four failures led to `b7dfa5b`, which exposed visual selections to accessibility and removed empty rows when the bar plugin was inactive. Eight focused sanitizer checks and two process tests passed. The full rerun uncovered additional Agent split and draft regressions.

**Window bars at `9a85b20`.** Both editors matched on 87 [styled Lua bar screens](../tests/parity/window_bars.py), including clicks on clipped text and both cells of a wide glyph. The sanitizer run exercised 32 split cycles. The [inline comparison](../tests/parity/inline_prompt.py) matched 145 screens, including a reopened draft, plus 12 style checks. The four earlier regressions passed six consecutive reruns. All 1,263 per-key states, 49 related tests and 31 plugin tests passed.

The [version 5 session checks](../tests/parity/wire.py) passed in both directions. The Rust client Alt-clicked the first source row with and without a breadcrumb bar. After reconnecting, edits reached both carets and left disk bytes unchanged. AppKit input and accessibility checks passed.

**Follow-up at `a6bece0`.** A full run caught a startup message change and a split check that ran before both bars appeared. Restricting quiet startup to Lua sources and waiting for both bars fixed those cases across six reruns. A frozen Apple Silicon build passed 300 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays, plus the desktop build and benchmarks.

**Replay timing.** The Debian run at `9a85b20` stopped at 62 of 63 replays on `tabs-smart`. In all 18 traced attempts, the driver sent input before the first frame finished. At `728b7c7`, the [driver](../tests/replay.py) waits for the startup and input frames to finish. The same guest binary then passed 36 traced replays and the full 63-case terminal suite. This retest covered the build only.

A frozen Apple Silicon export at `728b7c7` passed 302 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed.

### Inspecting and staging local Git changes

At `ca1efcf`, open the bundled dashboard with `Space G` or `:GitDashboard`. Press `Tab` to inspect the patch. In the file list, `s` stages a file. In the diff it stages a line. Use `u` to unstage the corresponding change. Set `k1_git_commands = true` to restore the earlier K1 picker and shortcuts.

The [dashboard comparison](../tests/parity/git_dashboard.py) used 32 temporary local repositories. All 208 styled screens and 205 Git index comparisons matched Rust Red. All 208 checks of working files found the original bytes intact. Twelve sanitizer checks, 54 process tests and the Agent history comparison also passed. These trials covered local operations without remotes. The [range comparison](#reviewing-both-sides-of-a-git-change) followed separately.

**Reusing the diff parser.** At `09e19d2`, each workspace keeps one parser for both sides of a patch. The [test](../tests/workspace-rows.k1) refreshed the before and after views 32 times and checked cleanup. In five sanitizer runs on Apple Silicon, the median time for that test fell from 1,139.8 ms at `ca1efcf` to 17.4 ms. All 208 dashboard screens, 205 index comparisons and 208 working file checks still matched.

**Hunks in the editor.** At `83d4a2f`, use `]h` and `[h` to visit changed sections. Use `Space h s` to stage a hunk and `Space h u` to unstage it. Both editors matched on 58 [hunk screens](../tests/parity/git_hunks.py), 58 Git index snapshots and two saves covering deletion and undo. A rejected patch left the draft and index intact.

**Input and redraw regressions.** Full runs exposed redraws before Escape finished decoding, missing colors in Learn and stalls between small pipe reads. At `ee95191`, the terminal waits for Escape decoding and the practice view receives the frame colors. At `a22d0d0`, the editor drains active plugin pipes without waiting a full idle interval between reads.

On Apple Silicon, an archive of `a22d0d0` passed 294 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays, plus the desktop build and benchmarks. The earlier Debian run at `09e19d2` exposed the Learn color issue.

Debian x86-64 under QEMU passed the same runtime, process and keyboard counts at `a22d0d0`. The first terminal run stopped at 62 of 63 when `tabs-mixed` timed out on exit. After verifying the binary’s checksum, the same case passed 12 repeats. All 63 replays then passed against both the build and the installed package.

### How the Windows build works

[Issue #7](https://github.com/fcoury/red-k1/issues/7) asked how the port builds for Windows when the pinned K1 release lacks a Windows target. The [build notes](testing.md#how-red-targets-windows) at `15da40c` explain the patch to a separate compiler checkout, the MinGW-w64 cross-build and the Win32 adapters. The Wine checks cover GNU binaries. Native Windows execution and the MSVC target remain open.

The [K1 wishlist](../meta/k1_wishlist.md) at `2c6e844` records four requests to replace local workarounds. They cover a Windows x86-64 GNU compiler target, a Win64 runtime, Unicode arguments and paths, and directory notifications through `std/watch`. Each request links to the workaround and gives a check for its replacement.

### Lua processes and directory watches

At `e089c8d`, each plugin worker owns its child processes and directory watches. The [process tests](../tests/plugin_process_test.py) checked that an unconfigured plugin could not reuse another plugin’s grant, raw output preserved NUL bytes and UTF-8, and all 180 records arrived in order before exit.

Debian x86-64 under QEMU passed 291 tests per runtime configuration, 389 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 replays again. A separate Windows build with other changes also passed read-only attribute and watch metadata checks under Wine.

### Status line colors and labels

The first 125 [status line comparisons](../tests/parity/statusline.py) all differed from Rust Red. At `fa13e21`, all 147 matched, including characters, foregrounds, backgrounds and styling on blank cells. Hiding one section now keeps the other sections in their original color slots. The run also checked saving the layout to TOML, cancelling changes and all 42 diagnostic screens.

At `c4e911b`, translucent diagnostic badges blend against their own section’s background. The diagnostic status line then matched in **all 134 bundled themes**, up from 120. The expanded suite matched 198 lines including the earlier 147. It also covered read-only files, language-server and formatter names and nearby declarations.

- **At `fa13e21`**, Apple Silicon passed 287 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The desktop build and benchmarks passed.
- **At `c4e911b`**, 55 process tests and four [status line tests](../tests/statusline.k1) under the sanitizer passed. The Windows x64 build passed its Wine checks, including the read-only attribute. Debian x86-64 under QEMU passed 289 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed package passed all 63 again.

### Editing the layout and showing plugin status

Use `:statusline` to preview the layout. Press `s` to save or `Esc` to cancel. At `fbe2b63`, the [layout comparison](../tests/parity/settings_ui.py) matched 166 full styled screens and eight byte-identical TOML files on Apple Silicon. Cancelling wrote nothing. The checks covered scrolling, resizing, F1 and mouse actions. Both directions of the version 5 session protocol passed.

At `31a462c`, two [local RPC plugins](../tests/parity/rpc_status.py) matched Rust Red on 42 replies and 50 styled status lines. A malformed request removed only the offending plugin’s text. The tests also checked ordering, narrow terminals, repeated clears and disconnects. Apple Silicon passed 54 process tests and five sanitizer checks, including 20,000 status replacements. The macro and layout comparisons passed again.

**Packages at `fbe2b63`.** Apple Silicon passed 289 tests per runtime configuration, 380 process tests, 22 keyboard cases, 63 terminal replays, the desktop build and benchmarks. The CLI, ZIP and DMG passed local signature checks. The mounted app passed input and frame capture. Intel Mac packages were inspected without launching them. On Debian under Xvfb, the packaged GTK app passed its smoke test with a verified binary hash and captured frame.

### Jumping to diagnostics in another file

At `e7e3e3d`, use `]d` and `[d` to move between diagnostics. In Vim, `Space d` opens workspace diagnostics, `Space D` filters to errors and `D` shows details for the current line. The details card is limited to 128 KiB.

On Apple Silicon, 22 [diagnostic scenarios](../tests/parity/helix_language.py) matched Rust Red on 149 shared screens and four saves. Three additional frames checked the [Vim cursor correction](https://github.com/codersauce/red/issues/535) separately. After a jump to an unopened file, `x` deleted the `m` in `main`. Undo restored it, and the original file stayed unchanged.

The repeat runs matched 42 styled diagnostic screens, 324 Helix screens, 100 key hint screens and 1,263 per-key states. Ten sanitizer checks and 30 process tests passed.

At `e7e3e3d`, Apple Silicon and Debian x86-64 under QEMU each passed 285 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. The Mac desktop build and benchmarks passed. The Windows x64 cross-build passed file, private session, console and desktop input checks under Wine, including undo and a project tree capture.

### Applying a code action across two buffers

At `2b0cea1`, open code actions with `Space .` in Vim or `Space a` in Helix. The picker keeps the original server identity and document revisions. If a target changes before selection, K1 rejects the entire edit.

The [two-buffer test](../tests/code-actions.k1) replaced the second buffer’s server 19 times. Each rejection left both texts and undo histories intact. With both targets current, one action changed both buffers. Undo restored each file independently.

The [local server comparison](../tests/parity/helix_language.py) matched 126 screens, 23 requests and 22 saves. The fixture recorded two command requests without executing either command. Five sanitizer checks and 30 process tests passed.

### Formatting a document and renaming a symbol

At `2465078`, press `Space r` to rename a symbol in Vim or Helix. Format the document with `Space f` in Vim or `Space =` in Helix. To enable K1’s extra commands such as `:format`, `:rename` and `:LspStart`, set `k1_lsp_commands = true` at the top level of the configuration.

On Apple Silicon, the new [language-server cases](../tests/parity/helix_language.py) matched Rust Red on 190 screens, 19 requests and 28 saves. They exercised the default bindings with the extra commands disabled, multiline paste into the single-line rename field, cursor movement during delayed formatting, failed requests and undo.

At `2465078`, Apple Silicon and Debian x86-64 under QEMU each passed 280 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully. The Mac desktop build and benchmarks passed.

### Hover help and the Vim edit position

At `dc2da51`, use `K` in Vim or `Space k` in Helix to open language-server help. The [hover comparison](../tests/parity/helix_language.py) matched Rust Red on 155 screens, 44 requests and six saves. It covered scrolling, links, delayed replies, narrow windows and splits.

**Three additional frames checked a cursor correction.** After following a type link, [Rust Red could draw the block on the wrong character](https://github.com/codersauce/red/issues/535). In `bar()`, the block appeared over `(`, but `x` deleted `b`. K1 showed the block on `b`. Both editors wrote `ar()` and restored the same original bytes after undo.

The focused run passed 29 process tests, six sanitizer checks and 24 [hover card lifetime cycles](../tests/hover.k1). Repeat comparisons matched 26 release controls, 30 command screens, 144 inline prompt and style checks and 96 annotation screens.

At `dc2da51`, Debian x86-64 under QEMU passed 278 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. The Windows x64 cross-build and private console and desktop checks under Wine passed. Native Windows validation remains open.

### Previewing Helix completions across panes

At `cf2cb7c`, a multiline completion preview moves the Markdown table below it in both panes. Moving between candidates leaves the undo history alone. If a server’s extra edit overlaps a second cursor’s replacement, K1 rejects the conflicting batch. The [preview](../services/completion-preview.k1) limits the visible slice to 1 MiB.

The [comparison against Rust Red](../tests/parity/helix_completion.py) matched 222 screens, 26 requests and 24 saves, including cancellation and undo. The focused run passed 22 process tests and 42 sanitizer checks, including eight Felix suites. The [lifetime check](../tests/helix-completion.k1) repeated 24 preview cycles.

**Linked snippet fields.** At `2d0ff5c`, typing in one field also updates its mirrors at both cursors. A single undo restores the original text. Five additional cases matched 67 screens, 35 requests and ten saves across light and dark themes. Thirteen sanitizer checks and 22 process tests passed.

**Repeat and Tab.** At `2db2118`, `.` repeats the text of an accepted completion locally without requesting it again. In code, `Tab` can jump to the end of a syntax node. Undo restores the selections present when the first edit occurred.

**Removing a cursor.** At `072bfa6`, clicking to remove a secondary cursor invalidates a pending preview even if the primary caret stays put. The [regression test](../tests/helix-completion.k1) pressed Enter and checked that the old suggestion changed neither text nor undo history. Thirteen sanitizer checks and 18 process tests passed.

At each revision the four runs covered 43 completion cases. All 442 styled screens, 79 requests and 65 saves matched Rust Red. The screen count includes the earlier 289.

At `072bfa6`, Apple Silicon and Debian x86-64 under QEMU each passed 276 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again.

### Signature help in Vim and Helix

At `a6d5dbf`, Insert mode can show a function’s parameters, emphasize the current argument and cycle through overloads. To request help manually, press `Ctrl-K` in Vim or `Alt-K` in Helix. Separate request IDs keep late signature replies from replacing newer results.

- The expanded [language-server suite](../tests/parity/helix_language.py) matched 257 styled screens, 74 requests and eight saves against Rust Red. Signature cases disabled automatic completion to isolate the popup. A [later comparison](#previewing-helix-completions-across-panes) covered Helix completion previews.
- With an installed [clangd](../tests/parity/clang_completion.py), all 28 screens matched in each of the default asynchronous and `--sync` runs. The active argument changed at the comma in `add(11, 31)`. Undo restored the diagnostic, redo cleared it and each editor saved the same bytes to a second file.
- The [lifetime test](../tests/signature-help.k1) replaced results 64 times. Six focused sanitizer checks and 30 process tests passed.

At `80239e2`, completion and other language-server replies began sharing a check that the target document and window still match. All 33 server completion screens and 152 language screens matched. Ten sanitizer checks and 22 process tests passed.

At `a6d5dbf`, Apple Silicon and Debian x86-64 under QEMU each passed 272 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package also passed all 63. On Apple Silicon, all 324 Helix screens and four saves matched. AppKit and the Windows x64 cross-build under Wine passed their checks. Debian under Xvfb verified the GTK package hash and ran the hidden-window smoke test on both the build and the extracted app.

### Helix language-server navigation

At `fd0f47a`, Helix ties requests to the window and selection that issued them. The [local server comparison](../tests/parity/helix_language.py) held replies across edits, cursor movement and split replacement. It covered document highlights, range formatting, five jump commands (`gd`, `gD`, `gi`, `gy` and `gr`) and previews when the server returned several destinations.

Both editors matched on 152 styled screens, 33 request payloads and four saves. Undo restored the original bytes. All 1,263 per-key states matched. The focused run passed 42 process tests, seven sanitizer checks and three syntax checks.

Completion comparisons matched 117 word screens, 33 server screens, eight saves and six requests. The Agent language-server comparison matched 192 replies, 20 screens and 43 rename messages.

At `fd0f47a`, Apple Silicon and Debian x86-64 under QEMU each passed 268 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. Linux verified the package digest and repeated all 63 replays after installation. The Mac desktop build and benchmarks passed.

### Rust highlighting and cursor placement

At `7f36e0d`, Rust highlighting uses the pinned Tree-sitter query. For large files, a temporary parse can color the visible rows without supplying a partial tree to editing commands.

All 75 [source screens](../tests/parity/syntax_views.py) matched Rust Red, including colors, font styles, bracket pairs and cursor cells. One case jumped to line 3,141 of a 6,000-line Rust file, renamed a function and undid the change. The repeat comparisons matched 90 search screens, 33 completion screens, eight saves, six completion requests and 42 diagnostic screens.

**Typing in a 1 MiB Rust file.** Five alternating [terminal trials](../tools/latency.py) typed 64 distinct characters per run and verified the exact saved bytes. The table reports the median of the five per-run medians. Each key was timed until its glyph arrived on the terminal stream. Physical display time is excluded.

| Terminal | K1 before caching | K1 with viewport parsing | Rust Red |
| --- | ---: | ---: | ---: |
| 80×24 | 10.862 ms | 0.729 ms | 0.516 ms |
| 160×50 | 10.936 ms | 1.332 ms | 1.806 ms |

The K1 timings came from development builds before the counted `G` fix. They cover this workload only. A separate build combining `7f36e0d` with initial language-server changes passed AppKit, Wine and packaged GTK smoke checks, including the GTK package hash under Debian Xvfb. The Rust file-type glyph was missing from the status line on macOS.

At `82b5847`, [AppKit](../desktop/window.m) selected a font that contains the missing glyph. Strict signature verification and the hidden-window smoke test passed. Comparing the two 1080×680 captures showed that every changed pixel fell inside the glyph’s 11×15 area.

At `0b1592d`, the [undo regression](../tests/project.k1) also checks that the restored Rust breadcrumb, keyword and function name appear with the expected styling.

### Helix clipboard transfers and prompt history

Use `Space y` to copy all selections, `Space Y` for the primary selection and `Space R` to replace them. At `97c516a`, [session checks](../tests/session_test.py) verified that a rejected, expired or disconnected clipboard request could not complete a cut later. A [lifetime test](../tests/helix-clipboard.k1) repeated 64 cycles of retaining and retiring copied fragments.

At `62822c9`, the prompt comparison matched 59 search and register screens plus 12 paging screens, including navigation through 35 candidates. At `a481dc8`, the editor checked the clipboard again before adding search history. If another application changed the clipboard while the prompt was open, the new contents survived.

| [In-memory comparison](../tests/parity/helix_clipboard.py) | Matching screens | Ordered clipboard operations |
| --- | ---: | ---: |
| `6eb178a` across 38 cases | 315 | 135 |
| `a481dc8` across 28 cases | 268 | 117 |
| `97c516a` | 188 | 65 |

At all three revisions a private terminal matched 15 frames, four decoded OSC 52 clipboard writes and two saves. **No live desktop clipboard was used.** The terminal capture confirms the bytes sent. Delivery to the system clipboard depends on the terminal.

At `6eb178a`, nested macros pause for clipboard replies. A denial stopped playback without changing the document or moving the cursor across 48 cycles. Physical `F12` stays unbound by default. To opt into copying between Helix registers, set `keys.normal.F12 = "FelixCopyBetweenRegisters"`. At `8c651f0`, `Ctrl-R` again performs redo with multiple Vim cursors.

- **At `97c516a`**, 71 process tests and 22 focused sanitizer checks passed. Debian x86-64 under QEMU passed 262 tests per runtime configuration, 379 process tests, 22 keyboard cases and 63 replays, including the installed terminal. AppKit, GTK including the packaged build, and Windows under Wine passed rejected-cut checks before the final change to shared polling.
- **At `8c651f0`**, Apple Silicon and Debian x86-64 under QEMU each passed 264 tests per runtime configuration, 380 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. AppKit and Wine smoke tests passed.

### Keeping Helix selections on the right words after a reload

An external edit followed by `:e!` could move two selections onto surrounding text. At `cf45429`, the [reload comparison](../tests/parity/helix_reload.py) selected both occurrences of `foo`, inserted text around them on disk and replaced only those two words with `BAR`. Both editors matched on 32 styled screens and all ten saves, including undo, automatic reloads, separate panes and CRLF files.

**After a large rewrite, check the selection count.** If comparing revisions exceeds the time, memory or edit budget, K1 drops ambiguous ranges before another edit can overwrite unrelated text. The [reload tests](../tests/helix-reload.k1) covered that fallback and 500 randomized replacements.

The focused run passed 104 process tests and 22 sanitizer checks. The Agent language-server comparison matched 192 replies, 20 frames and 43 protocol messages. The write comparison matched 103 replies, 58 screens and 15 file checks.

At `b3a03ac`, opening selected paths and moving panes preserve each pane’s selections and visit history. The expanded [Helix comparison](../tests/parity/helix_views.py) matched 253 screens and four saves. All 1,263 per-key states, 29 window screens and the reload comparison matched again. The focused run passed 34 process tests and 18 sanitizer checks.

Debian x86-64 under QEMU passed 260 tests per runtime configuration, 375 process tests and 22 keyboard cases at `b3a03ac`. The installed terminal passed all 63 replays.

### Key hints and Helix selections

At `4a41a2c`, pausing after the first key of a shortcut shows choices from the active bindings. All 100 [key hint screens](../tests/parity/key_hints.py) matched Rust Red, including 54 styled popups. The tests exercised inherited and custom bindings, pointer movement, cancellation and disabled hints. The [reload test](../tests/key-hints.k1) repeated 48 cycles. Debian x86-64 under QEMU passed 249 tests per runtime configuration, 374 process tests, 22 keyboard cases and 63 terminal replays. The installed package passed all 63 again.

All 101 [Helix screens](../tests/parity/helix_views.py) matched, including source colors, prompts and cursor positions. The separate [Felix suite](../tests/felix.k1) passed 240 model cases, and all 1,263 per-key states matched.

**Editing in splits.** At `6b78ce2`, each window keeps its own selections for a shared document. This fixed edits landing on the wrong ranges after moving in another split. The expanded comparison matched 113 screens and the exact bytes from four saves across both panes, including undo and redo. A [lifetime test](../tests/helix-views.k1) closed and reused panes 64 times.

**Shell filters.** At `be65698`, both editors discarded a late [filter result](../tests/parity/helix_filters.py) after the cursor moved away and back. Closing the original pane or keeping only a different pane stopped the child process. A fresh filter and undo still worked.

**Mouse input.** At `cf9f34e`, the suite added Alt-click, reversed drags and insertion with three carets. All 152 styled Helix screens and four saves matched. The 100 key hint screens, including 54 styled popups, still matched. Both version 5 session clients passed.

AppKit, the Windows console and desktop under Wine, and the Apple Silicon ZIP and mounted DMG passed their checks. Intel Mac coverage was limited to inspecting binaries and packages. On Debian under Xvfb, both the built and unpacked GTK app passed Alt-click editing and undo, keyboard input, resizing, clipboard, save, redo and quit checks.

**Explore double-click.** The full Mac run exposed a regression in how Explore identified the clicked window. At `bf76fe0`, [both clicks](../screen/explore.k1) use the same window identity. All 26 local Explore screens and the project comparison passed. Apple Silicon and Debian x86-64 under QEMU each passed 254 tests per runtime configuration, 375 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully.

### Reverting one edit from history

At `4d8c1d3`, the editor keeps [previews](../services/edit-preview.k1) for up to 256 recent Agent transactions. Open `:AgentHistory`, select an edit with `j` or `k` and press `Tab` to inspect the diff. Press `r` to revert that edit in memory. The buffer stays unsaved. Use `u` there to undo the revert.

At `bdcd7d6`, all 81 shared [history screens](../tests/parity/agent_history.py) and 33 tool replies matched on Apple Silicon. **Two additional checks verified a deliberate difference.** Switching to an empty list of Agent edits and back left Rust showing an older diff. Both editors selected and reverted the newer edit. K1 showed the newer edit’s diff. The tests verified undo and unchanged bytes on disk.

At `bdcd7d6`, Apple Silicon and Debian x86-64 under QEMU each passed 245 tests per runtime configuration, 374 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. AppKit and Wine smoke tests passed.

At `7668b52`, press `?` or `F1` to search history actions. The [menu checks](../tests/workspace-rows.k1) guard against running an old choice after the underlying list changes. Adding keyboard and pointer cases brought the comparison to 122 matching screens and 57 replies, with the two corrected previews checked separately. Six focused sanitizer checks and 19 process tests passed.

Debian x86-64 under QEMU passed 247 tests per runtime configuration, 374 process tests, 22 keyboard cases and 63 terminal replays at `7668b52`. The installed package passed all 63 replays again.

### Following edits and reviewing changed files

At `b4a2587`, press `Alt-F` in the Agent pane to preview edits. Move between changed sections with `Alt-J` and `Alt-K`. **A follow-up still uses the original file and cursor as context.** Click the preview to open the target file. The preview leaves the original selection and draft intact.

The [Follow comparison](../tests/parity/agent_follow.py) made real edits in a disposable project on Apple Silicon. It matched 77 screens, including 56 color checks on nonblank preview cells, 60 tool replies and 16 submitted prompts. The paired runs used reduced motion. [Separate tests](../tests/agent-follow.k1) exercised the animation clock and 64 cycles of replacing preview targets.

**Review navigation.** Click **Review** or run `:AgentChanges`, filter by file or line number and press `Enter` to jump there. At `b4b1fe8`, the picker realigned columns after filtering and centered the destination. At `8cbe14f`, rows sharing a source offset used the first visible row as their anchor. All 30 [review screens](../tests/parity/agent_changes.py) and 28 replies matched on Apple Silicon, including navigation through undo and redo.

**Protecting edits while filtering.** Before `3b61789`, typing `/story` in `:AgentHistory` could trigger Revert on the `r`. The filter now consumes typed and pasted text. Row actions only target visible entries.

Apple Silicon passed 240 runtime tests per configuration and 372 process tests at `b4a2587`, then 243 and 373 respectively at `8cbe14f`. Both runs passed 22 keyboard cases, 63 terminal replays and AppKit and Wine smoke checks. The later run also matched 144 inline prompt and style checks, 19 recovery screens and 90 search screens.

At `8cbe14f`, Debian x86-64 under QEMU matched the Apple Silicon runtime, process, keyboard and replay counts. The installed Linux package passed all 63 replays again.

### Inspecting Agent activity

At `b1f143d`, click **Activity** or use `:AgentActivity` to expand the latest turn. Choose **View all details…** to inspect command status and output. Press `q` to return to the conversation.

On Apple Silicon, all 63 [activity screens and caret positions](../tests/parity/agent_activity.py) matched Rust Red. Fifty of those checks also compared colors and emphasis in the conversation pane, excluding the inspector and elapsed time. The [lifetime tests](../tests/agent-activity.k1) replaced the model 48 times. The approval comparison again matched 53 screens and 49 replies after waiting for the final status.

At `aa34229`, a [local provider fixture](../tests/parity/agent_tool_activity.py) reported outcomes for all 20 advertised editor tools in native and editor-only modes. All 176 grids and caret positions matched on Apple Silicon across 96×26 and 176×45 terminals. **These were activity notifications.** The fixture made no editor calls. Separate checks confirmed that file bytes and undo history stayed unchanged.

| Apple Silicon revision | Runtime per build | Process | Keyboard | Terminal replays |
| --- | ---: | ---: | ---: | ---: |
| `aa34229` | 238 | 369 | 22 | 63 |
| `b1f143d` | 235 | 366 | 22 | 63 |

AppKit and Wine smoke tests passed at both revisions. Debian x86-64 under QEMU matched the `aa34229` counts and the installed Linux package repeated all 63 replays successfully.

### Reviewing a native command or patch

At `3ac8803`, the Agent approval dialog defaults to **Decline**. Use the arrow keys to read the request. To approve just that request, press `Right` to select **Allow once**, then `Enter`. If the patch changes, the editor withdraws the old question. The provider executes approved actions outside editor undo.

At `8109afc`, command reviews use a [shared escape routine](../document/escaped.k1) that shows control characters and hidden formatting marks without changing the source bytes. Two sanitizer checks and six native approval fixtures passed.

On Apple Silicon, the [simulated provider](../tests/parity/agent_native.py) matched 49 replies and 53 terminal screens against Rust Red, including 35 styled dialogs. It executed no commands and applied no patches. The comparison checked that the original bytes stayed intact. [Process tests](../tests/agent_native_test.py) covered queued requests and revoked trust. The [lifetime test](../tests/agent-native.k1) repeated output and cancellation 32 times.

At `3ac8803`, Apple Silicon and Debian x86-64 under QEMU each passed 233 tests per runtime configuration, 363 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully. The AppKit and Wine smoke tests passed.

### Starting an Agent conversation with explicit grants

At `3350c36`, `[agent]` settings control the conversation process arguments and environment. The `enabled_mcp_servers` list grants access by exact server name. The `enabled_codex_features` list grants individual extensions. Both lists default to empty. Conversation web search follows the provider setting. The separate `:Ask` command keeps web search and external tools disabled.

The [startup comparison](../tests/parity/agent_policy.py) used local fixtures in both native and editor-only modes. Apple Silicon matched Rust Red on ten launch screens, the arguments and test environment value, and eight complete `thread/start` requests after normalizing the project path. In two cases a required extension lacked a grant. Neither editor started a thread or sent a turn in those cases.

The repeat comparisons matched 55 conversation screens, 30 model screens, 54 session browser screens and 53 lifecycle screens. Apple Silicon and Debian x86-64 under QEMU each passed 231 tests per runtime configuration, 357 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully. AppKit and Windows under Wine passed their smoke checks.

### Previewing a rename across files

At `71b4cae`, the Agent can preview a language-server rename across files. The preview keeps focus in the original window and expires after two minutes, when the turn ends or when a target changes. Applying it checks every target before changing any buffer. **Renames stay unsaved, including in files opened in the background.** Undo works separately in each file.

The expanded [language-server comparison](../tests/parity/agent_language.py) matched 192 replies and 20 final screens, including 61 rename replies. It checked the order and contents of 43 server messages, excluding connection-specific RPC IDs. [Process tests](../tests/agent_language_test.py) checked independent undo and rejection of a whole plan after one file changed on disk. The [lifetime test](../tests/agent-language.k1) repeated 12 preview cycles.

The separate editor tool comparison again matched 273 replies and 18 screens. The write comparison matched 103 replies and 58 screens. These results used local fixtures.

At `71b4cae`, Apple Silicon and Debian x86-64 under QEMU each passed 230 tests per runtime configuration, 355 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package also passed all 63. The AppKit and Windows x64 smoke checks passed, with Windows running under Wine.

### Checking language-server status and diagnostics

At `03c973e`, the Agent can ask `lsp_status` about an existing language server without starting one. It can also request pages of diagnostics through `lsp_diagnostics`. The editor tracks locations across edits, undo and redo, then converts the updated positions to UTF-16 for the reply.

The [local Agent and language-server fixtures](../tests/parity/agent_language.py) matched 128 replies and 13 final screens against Rust Red. They covered reports published by the server, reports requested by the editor, unopened files, private locations and timeouts. The comparison checked that each receipt timestamp fell within the trial before normalizing timestamps and temporary paths. All 42 [styled diagnostic screens](../tests/parity/diagnostics.py) also matched.

At `03c973e`, Apple Silicon and Debian x86-64 under QEMU each passed 229 tests per runtime configuration, 351 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again.

### Lua help, draft checks and command access

The Agent can look up Lua APIs and check an unsaved draft without activating the plugin. The [local fixtures](../tests/agent_plugins_test.py) compared 21 help replies at `ed03fc3`, then 14 draft-check replies and two final screens at `84c1361`. The comparisons accounted for executable names in guides and temporary worker directories in reports. They kept source names, line numbers, revisions and Lua tracebacks intact. Checking the unsaved revision left the file on disk unchanged. On Apple Silicon, 18 sanitized checks and 35 process tests passed.

At `8d6fc06`, a plugin must declare `agent = true` and a result type for a read-only command. To grant access, list its exact name in `plugin_commands` under `[agent]`. Each call uses the last successfully loaded source and a filtered editor snapshot. Changing the source on disk after loading left the active commands unchanged.

The Apple Silicon [tool comparison](../tests/parity/agent_tools.py) included 17 command replies among 273 total. It checked arguments, typed results, denied UI effects and nested symbols at three UTF-16 positions.

At `8d6fc06`, Apple Silicon and Debian x86-64 under QEMU each passed 226 tests per runtime configuration, 347 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. AppKit and Wine smoke tests passed.

### Agent edits and unsaved work

At `9a67adc`, **both native Codex and editor-only mode can edit and save files.** Setting `native_codex = false` restricts Codex to editor tools, which now include `write_file` and `apply_edits`.

Clean files save automatically. K1 rejects edits that would overwrite unsaved work. If the edits do not overlap, the dialog offers three choices.

| Keys in the dialog | Result |
| --- | --- |
| `u` | Apply the edit and keep both sets of changes unsaved. |
| `Right`, then `Enter` | Save both sets of changes. |
| `n` | Decline the edit. |

The choice applies to this file and conversation until a save or rename. Back in the editor, `u` undoes the transaction in the buffer. Use `:w` to save the undo. [Conflict tests](../tests/agent_writes_test.py) changed the file while a decision was pending and checked that a late answer preserved both versions.

On Apple Silicon, the [write comparison](../tests/parity/agent_writes.py) matched 58 screens, 103 replies and 15 sets of file bytes and permissions against Rust Red. It normalized temporary paths, spinner frames and elapsed time. The separate editor tool suite matched 221 replies and 14 final screens. Both used local fixtures.

Apple Silicon and Debian x86-64 under QEMU each passed 224 runtime tests per configuration, 342 process tests, 22 keyboard cases and 63 terminal replays at `9a67adc`. The installed Linux package repeated all 63 successfully. AppKit input checks and the Windows smoke test under Wine also passed.

### Workspace scans, directories and checked saves

At `4992b5d`, workspace scans skip ignored directories before reading any rules inside them. This removed seven extra paths from the [scan fixture](../tests/agent_tools_test.py). An explicitly named read can still use a matching exception inside that directory. Across seven alternating runs listing the same 1,422 files, median time fell from 237.02 ms at `b04f471` to 10.91 ms.

At `b01a2dd`, Agent editor tools can create directories on Unix without changing the active buffer. The [comparison](../tests/parity/agent_tools.py) included 21 directory checks and matched 221 replies and 14 final screens in total. The checks cover existing directories, invalid paths and requests from a previous turn.

At `1b6c155`, the workspace save path checks the file and parent directory before replacing the file atomically. The [save tests](../tests/agent-tools.k1) cover stale snapshots, hard links and a parent replaced by a symlink. These checks exercise the file operation in isolation.

The first Debian run caught a cursor update before the theme picker repainted the editor. At `0d38544`, the [theme test](../tests/plugin_test.py) waits for the editor frame before checking its color. Debian x86-64 under QEMU passed 219 tests per runtime configuration, 335 process tests, 22 keyboard cases and 63 terminal replays. The installed package passed all 63 replays again.

### Agent navigation and inline comments

At `b04f471`, setting `native_codex = false` under `[agent]` restricts Codex to editor tools. These can still read eligible files and unsaved text, open a split, change the selection and annotate source. Comments stay in memory for the current session. Adding or removing one leaves the source and its undo history unchanged.

Use `Space ] c` and `Space [ c` to move between comments, `Space v` to inspect one and `] i` or `[ i` to cycle through overlaps. Redoing an edit above a comment now checks its final range before marking it stale.

On Apple Silicon, the expanded [tool comparison](../tests/parity/agent_tools.py) matched 194 replies and 12 final screens in total. That includes 43 annotation replies. A [separate comparison](../tests/parity/annotations.py) matched 96 screens across navigation, dialogs, edits, undo and redo. The [ownership test](../tests/annotations.k1) ran 270 cycles. Restoring comments after restart and linking them from the transcript remain open.

Apple Silicon passed 213 runtime tests per configuration, 333 process tests, 22 keyboard cases and 63 terminal replays. Benchmarks and AppKit input and frame capture checks also passed. The extracted GTK package and Windows smoke test under Wine passed at `b04f471`.

### Reading the workspace from an Agent conversation

At `12960aa` and `1582f1c`, the first four read tools report editor state, list files, search the workspace and read file contents. Window IDs remain stable across split changes. [Local checks](../tests/agent_tools_test.py) cover unsaved selections, revision checks, line limits and excluded files.

The [tool comparison](../tests/parity/agent_tools.py) matched Rust Red on all 110 replies and seven final screens on Apple Silicon. It included failed requests and checked that reading another file left the active view unchanged. The fixture exercised these four tools only.

At `1582f1c`, Apple Silicon and Debian x86-64 under QEMU each passed 207 runtime tests per build mode, 330 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again. The Mac benchmarks passed. The Windows smoke test passed under Wine and the Intel Mac cross-build passed signature checks.

### Previewing and continuing an earlier session

At `f6ef991`, open `:AgentSessions` or press `Alt-S` in the pane. Use `Tab` to change scope, `Alt-P` to preview the last exchange and `Esc` to restore your draft. **The preview hides attached editor context. Continuing sends the original message text, including that context, to a new thread.** A failed read or transfer keeps the old thread and draft.

On Apple Silicon, all 54 [session browser screens](../tests/parity/agent_sessions.py) and 53 requests to the local fixture matched Rust Red. The comparison covered five resizes. The [lifetime tests](../tests/agent-sessions.k1) repeated 48 cycles. Directly rejoining the old thread and reading older compressed metadata remained open at this revision.

Apple Silicon and Debian x86-64 under QEMU each passed 202 runtime tests per configuration, 328 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully. The Windows smoke test passed under Wine.

### Changing the Agent model and starting a new thread

At `0eb40b5`, use `:AgentModel` before a question or `Alt-M` inside the pane to choose a model and reasoning effort. Opening the picker can query provider metadata. Changing models during a response leaves that turn running.

At `3314db4`, closing and reopening the pane preserves the draft. `Alt-C` clears the visible transcript while keeping the current thread and queued input. `Alt-N` starts a new thread and interrupts an active turn on the old one. The next prompt goes to the new thread.

- **Model selection.** On Apple Silicon, all 30 [model screens and cursor positions](../tests/parity/agent_models.py) matched Rust before, during and after a turn. The local fixture received four matching settings updates, including one it rejected.
- **Conversation controls.** All 53 [lifecycle screens](../tests/parity/agent_lifecycle.py) matched, including mouse targets, focus and the Follow toggle. The test checked which prompts and interrupts reached each thread. The [later Follow comparison](#following-edits-and-reviewing-changed-files) exercised the edit previews.
- **Regression checks.** At `3314db4`, 16 conversation tests and 48 [reset cycles](../tests/conversation.k1) passed. The comparison also matched 77 Agent draft frames, 144 inline prompt and style checkpoints, 25 history screens, 19 restored screens and 26 release controls.
- **Platform checks.** At `0eb40b5`, Apple Silicon and Debian x86-64 under QEMU each passed 198 tests per runtime configuration, 321 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 again.

### Agent conversations and workspace trust

At `624b99c`, press `Space A` to draft a Codex question. **Enter submits the prompt and eligible editor context, which can include unsaved text.** Native Codex asks for trust in the current workspace first. It can change files outside Red’s undo history. When native Codex is off, the editor tools still support [navigation and comments](#agent-navigation-and-inline-comments) and, since `9a67adc`, [file edits](#agent-edits-and-unsaved-work).

At `232de54`, trust applies to the canonical workspace path. Declining keeps the draft and sends no turn. `Ctrl-C` stops the current turn and holds queued follow-ups. Use `:AgentSendQueued` to resume them or `:AgentDiscardQueued` to drop them.

On Apple Silicon, the draft tests ran offline and the conversation tests used a local app-server fixture.

- **On screen**, all 77 [draft frames](../tests/parity/agent_prompt.py) and 55 [conversation frames](../tests/parity/conversation.py) matched Rust Red, including cursor positions, trust prompts, refusal and returning to the editor.
- **At the server**, eight `turn/start` requests matched after normalizing the temporary project path. The selection case sent only the selected text as source context. The unsaved case included the edited text.
- **Coverage limits.** Live accounts and the full tool protocol remain unverified.

The run also passed 49 Rust reference tests. At `624b99c`, Apple Silicon and Debian x86-64 under QEMU each passed 195 tests per K1 runtime configuration, 317 process tests, 63 terminal replays and 22 keyboard cases. The installed Linux terminal repeated all 63 replays. The packaged GTK binary matched the build and passed draft isolation, paste and menu checks under Xvfb.

A hidden AppKit window exercised a Japanese draft, menu undo and redo, and a simulated late paste. The Intel Mac cross-build passed signature checks. Wine covered the Windows console, private sessions and desktop capture.

### Completion data and build directories

At `fe3fa21`, K1 began copying decoded completion data [directly into its destination arena](../services/value.k1). Apple Silicon passed 50 focused process tests, 117 completion frames and the status checks. With the pinned compiler, a dot in the checkout directory name could break generated JSON decoders. The [reproduction](../meta/k1_wishlist.md#language-gaps) at `2875a37` compares the same inputs in three directory names.

### Plugin pickers and clipboard warnings

At `ef0d9df`, compact plugin pickers share layout with the command palette and scroll without splitting graphemes. At `8d9f65b`, ordinary local yanks stopped warning when the clipboard was off. [Explicit clipboard writes](../tests/workspace_test.py) still warn.

### Desktop text input and accessibility

At `22999f8`, when an input method commits text, the desktop editor inserts it literally in one undo step. The [desktop tests](testing.md#check-the-desktop-app) inserted and undid an ASCII `i`, Japanese text and a combined emoji. They passed on AppKit, Windows under Wine and both the built and unpacked GTK app.

At `8015e39`, AppKit exposes the visible text, selection and focus through its [accessibility interface](../desktop/accessibility.k1). The checks covered a selection with a combining mark and a wide glyph, its screen bounds and the position returned by a click. The screenshots matched and all 20 Revide tests passed. Live VoiceOver navigation and switching input methods remain untested.

Apple Silicon and Debian x86-64 under QEMU each passed 187 tests per runtime configuration, 304 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 replays successfully. The Apple Silicon ZIP and DMG passed smoke tests. Intel Mac coverage stopped at cross-building and package inspection. Windows coverage used a cross-build and Wine.

### Stopping a macro when a plugin cannot proceed

At `87a9cc4`, Vim macros and mapped actions wait for the plugin to reply. Both editors stopped recorded keys after a plugin edit and allowed a mapped save. **K1 stops playback on a denied or busy command.** In the pinned Rust version, later keys could still delete text and write the file. K1 kept the original bytes in the [denial comparison](../tests/parity/macro_plugins.py).

[Local tests](../tests/macro_plugin_test.py) also covered nested playback, interruption, resize and reconnect. Apple Silicon matched all 1,263 per-key states. Both Apple Silicon and Debian x86-64 under QEMU passed 184 runtime tests per build mode, 304 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed all 63 replays again.

### Saving an inline draft without sending it

At `bafdb34`, open an inline prompt with `Space i`. **Enter sends the nonempty instruction and target text to the configured provider.** To preview the full context first, set `inline_context_preview = true` and send with `Ctrl-S`. Applying a proposed edit still requires a separate decision.

Press `Esc` to edit, discard or save a draft in memory. Reopen it with `Space H` or click its marker. A draft follows its source when earlier lines move. Changing the target itself blocks submission. [Process tests](../tests/assist_test.py) checked the displayed prompt, exactly one submitted instruction and selection, and that unsent drafts stayed out of exports and recovery snapshots.

At `3c342b8`, dialogs began sharing layout rules and selection colors derived from the active theme. On Apple Silicon at `bafdb34`, the [prompt comparison](../tests/parity/inline_prompt.py) matched all 132 screens and caret positions plus 12 style checks across light and dark themes. Opening, saving and discarding drafts never invoked the test provider. A [lifetime check](../tests/inline-history.k1) repeated the draft cycle 48 times. Live provider behavior remains unverified.

The same revision matched 25 history screens, 19 restored history screens, 26 release controls and 117 completion screens. Apple Silicon and Debian x86-64 under QEMU each passed 182 tests per runtime build, 292 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package passed another 63 replays, and the OpenSSH trial passed. The Mac desktop build and benchmarks passed.

### Keeping inline proposals in the right split

At `62667d5`, only the split that started an inline request can apply its proposal, even when another split shows the same buffer. The [regression tests](../tests/assist_test.py) check that switching back allows approval and undo, and that late or reordered replies cannot replace the acknowledged provider turn. All 29 [window screens](../tests/parity/windows.py) and the [link navigation checks](../tests/parity/links.py) passed.

### Reconnecting after a client drops

At `da55da8`, the [filter comparison](../tests/parity/jobs.py) disconnected the terminal client while a shell filter was still running. Both Rust Red and K1 finished the filter, accepted a new client in the same session and showed the filtered draft. Undo and redo worked after reconnection. The saved file stayed unchanged. This check used local session clients.

**Two OpenSSH disconnects.** The [transport trial](testing.md#reconnect-after-losing-a-terminal) used the `da55da8` driver and the `5d28258` K1 binary inside an isolated Debian x86-64 guest. The same session owner survived one disconnect during an offline inline request and another during a filter. Reverting the assisted edit and undoing the revert preserved a later human edit and the original request IDs. Only the explicit save changed the file. Shutdown removed the session socket, PID file and token.

- **Inline edits at `2c9e499`.** The undo transaction now records the originating session and request. All 19 [restored history screens](../tests/parity/inline_recovery.py) matched. Both editors undid the K1-approved edit and retained the transaction, session and request IDs.
- **Lua plugins at `a7872d7`.** Switching buffers cancels a stale handler without unloading the plugin or losing the next command. The [plugin checks](../tests/plugin_test.py) passed 14 paired repetitions.
- **Platform checks at `5d28258`.** Apple Silicon and Debian x86-64 under QEMU each passed 179 tests per runtime configuration, 285 process tests, 22 keyboard cases and 63 terminal replays. The installed Linux package repeated all 63 successfully. Apple Silicon also passed all 1,263 per-key comparisons, both directions of the session protocol, AppKit checks and benchmarks.

### Reading release notes offline

At `6dadd26`, `:whats-new` and `:changelog` open the installed release notes immediately. The panel requests updates for the installed version by default. Set `fetch_release_notes = false` to keep it offline.

Both editors matched all 26 [control checkpoints](../tests/parity/release_notes.py) using their own versions and release text. Four [local tests](../tests/release_notes_test.py) covered a published response, timeout, cancellation and links without contacting a live release service. Apple Silicon passed 177 tests per runtime configuration, 283 process tests, 22 keyboard cases and 63 terminal replays. The AppKit checks and benchmarks passed.

### Guided tour progress

At `e07456e`, the guided tour waits for `:tutorial next` after undoing the first practice edit with `u` and after closing the theme browser. Set `tutorial_auto_advance = true` to advance automatically at both steps.

On Apple Silicon, the [tour comparison](../tests/parity/welcome.py) matched the starter configuration, all 22 guided progress checkpoints and all nine quick-tour checkpoints. These checks compare saved progress. Individual tutorial screens still need comparison.

At `e07456e`, Apple Silicon and Debian x86-64 under QEMU each passed 173 tests per runtime configuration, 279 process tests, 22 keyboard protocol cases and 63 terminal replays. The installed Linux package passed all 63 replays again.

### Diagnostics, wrapping and scrolling

At `bc8a53d`, the editor indexes each new set of diagnostics by line and replaces the old index with the messages. The [shared layout](architecture.md) places the caret, mouse targets and diagnostic text using the same wrapped column. With `breakindent`, continuation rows keep their indentation without adding spaces to the file. With wrapping off, use `zs` and `ze` to bring the cursor column to either edge.

Apple Silicon comparisons against Rust Red matched all three sets of checks.

- **Position and input.** All 105 [terminal screens](../tests/parity/positions.py) matched across mouse clicks, horizontal scrolling, wrapped indentation, tabs and emoji.
- **Diagnostic display.** All 42 [controlled screens](../tests/parity/diagnostics.py) matched, including severity signs, inline notes, colors, italics and status counts.
- **Live completion.** The [clangd comparison](../tests/parity/clang_completion.py) matched all eight settled screens in both default asynchronous and synchronous modes. Both editors completed `value.radius`, updated the diagnostics through undo and redo, and wrote identical C files without modifying the originals.

**Platform checks at `bc8a53d`.** Apple Silicon passed 173 runtime tests per build mode, 277 process tests, 63 terminal replays, 22 keyboard protocol cases and the benchmark suite. After `386e42c` isolated [test preferences](../tests/linux_desktop.py) from recovery data, the GTK app passed both directly and after installation under QEMU. Intel Mac binary checks and a second Wine smoke test passed. Native Intel Mac and Windows sessions remain unverified.

### Typing while completion results arrive

At `839113b`, words from open buffers and language-server suggestions share one menu while Insert mode stays active. K1 computes [matched characters](../services/skim.k1) for visible labels on demand. If you keep typing before a reply arrives, `5a8a8b2` adjusts validated UTF-16 edit ranges for the new prefix.

On Apple Silicon, the comparisons against Rust Red covered the following cases.

- **Word completion.** All 117 [terminal screens](../tests/parity/completion.py) matched, including popup colors, bold matches, selection, undo and redo. This included rapid typing after a search with completion enabled.
- **Delayed replies.** A [local server](../tests/parity/completion_server.py) held replies while the user typed, selected a word or dismissed the menu. All 33 screens matched, including styled popup cells. Both editors saved identical bytes in eight files and sent the same positions and trigger information in six requests.
- **Live language server.** With `clangd`, both editors completed `value.radius`, supported undo and redo, and saved identical bytes. Diagnostic rendering still differed at this revision.

**Typing latency.** Keeping an empty filter available for Backspace reduced the 95th percentile from 4.857 ms to 0.312 ms in one 10 MiB, 80×24 [completion benchmark](testing.md#measure-interactive-work). The slowest sample afterward was 4.345 ms. The timer stops when the typed glyph reaches the terminal stream, before the display draws it.

**Platform checks at `839113b`.** Apple Silicon and Debian x86-64 under QEMU each passed 171 runtime tests per build mode, 277 process tests and 63 terminal replays. Linux verified the package checksums and repeated all 63 replays after installation. Apple Silicon passed 22 keyboard protocol cases and the signed AppKit checks for input, undo, the project tree and frame capture. Four cross-built binaries passed checks for Intel macOS and Windows. Wine covered file and console operations, session ownership, plugins, desktop input and frame capture.

### Cursor positions and attached sessions

At `503aaad`, the status line counts graphemes while mouse targets and the visible cursor use display cells. Apple Silicon matched all 17 [position screens](../tests/parity/positions.py) and 1,263 per-key states. A [project search check](../tests/plugin_test.py) at `f5f09cd` verifies that the byte offset after a wide character lands on the right text and that typing inserts there.

At `8854525`, a K1 client attached to Rust Red asks for background frames every 100 ms. This removes a delay of up to three seconds while idle. K1 session owners already send frames when they change. Both directions of the version 5 protocol and all 20 [session tests](../tests/session_test.py) passed.

### Search highlights and remapped keys

Mapping `zn` to `MoveRight` left stale highlights because the editor reported the final `n` as a repeat search. At `4da03ba`, plugins receive the action that the editor actually ran. The [Lua event test](../tests/plugin_test.py) checks movement, UTF-16 positions, search, clearing and mode changes in order.

On Apple Silicon, [search background colors](../tests/parity/search_views.py) matched Rust on 80 screens at `6439df6` and all 90 at `85edf1c` after adding mapped motions. The checks include the block caret, current and secondary matches, both themes and the search plugin enabled or disabled. The rapid typing case disabled completion to keep the next row visible. Interaction with the completion popup remained open at this revision.

- **At `6439df6`**, all 30 command grids matched. Apple Silicon and Debian x86-64 under QEMU each passed 166 runtime tests per build mode, 273 process tests and 63 terminal replays. The installed Linux package repeated all 63 successfully. Apple Silicon also passed 22 keyboard protocol cases and an AppKit check covering input, undo, the project tree and frame capture.
- **At `85edf1c`**, all 30 command grids matched again, and 49 process tests and focused sanitizer checks passed. The [palette](../screen/palette.k1) now takes its capacity from the renderer’s color roles.

**Memory and redraws.** The [lifetime test](../tests/lifetimes.k1) alternated two searches for 24 scans of 512 hits each. Reserved bytes stayed constant, and the live arena count returned to baseline after teardown. Across four paired [benchmark runs](testing.md#measure-interactive-work) on Apple Silicon with a Debian guest running, the median for 100,000 movement and redraw events was 1,679.5 ms at `5ee1dca` and 1,687.5 ms at `85edf1c`. Both used 68,808 scratch bytes and 4,394 retained frame bytes. Six terminal runs saved all 384 typed glyphs.

### Command palette layout

At `b287d7f`, all 30 [terminal text grids](../tests/parity/command_views.py) matched Rust across four sizes, with the input at the top or bottom. The checks covered plugin categories, search and shortcut help. All 17 [visible choices](../tests/parity/discovery.py) matched and 34 macOS process tests passed. The caret color and active search highlight still differed at this revision.

### Matching Rust Red’s default keys

The port now targets Rust Red’s defaults, with K1 additions available by opt-in. Starting at `12f3bd3`, Vim Normal mode leaves `"` unbound. Typing `"ap` appends a literal `p` in both editors. Set `vim_register_prefix = true` to paste from register `a` with `"ap` or yank to the clipboard with `"+y`.

The previous defaults produced 34 mismatches across [12 quote-key sequences](../tests/parity/register-compat.json). The [per-key comparison](../tests/parity/editor.py) now runs every sequence with the same defaults. All 1,263 states matched. The [opt-in shortcuts](../tests/workspace_test.py) have separate tests. The focused run passed 59 process tests and two sanitizer checks.

On Debian x86-64 under QEMU, `560a4bc` passed 165 runtime tests in each of three configurations and 272 process tests. The package checksum matched and the installed terminal passed all 63 replays.

### Managing language packs from the editor

At `beb3b8f`, open `:plugins` to search the catalog or choose **Add custom source** for a local pack. With the catalog unavailable, [both editors](../tests/parity/language_packs.py) installed, disabled, re-enabled and removed the same local pack. The source manifest stayed unchanged.

Native grammar approval covers the exact bytes shown for review. All 24 package and catalog tests passed. The [manager tests](../tests/package_test.py) include rejecting a changed release or grammar and preserving a command typed during a slow download.

At `beb3b8f`, Apple Silicon and Debian x86-64 under QEMU each passed 164 tests per runtime configuration, 270 process tests and 63 terminal replays. Linux verified the package checksum and repeated all 63 replays against the installed terminal. Apple Silicon also passed 22 keyboard cases. The Windows x64 GNU build passed its smoke test under Wine.

### Ex commands and saved files

At `61ddb9c`, all 87 [Ex command screens](../tests/parity/ex_commands.py) matched Rust Red, including messages and cursor positions for buffer changes, splits, ranges and joins. Both editors passed 12 new [terminal replays](../tests/ex-pty.json) checking saved bytes. For example, a ranged join followed by undo restored the original caret and a file without a final newline kept that property.

The same revision matched 29 window screens and 1,263 per-key states, including 63 with `vim_register_prefix = false`. On Apple Silicon, each runtime build passed 163 tests, alongside 263 process tests and 63 terminal replays.

### Reloading language rules with unsaved edits

At `97d224a`, run `:languages reload` after changing file detection, indentation, comments, grammars or language servers. The [comparison](../tests/parity/languages.py) edited a Buildfile, loaded a rule, tried an invalid replacement and then loaded a valid one. Both editors kept the draft and its undo history. The old comment rule still worked after the failed reload.

Apple Silicon and Debian x86-64 under QEMU each passed 161 runtime tests per build mode and 263 process tests. Linux also passed the archive checksum check and all 51 terminal replays before and after installation.

### What the comparison inventory counts

The [historical evidence](../tests/parity/evidence.json) below belongs to Rust Red `705bf1bd`. Later catalogs contain [6,203 entries at `8d4f5bb0`](#testing-the-updated-rust-editor), [6,235 at `9aeaae7e`](#editor-inventory-at-9aeaae7e), [6,242 at `ec516f8d`](#editor-inventory-at-ec516f8d), [6,259 at `a9af0d1f`](#editor-inventory-at-a9af0d1f) and [6,308 at `80d78e10`](#current-editor-inventory). The entries cover overlapping workflows, commands and tests, so they cannot measure a percentage of the port completed. The four blocked checks cover terminal and desktop builds on Intel Macs and native Windows.

| Revision | Editor entries | Partial | Unverified | Blocked |
| --- | ---: | ---: | ---: | ---: |
| `a9c0d86` | 6,172 | 2,812 | 3,356 | 4 |
| `5547cdb` | 6,172 | 2,709 | 3,459 | 4 |
| `88e19a8` | 6,172 | 2,669 | 3,499 | 4 |
| `199fb22` | 6,172 | 2,480 | 3,688 | 4 |
| `4ab50a2` | 6,172 | 2,448 | 3,720 | 4 |
| `c021333` | 6,172 | 2,415 | 3,753 | 4 |
| `68c5366` | 6,172 | 2,335 | 3,833 | 4 |
| `6597bd8` | 6,172 | 2,287 | 3,881 | 4 |
| `a13ba45` | 6,172 | 2,205 | 3,963 | 4 |
| `5631549` | 6,172 | 2,161 | 4,007 | 4 |
| `8637cbb` | 6,172 | 2,091 | 4,077 | 4 |
| `3dbf9c6` | 6,172 | 2,008 | 4,160 | 4 |
| `6611929` | 6,172 | 1,927 | 4,241 | 4 |
| `fbddd14` | 6,172 | 1,872 | 4,296 | 4 |
| `9e7f385` | 6,172 | 1,814 | 4,354 | 4 |
| `cd936f6` | 6,172 | 1,742 | 4,426 | 4 |
| `5bbf7fc` | 6,172 | 1,706 | 4,462 | 4 |
| `a90ce0f` | 6,172 | 1,626 | 4,542 | 4 |
| `1e8e467` | 6,172 | 1,556 | 4,612 | 4 |
| `af10d69` | 6,172 | 1,535 | 4,633 | 4 |
| `da1f9fd` | 6,172 | 1,502 | 4,666 | 4 |
| `33705c0` | 6,172 | 1,473 | 4,695 | 4 |
| `9ae9b13` | 6,172 | 1,431 | 4,737 | 4 |
| `217883e` | 6,172 | 1,399 | 4,769 | 4 |
| `97fd05f` | 6,172 | 1,338 | 4,830 | 4 |
| `b2f5bef` | 6,172 | 1,301 | 4,867 | 4 |
| `c6b8c2b` | 6,172 | 1,292 | 4,876 | 4 |
| `1852fbf` | 6,172 | 1,285 | 4,883 | 4 |
| `5b9467d` | 6,172 | 1,275 | 4,893 | 4 |
| `07abb8b` | 6,172 | 1,268 | 4,900 | 4 |
| `cdbbee6` | 6,172 | 1,262 | 4,906 | 4 |
| `d7fb0f0` | 6,172 | 1,245 | 4,923 | 4 |
| `0549c23` | 6,172 | 1,240 | 4,928 | 4 |
| `bfb4d50` | 6,172 | 1,211 | 4,957 | 4 |
| `5d8e5a1` | 6,172 | 1,165 | 5,003 | 4 |
| `ad7ad8b` | 6,172 | 1,130 | 5,038 | 4 |
| `f6923b1` | 6,172 | 1,111 | 5,057 | 4 |
| `7898ca6` | 6,172 | 1,061 | 5,107 | 4 |
| `9483b28` | 6,172 | 1,054 | 5,114 | 4 |
| `a78fb14` | 6,172 | 1,024 | 5,144 | 4 |
| `97b5bac` | 6,172 | 998 | 5,170 | 4 |
| `e4c49ee` | 6,172 | 959 | 5,209 | 4 |
| `1960a42` | 6,172 | 918 | 5,250 | 4 |
| `27ed6b6` | 6,172 | 898 | 5,270 | 4 |

At `a9c0d86`, the historical inventory added 103 partial records for Vim multi-cursor editing, undo branches, repeat and paste. Five records changed and 2,254 stayed unchanged. All 28 test references resolved across four revisions. These results apply to `705bf1bd` only.

At `5547cdb`, the historical inventory added 40 partial records, refreshed `GenerateCommitMessage` and kept 2,218 records unchanged. All 45 distinct test references resolved across 11 revisions. No status carried over to `8d4f5bb0`.

At `88e19a8`, the inventory added 189 partial records for Vim navigation, registers, structural queries, plugin controls and RPC. All 2,030 earlier records stayed unchanged. The 45 distinct test references resolved across seven revisions.

At `199fb22`, 32 new partial records covered RPC documents, text panels and pickers. All 1,998 earlier records stayed unchanged. The 20 distinct test references resolved across four revisions.

At `4ab50a2`, the inventory added 33 partial records and refreshed 12. The other 1,953 records stayed unchanged. The 55 distinct test references in these changes resolved across seven revisions.

At `c021333`, the inventory added 80 partial records, refreshed six and preserved 1,879 unchanged. All 65 distinct test references in the updates resolved across nine revisions.

At `68c5366`, the inventory added 48 partial records for timers, plugin status, reloads and dependencies. All 1,837 earlier records stayed unchanged. The 29 distinct test references resolved across seven revisions.

At `6597bd8`, 82 new partial records and an updated `GetBufferText` record left 1,754 earlier records unchanged. All 29 distinct test references resolved at the cited revisions.

At `a13ba45`, the inventory added 44 partial records and refreshed four test references after the offline Lua helper moved. The other 1,707 records stayed unchanged. All 26 distinct test references resolved at their cited revisions.

At `5631549`, 70 new partial records preserved all 1,641 earlier records. All 26 distinct test references resolved at the cited revisions.

At `8637cbb`, 83 additional partial records preserved all 1,558 prior records. The 39 distinct test references resolved at the cited revisions. At `3dbf9c6`, the inventory added 81 partial records and refreshed seven existing records. All 50 distinct test references in those changes resolved at their cited revisions.

At `9e7f385`, the upstream Rust Red branch still pointed to `705bf1bd`. The update added 72 partial records and preserved the previous 1,292. At `5bbf7fc`, 80 new partial records left all 1,176 earlier records unchanged. One record can cover multiple catalog entries.

The earlier inventory at `809b87c` counted all 6,654 entries before the scope change. It recorded 800 partial, 5,850 unverified and four blocked.

### Reopening an inline conversation

At `52c6ab7`, press `Space H` to search saved inline conversations. Restoring a session marks interrupted requests as cancelled without resending them. Set `persist_inline_history = false` to skip restoring history and omit it from the next snapshot.

Use `:InlineHistoryExport trail.json` to save a private copy. The export refuses to overwrite an existing file or follow a symlink. The [recovery tests](../tests/inline_history_test.py) also check that deleting a conversation requires confirmation.

On Apple Silicon, both editors produced the same 25 [offline history screens](../tests/parity/inline.py) across three terminal sizes. They exported empty histories as identical JSON files with mode `0600` and refused to overwrite them. All 19 [restored history screens](../tests/parity/inline_recovery.py) matched in isolated tmux sessions, including search and cancelling deletion. The exports preserved the resolved state. These tests made no live provider requests.

**Continuing a conversation.** At `ede46ab`, `r` continued a conversation and `R` prepared a recheck. The preview showed the target and up to four earlier turns before `Ctrl-S` sent the request. The [send default changed at `bafdb34`](#saving-an-inline-draft-without-sending-it). [Terminal tests](../tests/assist_test.py) checked both the preview and the submitted text. Disabling persistence kept live history available and left it out of new snapshots. Existing exports and snapshots stay on disk.

**Undo across editors.** A local provider proposed an edit that K1 recorded after approval. Rust Red and K1 each reopened the saved transaction and undid it without contacting the provider again. The exported history retained the transaction ID and marked the edit as undone.

### Following a name across files

With `:explore on`, follow a name to its definition, move between references and retrace your jumps in the active pane. The same sidebar shows headings in Markdown files. At `872eada`, all 26 [Explore screens](../tests/parity/explore.py) matched Rust Red on Apple Silicon, including the drawn and native cursor positions. The cases cover mouse targets, shortcut help, dimming, explicit types and the jump history within a file.

**Project and review scope.** At `a93cec7`, `:explore index` scans the project and `:explore pr HEAD~1` focuses on changes since the parent commit. In [isolated sessions](../tests/parity/explore_project.py), both editors found the same cross-file references and review changes. The 26 local screens still matched. [Additional checks](../tests/explore_test.py) passed for cancellation, navigation through unsaved edits and keeping the previous index after an error.

**Large files.** Explore stalled on a 1.4 MB Rust file when the highlighter ran out of time. Above 48 KiB, Rust Red uses a background thread. At `e680bcf`, K1 [resumes parsing](../services/explore-buffer.k1) between input frames for bundled grammars and drops stale results after an edit or buffer switch.

**Limits.** Explore uses syntax and spelling. Use `gd` for language-server navigation. A project scan considers up to 400 files of at most 512 KiB each.

### Process and platform checks

**Child processes.** On macOS and systems with glibc 2.34 or later, language servers and shell jobs no longer inherit unrelated file descriptors from the launcher. This prevents a child from keeping a pipe open after the editor closes it. The [shell regression](../tests/child_test.py) failed before `3231de8` and passed afterward on Apple Silicon.

Apple Silicon and Debian x86-64 under QEMU passed the checks in each row. Runtime counts apply to each ordinary, optimized and sanitized build.

| Revision | Runtime per build | Process | Terminal replays | Keyboard |
| --- | ---: | ---: | ---: | ---: |
| `ede46ab` | 159 | 258 | 51 | 22 |
| `e680bcf` | 157 | 249 | 51 | 22 |
| `872eada` | 154 | 245 | 51 | 22 |

At `872eada` and `e680bcf`, the Apple Silicon runs built the desktop app and verified its signature. The Linux runs checked the archive and repeated all 51 replays against the installed terminal. At `872eada`, the installed terminal also passed its self-check.

**Windows under Wine.** The [smoke test](../tests/windows_smoke.py) passed at `872eada` and `ede46ab`. The first run checked the GNU terminal and desktop binaries, including input, undo and a capture of the project tree. Native Windows testing remains open.

### Checking and rebuilding after an edit

After a one-line version change, the K1 terminal at `2c40666` took **0.23 seconds to check and 0.75 seconds to build**. The [field log](../meta/k1_fieldlog) records the commands, first runs and source counts.

At `2c40666`, first runs including setup took 6.25 seconds to check, 6.60 seconds to build and 12.82 seconds to build with optimization. All six edited executables printed the expected version. No guest or parallel K1 build ran during the December 25 sample recorded at `fe294ec`. The one-minute load average rose from 7.15 to 10.25. This revision includes changes beyond the POSIX terminal work at `e91ca03`, so the measurements cannot isolate the effect of removing libuv.

At `2a7787d`, first runs including setup took 6.63 seconds to check, 6.82 seconds to build and 12.69 seconds to build with optimization. All six edited executables printed the new version. No guest or parallel K1 build ran during the December 25 sample recorded at `7ea9be1`. The one-minute load average rose from 7.31 to 12.77.

At `d706b65`, first runs including setup took 6.82 seconds to check, 6.58 seconds to build and 12.33 seconds to build with optimization. All six edited executables printed the new version. No guest or other project build ran during the sample recorded at `ab5fee0`. The one-minute load average rose from 5.20 to 19.27.

At `e248fa5`, first runs including setup took 7.08 seconds to check, 6.56 seconds to build and 12.53 seconds to build with optimization. All six edited executables printed the new version. No guest or parallel build ran during the sample recorded at `6a1749f`. The one-minute load average rose from 3.93 to 12.03.

At `e7ec808`, first runs including setup took 8.03 seconds to check, 6.85 seconds to build and 13.41 seconds to build with optimization. All six edited executables printed the new version. No guest or parallel build ran during the sample recorded at `9d8f133`. The one-minute load average rose from 5.40 to 22.51.

At `8b2ef79`, first runs including setup took 6.89 seconds to check, 6.60 seconds to build and 12.60 seconds to build with optimization. All six edited executables printed the new version. The sample recorded at `332dd11` ran without a guest or another build. The one-minute load average rose from 4.32 to 9.91.

At `167e75c`, first runs including setup took 7.09 seconds to check, 6.62 seconds to build and 12.48 seconds to build with optimization. All six edited executables printed the expected version. The sample recorded at `e87c112` ran without a guest or parallel K1 build. The one-minute load average rose from 4.66 to 14.15.

At `6008499`, first runs including setup took 6.80 seconds to check, 6.46 seconds to build and 12.29 seconds to build with optimization. All six edited executables printed the new version. After correcting an initial log parsing error, the measurements recorded at `bf536f8` were independently checked. No virtual machine or parallel K1 build ran. Some tests overlapped the sample. The one-minute load average rose from 2.63 to 16.14.

At `c139922`, first runs including setup took 8.85 seconds to check, 9.21 seconds to build and 16.68 seconds to build with optimization. All six rebuilt executables printed their edited versions. The measurements recorded at `f43d8d2` ran without a guest or another K1 build. The host’s one-minute load average rose from 8.71 to 14.13.

**High host load at `279f8da`.** The timings recorded at `0c9cc20` overlapped a separate terminal comparison. No guest or parallel build ran. The host’s one-minute load average rose from 40.65 to 54.20. All six rebuilt executables printed their edited versions. The different host loads limit comparisons between these two revisions.

The measurements at `731887a` cover `2d46c8a`. No guest or concurrent project build ran. All six rebuilt executables printed their edited versions. The host’s one-minute load average rose from 6.61 to 16.47.

The measurements for `03bf849`, recorded at `7a6de4b`, ran without a guest or another project build. Each rebuilt executable reported its edited version. The host’s one-minute load average rose from 13.34 to 33.27. These samples cannot isolate the effect of the code changes on build time.

At `b409895` and `3dff23c`, no guest or parallel project build ran. Each rebuilt executable reported the expected version. The host’s one-minute load average rose from 14.08 to 24.57 at `b409895` and from 14.15 to 16.83 at `3dff23c`.

| Terminal revision | Check | Build | Optimized build |
| --- | ---: | ---: | ---: |
| K1 `2c40666` | 0.23 s | 0.75 s | 4.29 s |
| K1 `2a7787d` | 0.23 s | 0.77 s | 4.18 s |
| K1 `d706b65` | 0.23 s | 0.75 s | 4.19 s |
| K1 `e248fa5` | 0.22 s | 0.74 s | 4.12 s |
| K1 `e7ec808` | 0.23 s | 0.72 s | 4.14 s |
| K1 `8b2ef79` | 0.22 s | 0.72 s | 4.14 s |
| K1 `167e75c` | 0.22 s | 0.74 s | 4.16 s |
| K1 `6008499` | 0.21 s | 0.72 s | 4.14 s |
| K1 `c139922` | 0.25 s | 0.85 s | 4.47 s |
| K1 `279f8da` | 0.57 s | 2.75 s | 29.84 s |
| K1 `2d46c8a` | 0.22 s | 0.73 s | 6.94 s |
| K1 `03bf849` | 0.31 s | 0.94 s | 6.18 s |
| K1 `b409895` | 0.21 s | 0.72 s | 5.08 s |
| K1 `3dff23c` | 0.27 s | 0.88 s | 7.70 s |
| K1 `6e1a2e3` | 0.20 s | 0.69 s | 4.71 s |
| K1 `b3bc6a2` | 0.20 s | 0.70 s | 4.52 s |
| K1 `ce4e158` | 0.20 s | 0.72 s | 4.25 s |
| K1 `a9ae439` | 0.20 s | 0.65 s | 4.03 s |
| K1 `895bc61` | 0.40 s | 1.16 s | 10.69 s |
| K1 repeat `895bc61` | 0.20 s | 0.68 s | 4.67 s |
| K1 `73bcdb0` | 0.20 s | 0.67 s | 4.34 s |
| K1 `4dfcd92` | 0.20 s | 0.66 s | 4.04 s |
| K1 `b875916` | 0.19 s | 0.62 s | 3.54 s |
| K1 `56996ff` | 0.19 s | 0.62 s | 5.21 s |
| K1 `cc18d5c` | 0.18 s | 0.62 s | 3.54 s |
| K1 `b129ec7` | 0.18 s | 0.61 s | 3.35 s |
| K1 `c442c48` | 0.18 s | 0.60 s | 3.31 s |
| K1 `3990594` | 0.31 s | 0.71 s | 3.32 s |
| K1 `608b9b9` | 0.17 s | 0.60 s | 3.12 s |
| K1 `f564f53` | 0.17 s | 0.60 s | 3.23 s |
| K1 `be85cab` | 0.18 s | 0.56 s | 3.04 s |
| K1 `44ec59e` | 0.25 s | 0.69 s | 6.65 s |
| K1 `f0bd7d1` | 0.17 s | 0.57 s | 3.18 s |
| K1 `03dc752` | 0.21 s | 0.59 s | 4.13 s |
| K1 `09e19d2` | 0.16 s | 0.51 s | 2.77 s |
| K1 `2d0ff5c` | 0.16 s | 0.49 s | 2.65 s |
| K1 `8015e39` | 0.13 s | 0.40 s | 1.98 s |
| K1 `85edf1c` | 0.15 s | 0.47 s | 2.10 s |
| K1 `e680bcf` | 0.14 s | 0.40 s | 1.82 s |
| K1 `c85c9c5` | 0.14 s | 0.38 s | 1.99 s |
| K1 `8998cbe` | 0.13 s | 0.38 s | 1.87 s |
| Rust Red `705bf1bd` | 4.30 s | 7.61 s | 64.31 s |

These are medians of three runs on the same Apple M5 Max with normal caching. With no edits at `2c40666`, checking took 0.23 seconds, building took 0.74 seconds and an optimized build took 2.76 seconds. The three optimized version edits took 7.18, 4.29 and 4.28 seconds. The edit changed K1’s entry point and Rust’s library. The editors cover different features, so the table measures the time a developer waits in each project.

**Two samples of the same revision.** In the first run at `895bc61`, host load rose and inventory checks overlapped the final measurements. In the repeat recorded at `0eee965`, no other project builds, tests, guest or verification tasks were running. Host load average still rose from 11.41 to 29.24. Each rebuilt binary reported the expected version. The difference between these samples cannot establish a change in compiler performance.

At `895bc61`, the three optimized edits took 15.35, 10.69 and 9.97 seconds in the first sample and 6.79, 4.67 and 4.56 seconds in the repeat. With no edits, check, build and optimized build took 0.40, 1.13 and 5.48 seconds initially and 0.20, 0.68 and 2.61 seconds on repeat.

For `73bcdb0`, the Linux guest and other project builds were idle. A short shell completion check ran during the measurements. For `b875916`, the Windows guest was idle and no other builds were running. Each edited build reported the expected new version.

**Paired follow-up.** A separate trial warmed both K1 builds and alternated which ran first in seven pairs of optimized edits. The medians were 4.98 seconds at `f0bd7d1` and 5.88 seconds at `44ec59e`. Subtracting the older time from the newer time within each pair gave a median difference of **+0.23 seconds**. The newer revision was slower in four of seven pairs. Machine load also varied, so these samples cannot isolate the cost of the code changes.

**Full checks used a separate method.** The [uncached K1 checks](../tools/check_time.py) below exclude native setup and test code. Each time is the median of five runs. Physical line counts include tests, comments and blank lines.

At `2c40666`, the uncached checks excluded 6.201 seconds for terminal setup and 6.661 seconds for desktop setup. With test code included, the median checks took 270 ms and 278 ms respectively.

At `2a7787d`, the uncached checks excluded 5.884 seconds for terminal setup and 6.215 seconds for desktop setup. With test code included, the median checks took 270 ms and 266 ms respectively.

At `d706b65`, the uncached checks excluded 5.960 seconds for terminal setup and 6.759 seconds for desktop setup. With test code included, the median checks took 272 ms and 267 ms respectively.

At `e248fa5`, the uncached checks excluded 5.907 seconds for terminal setup and another 1.619 seconds for desktop setup. With test code included, the median checks took 260 ms and 266 ms respectively.

At `e7ec808`, the uncached checks excluded 5.934 seconds for terminal setup and another 1.610 seconds for desktop setup. With test code included, the median checks took 259 ms and 262 ms respectively.

At `8b2ef79`, the uncached checks excluded 5.839 seconds for terminal setup and another 1.674 seconds for desktop setup. With test code included, the median checks took 259 ms and 258 ms respectively.

At `167e75c`, the uncached checks excluded 5.890 seconds for terminal setup and another 1.606 seconds for desktop setup. With test code included, the median checks took 259 ms and 280 ms respectively.

At `6008499`, the uncached checks excluded 5.969 seconds for terminal setup and another 1.626 seconds for desktop setup. With test code included, the median checks took 265 ms and 272 ms respectively.

At `c139922`, the uncached checks excluded 8.321 seconds for terminal setup and another 1.445 seconds for desktop setup. With test code included, both median checks took 255 ms.

At `279f8da`, the uncached checks excluded 37.195 seconds for terminal setup and another 4.245 seconds for desktop setup. With test code included, the median checks took 588 ms and 526 ms respectively.

At `2d46c8a`, the uncached checks excluded 11.435 seconds for terminal setup and another 2.182 seconds for desktop setup in the same export. With test code included, the median checks took 365 ms and 359 ms respectively.

At `03bf849`, the uncached checks excluded 11.883 seconds for terminal setup and another 1.719 seconds for desktop setup in the same export. With test code included, the median checks took 292 ms and 278 ms respectively.

At `b409895`, the uncached checks excluded 8.536 seconds for terminal setup and another 1.588 seconds for desktop setup in the same export. With test code included, the median checks took 245 ms and 242 ms respectively.

At `3dff23c`, the uncached checks excluded 8.436 seconds for terminal setup and another 1.585 seconds for desktop setup in the same export. With test code included, the median checks took 242 ms and 246 ms respectively.

The measurements at `6e1a2e3`, `b3bc6a2`, `ce4e158` and `a9ae439` also ran without a guest or another project build. Each rebuilt executable reported its changed version.

At `6e1a2e3`, the uncached checks excluded 8.302 seconds for terminal setup and another 1.556 seconds for desktop setup in the same export. With test code included, the median checks took 237 ms and 236 ms respectively.

At `b3bc6a2`, native setup included the Wuffs decoder and miniz encoder. It took 8.312 seconds for the terminal and another 2.056 seconds for the desktop in the same export. Including test code, the median checks took 233 ms and 234 ms respectively.

At `ce4e158`, native setup took 6.225 seconds for the terminal and another 1.513 seconds for the desktop in the same export. Including test code, the median checks took 236 ms and 232 ms respectively.

At `a9ae439`, native setup took 6.210 seconds for the terminal and another 1.549 seconds for the desktop in the same export. Including test code, the median checks took 240 ms and 250 ms respectively.

With test code included at `895bc61`, the median check took 394 ms for the terminal and 413 ms for the desktop in the first sample, then 253 ms and 249 ms on repeat. At `73bcdb0`, these checks took 236 ms and 272 ms respectively. At `4dfcd92`, they took 233 ms and 227 ms.

With test code included, desktop checks at `b129ec7` took 215, 322, 414, 349 and 316 ms. The 322 ms median came from a wide range of times, making a trend hard to establish.

| Revision | K1 lines | C and Objective-C lines | Terminal check | Desktop check |
| --- | ---: | ---: | ---: | ---: |
| `2c40666` | 137,088 | 4,608 | 259 ms | 262 ms |
| `2a7787d` | 134,804 | 4,547 | 256 ms | 253 ms |
| `d706b65` | 134,168 | 4,500 | 256 ms | 249 ms |
| `e248fa5` | 132,302 | 4,500 | 244 ms | 242 ms |
| `e7ec808` | 131,625 | 4,500 | 240 ms | 243 ms |
| `8b2ef79` | 130,882 | 4,500 | 240 ms | 247 ms |
| `167e75c` | 129,666 | 4,479 | 246 ms | 240 ms |
| `6008499` | 129,197 | 4,479 | 249 ms | 246 ms |
| `c139922` | 125,372 | 4,450 | 244 ms | 269 ms |
| `279f8da` | 123,119 | 4,446 | 502 ms | 474 ms |
| `2d46c8a` | 121,277 | 4,424 | 336 ms | 348 ms |
| `03bf849` | 120,581 | 4,424 | 309 ms | 266 ms |
| `b409895` | 118,866 | 4,424 | 233 ms | 228 ms |
| `3dff23c` | 116,310 | 4,402 | 225 ms | 230 ms |
| `6e1a2e3` | 115,265 | 4,402 | 229 ms | 230 ms |
| `b3bc6a2` | 113,669 | 4,352 | 220 ms | 222 ms |
| `ce4e158` | 111,269 | 4,344 | 224 ms | 222 ms |
| `a9ae439` | 108,385 | 4,260 | 220 ms | 233 ms |
| `895bc61` | 107,400 | 4,260 | 376 ms | 396 ms |
| Repeat `895bc61` | 107,400 | 4,260 | 240 ms | 239 ms |
| `73bcdb0` | 105,669 | 4,260 | 225 ms | 225 ms |
| `4dfcd92` | 100,761 | 4,260 | 227 ms | 245 ms |
| `b875916` | 98,362 | 4,260 | 212 ms | 213 ms |
| `56996ff` | 96,698 | 4,260 | 230 ms | 236 ms |
| `cc18d5c` | 95,180 | 4,260 | 212 ms | 211 ms |
| `b129ec7` | 92,745 | 4,260 | 206 ms | 212 ms |
| `c442c48` | 90,989 | 4,260 | 203 ms | 204 ms |
| `3990594` | 89,646 | 4,260 | 201 ms | 208 ms |
| `608b9b9` | 87,807 | 4,260 | 202 ms | 202 ms |
| `f564f53` | 86,322 | 4,260 | 205 ms | 202 ms |
| `be85cab` | 83,524 | 4,260 | 196 ms | 196 ms |
| `44ec59e` | 80,483 | 4,260 | 220 ms | 255 ms |
| `f0bd7d1` | 77,943 | 4,260 | 230 ms | 237 ms |
| `03dc752` | 74,580 | 4,051 | 202 ms | 202 ms |
| `09e19d2` | 70,510 | 4,051 | 192 ms | 186 ms |
| `2d0ff5c` | 67,468 | 4,017 | 183 ms | 186 ms |
| `8015e39` | 51,495 | 3,888 | 160 ms | 166 ms |
| `85edf1c` | 48,505 | 3,640 | 163 ms | 162 ms |
| `e680bcf` | 45,337 | 3,640 | 161 ms | 162 ms |
| `c85c9c5` | 43,522 | 3,629 | 159 ms | 161 ms |

Rust took a median of 16.64 seconds to recheck all 21 first-party terminal packages with incremental compilation off. Cargo reused external dependencies. This Rust run excluded Revide and tests.

The Rust compiler read 387 first-party files containing 380,756 physical lines. Excluding tests and code disabled by the selected macOS configuration leaves an estimated 249,000 lines. Both counts include comments and blank lines and exclude macro expansion.

### Large Markdown outlines

A file with 2,700 headings exposed slow outline updates on Linux. The [regression test](../tests/markdown_test.py) navigates to the last heading, adds a new one without saving and finds it in the outline. It checks that the file on disk stays unchanged.

## 20 December 2026

### Markdown in split windows

Two panes can show the same Markdown file differently. One can reveal the source while the other aligns a table or displays a formula. Clicking a rendered character takes you back to its position in the source.

- [Tables at `e14cdfd`](https://github.com/fcoury/red-k1/commit/e14cdfd7f2e3b0a7efcb16278d1b815d145f2063) matched Rust across 22 Markdown states and 13 narrow table screens, including caret positions.
- [Frontmatter and formulas](https://github.com/fcoury/red-k1/commit/88dc0cd7b8dd9d5477b9d360c11242a8a8223885) use the same per-pane controls. Tests check that changing the display leaves the file intact.
- [Block rendering at `c85c9c5`](https://github.com/fcoury/red-k1/commit/c85c9c5c96e13ea78a0ba6ca30a9afad050858a2) matched 17 full screens at different widths. These covered frontmatter, math, display toggles and sample Mermaid diagrams. Graphs with cycles or edges that skip a level show their source.

These [comparisons](../tests/parity/evidence.json) ran on Apple Silicon. Image protocols, additional diagrams and some styling still need work.

### Why the first K1 check took 7.87 seconds

[Issue #5](https://github.com/fcoury/red-k1/issues/5) asked how much time K1 spent checking the source. The first run included native setup. In a separate fresh build, setup alone took **6.75 seconds**.

At [`8998cbe`](https://github.com/fcoury/red-k1/commit/8998cbeade2df6cef171ddf4974ef8eb19ac9689), the project had 41,121 lines of K1 and 3,636 lines of C and Objective-C, including tests, comments and blank lines. On an Apple M5 Max with K1 v2026.12.02, five uncached runs per command gave these median times **after setup**.

| Target | Full check | Check including test code, skipping runtime tests |
| --- | ---: | ---: |
| Terminal | 200 ms | 161 ms |
| Desktop | 190 ms | 183 ms |

**Keep embedded assets in the app.** Moving them into a submodule changed the median after a one-line edit from 140 ms to 136 ms across seven pairs. The ranges overlapped. More importantly, a cached check missed an invalid asset manifest. The [wishlist](../meta/k1_wishlist.md#language-gaps) describes how to reproduce the cache miss.

### What changed in the K1 code

| Issue | Decision | Example |
| --- | --- | --- |
| [#1 · Wishlist](https://github.com/fcoury/red-k1/issues/1) | Keep [concrete requests](../meta/k1_wishlist.md) for the language, standard library and third-party packages. | Track files read at compile time so editing a listed asset invalidates the cache. |
| [#2 · K1 features](https://github.com/fcoury/red-k1/issues/2) | Review compile-time values, generated code, expression macros and abilities at each milestone. | The [palette](../screen/palette.k1) computes all 256 sRGB channel values at compile time. |
| [#3 · Field log](https://github.com/fcoury/red-k1/issues/3) and [#6 · Language focus](https://github.com/fcoury/red-k1/issues/6) | Record K1 language wins and losses, line counts and timings in the [field log](../meta/k1_fieldlog). Keep editor comparisons here. | Explore's record update preserves two fields, but the old owner still needs to clear the copied arena handle. |
| [#4 · Native code](https://github.com/fcoury/red-k1/issues/4) | [Call C directly from K1](architecture.md#where-k1-calls-native-code) when the types and lifetimes are clear. | K1 passes Lua strings with explicit lengths and closes the VM. C still handles callbacks, allocation and protected calls. |

### What matched Rust and where K1 differed on 20 December

- **Editing.** At [`5637fac`](https://github.com/fcoury/red-k1/commit/5637facd5cebd49a8c0ae33ff353543358cfc217), 1,200 default per-key states matched Rust. Another 63 matched with `vim_register_prefix = false`. All 29 split-window grids matched, including cursor positions. A separate [panel comparison](../tests/parity/panels.py) matched all 16 NeoTree positions and preference snapshots.
- **Helix and plugins.** All 240 Helix scenarios matched across 5,556 key events. The [plugin comparison](testing.md#compare-plugin-runs) ran 39 bundled tests and compared scripted sessions for all 13 packages. The full plugin API remains open.
- **Vim registers at `5637fac`.** K1 enabled register prefixes by default. Typing `"ap` pasted from register `a`. With `vim_register_prefix = false`, K1 instead appended a literal `p`, matching [Rust Red at `705bf1bd`](https://github.com/codersauce/red/issues/533).
- **Guided tour.** The original comparison matched 18 of 20 checkpoints. K1 advanced after Undo and after closing the theme picker. Rust stayed on each step. The [later comparison](#guided-tour-progress) checks both transitions explicitly.

### Platforms and services

- **Linux.** At [`5421d01`](https://github.com/fcoury/red-k1/commit/5421d0194a4c6ea07c763e370b6e1156fc28036f), 148 runtime tests passed in each of the ordinary, optimized and sanitized builds. The build and installed package passed 234 process tests and 51 terminal replays.
- **Windows and Intel Macs.** The Windows x64 smoke test passed under Wine. Intel Mac packages passed static checks. Both still need native launch and input tests.
- **Copilot.** Both editors used a local provider to compare saved choices, device confirmation, displayed suggestions and accepted edits. Live sign-in still needs testing.
- **Remaining gaps on 20 December.** Other provider tests also used local fixtures. Built-in SSH transport, the full agent conversation pane and some desktop features remained open.

### Earlier milestones

- **[Style review](style-review.md).** The review covered all 89 original K1 files. Apple Silicon and Linux x86-64 passed the before-and-after checks. The recorded terminal output and caret positions matched.
- **Memory ownership.** The [arena migration](arena-review.md) grouped data by how long the editor needs it and removed 44 manual heap frees. After typing 256 bytes, committing the edit returned pending undo storage from 904 used bytes to zero.
