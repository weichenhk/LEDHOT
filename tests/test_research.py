"""Deterministic, network-free checks for the local research workflow."""
from datetime import datetime,timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lxml import html
import requests

from ledhot import excerpts, filings, local_model, research, vendor_check
from ledhot.sources import BJT, report
from ledhot.atlas import load_atlas
from tools.prepare_local import partial


class ResearchTest(unittest.TestCase):
    def setUp(self):
        self.atlas = load_atlas()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dest = Path(self.tmp.name)

    def test_match_issuer_before_accepting_an_announcement(self):
        item = dict(art_code="AN202610281831127898",
                    codes=[dict(short_name="卡莱特",stock_code="301391")],
                    notice_date="2026-10-29 00:00:00",title="卡莱特:2026年三季度报告")
        def read(rows):
            return filings.index_rows(json.dumps(dict(success=1,data={"list":rows})), "A", self.atlas)
        accepted, matching = read([item,{**item,"title":item["title"]+"摘要"}])
        self.assertEqual(matching,["colorlight"])
        self.assertEqual(len(accepted),1)
        self.assertEqual(accepted[0]["periodEnd"],"2026-09-30")
        self.assertEqual(accepted[0]["url"],"https://pdf.dfcfw.com/pdf/H2_AN202610281831127898_1.pdf")
        revised, _ = read([{**item,"title":item["title"]+"（修订版）"}])
        self.assertTrue(revised[0]["revision"])
        self.assertEqual(read([{**item,"art_code":"AN0000?url="}])[0],[])
        for codes in ([],[dict(stock_code="874660",short_name="小鸟科技")],
                      [dict(stock_code="301391",short_name="小鸟科技")]):
            with self.assertRaises(ValueError):
                read([{**item,"codes":codes}])

    def test_cannot_trust_unknown_pdf_sources_or_a_replacement_file(self):
        record = self.atlas["reports"][0]
        self.assertTrue(filings.valid_pdf(record["url"]))
        for url in ("https://other.example/file.pdf",record["url"]+"?token=x","file:///example.pdf"):
            with self.assertRaises(ValueError):
                filings.document({**record,"url":url},True,self.dest)
        fake=self.dest/(record["sha256"]+".pdf")
        fake.write_bytes(b"%PDF-1.5 replaced")
        with self.assertRaises(ValueError):
            filings.document(record,False,self.dest)
        self.assertEqual(fake.read_bytes(),b"%PDF-1.5 replaced")

    def test_boe_ticker_and_hc_semitek_do_not_cross_issuer_boundaries(self):
        items=[dict(art_code="AN202610281831127898",codes=[dict(short_name="京东方Ａ",stock_code="000725")],
                    notice_date="2026-10-29 00:00:00",title="京东方A:2026年三季度报告")]
        raw=json.dumps(dict(success=1,data={"list":items}))
        rows, issuers=filings.index_rows(raw, "A", self.atlas)
        self.assertEqual(issuers,["boe"])
        self.assertEqual(rows[0]["company"],"boe")
        items[0]["codes"][0]["stock_code"]="300323"
        with self.assertRaises(ValueError):
            filings.index_rows(json.dumps(dict(success=1,data={"list":items})), "A", self.atlas)

    def test_split_decimals_are_not_fabricated(self):
        rec = dict(sha256="a"*64, pages=1, total=3550794370.70,totalPage=1, segmentPages=[1],
                   segments=[dict(name="智慧显示",amount=3305791862.39)])
        company=self.atlas["companies"]["unilumin"]
        txt=company["legal"]+"\n合计 3,550,794,370.70\n智慧显示 3,305,791,862.  2,496,219,055.\n 39     42"
        total, split = filings.audit(rec,"a"*64,[txt],company)
        self.assertEqual(total["exact"],[1])
        self.assertFalse(split["exact"])
        with self.assertRaises(ValueError):
            filings.audit(rec,"b"*64,[txt],company)
        with self.assertRaises(ValueError):
            filings.audit(rec,"a"*64,[txt],self.atlas["companies"]["digibird"])

    def test_text_and_tables_differ(self):
        texts=["公司推出了新款视频处理设备，增加 IPMX 接入。",
               "分产品     主营业务分产品     营业收入\n视频处理设备   24,000,000.00   8,000,000.00"]
        hits=filings.passages(texts)
        self.assertTrue(any(h["page"]==1 and not h["manual"] for h in hits))
        self.assertTrue(any(h["page"]==2 and h["manual"] for h in hits))

    def test_release_excerpt_stops_at_another_version(self):
        doc = """<div class="downloadContent">2026.11.2 V13.3.0
          【新增内容】支持更多设备，适配园区调度。 【修复内容】【注意事项】现有配置需核对。
          2026.8.19 V13.2.1 【修复内容】修复应用在某些环境下启动后无窗口问题。
          2026.7.10 V13.2.0 【修复内容】修复图层状态异常的问题。</div>"""
        path = "https://www.hynamic.cn/index.php/Down/down/catid/23.html#:~:text="
        text = excerpts.body(doc.encode(),path+"2026.8.19%20V13.2.1")
        self.assertIn("无窗口",text)
        self.assertNotIn("图层状态",text)
        self.assertNotIn("园区调度",text)
        self.assertIsNone(excerpts.reader("https://www.hynamic.cn/download/setup.exe"))
        self.assertIsNone(excerpts.reader("https://mp.weixin.qq.com/s/share"))
        self.assertIsNone(excerpts.reader("https://www.huidu.cn/CnNews/61.html?secret=1"))
        self.assertIsNone(excerpts.reader("https://www.huidu.cn.evil.example/CnNews/61.html"))

    def test_material_export_uses_verified_line_names_not_model_guesses(self):
        case=dict(company="novastar",title="COEX",clock="报道日期",day="2026-12-01",
                  lines=["控制与收发卡"],text="COEX 软件支持某型号",url="https://example.org/",
                  previous=[],question="检查兼容范围",suggestion=dict(status="候选",kind="能力扩展",
                  evidence="COEX 软件支持某型号",product="COEX"))
        text=research.md_pack(dict(stamp="2026-12-26",firms={"novastar":"诺瓦"},queue=[case]))
        self.assertIn("控制与收发卡",text)
        self.assertIn("能力扩展 · COEX",text)
        self.assertNotIn("undefined",text)

    def test_local_text_never_uses_external_network(self):
        f=self.dest/"sample.md"
        f.write_text("新版本标题\\n接收卡现场的本机记录。",encoding="utf8")
        args=research.parser().parse_args(["--text",str(f),"--company","huidu","--fetch-reports","--direct"])
        with patch.object(filings,"fetch",side_effect=AssertionError("unexpected remote call")), \
             patch.object(excerpts,"fetch",side_effect=AssertionError("unexpected source call")), \
             patch.object(vendor_check,"collect_source",side_effect=AssertionError("no live vendors")), \
             patch.object(research,"CACHE", self.dest), patch.object(research,"OUT",self.dest), \
             patch.object(research,"render"),patch.object(research,"review_pdf",return_value=dict(
                  verified=False,pending=False,company="",checks=[])),patch("builtins.print"):
            out=research.process(args)
            self.assertTrue(args.offline)
            self.assertEqual([item["company"] for item in out["queue"]],["huidu"])
            self.assertTrue(out["queue"][0]["private"])
            self.assertNotIn("file:",out["queue"][0]["url"])

    def test_negative_control_and_award_year_do_not_create_events(self):
        self.assertEqual(filings.signal("图标不展示"),"无法判断")
        self.assertEqual(filings.signal("修复图标不展示和模块卡死问题"),"明确修复")
        self.assertEqual(filings.signal("发布三款年度硬件新品，含 R8s 接收卡"),"型号发布")
        self.assertNotEqual(filings.signal("申请年度产品评选"),"经营披露")
        self.assertNotEqual(filings.signal("是否已修复模块卡死"),"明确修复")

    def test_timeline_context_hides_later_events(self):
        context=research.company_notes(self.atlas,"huidu",["card","platform"],"2026-04-10")
        self.assertTrue(all(s[:7]<"2026-04" for s in context["previous"]))
        self.assertTrue(any("2026-03" in s for s in context["previous"]))

    def test_stale_and_failed_sources_can_be_checked_independently(self):
        now=datetime(2026,12,26,15,30,tzinfo=BJT)
        public=dict(updated=now.isoformat(),offline=False,sources=[dict(id="kystar",status="error"),
                        dict(id="kommander",status="ok")])
        self.assertEqual(vendor_check.required_keys(public,{"kystar"},now),["kystar"])
        self.assertEqual(set(vendor_check.required_keys(public,{"kystar"},now+timedelta(hours=13))),
                         {"kystar","kommander"})
        self.assertEqual(vendor_check.required_keys(public,{"huidu"},now,True),["huidu"])

    def test_local_read_hides_items_already_on_site(self):
        now=datetime(2026,12,26,15,30,tzinfo=BJT)
        public=dict(control={"catalogs":[]},events=[],archive=[])
        card=report("huidu","/CnNews/0021.html","灰度新增接收卡测试项目","2026-12-25")
        baseline=vendor_check.reconcile("huidu",{},[card],{"huidu-set":["HDSet V1.0"]},
                                        {"status":"ok"},now,{})
        self.assertFalse(baseline["observations"])
        added=vendor_check.reconcile("huidu",baseline,[],{"huidu-set":["HDSet V1.1"]},
                                     {"status":"ok"},now,{})
        after=vendor_check.reconcile("huidu",added,[],{},{"status":"error"},now,{})
        self.assertEqual(after["lastFull"],baseline["lastFull"])
        self.assertEqual(len(list(vendor_check.unseen("huidu",after,public,{},now))),2)
        public["events"]=[{"reports":[{"url":card.url}]}]
        self.assertFalse(list(vendor_check.unseen("huidu",after,public,
                              {"huidu-set":{"values":["HDSet V1.1"]}},now)))
        self.assertFalse(list(vendor_check.unseen("huidu",after,public,{},now+timedelta(days=47))))

    def test_same_content_not_counted_twice(self):
        row=dict(id="item",url="https://example.org/a",text="test",title="设备故障",day="2026-10-03")
        a=research.new_state([row],{},"2026-12-01")
        self.assertEqual(row["diff"],"首次建档")
        b=research.new_state([row],a,"2026-12-10")
        self.assertEqual(row["diff"],"此前已见")
        new={**row,"id":"new"}
        row["text"]="changed"
        research.new_state([row,new],b,"2026-12-26")
        self.assertEqual(row["diff"],"资料变化")
        self.assertEqual(row["first"],"2026-12-01")
        self.assertEqual(new["diff"],"本次新增")

    def test_offline_means_no_external_calls(self):
        args=research.parser().parse_args(["--offline","--fetch-reports"])
        with patch.object(filings,"fetch",side_effect=AssertionError("unexpected remote call")), \
             patch.object(research,"CACHE", self.dest), patch.object(research,"OUT",self.dest), \
             patch.object(research,"ROOT",self.dest), \
             patch.object(research,"render") as render, \
             patch.object(research,"review_pdf",return_value=dict(verified=False,pending=False,company="",checks=[])), \
             patch.object(local_model,"server",side_effect=AssertionError("unexpected model")),patch("builtins.print"):
            out=research.process(args)
            self.assertEqual(out["models"],0)
            self.assertEqual(out["method"],"仓库基线")
            render.assert_called_once()
            self.assertTrue(all(x["note"]=="离线" for x in out["statuses"]))

    def test_private_render_escapes_source_material(self):
        value="</script><script>console.error('should never run')</script>"
        obj=dict(added=0,queue=[{"company":"colorlight","title":value,"clock":"发布日期","day":"",
                                 "lines":[],"text":"", "url":"https://example.org/", "previous":[], "question":""}],
                 stamp="2026-12-26T12:15:00+08:00", source="", method="offline", site=research.SITE,
                 firms={"colorlight":"卡莱特"},rivals=[], hits=0,total=0,models=0,first=True,reviewed=0,
                 warnings=[value],statuses=[],reports=[],focus="")
        research.render(obj,self.dest)
        page=(self.dest/"index.html").read_text(encoding="utf-8")
        doc=html.fromstring(page)
        self.assertEqual(len(doc.xpath("//script")),2)
        self.assertFalse(doc.xpath("//script/@src"))
        self.assertNotIn("<script>console.error(",page)
        self.assertEqual(json.loads(doc.xpath("string(//script[@id='payload'])"))["queue"][0]["title"],value)


class LocalModelTest(unittest.TestCase):
    def test_must_abstain_without_grounding(self):
        text="凯视达控制系统软件 V3.3.1 列入下载中心"
        guess=dict(kind="版本待核",product="V3.3.1", evidence=text)
        self.assertEqual(local_model.validated(guess,text)["kind"],"版本待核")
        for patch_ in (dict(product="V3.3.2"),dict(evidence="新版本已修复缺陷"),dict(kind="明确修复"),
                       dict(kind="项目交付"),dict(kind="型号发布"),dict(kind="首发"),dict(extra="unexpected")):
            with self.assertRaises(ValueError):
                local_model.validated({**guess,**patch_},text)

    def test_real_fix_is_one_line_not_a_whole_release(self):
        text="NovaLCT 修复 DP3269S 配置文件回读失败"
        item=dict(kind="明确修复",product="DP3269S",evidence=text)
        self.assertIn("回滚",local_model.validated(item,text)["question"])
        for t in ("V3.3.1 是否修复 DP3269S 配置文件回读失败","计划修复 DP3269S 回读失败"):
            with self.assertRaises(ValueError):
                local_model.validated({**item,"evidence":t},t)

    def test_exact_passage_is_resolved_locally(self):
        text="公司介绍了自身的产品线。报告期内，北京嗨动推出泰山系列光纤坐席系统。"
        blocks=local_model.split_evidence(text)
        info=local_model.selected_result({"kind":"型号发布","passage":"2"},blocks,text)
        self.assertEqual(info["product"],"泰山系列")
        self.assertEqual(info["evidence"],"报告期内，北京嗨动推出泰山系列光纤坐席系统。")
        self.assertNotIn("line",info)
        for bad in ({"kind":"型号发布","passage":"9"},
                    {"kind":"型号发布","passage":"2","evidence":"添加未提供的描述"},
                    {"kind":"明确修复","passage":"2"}):
            with self.assertRaises(ValueError):
                local_model.selected_result(bad,blocks,text)
        self.assertEqual(local_model.product_in("ISE 2026 展会"),"")
        self.assertEqual(local_model.product_in("Kommander 360 8.2.150"),"Kommander 360")

    def test_software_upgrade_is_not_a_new_hardware_release(self):
        text="诺瓦星云 H 系列旗舰拼控 V2.3.0 升级发布"
        hypothesis=dict(kind="型号发布",product="H 系列",evidence=text)
        with self.assertRaisesRegex(ValueError,"software version"):
            local_model.validated(hypothesis,text)
        question="是否修复了接收卡的回读失败"
        with self.assertRaisesRegex(ValueError,"unconfirmed"):
            local_model.validated(dict(kind="明确修复",product="接收卡",evidence=question[2:]),question)

    def test_model_cache_is_per_company_and_text(self):
        a=local_model.cache_key("A","v1")
        self.assertNotEqual(a,local_model.cache_key("B","v1"))
        self.assertNotEqual(a,local_model.cache_key("A","v2"))

    def test_dropped_connection_resumes_right_after_last_completed_block(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"8.part"
            path.write_bytes(b"abc")
            calls=[]
            class Source:
                def get(self,url,**kw):
                    calls.append(kw["headers"]["Range"])
                    offset=11 if len(calls)==1 else 13
                    self.headers={"Content-Range":f"bytes {offset}-15/16"}
                    return self
                status_code=206
                def __enter__(self):return self
                def __exit__(self,*args):return False
                def iter_content(self,n):
                    if len(calls)==1:
                        yield b"de"
                        raise requests.ConnectionError()
                    yield b"fgh"
            class Stop:
                def is_set(self): return False
                def wait(self, seconds): pass
            partial(Source(),path,8,15,16,Stop())
            self.assertEqual(calls,["bytes=11-15","bytes=13-15"])
            self.assertEqual(path.read_bytes(),b"abcdefgh")


if __name__=="__main__":
    unittest.main()
