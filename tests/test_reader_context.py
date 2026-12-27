"""A small dated sample of real editorial links. No downloads or local history needed."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from lxml import html

from ledhot.build import model, render, rss
from ledhot.editor import load_notes, select
from ledhot.sources import BJT, SOURCES, Report


def sample_edition():
    notes = load_notes()
    by_id = {note["id"]: note for note in notes.values()}
    rows = []

    def add(key, source, day, index=0):
        note = by_id[key]
        url = note["links"][index]
        assert url.startswith(SOURCES[source].origin + "/"), (source, url)
        rows.append(Report(source, url, note["title"], "2026-" + day))

    add("nova-h23", "itav", "11-25")
    add("huidu-ai", "huidu", "10-21")
    add("color-asia", "colorcn", "07-20", 1)
    add("kommander-cloud", "kystar", "12-15")
    add("brompton-ldi", "brompton", "12-03")
    add("hcf10", "colorlight", "12-24")
    add("xmu-red-ingan", "micro", "12-24")
    add("kinglight-outdoor", "kingcn", "12-17", 3)
    add("kinglight-outdoor", "inside", "12-22")
    add("leica-geovid", "micro", "12-24", 1)
    for key in ("shanghai-cob-cinema", "leica-geovid", "inside-week-1225", "rgb-mini-forecast"):
        add(key, "inside", "12-25")
    states = {key: dict(status="offline", checked=0, total=len(s.pages)) for key, s in SOURCES.items()}
    now = datetime(2026, 12, 27, 0, 50, tzinfo=BJT)
    return model(select(rows, [], now, notes), states, now, notes, offline=True)


class ReaderContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = sample_edition()
        cls.stories = {e["id"]: e for e in cls.data["events"] + cls.data["archive"]}

    def test_filter_key_is_not_a_release_claim(self):
        for key, label in (("nova-h23", "能力扩展"), ("brompton-ldi", "展会预告"),
                           ("kommander-cloud", "版本待核"), ("color-asia", "公开展示")):
            self.assertEqual(self.stories[key]["category"], "新品发布")
            self.assertEqual(self.stories[key]["badge"], label)
        self.assertIn("媒体报道日", self.stories["nova-h23"]["dateline"])
        self.assertIn("V2.2.0.0", self.stories["nova-h23"]["summary"])
        self.assertTrue(any("Release%20Note" in url for _, url in self.stories["nova-h23"]["references"]))

    def test_keep_reporting_order_and_original_dates(self):
        for key, when, last in (("huidu-ai", "发布会日期 2026-10-20", "10-21"),
                                ("leica-geovid", "全球开售日 2026-09-17", "12-25"),
                                ("rgb-mini-forecast", "预测公布日 2026-11-16", "12-25"),
                                ("xmu-red-ingan", "论文发表日 2026-12-02", "12-24"),
                                ("kinglight-outdoor", "主来源日期 2026-12-17", "12-22")):
            e = self.stories[key]
            self.assertEqual(e["day"], "2026-" + last)
            self.assertEqual(e["dateline"], when + " · 最近报道日 " + e["day"])
        self.assertEqual(self.stories["kinglight-outdoor"]["reports"][0]["source"], "kingcn")
        self.assertIn("Micro RGB", self.stories["rgb-mini-forecast"]["summary"])
        self.assertEqual(self.stories["leica-geovid"]["publishers"], 2)

    def test_fallback_html_and_feeds(self):
        with TemporaryDirectory() as folder:
            render(self.data, Path(folder))
            page = html.fromstring((Path(folder) / "index.html").read_text(encoding="utf8"))
            label = page.xpath("string(//article[.//a[contains(@href,'79957')]]/small)")
            self.assertIn("媒体报道日 2026-11-25 · 能力扩展", label)
        for opts in ({"topic": "新品发布"}, {"company": "novastar"}, {"topic": "control"}, {}):
            channel = ET.fromstring(rss(self.data, **opts)).find("channel")
            h = next(e for e in channel.findall("item") if e.findtext("guid").endswith("story=nova-h23"))
            self.assertEqual(h.findtext("category"), "能力扩展")
            self.assertIn("Q-SYS", h.findtext("title"))
            self.assertIn("媒体报道日", h.findtext("description"))
        first = ET.fromstring(rss(self.data, daily=True)).findtext("channel/item/description")
        self.assertIn("全球开售日 2026-09-17", first)

    def test_comparable_line_is_a_demo_not_a_release(self):
        changes = {c["id"]: c for c in self.data["atlas"]["changes"]}
        for key in ("color-infocomm-cn", "color-asia"):
            self.assertIn("network", changes[key]["lines"])
            self.assertEqual(changes[key]["kind"], "公开展示")
        self.assertIn("64 台 DLP", changes["nova-taishan"]["delta"])
        self.assertFalse(any(c["story"] == "color-asia" for c in self.data["atlas"]["leads"]))
        task = next(t for t in self.data["seat"]["tasks"] if t["id"] == "output")
        self.assertIn("DLP", task["coverage"][0])
