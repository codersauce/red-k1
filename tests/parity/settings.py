"""Compare recovered settings, ordered CLI overrides and config diagnostics."""

import argparse
from difflib import unified_diff
import json
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from launch import ROOT, invoke

OVERRIDES = [
    "theme=",
    "=42",
    "test xx=1",
    "a..x=3",
    "'thing.foo'=true",
    "lsp.enabed=true",
    "lsp.servers.foo.nope=2",
    "lsp.servers.foo.command=foo-lsp",
    "lsp.format_on_save=false",
    "formatting.on_save=true",
    "search.warp=true",
    "search.ignorecase=1",
    "scrolloff=-1",
    "scrolloff=513",
    "scrolloff=x",
    "wrap=1",
    "wrap=maybe",
    "theme=false",
    "theme=missing.json",
    "theme=onedark.json",
    'keys.normal.F12.OpenPicker=["Plain",["z","j"],99]',
    'keys.normal.F12.OpenPicker=["Plain",["a"],2147483648]',
    'keys.normal.F12.OpenLivePicker=["Live",["alpha"],0,{}]',
    'keys.normal.F12.OpenLivePicker=["Live",["alpha"],-5,{initial_selection="alpha"}]',
    'keys.normal.F12.OpenLivePicker=["Live",["row"],1,{presentation="compact"}]',
    'keys.normal.F12.OpenLivePicker=["Live",["row"],1,{presentation="wide"}]',
    'keys.normal.F12.OpenLivePicker=["Live",["row"],1,{unknown=true}]',
    'keys.normal.F12.Picked=["row",823]',
    "editing_model=emacs",
    "editing_model=helix",
    "agent.backend=claude",
    "agent.adapter=claude",
    "agent.weird=true",
    "languages.rust.indent_width=0",
    "languages.rust.bad=7",
    "languages.rust.formatter.command=abc",
    "plugins.bad=unknown.lua",
    "disabled_plugins=['git']",
    "keys.normal.q=quit",
    "keys.normal.q=Quit",
    "language.rust.indent_width=6",
    "key_hints.delay_ms=x",
    "updates.mode=invalid",
    "updates.language_tools=true",
    "updates.language_tools=unknown",
    'keys.normal.F6={PluginManagerTrustConsent="demo"}',
    'keys.normal.F6={PluginManagerTrustConfirmed={package="demo",digests={}}}',
    'keys.normal.F6={PluginManagerCatalogInstall={catalog_url="x",package={},trust_native_grammars=true}}',
    "keys.normal.F6={PackageDecision=[1,true]}",
    'keys.normal.F6={ShowProgress={token="compile",value=false}}',
    'keys.normal.F6={ShowProgress={token=5,value=true}}',
    'keys.normal.F6={ShowProgress={token="7",value={kind="begin",message="test"},lspClient={name="rs",workspaceRoot="/empty"}}}',
    'keys.normal.F6={ShowProgress={token=-1,value={}}}',
    'keys.normal.F6={ShowProgress={token=true,value={}}}',
    'keys.normal.F6={ShowProgress={token=3.0,value={}}}',
    'keys.normal.F6={ShowProgress={token=4}}',
    'keys.normal.F6={ShowProgress={value="label"}}',
    'keys.normal.F6={ShowProgress={token="running",value=true,message=1}}',
    'keys.normal.F6={ShowProgress={token="running",value={},cancellable=1}}',
    'keys.normal.F6={ShowProgress={token="running",value={},percentage="30"}}',
    'keys.normal.F6={ShowProgress={token=9,value="x",percentage=0.5}}',
    'keys.normal.F6={ShowProgress={token="text",value=true,lspClient={name="rs"}}}',
    'keys.normal.F6={ShowProgress={token="case",value=true,lspClient={name="rs",workspace_root="bad"}}}',
    'keys.normal.F6={ShowProgress={token="unknown",value=true,unknown_key="xyz"}}',
    'keys.normal.F6={ShowProgress={token=12,value={extra=7},percentage=25,lspClient={name="s",workspaceRoot="/",extra=true}}}',
    'keys.normal.F6={ShowProgress={token="n",value=[false,5],kind=false}}',
    'keys.normal.F6={ShowProgress={token="a",value=true,title=8}}',
    "keys.normal.F6={StartFormatOperator=3}",
    'keys.normal.F6={ReplaceCharsAtCursor={character="雪",count=1}}',
    'keys.normal.F6={ReplaceCharsAtCursor={character="雪a",count=2}}',
    'keys.normal.F6={ReplaceCharsAtCursor={character="A",count=65536}}',
    'keys.normal.F6={ReplaceCharsAtCursor={character="Z"}}',
    'keys.normal.F6={TransformTextRange={range={start={line=0,character=1},end={line=2,character=0}},transform="Upper"}}',
    'keys.normal.F6={TransformTextRange={range={start={line=0,character=1},end={line=2,character=0}},transform="upper"}}',
    'keys.normal.F6={TransformTextRange={transform="Lower"}}',
    'keys.normal.F6={InsertText={x=0,y=1,content={kind="Charwise",text="a"}}}',
    'keys.normal.F6={InsertText={x=0,y=1,content={kind="Blockwise",text="b",multi_cursor_segments=["b","c"]}}}',
    'keys.normal.F6={InsertText={x=-1,y=1,content={kind="Charwise",text="a"}}}',
    'keys.normal.F6={InsertText={x=0,y=1,content={kind="Linewise"}}}',
    'keys.normal.F6={InsertText={x=0,y=1,content={kind="charwise",text="a"}}}',
    'keys.normal.F6={InsertText={x=0,y=1,content={kind="Charwise",text="a",multi_cursor_segments=[5]}}}',
    'keys.normal.F6={InsertLineAt=[1,"two"]}',
    'keys.normal.F6={InsertLineAt=[1]}',
    'keys.normal.F6={DeleteRange=[1,2,3,4]}',
    'keys.normal.F6={DeleteRange=[1,2,3]}',
    "keys.normal.F6={JoinLinesInRange={start_line=3,end_line=4,keep_spaces=false}}",
    "keys.normal.F6={JoinLinesInRange={start_line=-1,end_line=2,keep_spaces=true}}",
    "keys.normal.F6={JoinLinesInRange={start_line=1,end_line=3}}",
    "keys.normal.F6={FormatTextRange={start={line=0,character=1},end={line=2,character=0}}}",
    "keys.normal.F6={ToggleCommentRange={start={line=2,character=1}}}",
    "keys.normal.F6={DeleteTextRange={start={line=0,character=-1},end={line=2,character=1}}}",
    "keys.normal.F6={YankLinewiseRange={start={line=0,character=0},end={line=2}}}",
    "commenting.text_width=-1",
    "commenting.auto_wrap=true",
    "languages.rust.text_width=0",
    'keys.normal.F6={LanguageTool=[2,"Apply"]}',
    "cursor.insert=bad",
    "diagnostics.gutter_signs=false",
    "tabstop=0",
    "tabstop=10000",
    "vartabstop=[2,0]",
    "shiftwidth=-1",
    "softtabstop=-25",
    "plugin_permissions.agent.x=1",
    "revide.font.size=10",
    "plugin_config.abc.x=true",
    "log_file=nonexistent/file.log",
    'plugin_config."a.b".value=red',
    'plugin_config."a=b".value=on',
    "statusline.left=['mode', 'filename']",
    "commenting.languages.rust=// %s",
    "clipboard.max_bytes=262145",
    "clipboard.copy_on_select=false",
    "clipboard.copy_on_select=42",
    "languages.rust.grammar.builtin=rust",
    "languages.blood.grammar.builtin=blood",
    "languages.blood.lsp.command=missing-blood-server",
    "lsp.servers.blood.command=missing-blood-server",
    "commenting.languages.blood=// %s",
    "keys.normal.F6={SearchKeyboardShortcuts='close window'}",
    "languages.rust.tabstop=3",
    "languages.rust.lsp.command=nonexistent",
    'keys.normal." ".x={PluginCommand="Mock"}',
    "keys.normal.x=['MoveDown','MoveUp']",
    "keys.normal.x={EnterMode='Insert'}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=2},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=3,column_encoding='utf-16'},'vertical']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=6,column_encoding='utf8-byte'},'horizontal']}",
    "keys.normal.F6={OpenLocation=[{line=1,column=2},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=-1},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=true,column=2},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=2,extra=0},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=2,column_encoding='byte'},'current']}",
    "keys.normal.F6={OpenLocation=[{path='d.txt',line=1,column=2},'unknown']}",
]

# The older Rust location lookup can select a quoted value or comment.
# Require the precise old position and K1's actual assignment key, as well
# as the complete diagnostic, exit status and any other captured files.
PLUGIN_INLINE = "[plugin_config]\nbarbecue={separator=42,show_file=false,other=10}\nx={}\ny=[1,2]\nz=false"
INLINE = {
    PLUGIN_INLINE: ("separator", ""),
    'search = { ignorecase = 7 }': ("ignorecase", ""),
    'search = { ignorecase = 7 } # "ignorecase"': ("ignorecase", ":1:31"),
    'search = { ignorecase = "ignorecase" }': ("ignorecase", ":1:25"),
}


def check_location(doc, rust, k1):
    key, old = INLINE[doc]
    before, field, _ = doc.partition(key)
    assert field == key
    line = before.count("\n") + 1
    col = len(before.split("\n")[-1].encode()) + 1
    path = "<config>/config.toml"
    original = f"{path}{old}: CFG102 error at "
    position = f"{path}:{line}:{col}: CFG102 error at "
    assert k1[0] == 1 and k1[1].startswith(position), k1
    if rust != k1:
        assert rust == (1, original + k1[1][len(position):], *k1[2:]), (rust, k1)


DOCUMENTS = [
    "",
    "typo=42",
    "wrap='yes'",
    "wrap='yes'\nscrolloff=2\nrelative_line_numbers=true\nfoo=0",
    "bad = [",
    "[",
    "[\n",
    "[a.",
    "[key=",
    "[foo bar",
    "[]",
    "[[plugin]",
    "   [revide.cursor  # missing bracket",
    "theme=bogus",
    'theme="absent.json"',
    'log_file="nowhere/unwritable.log"',
    "indent_width=5",
    "scrolloff=-2",
    "scrolloff=65536",
    "scrolloff=750",
    "tabstop=0",
    "tabstop=-1",
    "softtabstop=-50",
    "shiftwidth=0",
    "vartabstop=[2,3]",
    "[search]\nignorecase=true\nwrong=false",
    "[agent]\nenv={OK=42}",
    "[agent]\ncommand=123",
    "[agent]\nbackend='claude'",
    "[agent]\nadapter='claude'",
    "[plugins]\nfoo='missing.lua'",
    "[plugins]\nbarbecue=false",
    "disabled_plugins=['git','agent']",
    "[plugin_permissions.git]\nprocess=7",
    "[lsp]\nenabled='yes'",
    "[lsp.servers.test]\ncommand='missing-bin'",
    "[lsp.servers.rust]\ncommand=123",
    "[languages.rust]\nindent_width=2",
    "[languages.rust]\nextensions=['rs','rkx']",
    "[languages.rust]\nfile_extensions=['rs','rkx']",
    "[languages.foo]\ninterpreters=['sample']",
    "[languages.try]\ncomment='// invalid'",
    "[languages.rust.lsp]\nserver='bad'",
    "[languages.rust.lsp]\ncommand='   '",
    "[lsp.servers.new]\ncommand='echo'\nenv={PATH='/not/a/bin'}",
    "[lsp.servers.new]\ncommand='echo'\nenv={PATH='/bin'}",
    "[languages.rust]\nindent_width=0",
    "[languages.rust]\nfoo=4",
    "[languages.rust]\ntabstop='x'",
    "[languages.rust.lsp]\ncommand='example'",
    "[lsp]\nformat_on_save=false",
    "[keys.normal]\nx='unknown_action'",
    "[keys.normal]\nq='quit'",
    "[keys.wrong]\na='quit'",
    "[updates]\nmode='bad'",
    "[clipboard]\nbackend='bad'",
    "[picker.icons]\nstyle='ascii'",
    "[appearance]\nmode='bad'",
    "[statusline]\nleft=['mode']",
    "[formatting]\nprovider='abc'",
    "[revide]\nfont_size=14",
    "[plugin_config.weird]\nname=true",
    "plugin_config=3",
    "[plugin_config]\nlsp_symbols=3",
    "[plugin_config.lsp_symbols]\nicons=false",
    '[plugin_config.lsp_symbols.icons]\nenabled="yes"\n[plugin_config.lsp_symbols.icons.overrides]\nstruct="S"',
    '[plugin_config.git.signs]\nadd="A"\nchange=false\ndelete=2',
    '[plugin_config.git]\nsigns=[]\n[plugin_config.git.commit_generation]\nhistory_count="3"',
    "[plugin_config.git.commit_generation]\nhistory_count=3.5",
    *INLINE,
    'search = { "ignorecase" = 7 }',
    '[plugin_config."other.plugin"]\n"arbitrary.key"={enabled=true, names=["x","y"]}',
    "[plugin_config]",
    "show_diagnostics=false\nwrap=true\nediting_model='helix'",
    'theme="red-light.json"',
    '[languages.rust.formatter]\nname="Fmt"\ncommand="fmt"',
    '[keys.normal]\nx="MoveDown"\ny="unknown"\nq="Quit"',
    '[lsp.servers.rust]\ncommand="echo"',
    'tabstop=3\n[languages.rust]\ncomment="// %s"\nindent_width=2',
    'disabled_plugins=["git"]\n[lsp]\nenabled=false\n[lsp.servers.zz]\ncommand="bad"',
]


def scenarios():
    for raw in OVERRIDES:
        yield None, [raw]
    for doc in DOCUMENTS:
        yield doc, []
    yield "", ["wrap=2", "wrap=true"]
    yield "", ["tabstop=2", "tabstop=3", "shiftwidth=4", "lsp.enabld=true"]
    yield "", ["editing_model=helix", "editing_model=vim"]
    yield "editing_model='helix'\nscrolloff=9", ["wrap=true"]
    yield "tabstop=0\nwrap=false", ["tabstop=4", "wrap=true"]
    yield "wrap=[", ["wrap=false", "scrolloff=8"]
    yield "[lsp.servers.rust]\ncommand=7", ["lsp.enabled=true"]
    yield "[search]\nignorecase=true", ["search.smartcase=true"]
    yield "[formatting]\non_save=true", ["lsp.format_on_save=false"]
    yield "[keys.normal]\nx='MoveDown'", ["keys.normal.x=MoveUp"]
    yield "[plugin_config.lsp_symbols.icons.overrides]\nstruct='S'", [
        'plugin_config.lsp_symbols.icons.overrides.enum="enum-icon"',
        "plugin_config.lsp_symbols.icons.enabled=false",
    ]
    yield "[plugin_config.git.signs]\nadd='A'", ["plugin_config.git.signs.change=X"]


def shipped_settings():
    document = tomllib.loads((ROOT / "runtime/default_config.toml").read_text())
    del document["keys"]

    def walk(value, path=()):
        if isinstance(value, dict) and value:
            for key, child in value.items():
                yield from walk(child, (*path, key))
        else:
            # The pinned file has scalar, string-list and empty-table leaves.
            literal = json.dumps(value, ensure_ascii=False)
            key = ".".join(json.dumps(part) for part in path)
            yield f"{key}={literal}"

    fragments = list(walk(document))
    assert len(fragments) == 158 and document["clipboard"]["copy_on_select"] is True
    for item in fragments:
        yield item, []
        yield None, [item]


def compare(red, k1, group="all", strict=False):
    positions = 0
    total = 0
    failures = 0
    if group == "themes":
        inputs = [(None, [f"theme={file.name}"]) for file in sorted((ROOT / "runtime/themes").glob("*.json"))]
    elif group == "catalog":
        inputs = shipped_settings()
    else:
        inputs = scenarios()
    for doc, overrides in inputs:
        if group == "overrides" and doc is not None:
            continue
        if group == "files" and doc is None:
            continue
        flags = ("--print-config",) if group == "themes" else ("--print-config", "--check-config")
        for flag in flags:
            args = [flag]
            for raw in overrides:
                args.extend(["-c", raw])
            left = invoke(red, args, True, doc)
            right = invoke(k1, args, False, doc)
            total += 1
            if not strict and flag == "--check-config" and doc in INLINE and not overrides:
                check_location(doc, left, right)
                positions += left != right
                continue
            if left == right:
                continue
            failures += 1
            print(f"FAIL {flag} {doc!r} {overrides!r} (Red {left[0]}, K1 {right[0]})")
            for stream, label in ((1, "stdout"), (2, "stderr")):
                a, b = left[stream], right[stream]
                if a != b:
                    diff = unified_diff(
                        a.splitlines(keepends=True),
                        b.splitlines(keepends=True),
                        fromfile=f"red/{label}",
                        tofile=f"k1/{label}",
                        n=0,
                    )
                    print("".join(diff)[:590])
    print(f"{total-failures-positions}/{total} identical settings reports, {positions} separate location checks")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("red", type=Path)
    p.add_argument("--k1", type=Path, default=ROOT / "bin/red-k1")
    p.add_argument("--group", choices=["all", "files", "overrides", "themes", "catalog"], default="all")
    p.add_argument("--strict", action="store_true", help="Also require the original inline diagnostic positions")
    args = p.parse_args()
    compare(args.red.resolve(), args.k1.resolve(), args.group, args.strict)
