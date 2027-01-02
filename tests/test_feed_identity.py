"""The same guide survives a hostname change in both original and mixed RSS."""
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from ledhot.guides import PAGES, Page, guide_feed


class FeedIdentityTest(unittest.TestCase):
    def test_hostname_change_and_future_guides(self):
        repo = "https://github.com/ledhot/ledhot.github.io"
        old = "https://weichenhk.github.io/LEDHOT/"
        new = "https://led.example/"
        news = [dict(title="Example", url="https://vendor.example/news/", kind="Vendor",
                     day="2026-12-29", publisher="Vendor")]
        for lang, items in (("en", None), ("en", news), ("zh-CN", None)):
            xml = ET.fromstring(guide_feed(new, lang, items, repo=repo))
            guides = [i for i in xml.findall("channel/item") if i.findtext("link").startswith(new)]
            self.assertGreaterEqual(len(guides), 7)
            legacy = [i for i in guides if i.findtext("guid").startswith(old)]
            self.assertEqual(len(legacy), 7)
            for item in legacy:
                self.assertEqual(item.findtext("guid"), item.findtext("link").replace(new, old))
                self.assertEqual(item.find("guid").get("isPermaLink"), "false")
            if items:
                self.assertIn(news[0]["url"], [i.text for i in xml.findall("channel/item/guid")])
            for site, publisher in ((old, repo), (new, "https://github.com/example/fork")):
                feed = ET.fromstring(guide_feed(site, lang, items, repo=publisher))
                for item in feed.findall("channel/item"):
                    self.assertEqual(item.findtext("guid"), item.findtext("link"))
                    self.assertEqual(item.find("guid").get("isPermaLink"), "true")
        future = Page("en/future/", "Future note", "Example", "Field Notes", "2026-12-30")
        with patch.dict(PAGES, future=future):
            feed = ET.fromstring(guide_feed(new, "en", repo=repo))
            self.assertIn(new + future.path, [i.text for i in feed.findall("channel/item/guid")])
