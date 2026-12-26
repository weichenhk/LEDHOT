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

    def test_first_tick_or_catch_up(self):
        first=datetime(2026,12,26,12,13,tzinfo=BJT)
        backup=first.replace(hour=13)
        previous={"updated":"2026-12-26T11:55:00+08:00","offline":False}
        same={"updated":"2026-12-26T04:17:00Z","offline":False}
        self.assertTrue(due(first,previous))
        self.assertTrue(due(backup,previous))
        self.assertFalse(due(backup,same))
        self.assertTrue(due(first.replace(hour=14),same))

    def test_half_hour_checks_produce_one_edition_per_two_hour_window(self):
        for missed in [0,1,2,3]:
            seen, completed = {}, []
            for hour in range(24):
                for i, minute in enumerate((13,43)):
                    if (hour%2)*2+i<missed:
                        continue
                    tick=datetime(2026,12,26,hour,minute,tzinfo=BJT)
                    if due(tick,seen):
                        seen={"updated":tick.isoformat(),"offline":False}
                        completed.append((hour//2, minute))
            self.assertEqual([v[0] for v in completed], list(range(12)))

    def test_local_midnight_and_bad_data(self):
        now=datetime(2026,12,27,0,13,tzinfo=BJT)
        for bad in [None,{},[],{"offline":True,"updated":now.isoformat()},
                    {"offline":False,"updated":"invalid"},{"offline":False,"updated":"2026-12-27T00:12:00"},
                    {"offline":False,"updated":"2026-12-27T00:14:00+08:00"},
                    {"offline":False,"updated":"2026-12-26T23:59:59+08:00"}]:
            self.assertTrue(due(now,bad))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-27T00:00:00+08:00"}))
