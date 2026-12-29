"""Coverage is a list of sourced products, not a vendor score or a simulated release."""
from datetime import date, datetime
import unittest
from xml.etree import ElementTree as ET

from ledhot.atlas import load_atlas, locate
from ledhot.build import model, rss
from ledhot.control import PRIMARY, company_ids, pro_focus, related
from ledhot.editor import load_notes, relevant
from ledhot.filings import matches_issuer
from ledhot.sources import BJT, ISSUERS, SOURCES, parse, report


def headline(text, source="inside"):
    return report(source, "/article/101", text, "2026-12-24")


class IndustryTest(unittest.TestCase):
    def test_supplemental_sources_keep_relevant_projects_but_not_consumer_monitors(self):
        for publisher, title in [
            ("itav", "7thSense S 系列媒体服务器新品上市"),
            ("itav", "诺瓦星云全链路方案助力三大核心会场"),
            ("itav", "摩西尔护航世界杯演播厅"),
            ("ofweek", "利亚德、雷曼、诺瓦等9家LED相关企业发布三季报"),
            ("inside", "新进展：单片集成有源驱动 Micro LED显示模块"),
        ]:
            self.assertTrue(related(headline(title, publisher)), title)
        self.assertFalse(relevant(headline("优派电竞显示器", "itav")))

    def test_representative_coverage_by_product(self):
        atlas = load_atlas()
        firms = atlas["companies"]
        self.assertEqual(set(PRIMARY), firms.keys())
        self.assertNotIn("reference", atlas)
        # TrendForce's historical fine-pitch manufacturer sample, not a current ranking.
        sample = {"unilumin", "leyard", "absen", "qiangli", "hikvision",
                  "samsung", "cailiang", "gkgd", "lg", "dahua"}
        for key in sample:
            self.assertIn("display", {b["id"] for b in firms[key]["branches"]})
        for key, name, line in [
            ("mooncell", "A712", "card"), ("brompton", "Tessera SQ200", "video"),
            ("megapixel", "PX1", "card"), ("cvte", "PCON 600", "card"),
            ("crestron", "DM-NVX-363", "network"), ("brightsign", "XC4055", "media"),
            ("macroblock", "MBI5264", "driver"), ("chipone", "ICND2210", "driver"),
            ("kinglight", "MC1010P-B-M1", "package"), ("meanwell", "UDP-300", "power"),
            ("radiant", "VisionCAL", "image"), ("asmpt", "LT300Pro", "parts"),
            ("novastar", "PIXELHUE", "video"), ("unilumin", "Black Pearl", "display"),
        ]:
            with self.subTest(key=key, line=line):
                self.assertIn(line, locate(firms[key], name))
        for co in firms.values():
            self.assertTrue(co["sources"] and co["branches"])
            for b in co["branches"]:
                self.assertTrue(b["check"] and b["evidence"] and b["groups"][0]["models"])
        self.assertTrue(any(b.get("integrated") for b in firms["qiangli"]["branches"] if b["id"] == "card"))
        self.assertFalse(matches_issuer(["This report mentions a product from Barco."], firms["barco"]))

    def test_aliases_do_not_turn_other_words_and_units_into_brands(self):
        for title, expected in [
            ("AET NX COB Pro 实测", "aet"), ("LG发布新一代Micro LED显示屏", "lg"),
            ("三星电子 The Wall 商显", "samsung"), ("京东方华灿交付 Micro LED 器件", "hcsemitek"),
            ("Megapixel HELIOS LED processing system", "megapixel"),
            ("BARCO推出 LED 视频墙", "barco"), ("青松光电发布 PCON 600 控制器", "cvte"),
            ("MAXHUB LED 会议一体机", "cvte"), ("AMiP 光电 Micro-MiP", "sanan"),
            ("艾迈谱 Micro-MiP 器件", "sanan"), ("ICND2210 驱动芯片", "chipone"),
            ("iSwitch 2000H-TR from INFOBIT", "infobit"), ("羽控推出收发卡", "digibird"),
        ]:
            with self.subTest(title=title):
                self.assertEqual(set(company_ids(headline(title))) & set(PRIMARY), {expected})
        for title in ("屏幕达到三星级能效标准", "三星酒店安装 LED 显示屏", "LED wall with a 50 megapixel camera",
                      "A sharper LED screen", "低亮度灰度表现", "Stage lighting and event screens",
                      "An exceptionally sharp LED video wall", "A new disguise for LED signs",
                      "影响 LED 灯珠寿命的三大因素", "美国 ITC 对显示屏启动调查", "液晶电视的背光方案"):
            with self.subTest(title=title):
                self.assertFalse(set(company_ids(headline(title))) & set(PRIMARY))
        for title in ("三星电子 Mini LED 背光电视", "京东方手表 Micro LED 显示屏",
                      "LG OLED smartphone displays", "索尼手机 OLED 显示屏"):
            self.assertFalse(related(headline(title)), title)
        self.assertFalse(related(headline("优派电竞显示器", "itav")))
        self.assertTrue(related(headline("Megapixel launches HELIOS 8K LED processor")))
        self.assertEqual(company_ids(headline("Seoul Semiconductor launches a new LED", "kinglight")), ["seoulsemi"])
        for key, firm in load_atlas()["companies"].items():
            tagged=company_ids(headline(firm["name"] + "发布全新 LED 产品"))
            self.assertEqual(set(tagged) & set(PRIMARY), {key})

    def test_bilingual_manufacturer_counts_as_one_publisher(self):
        note = next(n for n in load_notes().values() if n["id"] == "d04adfb55b27e18d")
        entries = [report("dicolorcn", note["links"][0], "深德彩 LED 显示方案", "2026-12-07"),
                   report("dicolor", note["links"][1], "LED display solutions", "2026-12-09")]
        data = model(entries, {k:{} for k in SOURCES}, datetime(2026,12,10,tzinfo=BJT), load_notes())
        story, = data["events"]
        self.assertEqual((story["publishers"], len(story["reports"])), (1,2))
        self.assertEqual(story["companies"], ["dicolor"])

    def test_general_news_reaches_company_and_atlas_but_not_controller_feeds(self):
        day = datetime(2026,12,25,tzinfo=BJT)
        for title, company, line in [
            ("海信推出新款 RGB Mini LED 电视", "hisense", "backlight"),
            ("LEDiL AMY-X lighting optics", "ledil", "lighting"),
            ("Avicena introduces MicroLED optical interconnect", "avicena", "optical"),
            ("Micro LED 车灯模组由晶科电子开发", "apt", "automotive"),
            ("思坦科技展示 Micro LED 微显示模组", "sitan", "near"),
        ]:
            with self.subTest(company=company):
                entry = headline(title)
                data = model([entry], {k:{} for k in SOURCES}, day, {})
                self.assertIsNone(data["events"][0]["control"])
                self.assertEqual(data["events"][0]["companies"], [company])
                self.assertEqual(data["atlas"]["leads"][0]["lines"], [line])
                self.assertIsNone(ET.fromstring(rss(data, topic="control")).find("./channel/item"))
                for args in ({"company":company}, {"topic":"atlas"}):
                    feed = ET.fromstring(rss(data, **args))
                    self.assertIn(entry.url, [n.text for n in feed.findall("channel/item/link")])

    def test_roundup_is_one_article_and_several_specific_company_lines(self):
        entry=report("inside", "/showreport/20260309-61221.html", "ISLE 2026 的展品记录", "2026-03-09")
        data=model([entry], {k:{} for k in SOURCES}, datetime(2026,3,10,tzinfo=BJT), load_notes())
        by_firm={c["company"]: c["lines"] for c in data["atlas"]["leads"]}
        self.assertEqual(by_firm["chipone"], ["driver", "card"])
        self.assertEqual(by_firm["absen"], ["display"])
        self.assertEqual(by_firm["mls"], [])
        self.assertEqual(len(data["events"]),1)
        self.assertNotIn("goerpixel",by_firm)
        for key in ("chipone","absen"):
            self.assertEqual(ET.fromstring(rss(data,company=key)).findtext("channel/item/link"),entry.url)

    def test_financial_identity_and_scope(self):
        a = load_atlas()
        self.assertEqual(set(ISSUERS), {c["code"] for c in a["companies"].values()
                                        if (c.get("market") or "").startswith(("上交所","深交所"))})
        for code, (key,name) in ISSUERS.items():
            path=f"/corp/view/vCB_AllBulletinDetail.php?stockid={code}&id=1234567"
            title=name.replace("A","Ａ")+"：2026年第三季度报告"
            entry=report("disclosures",path,title,"2026-10-31")
            self.assertEqual(company_ids(entry),[key])
            self.assertTrue(related(entry))
            mismatch=report("disclosures",path,"其他公司：与"+name+"签订合同","2026-12-01")
            self.assertFalse(company_ids(mismatch))
        records={r["id"]:r for r in a["reports"]}
        self.assertEqual(records["boeA"]["segments"][-1]["amount"], -12581548468)
        self.assertEqual(records["ledmanA"]["segmentPages"], [25,26])
        self.assertEqual(len(records["cvteA"]["segments"]), 3)
        self.assertFalse(any(b["segments"] for b in a["companies"]["hikvision"]["branches"]))

    def test_brand_is_not_a_front_page_weight(self):
        day = date(2026, 12, 24)
        def article(key):
            return dict(id=key, day=day.isoformat(), summary="", control=dict(
                priority=0, companies=[key], signal="新品与升级"))
        for first, second in [("absen", "digibird"), ("brompton", "novastar"), ("sansi", "huidu")]:
            self.assertEqual(pro_focus([article(first), article(second)], day), [first, second])
            self.assertEqual(pro_focus([article(second), article(first)], day), [second, first])

    def test_manufacturer_feeds_require_dated_same_host_and_topic_context(self):
        for key, title in [("ledman", "A new COB display in a broadcast studio"),
                           ("dicolor", "Outdoor LED display for a stage"),
                           ("dicolorcn", "LED租赁显示屏技术"),
                           ("avicena", "Avicena MicroLED optical interconnect"),
                           ("polar", "A green MicroLED development kit"),
                           ("aoto", "New virtual production facility")]:
            origin = SOURCES[key].origin
            sample = f"""<rss><channel><item><title>{title}</title><link>{origin}/news/view/</link>
            <pubDate>Thu, 24 Dec 2026 11:10:34 +0000</pubDate></item>
            <item><title>Wrong publisher LED wall</title><link>https://invalid.example/news/x/</link>
            <pubDate>Thu, 24 Dec 2026 11:00:00 +0000</pubDate></item>
            <item><title>Undated LED display</title><link>{origin}/news/y/</link></item></channel></rss>"""
            row, = parse(key, "rss", sample.encode())
            self.assertEqual((row.day, row.time), ("2026-12-24", "19:10"))
            self.assertEqual(company_ids(row), [SOURCES[key].publisher or key])
            self.assertTrue(relevant(row))
            self.assertFalse(relevant(headline("Annual party and awards", key)))
            self.assertFalse(relevant(headline("Poster Series", key)))

    def test_every_company_is_in_the_directory_and_has_a_working_subscription(self):
        data = model([headline("Brompton Tessera SQ200 LED video processor", "brompton")],
                     {key: {} for key in SOURCES}, datetime(2026,12,25,tzinfo=BJT), {})
        self.assertEqual(set(data["control"]["directory"]), set(PRIMARY))
        self.assertEqual(set(data["control"]["perspectives"]), set(data["control"]["specialists"]))
        for co in PRIMARY:
            node = ET.fromstring(rss(data, company=co))
            self.assertIn(data["control"]["brands"][co], node.findtext("channel/title"))
            self.assertEqual(len(node.findall("channel/item")), int(co == "brompton"))
