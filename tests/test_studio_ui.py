"""Static smoke tests for the Studio UI assets (no browser needed)."""
import re
import shutil
import subprocess
import unittest
from pathlib import Path

from htcore import server

UI_DIR = Path(__file__).resolve().parent.parent / "htcore" / "ui"


class StudioUiStaticTests(unittest.TestCase):
    def setUp(self):
        self.html = (UI_DIR / "index.html").read_text(encoding="utf-8")

    def test_all_assets_exist_and_are_served(self):
        for name, ctype in server.ASSETS.items():
            path = UI_DIR / name
            self.assertTrue(path.is_file(), "missing asset: %s" % name)
            self.assertGreater(path.stat().st_size, 0, "empty asset: %s" % name)
            self.assertTrue(ctype, name)

    def test_html_references_only_whitelisted_assets(self):
        refs = re.findall(r'(?:src|href)="(/assets/[^"]+)"', self.html)
        self.assertTrue(refs)
        for ref in refs:
            name = ref[len("/assets/"):]
            self.assertIn(name, server.ASSETS, "index.html references unserved asset: %s" % ref)
        # every JS asset is loaded by index.html
        loaded = [r[len("/assets/"):] for r in refs if r.endswith(".js")]
        expected = [n for n in server.ASSETS if n.endswith(".js")]
        self.assertEqual(loaded, expected)

    def test_no_inline_or_external_scripts_or_styles(self):
        # CSP forbids inline scripts and all external origins
        self.assertNotRegex(self.html, r"<script(?![^>]*\bsrc=)[^>]*>")
        self.assertNotIn("http://", self.html)
        self.assertNotIn("https://", self.html)
        self.assertNotIn("//cdn", self.html)
        self.assertRegex(self.html, r'<meta name="ht-token" content="\{\{TOKEN\}\}">')
        css = (UI_DIR / "app.css").read_text(encoding="utf-8")
        self.assertNotRegex(css, r"@import\s+url\(\s*['\"]?https?:")
        self.assertNotRegex(css, r"url\(\s*['\"]?https?:")

    def test_csp_has_no_unsafe_script_sources(self):
        # _csp is a request-handler method; verify the source contract here and exercise
        # the actual header in tests/test_studio_server.py.
        src = Path(server.__file__).read_text(encoding="utf-8")
        start = src.index('"Content-Security-Policy"')
        snippet = src[start:start + 700]
        self.assertIn("script-src 'self'", snippet)
        self.assertIn("object-src 'none'", snippet)
        self.assertIn("frame-ancestors 'none'", snippet)
        self.assertNotIn("unsafe-eval", snippet)
        script_part = snippet.split("script-src", 1)[1].split(";", 1)[0]
        self.assertNotIn("unsafe-inline", script_part)

    def test_no_external_asset_urls_in_js(self):
        for name in server.ASSETS:
            if not name.endswith(".js"):
                continue
            text = (UI_DIR / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"<script[^>]+src=['\"]https?://",
                                "external script tag in %s" % name)
            self.assertNotRegex(text, r"@import\s+['\"]https?://")

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_js_syntax_with_node(self):
        node = shutil.which("node")
        for name in server.ASSETS:
            if not name.endswith(".js"):
                continue
            proc = subprocess.run([node, "--check", str(UI_DIR / name)],
                                  capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0,
                             "node --check failed for %s: %s" % (name, proc.stderr[:400]))


if __name__ == "__main__":
    unittest.main()
