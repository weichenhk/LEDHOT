"""The case page's figures must add up, and it must stay out of the public build."""
import re
import unittest
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

from lxml import html

from cases.build import load, render


class CasePageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case, cls.site = load()
        cls.text = render(cls.case, cls.site)
        cls.page = html.fromstring(cls.text)

    def test_bids_add_up_to_the_tabulated_totals(self):
        for vendor, total in self.case["bids"].items():
            self.assertEqual(sum(line[vendor] or 0 for line in self.case["lines"]), total)

    def test_checklist_repeats_the_bid_amounts(self):
        for line, (_, where, _) in zip(self.case["lines"][:3], self.case["scope"]):
            self.assertTrue(where.startswith("${:,} in the bid".format(line["nevco"])))

    def test_payments_match_the_yearly_total(self):
        paid = sum(Decimal(row[f]) for row in self.case["payments"] for f in ("activity", "capital", "tort"))
        self.assertEqual(paid, Decimal("231924.55"))
        self.assertEqual(paid + Decimal(self.case["other_payment"]["amount"]), Decimal(self.case["year_total"]))

    def test_links_are_known_https_sources_and_each_is_used(self):
        known = {s["url"] for s in self.case["sources"].values()}
        links = {a for a in self.page.xpath("//a/@href") if not a.startswith("#")}
        self.assertLessEqual(known, links)
        self.assertEqual({a.split("#")[0] for a in links}, {url.split("#")[0] for url in known})
        self.assertTrue(all(urlsplit(url).scheme == "https" for url in known))
        for anchor in self.page.xpath("//a[starts-with(@href,'#')]/@href"):
            self.assertTrue(self.page.xpath("//*[@id=$name]", name=anchor[1:]))

    def test_unnamed_site_is_a_marked_noindex_draft(self):
        self.assertFalse(self.site["public"])
        self.assertTrue(self.page.xpath('//meta[@name="robots" and contains(@content,"noindex")]'))
        self.assertIn("Draft preview", self.text)
        renamed = render(self.case, {"name": "Example", "url": "", "public": True})
        self.assertNotIn(self.site["name"], renamed)
        self.assertNotIn("noindex", renamed)

    def test_public_build_does_not_read_this_folder(self):
        root = Path(__file__).resolve().parents[1]
        for path in (root / "ledhot").glob("*.py"):
            self.assertIsNone(re.search(r"\bcases\b", path.read_text(encoding="utf-8")), path.name)


if __name__ == "__main__":
    unittest.main()
