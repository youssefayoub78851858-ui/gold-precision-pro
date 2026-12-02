import copy
import datetime as dt
import unittest
from barchart_history_preflight import review_history_fixture, SYMBOL

START = dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc)
def fixture(n=16, start=START):
    rows = []
    for i in range(n):
        p = 100 + i
        bid = dict(open=p, high=p+2, low=p-1, close=p+1)
        ask = {k:v+0.5 for k,v in bid.items()}
        rows.append(dict(openTime=(start+dt.timedelta(minutes=15*i)).isoformat(),
                         bid=bid, ask=ask))
    return dict(sourceDataMode="SYNTHETIC_TEST_ONLY", symbol=SYMBOL,
                priceBasis="SYNTHETIC_SEPARATE_BID_ASK", rows=rows)

class TestHistory(unittest.TestCase):
    def check(self, f, n=16, reason=None, counts=None, start=START, as_of=None):
        end=start+dt.timedelta(minutes=15*n)
        r=review_history_fixture(f, start_utc=start.isoformat(),
            end_utc=end.isoformat(), as_of_utc=(as_of or end).isoformat())
        self.assertEqual(r["signal"], "WAIT")
        for k in ("executable","paperOrdersAllowed","liveDataValidated",
                  "licenseVerified","marketHistoryVerified","sessionCalendarVerified"):
            self.assertIs(r[k], False)
        self.assertEqual(r["sourceRequestsMade"],0)
        if reason:
            self.assertIn(reason,r["blockingReasons"])
            self.assertFalse(r["historyGeometryPassed"])
            self.assertEqual(r["completeClosedBarCounts"],{"M15":0,"H1":0,"H4":0})
        else:
            self.assertTrue(r["historyGeometryPassed"])
            self.assertEqual(r["completeClosedBarCounts"],counts)
        return r
    def test_complete(self):
        self.check(fixture(),counts={"M15":16,"H1":4,"H4":1})
    def test_warmup_geometry_only(self):
        r=self.check(fixture(800),n=800,counts={"M15":800,"H1":200,"H4":50})
        self.assertTrue(r["synthetic50H4GeometryMet"])
    def test_partial_h4(self):
        self.check(fixture(15),n=15,counts={"M15":15,"H1":3,"H4":0})
    def test_partial_alignment(self):
        start=START+dt.timedelta(minutes=15)
        self.check(fixture(16,start),start=start,counts={"M15":16,"H1":3,"H4":0})
    def test_missing(self):
        f=fixture();f["rows"].pop(3)
        self.check(f,reason="WINDOW_MISSING_OR_EXTRA_BARS")
    def test_duplicate_and_reversed(self):
        for kind in ("duplicate","reversed"):
            f=fixture()
            if kind=="duplicate": f["rows"][3]=copy.deepcopy(f["rows"][2])
            else: f["rows"][3],f["rows"][4]=f["rows"][4],f["rows"][3]
            self.check(f,reason="MISSING_DUPLICATE_OR_REVERSED_SLOT")
    def test_unclosed(self):
        self.check(fixture(),as_of=START+dt.timedelta(hours=3,minutes=59),reason="INVALID_OR_UNCLOSED_WINDOW")
    def test_side_missing(self):
        f=fixture();del f["rows"][0]["ask"]
        self.check(f,reason="SEPARATE_SIDE_OHLC_REQUIRED")
    def test_ohlc_and_crossed(self):
        f=fixture();f["rows"][0]["bid"]["high"]=1
        self.check(f,reason="INVALID_OHLC_GEOMETRY")
        f=fixture();f["rows"][0]["ask"]={k:v-1 for k,v in f["rows"][0]["bid"].items()}
        self.check(f,reason="BID_ASK_SIDE_ORDER_INVALID")
    def test_unverified_real_or_mid_only(self):
        for k,v in [("symbol","XAUUSD"),("sourceDataMode","recorded"),("priceBasis","LAST_TRADE_OHLC")]:
            f=fixture();f[k]=v
            self.check(f,reason="OFFLINE_SEPARATE_SIDE_FIXTURE_REQUIRED")
if __name__=="__main__":
    unittest.main()
