import unittest
from datetime import datetime
from tools.refresh_due import due, BJT


class PublicationWindow(unittest.TestCase):
    def test_first_tick_or_catch_up(self):
        first=datetime(2026,12,26,12,13,tzinfo=BJT)
        backup=first.replace(hour=13)
        previous={"updated":"2026-12-26T11:55:00+08:00","offline":False}
        same={"updated":"2026-12-26T04:17:00Z","offline":False}
        self.assertTrue(due(first,previous))
        self.assertTrue(due(backup,previous))
        self.assertFalse(due(backup,same))
        self.assertTrue(due(first.replace(hour=14),same))

    def test_local_midnight_and_bad_data(self):
        now=datetime(2026,12,27,0,13,tzinfo=BJT)
        for bad in [None,{},[],{"offline":True,"updated":now.isoformat()},
                    {"offline":False,"updated":"invalid"},{"offline":False,"updated":"2026-12-27T00:12:00"},
                    {"offline":False,"updated":"2026-12-27T00:14:00+08:00"},
                    {"offline":False,"updated":"2026-12-26T23:59:59+08:00"}]:
            self.assertTrue(due(now,bad))
        self.assertFalse(due(now,{"offline":False,"updated":"2026-12-27T00:00:00+08:00"}))
