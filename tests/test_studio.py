"""Publication boundaries for the self-contained authoring app."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from lxml import html

from ledhot.build import model
from ledhot.sources import BJT, SOURCES, report
from ledhot.studio import ROOT, read_questions, render_studio


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)/"index.html"
        self.draft = {"name":"draft.md","markdown":"# Unpublished example\n\n</script><script>private()</script>"}
        row = report("inside","/news/one","LED 系统卡技术试验","2026-10-03")
        self.data = model([row],{k:{} for k in SOURCES},datetime(2026,10,4,tzinfo=BJT),{})

    def test_public_render_has_no_drafts(self):
        render_studio(self.data,self.out)
        doc=html.fromstring(self.out.read_text("utf8"))
        data=json.loads(doc.xpath("string(//script[@id='payload'])"))
        self.assertFalse(data["private"])
        self.assertEqual(data["drafts"],[])
        self.assertFalse(data["workbook"])
        self.assertFalse(data["figures"])
        self.assertTrue(data["questions"])
        materials = {c["id"] for c in data["atlas"]["changes"]} | {"report-"+r["id"] for r in data["atlas"]["reports"]}
        for question in data["questions"]:
            self.assertTrue(set(question.get("materials",[])) <= materials)
        self.assertIn("ir-color", next(q for q in data["questions"] if q["id"]=="Q20")["materials"])
        self.assertTrue(all(q["desk"] in data["topics"] for q in data["questions"]))
        self.assertTrue(all(q["url"].startswith("https://") for q in read_questions()))
        self.assertNotIn("Unpublished example",self.out.read_text("utf8"))

    def test_private_draft_survives_without_creating_an_extra_script(self):
        render_studio(self.data,self.out,private=True,drafts=[self.draft])
        doc=html.fromstring(self.out.read_text("utf8"))
        self.assertEqual(len(doc.xpath("//script")),2)
        self.assertEqual(json.loads(doc.xpath("string(//script[@id='payload'])"))["drafts"][0],self.draft)

    def test_publication_protections(self):
        with self.assertRaises(ValueError):
            render_studio(self.data,self.out,drafts=[self.draft])
        with self.assertRaises(ValueError):
            render_studio(self.data,ROOT/"dist"/"column"/"forbidden.html",private=True,drafts=[self.draft])

    def test_reader_questions_have_separate_evidence_and_limit(self):
        for q in read_questions():
            self.assertNotEqual(q["evidence"],q["limit"])
            self.assertIn(q["kind"],{"工程复盘","同行自述","厂商文档","厂商问答","采购需求"})
        self.assertEqual(set(self.data["control"]["specialists"]), set(self.data["control"]["perspectives"]))
        for profile in self.data["control"]["perspectives"].values():
            self.assertTrue(set(profile["desks"])<=set(self.data["desks"]))
            self.assertTrue(all(profile[role] for role in self.data["control"]["roles"]))
