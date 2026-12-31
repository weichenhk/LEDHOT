"""The ad-funded scoreboard page: its sums must hold, and it must stay a marked draft."""
import unittest
from urllib.parse import urlsplit

from lxml import html

from cases.free_boards import break_even, load, render


class FreeBoardsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.site = load()
        cls.text = render(cls.data, cls.site)
        cls.page = html.fromstring(cls.text)

    def test_at_break_even_both_choices_cost_the_same(self):
        ex = self.data["example"]
        even = break_even(ex["price"], ex["years"], ex["share"])
        self.assertEqual(even, 20000)
        fixed = ex["site"] + ex["software"] * ex["years"]
        self.assertEqual(fixed, 117000)
        self.assertAlmostEqual(fixed - even * ex["years"] * ex["share"] / 100, ex["price"] + fixed - even * ex["years"])

    def test_reported_figures_add_up(self):
        masuk, glen = self.data["masuk"], self.data["glenbrook"]
        self.assertEqual(masuk["board"] + sum(masuk["install"]) + masuk["power"], masuk["total"])
        self.assertEqual(masuk["total"] - masuk["raised"], masuk["gap"])
        paid = {r["who"]: r["low"] for r in self.data["income"]}
        self.assertEqual(sum(glen["first_paid"]) / glen["first_years"] / 2, paid["Glenbrook, Illinois, first 5 years"])
        self.assertEqual(sum(glen["next_paid"]) / glen["next_years"] / 2, paid["Glenbrook, next 2 years"])

    def test_links_are_known_https_sources_and_each_is_used(self):
        known = {s["url"] for s in self.data["sources"].values()}
        links = set(self.page.xpath("//main//section[position()<last()]//a/@href | //div[@class='under']//a/@href"))
        self.assertEqual(links, known)
        self.assertTrue(all(urlsplit(url).scheme == "https" for url in known))
        for anchor in self.page.xpath("//a[starts-with(@href,'#')]/@href"):
            self.assertTrue(self.page.xpath("//*[@id=$name]", name=anchor[1:]))

    def test_unnamed_site_is_a_marked_noindex_draft(self):
        self.assertFalse(self.site["public"])
        self.assertTrue(self.page.xpath('//meta[@name="robots" and contains(@content,"noindex")]'))
        self.assertIn("Draft preview", self.text)


if __name__ == "__main__":
    unittest.main()
