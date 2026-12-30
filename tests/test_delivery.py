import io
import json
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from ledhot.build import publication
from tools.refresh_due import BJT, RECOVERY_CRON, due, latest, main, recovery_due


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
        workflow=(Path(__file__).parents[1]/".github/workflows/publish.yml").read_text(encoding="utf8")
        self.assertIn('cron: "37 4,12,20 * * *"', workflow)
        self.assertIn(f'cron: "{RECOVERY_CRON}"', workflow)
        self.assertIn("SCHEDULE: ${{ github.event.schedule }}", workflow)
        self.assertEqual(workflow.count("cron:"), 2)
        first=datetime(2026,12,26,4,37,tzinfo=BJT)
        for hour in (0,8,16,24):
            tick=first+timedelta(hours=hour)
            self.assertTrue(due(tick,dict(updated=(tick-timedelta(seconds=1)).isoformat(),offline=False)))
            latest=dict(updated=tick.isoformat(),offline=False)
            self.assertFalse(due(tick+timedelta(hours=7,minutes=59),latest))
            self.assertTrue(due(tick+timedelta(hours=8),latest))
            self.assertTrue(due(tick+timedelta(hours=16),latest))

    def test_recover_only_confirmed_late_online_editions(self):
        now = datetime(2026, 12, 30, 9, 17, tzinfo=BJT)
        for delta, expected in [(timedelta(hours=h), h > 12) for h in (-1, 0, 7, 8, 12, 13, 19)] + [
                (timedelta(hours=11, minutes=59), False), (timedelta(hours=12, seconds=1), True)]:
            last = dict(updated=(now-delta).isoformat(), offline=False)
            self.assertEqual(recovery_due(now, last), expected, delta)
        for bad in [None, {}, [], {"offline": False}, {"offline": False, "updated": "bad"},
                    {"offline": False, "updated": "2026-12-28T20:58:00"},
                    {"offline": True, "updated": "2026-12-28T20:58:00+08:00"}]:
            self.assertFalse(recovery_due(now, bad))

    def test_late_check_replaces_one_missing_slot_and_never_adds_a_fourth(self):
        first = datetime(2026, 12, 30, 4, 37, tzinfo=BJT)
        for missed in [None, 0, 1, 2]:
            last = dict(offline=False, updated=(first-timedelta(hours=8)).isoformat())
            editions = []
            for i in range(3):
                tick = first + timedelta(hours=8*i)
                check = tick + timedelta(hours=4, minutes=40)
                if i != missed and due(tick, last):
                    editions.append("regular")
                    last["updated"] = (tick + timedelta(minutes=21)).isoformat()
                if recovery_due(check, last):
                    editions.append("recovery")
                    last["updated"] = check.isoformat()
                self.assertFalse(due(check + timedelta(minutes=3), last))
            self.assertEqual(len(editions), 3)
            self.assertEqual(editions.count("recovery"), int(missed is not None))

    def test_recovery_checks_site_and_repository(self):
        now = datetime(2026, 12, 30, 9, 17, tzinfo=BJT)
        target = dict(version=1, site="https://example.github.io/LEDHOT/",
                      repo="https://github.com/example/LEDHOT", offline=False,
                      updated="2026-12-29T20:58:10+08:00")
        for change in [{}, {"version": 2}, {"site": "https://wrong.example/"}, {"repo": ""}]:
            with patch.dict("os.environ", {"GITHUB_REPOSITORY": "example/LEDHOT", "SITE_URL": ""}), \
                    patch("tools.refresh_due.urlopen", return_value=io.BytesIO(json.dumps(target | change).encode())):
                self.assertEqual(recovery_due(now, latest(now)), not change)

    def test_a_failed_probe_only_allows_the_regular_slot_or_an_explicit_update(self):
        for event, cron, attempt, expected in [
                ("schedule", RECOVERY_CRON, "1", "false"), ("schedule", RECOVERY_CRON, "2", "false"),
                ("schedule", "37 4,12,20 * * *", "1", "true"), ("push", "", "1", "true"),
                ("workflow_dispatch", "", "1", "true")]:
            env = dict(GITHUB_EVENT_NAME=event, SCHEDULE=cron, GITHUB_RUN_ATTEMPT=attempt)
            with patch.dict("os.environ", env, clear=True), patch("tools.refresh_due.latest", return_value=None) as read, \
                    redirect_stdout(io.StringIO()) as logs:
                main()
                self.assertIn("publish=" + expected, logs.getvalue())
                self.assertEqual(read.called, event == "schedule")

    def test_local_midnight_and_bad_data(self):
        now=datetime(2026,12,27,0,13,tzinfo=BJT)
        for bad in [None,{},[],{"offline":True,"updated":now.isoformat()},
                    {"offline":False,"updated":"invalid"},{"offline":False,"updated":"2026-12-27T00:12:00"},
                    {"offline":False,"updated":"2026-12-27T00:14:00+08:00"},
                    {"offline":False,"updated":"2026-12-26T20:36:59+08:00"}]:
            self.assertTrue(due(now,bad))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-27T00:00:00+08:00"}))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-26T23:59:59+08:00"}))
