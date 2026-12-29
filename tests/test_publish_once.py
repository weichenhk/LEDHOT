from unittest import TestCase
from unittest.mock import patch, MagicMock

from tools.publish_once import Publisher, WORKFLOW, repository


class ManualPublishTests(TestCase):
    def setUp(self):
        self.client = Publisher("example/LEDHOT")
        self.addCleanup(self.client.http.close)
        self.previous = dict(id=1, status="completed", event="push", head_branch="main")

    def test_gets_only_the_github_repo_from_origin(self):
        for url in ("git@github.com:example/LEDHOT.git","https://github.com/example/LEDHOT.git",
                    "ssh://git@github.com/example/LEDHOT"):
            self.assertEqual(repository(url),"example/LEDHOT")
        for url in ("https://wrong.example/a/b","../anything","https://example@github.com/example/LEDHOT.git",
                    "https://github.com/example/../../other"):
            with self.assertRaises(ValueError):
                repository(url)

    def test_activation_and_private_repository_are_not_changed(self):
        info=dict(full_name="example/LEDHOT", private=False, default_branch="main")
        with patch.object(self.client,"get",return_value={**info,"private":True}):
            with self.assertRaises(RuntimeError):
                self.client.preflight()
        with patch.object(self.client,"get",side_effect=[info,{"state":"disabled_manually","path":WORKFLOW}]):
            with self.assertRaises(RuntimeError):
                self.client.preflight()

    def test_busy_does_not_submit(self):
        for status in ("queued","in_progress","waiting"):
            with patch.object(self.client,"dispatch") as submit, patch("builtins.print"):
                self.assertEqual(self.client.start([{**self.previous,"status":status}]),1)
                submit.assert_not_called()

    def test_server_receipt_is_checked_before_another_write(self):
        receipt=dict(id=3,status="queued",event="workflow_dispatch",head_branch="main")
        unrelated=dict(id=2,status="completed",event="schedule",head_branch="main")
        with patch("tools.publish_once.time.sleep"), patch("builtins.print"), \
                patch.object(self.client,"dispatch",return_value=False) as submit, \
                patch.object(self.client,"latest",side_effect=[[unrelated],[receipt,unrelated]]):
            self.assertEqual(self.client.start([self.previous]),3)
            submit.assert_called_once_with()

    def test_missing_confirmation_is_not_silently_retried(self):
        with patch("tools.publish_once.time.sleep"), patch("builtins.print"), \
                patch.object(self.client,"dispatch",return_value=False) as submit, \
                patch.object(self.client,"latest",return_value=[self.previous]):
            with self.assertRaises(RuntimeError):
                self.client.start([self.previous])
            submit.assert_called_once_with()

    def test_clock_and_repo_must_match(self):
        run=dict(event="workflow_dispatch",created_at="2026-12-26T10:52:45Z",
                 html_url="https://github.com/example/LEDHOT/actions/runs/123")
        resp=MagicMock(status_code=200)
        page=dict(updated="2026-12-26T18:53:19+08:00",events=[{}],sources=[],offline=False,
                  publication={"run":run["html_url"]},repo="https://github.com/example/LEDHOT")
        with patch.object(self.client.http,"get",return_value=resp),patch("tools.publish_once.time.sleep"),patch("builtins.print"):
            resp.json.return_value=page
            self.assertTrue(self.client.confirm(run,"https://example.github.io/LEDHOT/"))
            for bad in ({"publication":{"run":"https://github.com/example/LEDHOT/actions/runs/456"}},
                        {"offline":True},{"repo":"https://github.com/someone/other"},
                        {"updated":"2026-12-26T10:51:00Z"}):
                resp.json.return_value={**page,**bad}
                with self.assertRaises(RuntimeError):
                    self.client.confirm(run,"https://example.github.io/LEDHOT/")
