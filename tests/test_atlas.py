"""The atlas should preserve provenance and be conservative about claims."""
import json
import unittest
from xml.etree import ElementTree as ET

from ledhot.atlas import attach, comparisons, filing_period, load_atlas, validate
from ledhot.catalog import read_values
from ledhot.sources import parse, report
from ledhot.control import related, company_ids, phase
from ledhot.build import rss, last_read
from ledhot.editor import classify
from datetime import datetime, timezone


def sample(key, co, title, day="2026-12-01", url="https://example.org/story"):
    return dict(id=key, title=title, control={"companies": [co]} if co else None,
                day=day, reports=[{"url": url}])


def edition(*stories, catalogs=()):
    return dict(events=list(stories), archive=[], control=dict(catalogs=catalogs),
                updated="2026-12-26T13:00:00+08:00", site="https://example.org/")


class AtlasTest(unittest.TestCase):
    def test_success_time_is_not_advanced_by_a_partial_collection(self):
        now=datetime(2026,12,26,6,30,tzinfo=timezone.utc)
        previous=dict(updated="2026-12-25T14:30:00+08:00",offline=False,
                      sources=[{"id":"digibird","status":"ok"}])
        last=last_read("error","digibird",now,previous)
        self.assertEqual(last,previous["updated"])
        previous["sources"][0].update(status="error",lastFull=last)
        self.assertEqual(last_read("partial","digibird",now,previous),last)
        self.assertIsNone(last_read("partial","novastar",now,previous))
        previous["sources"][0].update(lastFull="2030-12-25T14:30:00+08:00")
        self.assertIsNone(last_read("error","digibird",now,previous))
        self.assertEqual(last_read("ok","digibird",now,previous),now.isoformat(timespec="seconds"))

    def test_real_financial_baseline(self):
        a = load_atlas()
        self.assertNotIn("reference", a)
        self.assertTrue({"novastar", "huidu", "colorlight", "kystar", "digibird",
                         "tricolor", "leyard", "unilumin"} <= a["companies"].keys())
        self.assertEqual(set(a["rivals"]), {"novastar", "colorlight", "huidu", "kystar"})
        self.assertGreaterEqual(len(a["reports"]), 17)
        self.assertEqual({r["company"] for r in a["reports"] if r["market"].startswith("全国股转")}, {"digibird"})
        for r in a["reports"]:
            if r["id"] == "colorQ":
                self.assertGreater(r["yoy"], 0)
                self.assertLess(r["quarter"]["yoy"], 0)
            if r["id"] == "leyH":
                self.assertEqual(r["segmentUnit"], "亿元")
        branch = lambda k: next(b for b in a["companies"][k]["branches"] if b["id"] == "card")
        self.assertEqual(branch("digibird")["segments"], ["集中式音视频处理设备"])
        self.assertNotIn("接收卡", branch("novastar")["segments"])
        self.assertIn("接收卡", branch("colorlight")["segments"])

    def test_wrong_table_value_period_or_evidence_fails_build(self):
        def bad(edit):
            a = load_atlas()
            edit(a)
            with self.assertRaises(ValueError):
                validate(a)
        bad(lambda a: a["reports"][0]["segments"][1].update(amount=18))
        bad(lambda a: a["reports"][0].update(code="019999"))
        bad(lambda a: a["reports"][0].update(totalPage=99999))
        bad(lambda a: next(t for t in a["reports"] if t["id"] == "colorQ")["quarter"].update(total=1000))
        bad(lambda a: a["changes"][0].update(evidence=[dict(report="birdA", page=7)]))
        bad(lambda a: a["changes"][0].update(evidence=[dict(url="javascript:void(0)", label="X")]))
        bad(lambda a: a["changes"][0].update(lines=["unknown"]))
        bad(lambda a: a["changes"][0].update(day="2099-01-01"))
        bad(lambda a: a.update(reference="novastar"))
        bad(lambda a: a["companies"]["absen"].update(aliases=["卡莱特"]))
        bad(lambda a: a["companies"]["brompton"]["branches"][0].update(evidence=[]))

    def test_hardware_software_and_fixes_are_separate(self):
        cases = {c["id"]: c for c in load_atlas()["changes"]}
        self.assertEqual(cases["kystar-331"]["kind"], "版本待核")
        self.assertEqual(cases["novalct-594-fix"]["kind"], "明确修复")
        self.assertIsNone(cases["novalct-594-fix"]["day"])
        fix = cases["novalct-594-fix"]
        for version in ("V5.9.3", "V5.9.4"):
            self.assertIn(version, fix["title"])
            self.assertTrue(any(version in ref["url"] and ref["url"].endswith("#page=27")
                                for ref in fix["evidence"]))
        self.assertEqual(cases["huidu-ai"]["day"], "2026-10-20")
        self.assertTrue(set(cases["huidu-ai"]["lines"]) >= {"card", "video", "media"})
        self.assertNotEqual(cases["coex-10g"]["clock"], "首发日")
        self.assertIn("在", cases["hcf10"]["prior"])

    def test_new_title_is_not_a_verified_launch(self):
        a = attach(edition(sample("abc", "colorlight", "HCF10 系列推出新版"),
                           sample("irrelevant", None, "HCF10"),
                           sample("unknown", "huidu", "HCF10"),
                           sample("kystar-331", "kystar", "V3.3.1")))
        self.assertEqual(len(a["leads"]), 2)
        self.assertEqual(a["leads"][0]["lines"], ["card"])
        self.assertEqual(a["leads"][1]["lines"], [])
        self.assertTrue(all(x["kind"] == "报道待核" for x in a["leads"]))

    def test_announcement_and_milestone_are_not_product_releases(self):
        for title, kind, signal in [
                ("利亚德、雷曼、诺瓦等9家LED相关企业发布三季报","产业动态","经营动向"),
                ("凯视达亮相LED行业研讨会","技术进展","技术方案"),
                ("世界杯从揭幕战到决赛，诺瓦星云全程护航","应用案例","项目交付"),
                ("Colorlight Universe Series: 5 Landmark UHD Display Case Studies","应用案例","项目交付")]:
            src = "kystar" if "凯视达" in title else "inside"
            row = report(src,"/article/211",title,"2026-12-25")
            self.assertEqual(classify(title,row.url),kind)
            self.assertEqual(phase(row,kind)[0],signal)
            if "三季报" in title:
                self.assertTrue({"novastar","leyard"}<=set(company_ids(row)))

    def test_new_products_in_filter_remain_unverified(self):
        changes = attach(edition(sample("fresh","huidu","厂商发布新款接收卡")))["leads"]
        self.assertEqual(changes[0]["bucket"],"product")
        self.assertEqual(changes[0]["kind"],"报道待核")

    def test_same_version_is_a_clue_only_with_matching_company_and_family(self):
        def index(name):
            event=sample("one","kystar","凯视达下载中心 · Kommander云控助手（2.13.426）",day="2026-12-15")
            event["reports"][0].update(day=event["day"],title=event["title"])
            channel=dict(id="kommander-t",company="kystar",name="播控",url="https://example.org/list",
                         changes=[dict(day="2026-12-26",names=[name])])
            info=attach(edition(event,catalogs=[channel]))
            return next(c for c in info["leads"] if c["kind"]=="目录变化")["priorVersions"]
        self.assertEqual(index("Kommander云控_ V2.13.426")[0]["day"],"2026-12-15")
        self.assertFalse(index("Kommander Z1 V2.13.426"))
        self.assertFalse(index("Kommander云控 V2.13.4261"))
        self.assertFalse(index("某软件 2.13.426"))

    def test_catalogue_observation_keeps_its_date_type(self):
        common = dict(company="novastar", name="VMP", url="https://example.org/menu")
        a = attach(edition(catalogs=[
            dict(id="first", **common, values=["VMP V1.1.0"], changes=[]),
            dict(id="second", **common, values=["VMP V1.1.1"],
                 changes=[{"day": "2026-12-23", "names": ["VMP V1.1.1"]}])]))
        self.assertEqual(len(a["leads"]), 1)
        self.assertEqual(a["leads"][0]["clock"], "首次观察日")
        self.assertEqual(a["leads"][0]["bucket"], "product")
        self.assertEqual(a["leads"][0]["lines"], ["card"])

    def test_prior_period_and_conflicting_basis(self):
        atlas=load_atlas()
        self.assertGreaterEqual(len(atlas["reports"]),34)
        data={r["id"]:r for r in atlas["reports"]}
        pairs=comparisons(atlas["reports"])
        self.assertEqual(pairs["novaH"]["previous"],"novaPH")
        self.assertEqual(pairs["colorA"]["previous"],"colorPA")
        self.assertEqual(pairs["colorQ"]["previous"],"colorPQ")
        self.assertEqual(pairs["colorH"]["segments"][0]["points"],-4.0)
        self.assertEqual(pairs["colorH"]["segments"][1]["points"],0.97)
        self.assertEqual(data["leyA"]["segments"][-1]["yoy"],-27.57)
        self.assertEqual(data["uniH"]["segments"][0]["alternative"],{"page":28,"yoy":-3.54})
        self.assertEqual(pairs["uniA"]["segments"][1]["previous"],510566140.32)
        self.assertEqual(pairs["leyH"]["segments"][0]["points"],-2.58)
        # Last year's revenue share once got mistaken for the YoY growth in a PDF.
        data["leyA"]["segments"][-1]["yoy"]=0.35
        with self.assertRaisesRegex(ValueError,"YoY"):
            validate(atlas)
        data["leyA"]["segments"][-1]["yoy"]=-27.57
        data["uniH"]["segments"][0].pop("alternative")
        with self.assertRaisesRegex(ValueError,"YoY"):
            validate(atlas)

    def test_disclosure_deduplication(self):
        self.assertEqual(filing_period("诺瓦星云：2026年半年度报告"), "2026-06-30")
        self.assertEqual(filing_period("卡莱特：2026年三季度报告"), "2026-09-30")
        self.assertEqual(filing_period("小鸟科技 2025 年年度报告"), "2025-12-31")
        self.assertFalse(filing_period("2026年半年度报告（更正后）"))
        self.assertFalse(filing_period("2026年半年度报告摘要"))
        a = attach(edition(sample("known", "colorlight", "卡莱特：2026年三季度报告", "2026-10-29"),
                           sample("new", "novastar", "诺瓦星云：2026年年度报告", "2027-04-25")))
        self.assertEqual([q["story"] for q in a["leads"]], ["new"])
        self.assertEqual(a["leads"][0]["periodEnd"], "2026-12-31")
        self.assertEqual([q["id"] for q in a["reports"] if "story" in q], ["colorQ"])

    def test_publisher_for_sub_brand_and_no_installer_in_feed(self):
        fixture = """<a href="https://cdn.example.org/x.exe"><h5>Kommander T3_V8.2.149</h5>
            <p>更新时间：2026年12月15日</p></a><a><h5>Kommander T3</h5><p>更新时间：2026年10月12日</p></a>"""
        row, = parse("kommander","kommander",fixture.encode())
        self.assertNotIn(".exe", row.url)
        self.assertIn("/news/downlist/pid/5/cid/15.html#:~:text=", row.url)
        self.assertEqual(row.day, "2026-12-15")
        self.assertTrue(related(row))
        self.assertEqual(phase(row, "产业动态"), ("新品与升级", "下载页更新"))
        self.assertEqual(company_ids(row), ["kystar"])
        self.assertEqual(read_values("kommander-t", fixture.encode()), ["Kommander T3_V8.2.149"])

    def test_year_precision_and_historic_counterexample(self):
        hx = load_atlas()["companies"]["huidu"]["history"]
        self.assertTrue(any(h["period"]=="2019" and "video" in h["lines"] for h in hx))

    def test_affiliate_news_requires_real_date_and_publisher(self):
        payload = """<a href="/index.php/content/detail/catid/1/cid/26/id/255.html">
            <p class="index_news_text61">嗨动视觉入围音视频项目</p><p class="index_news_text63">2026-09-20</p></a>
            <a href="/index.php/content/detail/catid/1/cid/26/id/256.html">
              <p class="index_news_text61">嗨动视觉入围其他项目</p><img src="/2026-03-02/x.jpg"></a>"""
        row, = parse("hynamic","hynamic",payload.encode())
        self.assertEqual(row.day,"2026-09-20")
        self.assertEqual(company_ids(row),["novastar"])
        self.assertTrue(related(row))
        fixture = """<script>{"id":"58","title":"羽控发布拼接控制设备","desc":"设备",
                     "date":"2026-12-16 20:31:00"}</script>"""
        row, = parse("yukit","yukit",fixture.encode())
        self.assertEqual(row.url,"https://www.yukit.com.cn/news/58")
        self.assertEqual(company_ids(row),["digibird"])
        self.assertTrue(related(row))

    def test_version_note_keeps_different_versions_on_the_same_page(self):
        payload = """<div class="downloadTitle"><p>灵石可视化控制平台 V13.3.0</p>
          <div class="downloadContent">2026.11.2 V13.3.0
          配套设备 DCS3 V3.8.0
          2026.8.19 V13.2.1
          其他内容</div><a href="/sample.exe">下载</a></div>"""
        rows=parse("hynamic","lingstone",payload.encode())
        self.assertEqual([row.day for row in rows],["2026-11-02","2026-08-19"])
        self.assertEqual(len({row.url for row in rows}),2)
        self.assertTrue(all(".exe" not in row.url for row in rows))

    def test_actual_competitor_context_not_just_a_protocol(self):
        a=load_atlas()
        lane=next(b for b in a["companies"]["novastar"]["branches"] if b["id"]=="network")
        self.assertFalse(lane.get("integrated"))
        self.assertIn("泰山 5U",[m for g in lane["groups"] for m in g["models"]])
        joint=next(r for r in a["relationships"] if r["id"]=="joint")
        self.assertEqual(len(joint["transactions"]),3)
        self.assertEqual({t["report"] for t in joint["transactions"]},{"leyH","birdH"})

    def test_neeq_needs_the_expected_issuer(self):
        item = dict(codes=[dict(stock_code="874660", short_name="小鸟科技")],
                    title="小鸟科技:2026年半年度报告", notice_date="2026-08-25 00:00:00",
                    art_code="AN202608251828403905")
        def read(values):
            return parse("neeq", "neeq", json.dumps({"re":True,"result":values}).encode())
        row, = read([item])
        self.assertTrue(related(row))
        self.assertEqual(company_ids(row), ["digibird"])
        self.assertEqual(row.day, "2026-08-25")
        self.assertTrue(row.url.endswith("?id=AN202608251828403905&pageIndex=1"))
        for invalid in [dict(codes=[]),dict(art_code="AN123&amp;"),dict(title="其他公司"),
                        dict(codes=[{"stock_code":"301589","short_name":"小鸟科技"}])]:
            with self.assertRaises(ValueError):
                read([{**item,**invalid}])

    def test_one_event_can_describe_different_kinds_of_product_changes(self):
        change = next(c for c in load_atlas()["changes"] if c["id"] == "huidu-ai")
        rows = {f["line"]: f for f in change["facets"]}
        self.assertEqual(rows["card"]["level"], "型号扩展")
        self.assertIn("3 月",rows["platform"]["fact"])
        self.assertEqual(len(rows),4)

    def test_rivals_feed_uses_original_links(self):
        data = edition(sample("one", "novastar", "COEX 规格更新"), sample("two", "digibird", "VWC 系列"))
        data["atlas"] = attach(data)
        nodes = ET.fromstring(rss(data, topic="rivals")).findall("channel/item")
        titles = [el.findtext("title") for el in nodes]
        self.assertTrue(any("COEX 规格更新" in t for t in titles))
        self.assertFalse(any("VWC 系列" in t or "DP3269S" in t for t in titles))
        self.assertEqual(len(nodes), len({el.findtext("guid") for el in nodes}))
        self.assertTrue(all(el.findtext("link").startswith("https://") for el in nodes))

    def test_atlas_feed_includes_all_companies_and_counts_shared_coverage_once(self):
        one = sample("new", "digibird", "多家公司展示新一代设备", day="2026-12-27")
        one["control"]["companies"].extend(["megapixel", "absen", "av"])
        data = edition(one)
        data["atlas"] = attach(data)
        feed = ET.fromstring(rss(data, topic="atlas"))
        self.assertEqual(feed.findtext("channel/link"), data["site"] + "?view=atlas&mode=timeline")
        headlines = [n.text for n in feed.findall("channel/item/title") if one["title"] in n.text]
        self.assertEqual(len(headlines), 1)
        for name in ("小鸟科技", "Megapixel", "艾比森"):
            self.assertIn(name, headlines[0])
        self.assertNotIn("其他专业视听", headlines[0])


if __name__ == "__main__":
    unittest.main()
