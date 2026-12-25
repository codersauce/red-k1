# Dependency notices

The original editor, test inputs, Lua examples, logo and themed presentation derive from [codersauce/red](https://github.com/codersauce/red) under its [MIT license](LICENSE). The K1 editor is a new implementation. Rust Red and Vimlet are not linked into the editor.

| Component | Version or source | License files |
|---|---|---|
| Linux desktop icons and macOS disk image background | [Red release assets at 705bf1bd](https://github.com/codersauce/red/tree/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/packaging/revide) | [Red](LICENSE) |
| [K1](https://github.com/kolemannix/k1) and core support routines | v2026.12.02 | [K1](licenses/k1.txt), [musl](licenses/musl.txt), [Ryu](licenses/ryu.txt), [libbacktrace](licenses/libbacktrace.txt) |
| Leaf Markdown frontmatter and pie charts | Adapted through [Red’s Markdown renderer](https://github.com/codersauce/red/blob/705bf1bd203f49d99aeedd9468bad19a1ffa54bd/src/editor/markdown_frontmatter.rs) | [MIT](licenses/leaf-MIT.txt) |
| [Skim matching algorithm](https://github.com/lotabout/fuzzy-matcher) | K1 port of fuzzy-matcher 0.3.7 scoring | [MIT](licenses/fuzzy-matcher.txt) |
| [libuv](https://github.com/libuv/libuv) | K1's vendored 1.52.1, used by earlier POSIX builds | [libuv](licenses/libuv.txt), [additional notices](licenses/libuv-extra.txt) |
| [unicode-linebreak](https://github.com/axelf4/unicode-linebreak) | 0.1.5, repacked Unicode 15 line break tables | [Apache 2.0](licenses/unicode-linebreak.txt) |
| [utf8proc](https://github.com/JuliaStrings/utf8proc) | v2.12.0 | [utf8proc and Unicode data](licenses/utf8proc.md) |
| [tomlc17](https://github.com/cktan/tomlc17) | 93f6a3e | [tomlc17](licenses/tomlc17.txt) |
| [Red themes](runtime/themes/THIRD_PARTY.md) | Upstream theme catalog | [Theme notices](runtime/themes/licenses/) |
| [Helix text object queries](runtime/queries/felix/README.md) | 25.07.1, via Red | [MPL 2.0](runtime/queries/felix/LICENSE) |
| [Vim structural queries](runtime/queries/textobjects/README.md) | nvim-treesitter-textobjects 851e865, adapted by Red | [Apache 2.0](runtime/queries/textobjects/LICENSE.Apache-2.0) |
| [tmux syntax](https://github.com/neovim/neovim/blob/v0.12.6/runtime/syntax/tmux.vim) by Eric Pruitt | Neovim v0.12.6 via Red’s [keywords](https://github.com/codersauce/red/blob/80d78e105c2412f0e28e207764455e62c98f24f0/src/highlighter/tmux-keywords.txt) and [fixtures](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0/tests/fixtures/tmux) | [Neovim and Vim notices](licenses/neovim.txt) |
| [Neovim](https://github.com/neovim/neovim) filetype registry and tests | v0.12.6 via [Red](https://github.com/codersauce/red/tree/80d78e105c2412f0e28e207764455e62c98f24f0/crates/red-filetype) | [Neovim and Vim notices](licenses/neovim.txt) |
| [PCRE2](https://github.com/PCRE2Project/pcre2) | 10.49 | [PCRE2](licenses/pcre2.md) |
| [Lua](https://www.lua.org/) and [json.lua](https://github.com/rxi/json.lua) | 5.5.1 and dbf4b2d | [Lua](licenses/lua-MIT.txt), [Lua sources](licenses/lua-src.txt), [json.lua](licenses/json-lua.txt) |
| [miniz](https://github.com/richgel999/miniz/tree/174573d60290f447c13a2b1b3405de2b96e27d6c) | 3.1.0, in-memory PNG encoder for terminal graphics | [MIT](licenses/miniz.txt) |
| [Wuffs](https://github.com/google/wuffs-mirror-release-c/tree/04a296e3ba98e00bcf0476f23a996e409eddc5c6) | 0.4.0-alpha.13+4116.20261212, PNG, JPEG and GIF decoders | [MIT](licenses/wuffs.txt) |
| [Tree-sitter Blood](https://github.com/anomalyco/tree-sitter-blood/tree/53868306130cb4039580b2d12bf9d57684f93ab8) | Parser and scanner from `53868306`, highlight and editing queries from [Red](https://github.com/codersauce/red/tree/a9af0d1feee8557da3e30a3a2dbe9032c2eae77c/src/queries) | [MIT](licenses/tree-sitter-blood.txt) |
| [Tree-sitter](https://github.com/tree-sitter/tree-sitter) and grammars | [Version and checksum list](vendor/sources.json) | [Runtime and grammar notices](licenses/) |

Language servers and model providers are separate installations. The Claude integration uses the flags in the [Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference).
