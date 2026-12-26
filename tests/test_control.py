from datetime import date, datetime
from pathlib import Path
import unittest
from xml.etree import ElementTree as ET

from ledhot.build import model, rss
from ledhot.catalog import CHANNELS, evolve, read_values
from ledhot.control import company_ids, PRIMARY, related
from ledhot.editor import editorial, load_notes, relevant, select
from ledhot.sources import BJT, SOURCES, parse, report, source_url


def sample(key, text, day="2026-03-01", path="/article/1"):
    return report(key, path, text, day)


class ControlTest(unittest.TestCase):
    def test_grayscale_is_not_huidu(self):
        a = sample("inside","低亮度下灰度精修的技术进展")
        self.assertNotIn("huidu",company_ids(a))
        self.assertTrue(related(a))
        b = sample("inside","灰度科技发布接收卡")
        self.assertIn("huidu",company_ids(b))

    def test_relevance_and_false_positives(self):
        for row,expected in [
            (sample("itav","COEX-10G光纤直连解决方案发布"), True),
            (sample("digibird","小鸟科技助力能源企业会务空间升级"),True),
            (sample("colorcn","某智算平台参访交流活动"),False),
            (sample("colorlight","HCF10 | 10G Direct Fiber Solution"),True),
            (sample("colorlight","A new DeepSeek model deployed"),False),
            (sample("inside","Mini LED 背光电视新品发布"),False),
            (sample("inside","运动手表换用 Micro LED 显示屏"),False),
            (sample("inside","8K LED 电影屏进入影院"),True),
            (sample("novastar","诺瓦星云通过海关AEO高级认证"),False),
        ]:
            with self.subTest(row=row):
                self.assertEqual(related(row),expected)
                if expected:
                    self.assertTrue(relevant(row))

    def test_control_and_general_have_different_windows(self):
        now = datetime(2026,6,1,10,tzinfo=BJT)
        keep=sample("inside","国产 LED 发送卡发布",path="/p/ok")
        fresh=sample("inside","最新 Mini LED 背光发布","2026-05-31",path="/p/new")
        rows=select([], [keep,fresh,sample("inside","新款 Mini LED 电视发布"),sample("itav","COEX 10G 光纤直连","2025-06-01")],now,{})
        states={k:{} for k in SOURCES}
        d=model(rows,states,now,{})
        self.assertEqual(len(d["events"]),1)
        self.assertEqual(d["archive"][0]["title"],keep.title)
        self.assertEqual(len(d["control"]["ids"]),1)
        self.assertEqual(ET.fromstring(rss(d,topic="control")).findtext("./channel/item/title"),keep.title)
        self.assertEqual(ET.fromstring(rss(d,desk="cards")).findtext("./channel/item/title"),keep.title)
        self.assertEqual(ET.fromstring(rss(d)).findtext("./channel/item/title"),fresh.title)
        self.assertEqual(set(d["control"]["directory"]),set(PRIMARY))

    def test_disclosure_links_keep_ids_only(self):
        path="/corp/view/vCB_AllBulletinDetail.php?stockid=301589&id=9876543"
        self.assertTrue(source_url("disclosures",path).endswith(path))
        for bad in (path+"&url=http://bad",path.replace("301589","999999"),path.replace("9876543","text")):
            with self.assertRaises(ValueError):
                source_url("disclosures",bad)
        record=sample("disclosures","诺瓦星云：2026年三季度报告",path=path)
        self.assertTrue(relevant(record))
        self.assertFalse(relevant(sample("disclosures","诺瓦星云：关于股份回购进展公告",path=path)))
        feed=ET.fromstring(rss(model([record],{k:{} for k in SOURCES},datetime(2026,3,2,tzinfo=BJT),{}),company="novastar"))
        self.assertEqual(feed.findtext("./channel/item/link"),record.url)

    def test_configuration_is_consistent(self):
        self.assertTrue(all(c.source in SOURCES for c in CHANNELS.values()))
        for url,note in load_notes().items():
            key=next(k for k,s in SOURCES.items() if url.startswith(s.origin+"/"))
            self.assertEqual(source_url(key,url),url)
            if "control" in note:
                self.assertIn(note["control"]["signal"],("新品与升级","技术方案","经营动向","项目交付"))


class AdapterTest(unittest.TestCase):
    def test_digibird_joins_date_by_id(self):
        markup = r'''<a href="/news/12"><h3>显示控制设备升级</h3><p>2024-01-01</p></a>
          <a href="/news/77"><h3>没有日期的新闻</h3></a>
          <script>bundle("{\"id\":12,\"title\":\"显示控制设备升级\",\"desc\":\"...\",\"date\":\"2026-10-01 12:35:46\"}")</script>'''
        row, = parse("digibird","bird",markup.encode())
        self.assertEqual((row.day,row.time),("2026-10-01","12:35"))

    def test_public_lists(self):
        fixtures=[
            ("colorlight","color",'<a href="/news/technology/102.html"><h5>10G Receiving Card</h5><div class="data">2026.05.23</div></a>'),
            ("kystar","kystar",'<div class="con"><div class="date"><span class="year">2026</span><span class="day">05-23</span></div><h4><a href="/p">显控方案更新发布</a></h4><span>2019-04-27</span></div>'),
            ("huidu","huidu",'<a href="/CnNews/55.html"><div class="time">2026.05.23</div><div class="name">显示屏接收卡发布</div></a>'),
            ("tricolor","tricolor",'<div class="trow"><div class="day"><strong>05</strong><span>23</span></div><div class="year">2026</div><a href="/p" class="t">全新拼接平台发布</a></div>'),
            ("leyard","leyard",'<div><p><time datetime="2026-05-23T01:00:00+02:00"></time></p><h2><a href="en/about/news/story">Rental LED walls</a></h2></div>'),
            ("planar","planar",'<div class="PRD-tile"><h3><a href="/news/2026/example">New LED walls</a></h3> May 23, 2026</div>'),
            ("macroblock","macro",'<div class="news_list newsrelease 2026-1"><div class="news_box"><div class="mmdd"><h4>23</h4><h5>May</h5></div><div class="txt"><p>LED 显示驱动芯片</p><a href="/cn/news/detail/a b">更多</a></div></div></div>'),
            ("inavate","inavate",'<div class="article-body"><h4><a href="/p">AV over IP launch</a></h4><li><i class="clock"></i>23/05/2026</li></div>'),
        ]
        for key,adapter,markup in fixtures:
            with self.subTest(key=key):
                self.assertEqual(parse(key,adapter,markup.encode())[0].day,"2026-05-23")

    def test_no_executable_links(self):
        markup='<table><tr><td><a href="/install.exe">控制系统软件 V1.2</a></td><td>2026-02-03</td></tr></table>'
        row,=parse("kystar","kysoft",markup.encode())
        self.assertTrue(row.url.startswith("https://www.kystar.com.cn/Down/82.html#:~:text="))
        self.assertNotIn(".exe",row.url)

    def test_gbk_and_dated_permalinks(self):
        header='<meta charset="gbk">'
        content=header+'<a href="http://www.itavcn.com/news/202606/20260611/991.shtml">诺瓦控制系统平台发布</a>'
        row,=parse("itav","itav",content.encode("gbk"))
        self.assertEqual((row.title,row.day),("诺瓦控制系统平台发布","2026-06-11"))
        self.assertTrue(row.url.startswith("https://www.itavcn.cn/"))
        content=header+'<div><h3><a href="/2026-12/ART-345.html">LED显示行业最新动态</a></h3><div class="tag"><span class="date">2026-12-05 12:17</span></div></div>'
        self.assertEqual(parse("ofweek","ofweek",content.encode("gbk"))[0].time,"12:17")
        content=header+'<ul>2026-12-05 <a href="/corp/view/vCB_AllBulletinDetail.php?stockid=301589&amp;id=12345678">诺瓦星云最新披露</a></ul>'
        self.assertEqual(parse("disclosures","disclosures",content.encode("gbk"))[0].day,"2026-12-05")

    def test_watch_does_not_invent_releases(self):
        values=read_values("nova-lct",b'<p class="name">NovaLCT V1.0</p><p class="name">Installer</p>')
        self.assertEqual(values,["NovaLCT V1.0"])
        _,base=evolve({"nova-lct":values},{},date(2026,3,1))
        self.assertFalse(base["nova-lct"]["changes"])
        _,failure=evolve({},base,date(2026,3,2))
        self.assertEqual(failure,base)
        _,changed=evolve({"nova-lct":values+["NovaLCT V2.0"]},base,date(2026,3,3))
        self.assertEqual(changed["nova-lct"]["changes"],[{"day":"2026-03-03","names":["NovaLCT V2.0"]}])
        _,repeat=evolve({"nova-lct":values+["NovaLCT V2.0"]},changed,date(2026,3,4))
        self.assertEqual(repeat,changed)
        _,expired=evolve({},changed,date(2026,8,1))
        self.assertFalse(expired["nova-lct"]["changes"])


class SpecialistSourcesTest(unittest.TestCase):
    def test_brompton_no_fetch_for_known_or_untrusted(self):
        from ledhot.pro_sources import brompton_reports
        sample_html=b"""<div class="archive-item-content">
          <h2>Tessera processing for a new stage</h2><a href="https://www.bromptontech.com/news/new-stage/">Read</a>
          </div><div class="archive-item-content">
          <h2>Tessera processing for another stage</h2><a href="https://external.invalid/news/bad/">Read</a></div>"""
        calls=[]
        def article(url):
            calls.append(url)
            return b'<div class="block-subtitle left">21st December, 2026</div>'
        row, = brompton_reports(sample_html,{},article)
        self.assertEqual(row.day,"2026-12-21")
        self.assertEqual(len(calls),1)
        self.assertEqual(brompton_reports(sample_html,{row.url:row},article),[row])
        self.assertEqual(len(calls),1)

    def test_mooncell_chinese_unilumin_and_undated_labels(self):
        moon=b'<a href="/news/company/999.html"><div class="time"><span>2026/01/01</span></div><div class="title">LED screen controller</div></a>'
        self.assertEqual(parse("mooncell","mooncell",moon)[0].day,"2026-01-01")
        unilumin=b'<a href="/news/company_101.html"><h3>Airport LED display</h3><time>2026-02-04</time></a>'
        self.assertEqual(parse("unilumincn","unilumincn",unilumin)[0].day,"2026-02-04")
        with self.assertRaises(ValueError):
            parse("unilumincn","unilumincn",unilumin.replace(b"2026-02-04",b"02-04"))

    def test_catalog_only_publishes_observed_changes(self):
        now=datetime(2026,10,12,8,tzinfo=BJT)
        first={"nova-lct":["NovaLCT 5.0"]}
        catalogs,hist=evolve(first,{},now.date())
        data=model([sample("inside","Mini LED 电视新品发布",day="2026-10-09")],
                   {k:{} for k in SOURCES},now,{},catalogs=catalogs)
        self.assertFalse(ET.fromstring(rss(data,topic="versions")).findall("./channel/item"))
        data["control"]["catalogs"],_=evolve({"nova-lct":["NovaLCT 5.0","NovaLCT 5.1"]},hist,now.date())
        for kwargs in ({"topic":"versions"},{"topic":"control"},{"company":"novastar"}):
            node=ET.fromstring(rss(data,**kwargs)).find("./channel/item")
            self.assertIn("NovaLCT 5.1",node.findtext("description"))
            self.assertIn("未确认发布日期",node.findtext("description"))
        self.assertFalse(ET.fromstring(rss(data,company="kystar")).findall("./channel/item"))

    def test_role_feeds_include_relevant_editor_notes(self):
        a=sample("itav","COEX-10G 光纤直连解决方案发布",day="2026-12-10",
                 path="/news/202612/20261210/79977.shtml")
        b=sample("disclosures","诺瓦星云：2026年三季度报告",day="2026-12-01",
                 path="/corp/view/vCB_AllBulletinDetail.php?stockid=301589&id=2134567")
        info=model([a,b],{k:{} for k in SOURCES},datetime(2026,12,12,tzinfo=BJT),load_notes())
        field=ET.fromstring(rss(info,role="field"))
        self.assertEqual(len(field.findall("./channel/item")),1)
        self.assertIn("编辑建议",field.findtext("./channel/item/description"))
        business=ET.fromstring(rss(info,role="business"))
        self.assertEqual(len(business.findall("./channel/item")),2)

    def test_publisher_local_language_variants_share_a_vote(self):
        cn='<a href="/p.html"><h2>晶台新款户外 MiP LED 器件</h2><p class="time news">2026-12-17</p></a>'
        r,=parse("kingcn","kingcn",cn.encode())
        english=sample("kinglight",r.title,day=r.day)
        d=editorial([r,english],{},date(2026,12,18))
        self.assertEqual(d["events"][0]["publishers"],1)
