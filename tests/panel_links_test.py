"""Exercise local file links that must not change editor focus or disk bytes."""

from contextlib import contextmanager
from pathlib import Path
import tempfile
import unittest

from parity.panel_links import BINARY, BODY, FILE, SAMPLE, Case, plugin, prepare
from parity.lua_host import settle, with_plugin
from parity.terminal_views import resize_grid, send_step


class PanelLinkTest(unittest.TestCase):
    @contextmanager
    def fixture(self, path):
        with tempfile.TemporaryDirectory(prefix="rk-panel-link-", dir="/tmp") as tmp:
            root = Path(tmp).resolve() / "profile"
            case = Case(f"[Open source]({path})")
            with with_plugin(BINARY, False, root, plugin(case), content=SAMPLE, setup=prepare) as (ed, _):
                resize_grid(ed, 132, 25)
                yield ed, root / "work"
                self.assertEqual((root / "work" / FILE).read_text(), BODY)
                self.assertEqual((root / "work/sample.txt").read_text(), SAMPLE)

    def focus(self, ed):
        for step in (":PanelOpen\r", ":PanelLinks\r", ":PanelFocus\r"):
            send_step(ed, step)
            settle(ed, .12)
        ed.sees("Open source")
        self.assertEqual(ed.cursor, (2, 3))

    def refuse(self, ed, reason):
        caret = ed.cursor
        ed.send("\r", frame=False)
        ed.sees(reason)
        self.assertEqual(ed.cursor, caret)
        # A subsequent motion still belongs to the reader.
        ed.send("l", frame=False)
        ed.wait(lambda: ed.cursor == (3, 3))

    def test_byte_column_inside_a_grapheme_keeps_the_current_document(self):
        with self.fixture("src/other.txt:2:3") as (ed, work):
            self.focus(ed)
            self.refuse(ed, "Location splits a UTF-8 character")
            self.assertIn("sample.txt", ed.screen)
            self.assertNotIn("A雪BCD", ed.screen)
            ed.send("\x17l", frame=False)
            ed.wait(lambda: ed.cursor is not None and ed.cursor[0] > 42)
            ed.send("x", frame=False)
            ed.wait(lambda: "  1 ne" in ed.screen and "[+]" in ed.screen)
            ed.send("u", frame=False)
            ed.wait(lambda: "[+]" not in ed.screen)

    def test_location_uses_the_live_document_before_switching(self):
        with self.fixture("src/other.txt:2:5") as (ed, work):
            ed.send(":edit src/other.txt\r", frame=False)
            ed.sees("A雪BCD")
            # Inserting one byte moves the first byte of B from 4 to 5.
            ed.send("2G0iZ\x1b", frame=False)
            ed.wait(lambda: "NORMAL" in ed.screen and "ZA雪BCD" in ed.screen)
            ed.send(":edit sample.txt\r", frame=False)
            ed.sees("one")
            self.focus(ed)
            self.refuse(ed, "Location splits a UTF-8 character")
            self.assertIn("sample.txt", ed.screen)
            self.assertNotIn("ZA雪BCD", ed.screen)
            ed.send("\x17l:edit src/other.txt\r", frame=False)
            ed.sees("ZA雪BCD")
            ed.send("u", frame=False)
            ed.wait(lambda: "ZA雪BCD" not in ed.screen and "A雪BCD" in ed.screen)
            self.assertEqual((work / FILE).read_bytes(), BODY.encode())

    def test_visible_name_opens_the_full_escaped_file_path(self):
        for spelling in (r"data\_points/note.txt", r"data_points\/note.txt", "data_points/note.txt"):
            with self.subTest(spelling), tempfile.TemporaryDirectory(prefix="rk-name-", dir="/tmp") as tmp:
                home = Path(tmp).resolve() / "home"
                with with_plugin(BINARY, False, home, plugin(Case("Open source " + spelling)),
                                 content=SAMPLE) as (ed, _):
                    work = home / "work"
                    target = work / "data_points/note.txt"
                    target.parent.mkdir()
                    target.write_text(BODY)
                    resize_grid(ed, 132, 25)
                    self.focus(ed)
                    ed.sees("data_points/note.txt")
                    send_step(ed, "]l")
                    ed.wait(lambda: ed.cursor == (14, 3))
                    send_step(ed, "\r")
                    ed.sees("A雪BCD")
                    self.assertEqual(target.read_text(), BODY)
                    self.assertEqual((work / "sample.txt").read_text(), SAMPLE)

    def test_open_suffix_requires_a_unique_match(self):
        with self.fixture("other.txt:2:5") as (ed, work):
            (work / "sub").mkdir()
            (work / "sub/other.txt").write_text("another")
            for path in (FILE, "sub/other.txt", "sample.txt"):
                ed.send(f":edit {path}\r", frame=False)
                ed.sees(path)
            self.focus(ed)
            self.refuse(ed, "Link target matches multiple open files: other.txt")
            self.assertFalse((work / "other.txt").exists())
            self.assertEqual((work / "sub/other.txt").read_text(), "another")

    def test_open_suffix_can_return_to_an_unsaved_unique_document(self):
        with self.fixture("other.txt:2:5") as (ed, work):
            ed.send(":edit src/other.txt\r", frame=False)
            ed.sees("A雪BCD")
            ed.send("iZ\x1b", frame=False)
            ed.wait(lambda: "NORMAL" in ed.screen and "Zintro" in ed.screen)
            ed.send(":edit sample.txt\r", frame=False)
            ed.sees("sample.txt")
            self.focus(ed)
            ed.send("\r", frame=False)
            ed.sees("Zintro")
            self.assertIn("src/other.txt", ed.screen)
            ed.wait(lambda: ed.cursor == (51, 2))
            ed.send("u", frame=False)
            ed.wait(lambda: "Zintro" not in ed.screen and "[+]" not in ed.screen)
            self.assertFalse((work / "other.txt").exists())
