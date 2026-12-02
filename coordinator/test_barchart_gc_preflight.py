import copy
import unittest
from barchart_gc_preflight import review_gc_fixture, CONTRACT
NOW="2026-12-02T09:50:30Z"
def fixture():
    def ev(i,kind,**kwargs):
        return dict(kind=kind,contract=CONTRACT,sequence=i,
            eventUTC=f"2026-12-02T09:50:{i:02d}Z",
            receivedUTC=f"2026-12-02T09:50:{i+1:02d}Z",**kwargs)
    return dict(sourceDataMode="SYNTHETIC_TEST_ONLY",contract=CONTRACT,events=[
        ev(1,"BOOK",bids=[[100,4],[99,6]],asks=[[101,5],[102,8]]),
        ev(2,"TRADE",aggressor="BUY",priceTicks=101,size=5),
        ev(3,"TRADE",aggressor="SELL",priceTicks=100,size=2),
        ev(4,"TRADE",aggressor="SELL",priceTicks=101,size=1)])
class TestGC(unittest.TestCase):
    def check(self,f,reason=None,now=NOW):
        r=review_gc_fixture(f,decision_utc=now)
        self.assertEqual(r["signal"],"WAIT")
        for k in ("executable","paperOrdersAllowed","liveDataValidated","licenseVerified",
                  "orderFlowQualified","exchangeContinuityVerified"):
            self.assertIs(r[k],False)
        self.assertEqual(r["sourceRequestsMade"],0)
        if reason:
            self.assertIn(reason,r["blockingReasons"])
            self.assertFalse(r["syntheticShapePassed"])
            self.assertIsNone(r["syntheticMetrics"])
        else: self.assertTrue(r["syntheticShapePassed"])
        return r
    def test_metrics(self):
        m=self.check(fixture())["syntheticMetrics"]
        self.assertEqual((m["buyVolume"],m["sellVolume"],m["delta"]),(5,3,2))
        self.assertEqual(m["fixtureRelativeCVD"],[5,3,2])
        self.assertEqual(m["footprint"],[dict(priceTicks=100,buy=0,sell=2,delta=-2),
            dict(priceTicks=101,buy=5,sell=1,delta=4)])
        self.assertEqual(m["lastSnapshotDOM"],dict(bidLevels=2,askLevels=2,bidSize=10,askSize=13))
    def test_gap_duplicate(self):
        for seq in (1,3,True):
            f=fixture();f["events"][1]["sequence"]=seq
            self.check(f,"SYNTHETIC_SEQUENCE_GAP_OR_DUPLICATE")
    def test_wrong_contract(self):
        f=fixture();f["events"][2]["contract"]="GCZ6"
        self.check(f,"CONTRACT_MISMATCH")
    def test_unknown_side(self):
        f=fixture();f["events"][1]["aggressor"]="UNKNOWN"
        self.check(f,"UNKNOWN_AGGRESSOR")
    def test_crossed_book(self):
        f=fixture();f["events"][0]["bids"]=[[102,4],[99,6]]
        self.check(f,"CROSSED_BOOK")
    def test_top_only(self):
        f=fixture();f["events"][0]["bids"]=[[100,4]]
        self.check(f,"MULTILEVEL_BOOK_REQUIRED")
    def test_unsorted_levels(self):
        f=fixture();f["events"][0]["bids"].reverse()
        self.check(f,"INVALID_DEPTH_ORDER")
    def test_no_book(self):
        f=fixture();f["events"].pop(0)
        for i,e in enumerate(f["events"],1):e["sequence"]=i
        self.check(f,"MISSING_OR_STALE_BOOK")
    def test_trade_size(self):
        for size in (0,True,1.5,-1,10**1000):
            f=fixture();f["events"][1]["size"]=size
            self.check(f,"INVALID_TRADE_PRICE_SIZE")
    def test_future_or_reversed(self):
        for stamp in ("2026-12-02T09:50:31Z","2026-12-02T09:49:59Z"):
            f=fixture();f["events"][2]["eventUTC"]=stamp
            self.check(f,"INVALID_EVENT_CHRONOLOGY")
    def test_stale_context(self):
        self.check(fixture(),"STALE_FINAL_CONTEXT",now="2026-12-02T09:52:00Z")
    def test_untrusted(self):
        f=fixture();f["sourceDataMode"]="recorded"
        self.check(f,"OFFLINE_DATED_CONTRACT_FIXTURE_REQUIRED")
if __name__=="__main__":
    unittest.main()
