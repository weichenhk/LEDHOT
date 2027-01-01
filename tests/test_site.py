"""The Video Wall Scout site: drafts stay hidden, the public build is complete, and the copy counter stores no one."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from lxml import html

from cases.site import PAGES, build, bundle, read

ROOT = Path(__file__).resolve().parents[1]


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site, cls.pages = read("site.json"), {}
        cls.site["email"] = cls.site["email"] or "test@example.com"
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        for public in (False, True):
            out = Path(cls.temp.name) / str(public)
            build(cls.site | {"public": public}, out)
            cls.pages[public] = {p["slug"]: html.parse(out / f"{p['slug']}.html").getroot() for p in PAGES}

        worker = Path(cls.temp.name) / "worker"
        worker.mkdir()
        bundle(Path(cls.temp.name) / "True", worker / "files.js")
        shutil.copy(ROOT / "cases/worker/index.js", worker)
        cls.worker = worker / "index.js"

    def test_the_repository_holds_a_draft(self):
        self.assertFalse(self.site["public"])

    def test_the_public_site_needs_a_contact_email(self):
        with self.assertRaises(SystemExit):
            build(self.site | {"public": True, "email": ""}, Path(self.temp.name) / "none")

    def test_every_draft_page_is_marked_and_hidden(self):
        for slug, page in self.pages[False].items():
            with self.subTest(slug):
                self.assertTrue(page.xpath('//meta[@name="robots" and contains(@content,"noindex")]'))
                self.assertIn("Draft preview", page.text_content())
                self.assertFalse(page.xpath('//script[contains(text(),"sendBeacon")]'))

    def test_every_public_page_is_complete(self):
        titles = set()
        for slug, page in self.pages[True].items():
            with self.subTest(slug):
                self.assertFalse(page.xpath('//meta[@name="robots"]'))
                self.assertNotIn("Draft", page.text_content())
                self.assertNotIn("before launch", page.text_content())
                self.assertEqual(len(page.xpath("//h1")), 1)
                titles.add(page.findtext(".//title"))
                if slug != "404":
                    path = "/" if slug == "index" else f"/{slug}"
                    self.assertEqual(page.xpath('//link[@rel="canonical"]/@href'), [self.site["url"] + path])
        self.assertEqual(len(titles), len(PAGES))

    def test_internal_links_and_files_exist(self):
        for public, pages in self.pages.items():
            out = Path(self.temp.name) / str(public)
            for slug, page in pages.items():
                for link in page.xpath("//a/@href | //link[not(@rel='canonical')]/@href | //img/@src"):
                    with self.subTest(public=public, slug=slug, link=link):
                        if link.startswith("#"):
                            self.assertTrue(page.xpath("//*[@id=$name]", name=link[1:]))
                        elif link.startswith("mailto:"):
                            self.assertEqual(link, "mailto:" + self.site["email"])
                        elif not link.startswith("http"):
                            name = link.lstrip("/") or "index"
                            self.assertTrue((out / name).is_file() or (public and (out / f"{name}.html").is_file()))
                        else:
                            self.assertTrue(link.startswith("https://"))

    def test_sitemap_lists_every_page_but_the_error_page(self):
        text = (Path(self.temp.name) / "True" / "sitemap.xml").read_text()
        self.assertEqual(text.count("<loc>"), len(PAGES) - 1)
        self.assertFalse((Path(self.temp.name) / "False" / "sitemap.xml").exists())

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_copy_counter_accepts_only_what_the_pages_send(self):
        script = """
          const { default: worker } = await import(process.argv[1]);
          const rows = [];
          let open = true;
          const env = { LIMIT: { limit: async () => ({ success: open }) }, 
            DB: { prepare: sql => ({ bind: (...v) => ({ run: async () => rows.push(v) }) }) } };
          const send = (body, headers = { "Sec-Fetch-Site": "same-origin" }, method = "POST", path = "/api/copied", host = "videowallscout.com") =>
            worker.fetch(new Request(`https://${host}${path}`, { method, headers, body: method === "POST" ? body : undefined }), env);
          const ok = JSON.stringify({ page: "video-board-tariffs", item: "email" });
          const got = [await send(ok), await send(ok, {}), await send("{"), await send(JSON.stringify({ page: "toString", item: "email" })),
            await send(JSON.stringify({ page: "video-board-tariffs", item: "x" })), await send("", {}, "GET"), await send("", {}, "GET", "/about"),
            await send("", {}, "GET", "/about", "www.videowallscout.com")];
          open = false;
          got.unshift(await send(ok));
          const open_ = [["/", "GET"], ["/style.css", "HEAD"], ["/about.html", "GET"], ["/about/", "GET"], ["/index.html", "GET"], ["/nope", "GET"], ["/404", "GET"], ["//evil.example/", "GET"], ["/", "POST"]];
          const pages = [];
          for (const [path, method] of open_) { const r = await send("", {}, method, path); pages.push([r.status, r.headers.get("location") ?? r.headers.get("content-type")]); }
          const tag = (await send("", {}, "GET", "/")).headers.get("etag");
          pages.push([(await send("", { "If-None-Match": `W/${tag}` }, "GET", "/")).status, null]);
          const same = await (await send("", {}, "GET", "/about")).text();
          console.log(JSON.stringify({ pages, same, status: got.map(r => r.status), to: got.at(-1).headers.get("location"), rows }));
        """
        done = subprocess.run(["node", "--input-type=module", "-e", script, str(self.worker)],
                              capture_output=True, text=True, check=True, timeout=30)
        got = json.loads(done.stdout)
        self.assertEqual(got["status"], [429, 204, 403, 400, 400, 400, 405, 200, 301])
        html, site = "text/html; charset=utf-8", "https://videowallscout.com"
        self.assertEqual(got["pages"], [[200, html], [200, "text/css; charset=utf-8"], [301, site + "/about"], [301, site + "/about"],
                                        [301, site + "/"], [404, html], [404, html], [404, html], [405, None], [304, None]])
        self.assertEqual(got["same"], (Path(self.temp.name) / "True" / "about.html").read_text(encoding="utf-8"))
        self.assertEqual(got["to"], "https://videowallscout.com/about")
        self.assertEqual(got["rows"], [["video-board-tariffs", "email", ""]])

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_every_copy_button_is_one_the_counter_knows(self):
        script = "const m = (await import('node:fs')).readFileSync(process.argv[1], 'utf8').match(/const ITEMS = ([^;]+);/)[1]; console.log(JSON.stringify(eval(`(${m})`)))"
        items = json.loads(subprocess.run(["node", "--input-type=module", "-e", script, str(ROOT / "cases/worker/index.js")],
                                          capture_output=True, text=True, check=True, timeout=30).stdout)
        buttons = {slug: len(page.xpath("//button")) for slug, page in self.pages[True].items() if page.xpath("//button")}
        self.assertEqual({slug: len(known) for slug, known in items.items()}, buttons)


if __name__ == "__main__":
    unittest.main()
