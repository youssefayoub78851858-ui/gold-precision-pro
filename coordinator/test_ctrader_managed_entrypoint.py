import tempfile
import pathlib
import unittest
from unittest.mock import patch
from ctrader_managed_entrypoint import main
from ctrader_status_reader import read_status
from ctrader_continuous_worker import StatusFile
T=1800000000000
class EntrypointTests(unittest.TestCase):
    def test_disabled_no_secrets(self):
        with patch("ctrader_managed_entrypoint.AuthorizedVault",side_effect=AssertionError("vault opened")),patch("builtins.print") as p:
            main({})
        self.assertIn("DISABLED",p.call_args.args[0])
    def test_missing_evidence(self):
        with patch("ctrader_managed_entrypoint.AuthorizedVault",side_effect=AssertionError("vault opened")),patch("builtins.print") as p:
            main({"CTRADER_MANAGED_ENABLED":"1"})
        self.assertIn("PRIVATE_WORKER_BLOCKED",p.call_args.args[0])
    def test_status_allowlist_and_freshness(self):
        with tempfile.TemporaryDirectory() as d:
            s=StatusFile(d)
            self.assertEqual(read_status(d,now_ms=T)["status"],"WAIT_NOT_CONNECTED")
            s.write(dict(status="STREAM",signal="WAIT",executable=False,observedUTCms=T,freshQuote=True,validQuoteUpdatesThisRun=4,secret="fixture_secret"))
            result=read_status(d,now_ms=T+100)
            self.assertTrue(result["freshQuote"])
            self.assertNotIn("fixture_secret",repr(result))
            self.assertFalse(read_status(d,now_ms=T+6000)["freshQuote"])
            self.assertEqual(read_status(d,now_ms=T+16000)["status"],"WAIT_STALE")
            s.write(dict(status="STREAM",signal="BUY",executable=True,observedUTCms=T))
            self.assertEqual(read_status(d,now_ms=T)["status"],"WAIT_STATUS_INVALID")
