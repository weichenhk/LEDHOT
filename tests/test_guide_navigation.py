"""Verify the exact inline bytes the browser authorizes, including on file://."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from lxml import html
from ledhot.build import render
from ledhot.guides import PAGES, MATE
from test_guides import edition


class SectionSwitch(TestCase):
    def test_no_general_inline_permission_and_exact_digest(self):
        for offline in (False, True):
            with TemporaryDirectory() as directory:
                render(edition("https://example.org/display/", offline), Path(directory))
                for key, page in PAGES.items():
                    doc = html.fromstring((Path(directory)/page.path/"index.html").read_text("utf8"))
                    csp = doc.xpath('string(//meta[@http-equiv="Content-Security-Policy"]/@content)')
                    self.assertNotIn("unsafe-inline", csp)
                    scripts = doc.xpath('//script[not(@type) and not(@src)]')
                    self.assertEqual(len(scripts), int(key in MATE))
                    for script in scripts:
                        digest = b64encode(sha256(script.text.encode()).digest()).decode()
                        self.assertIn("'sha256-" + digest + "'", csp)
                        self.assertIn("data-translation", script.text)
                        self.assertLess(doc.xpath("//script").index(script),
                                        doc.xpath("//script").index(doc.xpath("//script[@defer]")[0]))
