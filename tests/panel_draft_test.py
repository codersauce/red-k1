"""Exercise owner-specific snapshots using temporary editors and synthetic drafts."""

import json
from pathlib import Path
import tempfile
import unittest

from parity.lua_host import BINARY, with_plugin

PLUGIN = r"""
local red = require("red")
local saved
local function panel()
    red.ui.create_text_panel("notes",{
        side="left", width=35, title="Notes", composer={placeholder="Type here",rows=2}
    })
end
local function current(ctx)
    return ctx.editor.state().panels.panels[1].text.composer
end
red.command { name="NotesOpen", run=function(ctx)
    panel()
    red.ui.focus_text_panel_composer("notes")
end }
red.command { name="NotesCapture", run=function(ctx)
    saved=ctx.editor.state()
    ctx.storage.set("first",current(ctx))
end }
red.command { name="NotesResume", run=function(ctx)
    red.ui.focus_text_panel_composer("notes")
end }
red.command { name="NotesRestore", run=function(ctx)
    local result=ctx.editor.restore(saved)
    ctx.storage.set("same",{current=current(ctx),ok=result.restored})
end }
red.command { name="NotesReopen", run=function(ctx)
    red.ui.close_panel("notes")
    local result=ctx.editor.restore(saved)
    panel()
    ctx.storage.set("new",{current=current(ctx),ok=result.restored})
end }
red.on("editor:ready",function(ctx)
    ctx.storage.set("owner_ready",true)
end)
red.on("editor:panes_restore",function(ctx,event)
    ctx.storage.set("layout",event)
end)
red.lifecycle("before_exit",function(ctx,event)
    ctx.storage.set("end",event.panels)
end)
"""


DOCKED = """
local red = require("red")
red.command {name="OpenDraft", run=function()
    red.ui.create_text_panel("draft", {title="Draft", side="SIDE", width=10})
    red.ui.update_text_panel("draft", {
        {id="question", kind="user", format="plain", text=string.rep("word ", 40)}
    })
end}
red.command {name="HideDraft", run=function()
    red.ui.set_panel_visible("draft", false)
end}
red.command {name="RestoreDraft", run=function()
    red.ui.set_panel_visible("draft", true)
    red.ui.restore_panel_focus("draft")
    red.ui.focus_panel("draft")
end}
"""


class PanelDraftTest(unittest.TestCase):
    def test_docked_conversation_restores_focus_at_the_current_width(self):
        for side in ("top", "bottom"):
            with self.subTest(side=side), tempfile.TemporaryDirectory(prefix="rk-dock-") as tmp:
                root = Path(tmp).resolve() / "profile"
                with with_plugin(BINARY, False, root, DOCKED.replace("SIDE", side)) as (ed, _):
                    ed.sees("untouched")
                    ed.resize(80, 24)
                    ed.send(":OpenDraft\r", frame=False)
                    ed.wait(lambda: ed.screen.count("word") == 40)
                    for width in (80, 55, 96):
                        ed.send(":HideDraft\r", frame=False)
                        ed.wait(lambda: "word" not in ed.screen and "untouched" in ed.screen)
                        if width != ed.cols:
                            ed.resize(width, 24)
                        ed.send(":RestoreDraft\r", frame=False)
                        ed.wait(lambda: ed.cursor and ed.screen.count("word") == 40
                                and "word" in ed.lines.get(ed.cursor[1], ""))
                        self.assertLessEqual(ed.cursor[0], width)
                        ed.send("\x1b", frame=False)
                        ed.wait(lambda: ed.cursor and "untouched" in ed.lines.get(ed.cursor[1], ""))
                    ed.send("x", frame=False)
                    ed.wait(lambda: "[+]" in ed.screen and "untouched" not in ed.screen)
                    self.assertIn("ntouched", ed.screen)
                    ed.send("u", frame=False)
                    ed.sees("untouched")
                    self.assertEqual((root / "work/sample.txt").read_bytes(), b"untouched\n")

    def test_draft_restore_and_shutdown_respect_the_live_owner(self):
        with tempfile.TemporaryDirectory(prefix="red-owner-") as tmp:
            home = Path(tmp).resolve() / "editor"

            def text(panels):
                return panels["panels"][0]["text"]["composer"]

            with with_plugin(BINARY, False, home, PLUGIN) as (ed, read):
                # Only the worker can confirm that it registered its commands.
                self.assertIs(read("owner_ready"), True)
                ed.send(":NotesOpen\r", frame=False)
                ed.focused_panel_text("Type here")
                ed.send("é🌊 test", frame=False)
                ed.sees("é🌊 test")
                ed.send("\x17l", frame=False)
                ed.sees("│ é🌊 test")
                ed.send(":NotesCapture\r", frame=False)
                saved = read("first")
                self.assertEqual(saved, {"text": "é🌊 test", "cursor": 7})
                ed.send(":NotesResume\r", frame=False)
                ed.sees("› é🌊 test")
                ed.send("!", frame=False)
                ed.sees("test!")
                ed.send("\x17l", frame=False)
                ed.sees("│ é🌊 test!")
                ed.send(":NotesRestore\r", frame=False)
                self.assertEqual(read("same"), {"current": {"text": "é🌊 test!", "cursor": 8}, "ok": True})
                ed.send(":NotesReopen\r", frame=False)
                self.assertEqual(read("new"), {"current": saved, "ok": True})
                self.assertIsNone(text(read("layout")))
                ed.sees("é🌊 test")
            stored = home / "state/red-k1/plugin-observe.end.json"
            self.assertEqual(text(json.loads(stored.read_bytes())), saved)
