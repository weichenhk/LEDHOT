"""Tariff notices and sell-through prices. Fixed samples, no network."""
from datetime import datetime
from unittest import TestCase

from ledhot.build import model
from ledhot.editor import load_notes, relevant, select
from ledhot.guides import english_news
from ledhot.publication import public_rows
from ledhot.sources import BJT, SOURCES, parse, report

NOW = datetime(2026, 12, 31, 23, tzinfo=BJT)
FEED = """<rss><channel><item><title>{title}</title><link>{link}</link>
  <pubDate>Thu, 03 Dec 2026 05:00:00 GMT</pubDate></item></channel></rss>"""


class QuoteSourceTests(TestCase):
    def test_notice_keeps_publication_day_without_a_made_up_time(self):
        row, = parse("fedreg", "rss", FEED.format(
            title="Section 301 Action: China", link=SOURCES["fedreg"].origin + "/documents/2026/12/03/2026-1/a").encode())
        self.assertEqual((row.day, row.time), ("2026-12-03", ""))

    def test_only_china_or_multi_economy_tariff_notices(self):
        def keep(title):
            return relevant(report("fedreg", "/documents/2026/12/03/2026-1/a", title, "2026-12-03"))
        base = "Notice of Determination in the Section 301 Investigation of Acts, Policies, and Practices of "
        self.assertTrue(keep(base + "China Relating to Structural Excess Capacity"))
        self.assertTrue(keep("Notice of Actions in Section 301 Investigations of Practices of Various Economies"))
        self.assertTrue(keep("Actions by the United States in the Investigations Under Section 301 of 60 Economies"))
        self.assertFalse(keep(base + "Mexico Relating to Structural Excess Capacity"))
        self.assertFalse(keep(base + "China's Targeting of the Maritime, Logistics, and Shipbuilding Sectors"))
        self.assertFalse(keep("Public Meeting on Trade With China"))

    def test_only_led_price_and_sales_data(self):
        def keep(title):
            return relevant(report("pma", "/pma-blogs/a/", title, "2026-12-03"))
        self.assertTrue(keep("Major Price Shifts in DVLED"))
        self.assertTrue(keep("PMA Research Tracking Shows Major Price Shifts in Direct-View LED"))
        self.assertFalse(keep("Projector Manufacturer Norxe Enters the dvLED Display Category"))
        self.assertFalse(keep("AWOL Vision Lux Vision Projectors Shipping in Time for the Holidays"))

    def test_publisher_headline_is_not_republished(self):
        title = "PMA Research Tracking Shows Major Price Shifts in Direct-View LED"
        row = report("pma", "/press-releases/new-item/", title, "2026-12-30")
        public, = public_rows([row], {})
        self.assertNotIn("Major Price", public.title)

    def test_english_list_labels_an_official_notice(self):
        notes = load_notes()
        rows = []
        for key, source, day in (("us-tariff-china-1203", "fedreg", "2026-12-03"),
                                 ("pma-dvled-price-q3", "pma", "2026-11-20")):
            note = next(n for n in notes.values() if n["id"] == key)
            rows.append(report(source, note["links"][0], note["title"], day))
        data = model(select(rows, [], NOW, notes), {k: {} for k in SOURCES}, NOW, notes)
        news = {n["publisher"]: n for n in english_news(data["events"])}
        self.assertEqual(news["Federal Register"]["kind"], "Official notice")
        self.assertIn("January 25", news["Federal Register"]["title"])
        self.assertEqual(news["PMA Research"]["kind"], "Trade press")
