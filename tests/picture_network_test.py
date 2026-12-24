"""Local-only integration checks for Markdown downloads and cancellation."""

from contextlib import ExitStack
from pathlib import Path
import shutil
import tempfile
import unittest

from picture_server import CUT_PALETTE, pictures
from terminal_test import Editor

PIXELS = "▗▄▟"
CLIENTS = ["/usr/bin/curl", "/bin/curl", "/usr/local/bin/curl", "/opt/homebrew/bin/curl"]


@unittest.skipUnless(any(Path(path).is_file() for path in CLIENTS), "Requires a system curl")
class PictureNetworkTest(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory(prefix="rk-md-image-")))
        self.source = self.root / "demo.md"

    def start(self, text, mode="halfblocks", env=None):
        self.source.write_text(text)
        flags = [
            "-c", "disable_ai=true",
            "-c", "updates.mode=off",
            "-c", "fetch_release_notes=false",
            "-c", "clipboard.enabled=false",
            "-c", "lsp.enabled=false",
            "-c", "formatting.on_save=false",
            "-c", f"markdown_images={mode}",
        ]
        editor = Editor(self.root, [*flags, self.source], env)
        self.addCleanup(editor.close)
        editor.sees("NORMAL")
        return editor

    def server(self, tls=False):
        return self.stack.enter_context(pictures(tls))

    def test_disabled_does_not_request_even_on_edit_and_repaint(self):
        server = self.server()
        content = f"Hi\n\n![x]({server.url}/off)\n\n<img src={server.url}/off-html>\n"
        ed = self.start(content, "off")
        ed.sees("/off-html")
        ed.send("2j")
        ed.send("gg")
        ed.resize(80, 24)
        ed.sees("/off-html")
        ed.send("i!\x1b")
        ed.sees("!Hi")
        ed.pump_for(0.25)
        ed.quit(":q!\r")
        self.assertEqual(self.source.read_text(), content)
        self.assertEqual(server.requests, [])

    def test_incomplete_downloaded_palette_leaves_a_note(self):
        server = self.server()
        server.image = CUT_PALETTE
        content = f"top\n\n![photo]({server.url}/palette)\n\nbelow\n"
        ed = self.start(content)
        ed.sees("unsupported image]")
        ed.send("GA!", frame=False)
        ed.sees("below!")
        ed.send("\x1b")
        ed.sees("NORMAL")
        ed.quit(":wq!\r")
        self.assertEqual(self.source.read_text(), content.replace("below", "below!"))
        self.assertEqual(server.requests, ["/palette"])

    def test_shared_download_survives_unrelated_edit_and_split(self):
        server = self.server()
        text = f"title\n\n![photo]({server.url}/hold)\n\nbottom\n"
        ed = self.start(text)
        ed.sees(" - loading]")
        self.assertTrue(server.started.wait(4))
        ed.send("i!\x1b")
        ed.sees("!title")
        ed.sees("NORMAL")
        ed.send("\x17v", frame=False)
        ed.sees("[2/2]")
        server.release.set()
        ed.wait(lambda: ed.screen.count(PIXELS) == 2, timeout=6)
        ed.send("\x17o", frame=False)
        ed.wait(lambda: ed.screen.count(PIXELS) == 1)
        ed.send("u", frame=False)
        ed.wait(lambda: "title" in ed.screen and "!title" not in ed.screen)
        ed.quit(":wq\r")
        self.assertEqual(self.source.read_text(), text)
        self.assertEqual(server.requests, ["/hold"])

    def test_removing_the_last_reference_cancels_an_inflight_download(self):
        server = self.server()
        text = f"title\n\n![photo]({server.url}/hold-cancel)\n\nbottom\n"
        ed = self.start(text)
        ed.sees(" - loading]")
        self.assertTrue(server.started.wait(4))
        ed.send("2jddgg", frame=False)
        ed.wait(lambda: "bottom" in ed.screen and "loading" not in ed.screen and "photo" not in ed.screen)
        self.assertTrue(server.cancelled.wait(3), "removed image connection stayed open")
        self.assertNotIn(PIXELS, ed.screen)
        ed.send("u", frame=False)
        ed.wait(lambda: server.requests == ["/hold-cancel"] * 2, timeout=4)
        ed.quit(":q!\r")
        self.assertEqual(self.source.read_text(), text)

    def test_many_images_fetch_once_and_survive_scrolling(self):
        server = self.server()
        routes = [f"/image-{index}" for index in range(42)]
        text = "Top\n\n" + "".join(f"![x]({server.url}{route})\n" for route in routes) + "\nLast\n"
        ed = self.start(text)
        ed.wait(lambda: len(server.requests) >= len(routes), timeout=25)
        for step in ("gg", "G", "gg"):
            ed.send(step, frame=False)
            ed.sees("Last" if step == "G" else "Top")
            ed.wait(lambda: PIXELS in ed.screen and " - loading]" not in ed.screen)
            self.assertNotIn("[image:", ed.screen)
        ed.quit()
        self.assertCountEqual(server.requests, routes)

    def test_non_http_redirect_does_not_open_a_local_file(self):
        server = self.server()
        ed = self.start(f"top\n\n![photo]({server.url}/local-file)\n")
        ed.sees("download failed]")
        self.assertNotIn(PIXELS, ed.screen)
        ed.quit()
        self.assertEqual(server.requests, ["/local-file"])

    def test_timeout_is_cached_until_the_source_changes(self):
        server = self.server()
        ed = self.start(f"title\n\n![photo]({server.url}/hold)\n")
        ed.sees(" - loading]")
        ed.wait(lambda: "download failed]" in ed.screen, timeout=9)
        ed.send("G")
        ed.send("gg")
        ed.sees("download failed]")
        ed.quit()
        self.assertEqual(server.requests, ["/hold"])

    @unittest.skipUnless(shutil.which("openssl"), "Requires openssl for an ephemeral test CA")
    def test_https_uses_the_editors_own_certificate_bundle(self):
        server = self.server(tls=True)
        text = f"top\n\n![photo]({server.url}/secure)\n"
        ed = self.start(text, env={"CURL_CA_BUNDLE": str(server.ca)})
        ed.wait(lambda: PIXELS in ed.screen, timeout=7)
        ed.quit()
        self.assertEqual(server.requests, ["/secure"])
        self.assertEqual(self.source.read_text(), text)
