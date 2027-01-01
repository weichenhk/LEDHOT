"""The front page leads with changes, and its figures must match the filings."""
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ledhot.atlas import load_atlas
from ledhot.earnings import PATH, earnings, growth
from ledhot.editor import classify, event, load_notes, ranked
from ledhot.sources import report


class EarningsTests(unittest.TestCase):
    def setUp(self):
        self.atlas = load_atlas()
        self.raw = json.loads(PATH.read_text(encoding="utf-8"))

    def load(self, raw):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "earnings.json"
            path.write_text(json.dumps(raw), encoding="utf-8")
            return earnings(self.atlas, path)

    def test_rates_follow_the_filings(self):
        rows = {r["company"]: r for r in earnings(self.atlas)["companies"]}
        self.assertEqual(rows["leyard"]["marginPrior"], 28.5)
        self.assertEqual(rows["leyard"]["margin"], 31.9)
        self.assertGreater(rows["leyard"]["margin"], rows["leyard"]["marginPrior"])
        self.assertTrue(all(r["margin"] < r["marginPrior"] for k, r in rows.items() if k != "leyard"))
        self.assertTrue(all(r["quarterYoy"] < 0 for r in rows.values()))
        self.assertEqual({k for k, r in rows.items() if r["quarterProfit"] < 0}, {"colorlight", "tricolor", "unilumin"})
        # A deeper loss is a fall, as printed in the filing.
        self.assertAlmostEqual(float(growth(-84680328.13, -29238454.83)), -189.62, places=2)

    def test_a_wrong_figure_stops_the_build(self):
        for field, value in (("profitPrior", 94482964.1), ("revenuePrior", 1), ("pages", [99]), ("report", "novaH")):
            raw = json.loads(json.dumps(self.raw))
            raw["companies"][0][field] = value
            with self.subTest(field), self.assertRaises(ValueError):
                self.load(raw)


class LeadTests(unittest.TestCase):
    def test_change_line_is_short_and_reaches_the_reader(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "notes.json"
            note = {"id": "x", "links": ["https://www.microled-info.com/x"], "shift": "长" * 81}
            path.write_text(json.dumps([note]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_notes(path)
        row = report("micro", "/a", "New Micro LED display launch", "2026-12-30")
        self.assertEqual(event({"id": "x", "shift": "不用外接转换器。"}, [row])["shift"], "不用外接转换器。")
        self.assertEqual(event({}, [row])["shift"], "")

    def test_fundraising_paperwork_ranks_below_products(self):
        item = dict(category="产业动态", feature=0, day="2027-01-01", weight=6)
        rows = [dict(item, id="a", title="洲明科技：关于部分募集资金投资项目延期的公告"),
                dict(item, id="b", title="资料索引 · 显示"),
                dict(item, id="c", title="新接收卡发布", day="2026-12-31", weight=3)]
        self.assertEqual(ranked(rows, date(2027, 1, 1))[0]["id"], "c")

    def test_buying_guide_is_not_a_launch(self):
        self.assertEqual(classify("艾比森发布政府公共空间LED显示屏采购指南", "https://example.com/"), "市场研究")


if __name__ == "__main__":
    unittest.main()
