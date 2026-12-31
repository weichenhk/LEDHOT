"""The ad-funded scoreboard page: its sums must hold, and it must stay a marked draft."""
import json
import shutil
import subprocess
import unittest
from urllib.parse import urlsplit

from lxml import html

from cases.free_boards import compare, load, render


class FreeBoardsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.site = load()
        cls.text = render(cls.data, cls.site)
        cls.page = html.fromstring(cls.text)

    def test_at_break_even_both_choices_cost_the_same(self):
        ex = self.data["example"]
        r = compare(ex)
        self.assertEqual((r["deal0"], r["own0"], r["even"]), (117000, 297000, 24000))
        level = compare(ex, r["even"])
        self.assertAlmostEqual(level["deal"], level["own"])
        # A share that starts in year four earns 7 of 10 years, so buying catches up sooner.
        late = compare(ex | {"start": 4})
        self.assertAlmostEqual(late["even"], 180000 / 8.25)
        self.assertIsNone(compare(ex | {"share": 100})["even"])
        self.assertIsNone(compare(ex | {"price": 0, "own_running": 0})["even"])

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_page_script_agrees_with_python_and_rejects_bad_numbers(self):
        sums = self.text.split("/* sums:start */")[1].split("/* sums:end */")[0]
        ex = self.data["example"]
        cases = [ex | change for change in (
            {}, {"sales": 0}, {"sales": 24000}, {"sales": 50000}, {"share": 100}, {"share": 0}, {"start": 4},
            {"start": 11}, {"years": 1}, {"price": 0, "own_running": 0}, {"software": 0, "share": 12.5})]
        texts = [["20,00", "$"], ["1,2345", "$"], ["20 000%", "$"], ["9" * 310, "$"], ["-5", "$"], ["", "$"], ["1e5", "$"],
                 ["$150,000", "$"], [" 7500.5 ", "$"], ["25%", "%"]]
        script = f"{sums}\nconsole.log(JSON.stringify([{json.dumps(cases)}.map(compare), {json.dumps(texts)}.map(t => read(...t))]))"
        done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30)
        compared, parsed = json.loads(done.stdout)
        for case, got in zip(cases, compared, strict=True):
            want = compare(case)
            for key, value in want.items():
                with self.subTest(case=case, key=key):
                    self.assertIsNone(got[key]) if value is None else self.assertAlmostEqual(got[key], value)
        self.assertEqual(parsed, [None] * 7 + [150000, 7500.5, 25])

    def test_reported_figures_add_up(self):
        masuk, cat, words = self.data["masuk"], self.data["catasauqua"], " ".join(self.page.text_content().split())
        self.assertEqual(masuk["board"] + sum(masuk["install"]) + masuk["power"], masuk["total"])
        self.assertEqual(masuk["total"] - masuk["raised"], masuk["gap"])
        self.assertEqual([cat["pays"] * cat["years"], cat["back"] * cat["years"]], [349300, 251300])
        for shown in ("$349,300", "$251,300", "$98,000",  # Catasauqua over seven years
                      "$15,000", "$24,100", "$6,025",  # Mid Valley split of $60,000
                      "$375,000", "$37,500 a year per stadium", "$40,000 and owed $60,000"):  # Glenbrook
            self.assertIn(shown, words)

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
