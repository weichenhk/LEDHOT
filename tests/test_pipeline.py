"""Offline tests. Dates are fixed and the titles are synthetic."""
from datetime import datetime
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock
from xml.etree import ElementTree as ET

from lxml import html

from ledhot.build import guard, model, render, rss, snapshot
from ledhot.collect import download, missing_page
from ledhot.editor import Fingerprint, classify, editorial, load_notes, read_history, relevant, select
from ledhot.sources import BJT, SOURCES, parse, report, source_url

NOW = datetime(2026, 7, 18, 12, tzinfo=BJT)


def entry(n=1, key="inside", day="2026-07-17", title="示例厂商发布新一代户外 Micro LED 显示屏", clock=""):
    return report(key, "/news/" + str(n), title, day, clock)


def states():
    return {k: {"status": "ok", "checked": len(s.pages), "total": len(s.pages)} for k, s in SOURCES.items()}


class ParserTest(unittest.TestCase):
    def test_soft_404(self):
        self.assertTrue(missing_page(b"<title>404 Not Found_example</title>"))
        self.assertFalse(missing_page(b"<title>New M404 screen</title>"))
        self.assertFalse(missing_page(b"<title>New LED</title><div>404 Not Found</div>"))

    def test_rss_dates_links_and_bad_records(self):
        batch = parse("inside", "rss", """
          <rss><channel><item><title>Micro LED &amp; Mini LED 小型化</title>
            <pubDate>Fri, 17 Jul 2026 20:30:00 +0000</pubDate>
            <link>news/mled.html?utm_campaign=x</link></item>
          <item><title>Micro LED</title><pubDate>invalid</pubDate><link>/no</link></item>
          <item><title>Micro LED</title><pubDate>Fri, 17 Jul 2026 20:30:00 +0000</pubDate>
            <link>//other.org/wrong.html</link></item></channel></rss>""".encode())
        self.assertEqual(len(batch), 1)
        r = batch[0]
        self.assertEqual((r.day, r.time), ("2026-07-18", "04:30"))
        self.assertEqual(r.url, "https://www.ledinside.cn/news/mled.html")
        self.assertIn("&", r.title)

    def test_reject_untrusted_links(self):
        for url in ("javascript:alert(1)", "https://u@www.ledinside.cn/hello", "//example.com/abc",
                    "/x\nq", "data:text/plain,hi", "https://example.com\\@www.ledinside.cn/name", "/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                source_url("inside", url)
        self.assertEqual(source_url("global", "//www.ledinside.com/news/test"), "https://www.ledinside.com/news/test")

    def test_reject_bad_markup(self):
        for payload in (b"<html>captcha</html>", b'<!DOCTYPE x [<!ENTITY e "no">]><rss/>'):
            with self.assertRaises(ValueError):
                parse("inside", "rss", payload)
        with self.assertRaises(ValueError):
            parse("hangjia", "hangjia", b"<div>no dated rows</div>")

    def test_list_adapters(self):
        fixtures = {
            "inside": '<a class="link3" href="/products/20260717-45.html" title="新品 LED 发布">更多</a>',
            "hangjia": '<a href="/topic/547">LED 显示新品</a><span>2026-07-17</span>',
            "ssl": '<a href="/news/202607/17/55.html">外延 LED 材料</a>',
            "novastar": '<a href="/news/newsdetail/id/78.html"><h3>显控系统整合升级</h3><p>unwanted</p><i>2026-07-17</i></a>',
            "unilumin": '<a href="/news/a.html"><div class="date">17 July, 2026</div><div class="title">New display</div></a>',
        }
        for key, markup in fixtures.items():
            with self.subTest(key=key):
                row = parse(key, key, markup.encode())[0]
                self.assertEqual((row.day, row.time), ("2026-07-17", ""))
                self.assertNotIn("unwanted", row.title)

    def test_no_redirects_or_oversize(self):
        session = MagicMock()
        reply = session.get.return_value.__enter__.return_value
        reply.status_code = 302
        with self.assertRaises(ValueError):
            download(session, "https://www.ledinside.cn/news/")
        self.assertIs(session.get.call_args.kwargs["allow_redirects"], False)
        reply.status_code = 200
        reply.iter_content.return_value = [b"x" * 2_000_001]
        with self.assertRaises(ValueError):
            download(session, "https://www.ledinside.cn/news/")


class EditorTest(unittest.TestCase):
    def test_relevance(self):
        for t in ["新品发布，亮度 800 nits 的 OLED 电视", "Micro OLED 材料量产", "大尺寸 QLED 电视发布",
                  "品牌 LED 显示技术喜报，荣获年度奖项", "AI 数据中心光模块获新融资",
                  "New solution unveiled by a company", "MicroLED event early bird ticket sale"]:
            with self.subTest(t=t):
                self.assertFalse(relevant(entry(title=t)))
        for t in ["两种方案，Micro OLED 与 Micro LED 同时展示", "小间距新品采用 MiP 封装", "企业推出 MiniLED 电视",
                  "RGB-Mini LED 电视", "New micro-LEDs for displays", "基于COB的显示产品", "新一代 LED 发送卡", "路灯照明新标准"]:
            with self.subTest(t=t):
                self.assertTrue(relevant(entry(title=t)))

    def test_categories(self):
        for t, cat in (("新品发布：新一代 LED 视频处理器","新品发布"),
                       ("研究团队突破 Micro LED 良率瓶颈","技术进展"),
                       ("透声 LED 电影屏落地两地影院","应用案例"),
                       ("企业募资推进 Mini LED 产线","产业动态"),
                       ("国内 LED 行业市场复盘","市场研究")):
            self.assertEqual(classify(t, "/"), cat)

    def test_window_and_clock(self):
        precise = entry(clock="08:05")
        self.assertEqual(select([precise],[entry(),entry(2,day="2026-07-19"),entry(3,day="2020-02-03"),
                                            entry(4,day="2026-07-18",clock="22:00")],NOW,{}),[precise])

    def test_no_false_merge(self):
        a = Fingerprint.of("厂商发布 4K 窄间距全彩 Micro LED 电影屏")
        self.assertTrue(a.matches(Fingerprint.of("厂商发布4K窄间距全彩 micro-LED 电影屏！")))
        self.assertFalse(a.matches(Fingerprint.of("厂商发布 8K 窄间距全彩 Micro LED 电影屏")))
        self.assertFalse(a.matches(Fingerprint.of("厂商拟发布 4K 窄间距全彩 Micro LED 电影屏")))
        self.assertFalse(Fingerprint.of("室内显示屏 P1.25").matches(Fingerprint.of("室内显示屏 P12.5")))

    def test_same_publisher_and_archive(self):
        rows = [entry(), entry(key="global"), entry(key="ssl"), entry(2,day="2026-07-06")]
        edition = editorial(select([],rows,NOW,{}),{},NOW.date())
        self.assertEqual(len(edition["events"]), 2)
        event = edition["events"][0]
        self.assertEqual((event["publishers"],len(event["reports"])), (2,3))
        self.assertEqual(edition["hot"], [event["id"]])

    def test_explicit_cross_language_group(self):
        a, b = entry(), entry(key="micro",title="A new microLED display device in a cinema")
        n = {"id":"sample-led","title":"跨来源测试","links":[a.url,b.url]}
        edition = editorial([a,b],{a.url:n,b.url:n},NOW.date())
        self.assertEqual(edition["focus"],["sample-led"])
        self.assertEqual(len(edition["events"][0]["reports"]),2)

    def test_registered_notes(self):
        notes = load_notes()
        for url,note in notes.items():
            self.assertIn(url,note["links"])
            self.assertTrue(note["title"])
            self.assertLessEqual(len(note.get("summary","")),180)


class PublicationTest(unittest.TestCase):
    def test_guard(self):
        good = states()
        rows = [entry(i) for i in range(12)]
        guard(rows,good,rows,NOW,[])
        for k in SOURCES:
            if SOURCES[k].language == "zh":
                good[k]["checked"] = 0
        with self.assertRaises(RuntimeError):
            guard(rows,good,rows,NOW,[])
        with self.assertRaises(RuntimeError):
            guard([],states(),rows,NOW,rows)
        with self.assertRaises(RuntimeError):
            guard(rows,states(),rows,NOW,rows*2)

    def test_history_roundtrip(self):
        with TemporaryDirectory() as td:
            p = Path(td)/"history.json"
            snapshot(p,[entry()])
            self.assertEqual(read_history(p),[entry()])

    def test_render_and_escape(self):
        attack = "LED </script><script>throw 'unsafe'</script> <b>样例 & 文字</b>"
        data = model([entry(title=attack)],states(),NOW,{})
        for daily in [True,False]:
            parsed = ET.fromstring(rss(data,daily=daily))
            self.assertEqual(len(parsed.findall("./channel/item")),1)
        with TemporaryDirectory() as td:
            out = Path(td)/"dist"
            render(data,out)
            doc = html.fromstring((out/"index.html").read_text(encoding="utf8"))
            self.assertEqual([src.split("?")[0] for src in doc.xpath("//script/@src")], ["picker.js","atlas.js","pro.js","feedback.js","app.js"])
            self.assertEqual(len(doc.xpath("//script[not(@src)]")),1)
            parsed = json.loads(doc.xpath('string(//script[@id="edition"])'))
            api = json.loads((out/"api/v1.json").read_text(encoding="utf8"))
            self.assertEqual(parsed, api)
            self.assertEqual(parsed["events"][0]["title"], attack)
            self.assertFalse((out/".cache").exists())
            self.assertTrue((out/"matrix.webp").is_file())


if __name__ == "__main__":
    unittest.main()
