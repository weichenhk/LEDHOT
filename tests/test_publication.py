import io
import json
import os
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from ledhot.build import model
from ledhot.excerpts import reader
from ledhot.catalog import evolve
from ledhot.collect import collect_source
from ledhot.publication import (ACTIVE, DIRECTORY_ONLY, HEADLINES, INDEX_ONLY, PRIMARY, NO_LINK,
                                allowed_link, freshness, public_references, public_rows)
from ledhot.sources import SOURCES, report
from tools import release
from tools.refresh_due import latest, due


class FieldPolicy(TestCase):
    def test_each_adapter_needs_an_explicit_policy(self):
        self.assertEqual(ACTIVE | DIRECTORY_ONLY, SOURCES.keys())
        self.assertFalse(ACTIVE & DIRECTORY_ONLY)
        self.assertEqual(len(ACTIVE), len(PRIMARY) + len(HEADLINES) + len(INDEX_ONLY))
        listed = (Path(__file__).parents[1] / "docs/sources.md").read_text(encoding="utf8")
        for key in HEADLINES | DIRECTORY_ONLY:
            self.assertIn(SOURCES[key].name, listed)
        self.assertIsNone(reader("https://www.itavcn.cn/news/202612/20261229/80006.shtml"))
        with patch("ledhot.collect.requests.Session", side_effect=AssertionError("network")):
            for key in DIRECTORY_ONLY:
                rows, state, samples = collect_source(key)
                self.assertEqual((rows,state["status"],state["checked"],samples), ([], "paused", 0, {}))

    def test_prior_snapshot_cannot_reintroduce_a_paused_source(self):
        old = report("inside", "/news/1234", "Article from an old edition", "2026-12-01")
        row = report("brompton", "/latest/news/display", "The marketing slogan MicroLED in a pair of glasses", "2026-12-01")
        eligible = public_rows([old,row], {})
        self.assertEqual(len(eligible), 1)
        self.assertNotIn("slogan", eligible[0].title)
        self.assertIn("Micro LED", eligible[0].title)
        self.assertEqual(public_rows(eligible, {}), eligible)
        note = {row.url:dict(title="近眼显示光机的技术路线")}
        edited = public_rows([row],note)
        self.assertEqual(public_rows(edited, note), edited)
        channels, saved = evolve({}, {"leyard-model":dict(values=["example"])},datetime.now().date())
        self.assertNotIn("leyard-model",saved)
        self.assertNotIn("leyard-model",[v["id"] for v in channels])

    def test_trade_press_keeps_its_own_headline_and_link(self):
        rows = [report(key, "/display", "MicroLED display from " + key, "2026-12-01") for key in sorted(HEADLINES)]
        self.assertEqual(public_rows(rows, {}), rows)
        # An edited Chinese title never rewrites the publisher's own record.
        self.assertEqual(public_rows(rows, {rows[0].url: dict(title="编辑标题")}), rows)

    def test_all_public_views_share_the_same_link_policy(self):
        row = report("colorlight", "/news/technology/15000.html", "LED controllers receive an update", "2026-12-01")
        data = model([row], {k:dict(status="ok") for k in SOURCES},
                     datetime(2026,12,3,tzinfo=timezone.utc), {})
        public_references(data)
        output = json.dumps(data)
        for host in NO_LINK:
            self.assertNotIn(host,output)
        self.assertTrue(allowed_link("https://eastmoney.com.example.org/"))
        self.assertFalse(allowed_link("https://www.eastmoney.com/test"))
        for item in data["atlas"]["reports"]:
            if item.get("lookup"):
                self.assertTrue(item["legal"] and item["period"] and item["published"] and item["pages"])

    def test_text_locators_and_homepage_links(self):
        from ledhot.atlas import load_atlas, validate
        atlas = load_atlas()
        chip = atlas["companies"]["chipone"]
        self.assertTrue(all(b["evidence"][0]["locator"] for b in chip["branches"]))
        dvx = atlas["companies"]["daktronics"]
        for b in dvx["branches"]:
            self.assertEqual(b["evidence"][0]["url"], "https://www.daktronics.com/")
        chip["branches"][0]["evidence"][0]["locator"] = "https://example.com/"
        with self.assertRaises(ValueError):
            validate(atlas)

    def test_duplicate_editions_and_clock_skew(self):
        now = datetime(2026,12,29,6,tzinfo=timezone.utc)
        for hours, status in [(7,"current"),(8,"current"),(12,"current"),(13,"late"),(19,"missed"),(-1,"future")]:
            self.assertEqual(freshness((now-timedelta(hours=hours)).isoformat(),now),status)
        for bad in [None,"","2026-12-28","tomorrow"]:
            self.assertEqual(freshness(bad,now),"invalid")
        with patch.dict(os.environ, {"GITHUB_REPOSITORY":"example/LEDHOT"}), \
             patch("tools.refresh_due.urlopen",side_effect=TimeoutError()):
            self.assertTrue(due(now,latest(now)))


class ReleaseChecks(TestCase):
    def test_reject_malformed_addresses(self):
        good = "https://example.github.io/site/"
        self.assertEqual(release.base_url(good),good)
        for bad in ["http://example.github.io/site/",good+"?a",good+"#a",good+"../other","https://abc@example.github.io/site/"]:
            with self.assertRaises(ValueError):
                release.base_url(bad)

    def test_forbid_private_files(self):
        for name in ["internal.md","private/notes.json","_worker.js","package.json","_headers"]:
            with TemporaryDirectory() as tmp:
                path=Path(tmp)/name
                path.parent.mkdir(exist_ok=True)
                path.touch()
                with self.assertRaisesRegex(ValueError,"Unexpected file"):
                    release.manifest(Path(tmp))

    def test_verified_bytes_and_indexing_header(self):
        entry=dict(run="123",updated="2026-12-29",site="https://example.github.io/site/",
                   files={k:sha256(k.encode()).hexdigest() for k in release.MARKERS})
        class Client:
            headers={}
            stale=False
            def open(self,req,timeout):
                key=req.full_url.split("?")[0].removeprefix(entry["site"])
                if not key or key.endswith("/"):
                    key+="index.html"
                resp=io.BytesIO(("old" if self.stale else key).encode())
                resp.status=200
                resp.headers=self.headers
                return resp
        client=Client()
        with patch("tools.release.build_opener",return_value=client):
            release.check(entry,retries=1)
            client.headers={"X-Robots-Tag":"noindex, nofollow"}
            with self.assertRaises(RuntimeError):
                release.check(entry,retries=1)
            client.headers={}
            client.stale=True
            with self.assertRaises(RuntimeError):
                release.check(entry,retries=1)
