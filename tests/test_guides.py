"""The English publication shares the public edition, never the local research desk."""
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from lxml import html

from ledhot.build import model, render
from ledhot.guides import PAGES, english_news
from ledhot.sources import BJT, SOURCES, report
from tools.check_site import verify_guides


def edition(site, offline=False):
    row = report("inside", "/news/one", "LED 处理器控制系统技术试验", "2026-12-25")
    with patch.dict("os.environ", {"SITE_URL": site, "GITHUB_REPOSITORY": "sample/wall"}, clear=True):
        return model([row], {key: {} for key in SOURCES}, datetime(2026, 12, 26, tzinfo=BJT), {},
                     offline=offline)


class GuidesTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def page(self, path):
        return html.fromstring((self.out / path / "index.html").read_text(encoding="utf-8"))

    def test_sitemap_and_local_links_at_root_subpath_and_on_disk(self):
        for site, offline in [("https://example.org/", False), ("https://example.org/project/", False),
                              ("https://example.org/project/", True)]:
            with self.subTest(site=site, offline=offline):
                data = edition(site, offline)
                render(data, self.out)
                verify_guides(lambda path: (self.out / path).read_bytes(), site, False)
                suffix = "index.html" if offline else ""
                main = self.page("")
                self.assertEqual(main.xpath('//header//a[@lang="en"]/@href'), ["en/" + suffix])
                self.assertIn(PAGES["maintenance"].path + suffix, main.xpath("//footer//a/@href"))
                for name, info in PAGES.items():
                    page = self.page(info.path)
                    self.assertEqual(page.xpath('//meta[@name="description"]/@content'), [info.summary])
                    self.assertNotIn("weichenhk", html.tostring(page, encoding="unicode"))
                    if name != "home":
                        schema = json.loads(page.xpath('string(//script[@type="application/ld+json"])'))
                        self.assertEqual(schema["mainEntityOfPage"], site + info.path)
                        self.assertEqual(schema["dateModified"], info.reviewed)
                    for link in page.xpath("//a/@href | //link/@href | //script/@src | //img/@src"):
                        if link.startswith("https://"):
                            continue
                        target = urljoin(site + info.path + suffix, link)
                        self.assertTrue(target.startswith(site), target)
                        local = urlsplit(target[len(site):]).path
                        if not local or local.endswith("/"):
                            self.assertFalse(offline, link)
                            local += "index.html"
                        self.assertTrue((self.out / local).is_file(), (name, link))
                        self.assertNotIn("..", local)

    def test_source_date_and_title_come_from_the_same_english_report(self):
        reports = [
            report("global", "/post/1", "First English version", "2026-12-19").export(),
            report("colorlight", "/post/2", "Newer English version", "2026-12-20").export(),
            report("colorcn", "/post/3", "较晚的中文版材料仍然独立", "2026-12-23").export(),
        ]
        rows = english_news([{"control": {"signal": "test"}, "reports": reports},
                             {"control": None, "reports": reports}])
        self.assertEqual(rows, [dict(title="Newer English version", url=reports[1]["url"],
                                    day="2026-12-20", publisher="Colorlight", kind="Manufacturer")])

    def test_empty_news_keeps_the_original_guides_and_feed(self):
        data = edition("https://example.org/led/")
        render(data, self.out)
        doc = self.page("en")
        self.assertFalse(doc.xpath("//li[@data-kind]"))
        self.assertIn("No recent English reports", doc.text_content())
        self.assertTrue(doc.xpath('//a[@download]'))
        items = ET.parse(self.out / "en/feed.xml").findall("channel/item")
        self.assertEqual(len(items), len([p for p in PAGES.values() if p.lang == "en" and p.reviewed]))
        self.assertTrue(all(i.findtext("link").startswith("https://example.org/led/en/") for i in items))

    def test_escaped_headlines_and_no_private_metadata_in_pages(self):
        data = edition("https://example.org/")
        headline = "LED wall </a><script>bad()</script> & spares"
        row = report("global", "/post/1", headline, "2026-12-20")
        data["events"][0]["reports"].append(row.export())
        data["events"][0]["control"] = {"signal": "test"}
        data["drafts"] = [{"markdown": "DO NOT PUBLISH THIS"}]
        render(data, self.out)
        doc = self.page("en")
        self.assertEqual(len(doc.xpath("//script")), 1)
        self.assertIn(headline, doc.xpath('string(//li[@data-kind]/div/a)'))
        xml = ET.parse(self.out / "en/feed.xml")
        self.assertIn("LEDinside · " + headline, [t.text for t in xml.findall("channel/item/title")])
        for p in PAGES.values():
            text = (self.out / p.path / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("DO NOT PUBLISH THIS", text)
            self.assertNotIn("editorial-private", text)
            self.assertNotIn("api/v1.json", text)
