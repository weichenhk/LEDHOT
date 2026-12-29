import unittest
from unittest.mock import patch
from ledhot.build import publication
from datetime import datetime
from tools.refresh_due import due, BJT


class PublicationWindow(unittest.TestCase):
    def test_each_publication_links_to_its_actual_cause(self):
        repo="https://github.com/example/LEDHOT"
        for trigger in ("push","workflow_dispatch","schedule"):
            with patch.dict("os.environ",dict(GITHUB_ACTIONS="true",GITHUB_EVENT_NAME=trigger,GITHUB_RUN_ID="456")):
                self.assertEqual(publication(repo,False),{"trigger":trigger,"run":repo+"/actions/runs/456"})
                self.assertEqual(publication(repo,True),{"trigger":"offline","run":""})
        with patch.dict("os.environ",dict(GITHUB_ACTIONS="true",GITHUB_EVENT_NAME="schedule",GITHUB_RUN_ID="/bad")):
            self.assertEqual(publication(repo,False)["run"],"")
        with patch.dict("os.environ",{},clear=True):
            self.assertEqual(publication(repo,False)["trigger"],"local")

    def test_three_slots_delays_and_duplicates(self):
        from datetime import timedelta
        from pathlib import Path
        workflow=(Path(__file__).parents[1]/".github/workflows/publish.yml").read_text(encoding="utf8")
        self.assertIn('cron: "37 4,12,20 * * *"', workflow)
        self.assertEqual(workflow.count("cron:"), 1)
        first=datetime(2026,12,26,4,37,tzinfo=BJT)
        for hour in (0,8,16,24):
            tick=first+timedelta(hours=hour)
            self.assertTrue(due(tick,dict(updated=(tick-timedelta(seconds=1)).isoformat(),offline=False)))
            latest=dict(updated=tick.isoformat(),offline=False)
            self.assertFalse(due(tick+timedelta(hours=7,minutes=59),latest))
            self.assertTrue(due(tick+timedelta(hours=8),latest))
            self.assertTrue(due(tick+timedelta(hours=16),latest))

    def test_local_midnight_and_bad_data(self):
        now=datetime(2026,12,27,0,13,tzinfo=BJT)
        for bad in [None,{},[],{"offline":True,"updated":now.isoformat()},
                    {"offline":False,"updated":"invalid"},{"offline":False,"updated":"2026-12-27T00:12:00"},
                    {"offline":False,"updated":"2026-12-27T00:14:00+08:00"},
                    {"offline":False,"updated":"2026-12-26T20:36:59+08:00"}]:
            self.assertTrue(due(now,bad))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-27T00:00:00+08:00"}))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-26T23:59:59+08:00"}))
