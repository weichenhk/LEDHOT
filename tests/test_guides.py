"""The English publication shares the public edition, never the local research desk."""
from datetime import datetime
import json
import math
import re
from zipfile import ZipFile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree as ET

from lxml import html

<<<<<<< HEAD
from ledhot.build import model, render
from ledhot.guides import PAGES, PAIRS, GUIDE_FEEDS, english_lead, english_news
=======
from ledhot.build import SEARCH_TAGS, model, render
from ledhot.guides import PAGES, PAIRS, GUIDE_FEEDS, english_news
>>>>>>> origin/main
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

    def test_message_box_only_on_the_official_online_site(self):
        official = "https://weichenhk.github.io/LEDHOT/"
        for site, offline, shown in ((official, False, True), (official, True, False), ("https://example.org/", False, False)):
            data = edition(site, offline)
            render(data, self.out)
            for path in ("", *(guide.path for guide in PAGES.values())):
                page = self.page(path)
                box, = page.xpath('//section[@class="feedback"]')
                self.assertEqual(box.get("data-page"), site + path)
                self.assertEqual(bool(box.get("data-inbox")), shown, path)
                self.assertEqual("ledhot-notes.pages.dev" in page.xpath('string(//meta[@http-equiv]/@content)'), shown)
                self.assertTrue(box.xpath('.//a[contains(@href, "/issues/new?template=hello.yml")]'), path)

    def test_english_front_page_never_shows_an_unedited_chinese_line(self):
        event = dict(category="新品发布", day="2026-01-02", en={}, title="中文标题",
                     reports=[dict(source="hangjia", day="2026-01-02", url="https://example.org/cn")])
        edited = dict(event, en=dict(title="A new wall", shift="Brighter than before."))
        row, = english_lead([event, edited, dict(edited, category="技术进展")], "新品发布")
        self.assertEqual((row["title"], row["chinese"], row["publisher"]), ("A new wall", True, "Hangjia Display"))

    def test_updates_usable_without_signup_or_scripts(self):
        site = "https://example.org/"
        with patch.dict("os.environ", {"LEDHOT_NEWSLETTER": ""}):
            render(edition(site), self.out)
        home = self.page("en/")
        self.assertEqual(home.xpath('//*[@id="updates"]//button/@data-copy-feed'),
                         [site + "en/guides.xml", site + "en/feed.xml"])
        self.assertEqual(len(home.xpath('//*[@id="updates"]//details')), 2)
        self.assertFalse(home.xpath('//form|//a[contains(@href,"/field-notes/")]'))
        for key, guide in PAGES.items():
            if guide.lang == "en" and key != "home":
                self.assertTrue(self.page(guide.path).xpath('//a[contains(@href, "#updates")]'))
        with patch.dict("os.environ", {"LEDHOT_NEWSLETTER": "enabled"}):
            render(edition(site), self.out)
            self.assertEqual(self.page("en/").xpath('//a[contains(@href,"/field-notes/")]/@href'),
                             [site + "field-notes/"])
            self.assertFalse(self.page("en/").xpath('//a[starts-with(@href,"mailto:")]'))
            for guide in PAGES.values():
                # LEDHOT is an open-source site: every guide links to its code and public corrections.
                links = self.page(guide.path).xpath('//a[starts-with(@href,"https://github.com/")]/@href')
                self.assertTrue(any(link.endswith("/issues/new/choose") for link in links), guide.path)
            render(edition(site, True), self.out)
            self.assertFalse(self.page("en/").xpath('//a[contains(@href,"/field-notes/")]'))
            with self.assertRaises(ValueError):
                render(edition("https://example.github.io/project/"), self.out)

    def test_localized_guides_keep_links_and_anchors_without_running_javascript(self):
        site = "https://example.org/wall/"
        render(edition(site), self.out)
        for english, chinese in PAIRS.items():
            for name, mate in ((english, chinese), (chinese, english)):
                page = self.page(PAGES[name].path)
                other = self.page(PAGES[mate].path)
                self.assertEqual(page.xpath('//a[@data-translation]/@lang'), [PAGES[mate].lang] * 2)
                for link in page.xpath('//a[@data-translation]/@href'):
                    self.assertEqual(urljoin(site + PAGES[name].path, link), site + PAGES[mate].path)
                self.assertEqual(page.xpath('//h2[@id]/@id'), other.xpath('//h2[@id]/@id'))
                ids = page.xpath('//@id')
                self.assertEqual(len(ids), len(set(ids)))
                for link in page.xpath('//a/@href'):
                    url = urlsplit(urljoin(site + PAGES[name].path, link))
                    if url.netloc == "example.org" and url.fragment:
                        dest = self.page(url.path.removeprefix("/wall/"))
                        self.assertIn(url.fragment, dest.xpath('//@id'), (name, link))
                self.assertEqual(page.xpath('//button[@data-copy-feed]/@data-copy-feed'),
                                 [site + GUIDE_FEEDS[PAGES[name].lang]])
                self.assertFalse(page.xpath("//form | //script[starts-with(@src,'https')]"))
                self.assertIn("connect-src 'none'", page.xpath('string(//meta[@http-equiv]/@content)'))
                text = page.text_content()
                for term in {"novalct": ["V5.8.0", "No Hardware", "No Screen", "Read from HW", ".scfg"],
                             "quotes": ["20.275", "703.67", "1,604.67", "149.08", "1,301"],
                             "calculator": ["1,280", "768", "3.90625", "983,040", "16,384", "650,000",
                                            "MX40 Pro", "659,722", "6,635,520", "663,552"],
                             "h2": ["144", "4,147,200", "V1.15.0", "V1.18.0"],
                             "versions": ["V3.3.1", "V3.2.1", "V2.2.10", "V2.2.0.0", "Q-SYS", "HCF10", "HD-R8s"],
                             "handover": [".rcfgx", ".scr", "V5.4.4"]}[english]:
                    self.assertIn(term, text)
        self.assertEqual(len(self.page(PAGES["handover"].path).xpath('//input[@type="checkbox"]')), 7)
        self.assertFalse(self.page(PAGES["vx"].path).xpath('//*[@hreflang]'))

    def test_signal_guide_port_counts_follow_the_vendor_limits(self):
        render(edition("https://example.org/"), self.out)
        page = self.page(PAGES["signal"].path)
        rows = page.xpath('//table')[0].xpath('.//tbody/tr')
        for row in rows:
            wall, *counts = [cell.text_content() for cell in row]
            width, height = (int(n) for n in re.findall(r"\d+", wall)[-2:])
            self.assertEqual([int(n) for n in counts],
                             [math.ceil(width * height / limit) for limit in (659_722, 2_950_000, 6_597_000)], wall)
        self.assertEqual(len(rows), 3)
        cabinets = 659_722 // (384 * 216)
        self.assertEqual((cabinets, math.ceil(100 / cabinets)), (7, 15))
        self.assertEqual([math.ceil(3840 * 2160 / limit) for limit in (494_792, 329_861)], [17, 26])

    def test_search_includes_each_chinese_guide_title_once_even_outside_home_selection(self):
        for offline in (True, False):
            render(edition("https://example.org/wall/", offline), self.out)
            main = self.page("")
            featured = main.xpath('//*[@id="field-guides"]//a[@data-vendor]')
            self.assertEqual(len(featured), 3)
            links = featured + main.xpath('//template[@id="other-guides"]//a')
            by_path = {a.get("href"): a.text_content() + " " + a.get("data-terms", "") for a in links}
            self.assertEqual(len(links), len(by_path))
            expected = {p.path + ("index.html" if offline else ""): p.title
                        for p in PAGES.values() if p.lang == "zh-CN"}
            self.assertEqual(set(by_path), set(expected))
            for path, title in expected.items():
                self.assertIn(title, by_path[path])

    def test_site_verification_is_opt_in_and_only_on_the_online_homepage(self):
        site = "https://example.org/LEDHOT/"
        selector = '//head/meta[@name="google-site-verification"]/@content'
        for token, offline in (("", False), ("sample-Gsc_1", False), ("sample-Gsc_1", True)):
            with patch.dict("os.environ", {"GOOGLE_SITE_VERIFICATION": token}):
                render(edition(site, offline), self.out)
            self.assertEqual(self.page("").xpath(selector), [token] if token and not offline else [])
            self.assertFalse(self.page("en/").xpath(selector))
            self.assertNotIn("sample-Gsc_1", (self.out / "api/v1.json").read_text(encoding="utf8"))

    def test_the_default_site_carries_its_own_search_tag(self):
        site, tag = next(iter(SEARCH_TAGS.items()))
        selector = '//head/meta[@name="google-site-verification"]/@content'
        with patch.dict("os.environ", {"GOOGLE_SITE_VERIFICATION": ""}):
            for url, offline, expected in ((site, False, [tag]), (site, True, []),
                                           ("https://fork.github.io/LEDHOT/", False, [])):
                render(edition(url, offline), self.out)
                self.assertEqual(self.page("").xpath(selector), expected)

    def test_discovery_without_javascript_and_template_download(self):
        site = "https://example.org/LEDHOT/"
        render(edition(site), self.out)
        root = self.page("")
        self.assertEqual(root.findtext("head/title"), root.xpath('string(//meta[@property="og:title"]/@content)'))
        self.assertIn("分辨率", root.xpath('string(//meta[@name="description"]/@content)'))
        seen = set()
        for name in ("", *PAGES):
            path = PAGES[name].path if name else ""
            page = self.page(path)
            self.assertEqual(page.xpath('//link[@rel="canonical"]/@href'), [site + path])
            self.assertEqual(len(page.xpath('//main//h1')), 1)
            self.assertNotIn(page.findtext("head/title"), seen)
            seen.add(page.findtext("head/title"))
            if name in ("", "home"):
                links = {urljoin(site + path, a).split("#")[0]
                         for a in page.xpath('//main//a[not(ancestor::template)]/@href')}
                for key in ("novalct", "calculator", "quotes"):
                    self.assertIn(site + PAGES[key if name else PAIRS[key]].path, links)
            if name in ("quotes", "quotes_cn"):
                link, = page.xpath('//a[@download and contains(@href, ".xlsx")]/@href')
                self.assertEqual(urljoin(site + path, link), site + "led-wall-quote.xlsx")
                self.assertIn("1,301", page.xpath('string(//main/article)'))
            if name in ("novalct", "novalct_cn"):
                self.assertTrue(page.xpath('//main//a[contains(@href, "V5.8.0.pdf#page=144")]'))
                self.assertFalse(page.xpath('//main//a[contains(@href, ".exe") or contains(@href, ".zip")]'))
        with ZipFile(self.out / "led-wall-quote.xlsx") as book:
            self.assertIsNone(book.testzip())
            self.assertNotIn("xl/vbaProject.bin", book.namelist())
            self.assertFalse(any(n.startswith("xl/externalLinks/") for n in book.namelist()))
            sheet = ET.fromstring(book.read("xl/worksheets/sheet1.xml"))
            self.assertEqual(sheet.find(".//{*}dataValidation").get("sqref"), "B9:B21")
            self.assertIn("SUM(F9:F21)", sheet.findtext('.//{*}c[@r="B7"]/{*}f'))
            self.assertEqual(sheet.findtext('.//{*}c[@r="D6"]/{*}v'), "13")

    def test_original_feeds_exclude_news_even_with_an_english_report(self):
        site = "https://example.org/"
        data = edition(site)
        data["events"][0]["control"] = {"signal": "test"}
        mention = report("global", "/one", "Source title only", "2026-12-25")
        data["events"][0]["reports"].append(mention.export())
        render(data, self.out)
        self.assertIn("Source title only", (self.out / "en/feed.xml").read_text(encoding="utf8"))
        for lang, path in GUIDE_FEEDS.items():
            root = ET.parse(self.out / path)
            links = [i.findtext("link") for i in root.findall("channel/item")]
            expected = {site + p.path for p in PAGES.values() if p.lang == lang and p.reviewed}
            self.assertEqual(set(links), expected)
            self.assertEqual(len(links), len(expected))
            self.assertNotIn("Source title only", (self.out / path).read_text(encoding="utf8"))
            self.assertEqual(root.find("channel/{http://www.w3.org/2005/Atom}link").get("href"), site + path)
            self.assertEqual(root.findtext("channel/language"), lang)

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
        self.assertEqual([s.get("src", "").split("?")[0].split("/")[-1] for s in doc.xpath("//script")],
                         ["feedback.js", "picker.js", "guides.js"])
        self.assertIn(headline, doc.xpath('string(//li[@data-kind]/div/a)'))
        xml = ET.parse(self.out / "en/feed.xml")
        self.assertIn("LEDinside · " + headline, [t.text for t in xml.findall("channel/item/title")])
        for p in PAGES.values():
            text = (self.out / p.path / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("DO NOT PUBLISH THIS", text)
            self.assertNotIn("editorial-private", text)
            self.assertNotIn("api/v1.json", text)
