import copy
import datetime as dt
import json
import socket
import unittest
from unittest.mock import patch
from barchart_combined_preflight import inspect_combined_fixture
from test_barchart_quote_preflight import BASE
from test_barchart_history_preflight import fixture as history
from test_barchart_macro_preflight import fixture as macro
from test_barchart_gc_preflight import fixture as gc
from test_barchart_news_preflight import fixture as news

NOW="2026-12-02T09:50:30Z"
END="2026-12-02T09:45:00Z"
START=dt.datetime(2026,11,24,tzinfo=dt.timezone.utc)
def bundle():
    return dict(sourceDataMode="SYNTHETIC_TEST_ONLY",historyStartUTC=START.isoformat(),
                historyEndUTC=END,historyReceivedUTC="2026-12-02T09:50:00Z",
                quote=copy.deepcopy(BASE),history=history(807,START),macro=macro(),gc=gc(),news=news())
class TestCombined(unittest.TestCase):
    def check(self,b,passed=False):
        with patch.object(socket,"socket",side_effect=AssertionError("NO_NETWORK")), patch(
            "xauusd_research_pipeline.subprocess.run",side_effect=AssertionError("NO_ENGINES")):
            r=inspect_combined_fixture(b,decision_utc=NOW)
        self.assertEqual(r["signal"],"WAIT")
        for k in ("executable","researchEligible","paperOrdersAllowed","liveOrdersAllowed",
                  "licenseVerified","liveDataValidated","purchaseRecommended"):
            self.assertIs(r[k],False)
        self.assertEqual(r["sourceRequestsMade"],0)
        self.assertEqual(r["paymentsMade"],0)
        self.assertEqual(r["actualIntakeQuarantinePassed"],passed)
        self.assertEqual(r["relabelRejected"],passed)
        self.assertEqual(r["status"],"OFFLINE_FIVE_LAYER_HANDOFF_PASSED" if passed else "BLOCKED")
        for raw in ('"open"','"bid"','"ask"','"footprint"','"value"','"paperSnapshot"'):
            self.assertNotIn(raw,json.dumps(r))
        return r
    def test_all_pass_quarantine(self):
        r=self.check(bundle(),True)
        self.assertEqual(r["counts"],{"M15":807,"H1":201,"H4":50})
        self.assertTrue(r["knownEventWindowVeto"])
    def test_each_layer_failure(self):
        for key in ("quote","history","macro","gc","news"):
            b=bundle();b[key]["sourceDataMode"]="live"
            r=self.check(b);self.assertIn("LAYER_FAILED:"+key,r["blockingReasons"])
    def test_missing_and_forged_rights(self):
        b=bundle();del b["macro"];self.check(b)
        b=bundle();b["licenseVerified"]=True;self.check(b)
    def test_history_receipt(self):
        for stamp in ("2026-12-02T09:48:29Z","2026-12-02T09:50:31Z"):
            b=bundle();b["historyReceivedUTC"]=stamp;self.check(b)
    def test_wrong_end(self):
        b=bundle();b["historyEndUTC"]="2026-12-02T09:30:00Z";self.check(b)
    def test_insufficient_warmup(self):
        b=bundle();start=START+dt.timedelta(days=1)
        b["historyStartUTC"]=start.isoformat();b["history"]=history(711,start)
        self.assertIn("INSUFFICIENT_SYNTHETIC_H4",self.check(b)["blockingReasons"])
    def test_env_no_promotion(self):
        with patch.dict("os.environ",{"GPP_SYNTHETIC_TEST_SIMULATION":"1","BARCHART_API_KEY":"DO_NOT_USE"}):
            self.check(bundle(),True)
if __name__=="__main__":
    unittest.main()
