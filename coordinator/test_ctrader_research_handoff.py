import unittest
from ctrader_research_handoff import review_handoff, iso

END = 1800000000000 // 14400000 * 14400000
SPEC = {"M15": (7,900000,800), "H1": (9,3600000,200), "H4": (10,14400000,50)}

def fixture():
    messages, calendar = {}, {}
    for tf, (enum,width,count) in SPEC.items():
        times = list(range(END-count*width, END,width))
        calendar[tf] = [iso(t) for t in times]
        messages[tf] = dict(ctidTraderAccountId=1,symbolId=2,period=enum,hasMore=False,
                            trendbar=[dict(utcTimestampInMinutes=t//60000,low=400000000,
                                            deltaOpen=10000,deltaHigh=30000,
                                            deltaClose=20000,volume=4) for t in times])
    return messages, calendar

class Handoff(unittest.TestCase):
    def run_review(self, m, c, now=END):
        return review_handoff(m,c,account=1,symbol=2,digits=2,as_of_ms=now)
    def test_valid_is_still_wait(self):
        m,c=fixture()
        x=self.run_review(m,c)
        self.assertEqual(x["status"],"SYNTHETIC_HANDOFF_VALIDATED")
        self.assertEqual(x["closedCounts"],{"M15":800,"H1":200,"H4":50})
        self.assertEqual(x["signal"],"WAIT")
        for k in ("researchEligible","executable","engineInvoked","liveEnabled","rightsVerified","bidBasisVerified"):
            self.assertFalse(x[k])
        self.assertNotIn("frames",x)
    def test_gap(self):
        m,c=fixture()
        del m["M15"]["trendbar"][4]
        self.assertEqual(self.run_review(m,c)["status"],"BLOCKED")
    def test_parity(self):
        m,c=fixture()
        m["H4"]["trendbar"][2]["deltaHigh"]=60000
        self.assertIn("CROSS_FRAME_PARITY_OR_COVERAGE_FAILED",self.run_review(m,c)["blockingReasons"])
    def test_short_history(self):
        m,c=fixture()
        for tf,n in (("M15",16),("H1",4),("H4",1)):
            m[tf]["trendbar"]=m[tf]["trendbar"][-n:]
            c[tf]=c[tf][-n:]
        self.assertIn("INDICATOR_WARMUP_INSUFFICIENT",self.run_review(m,c)["blockingReasons"])
    def test_stale(self):
        m,c=fixture()
        self.assertEqual(self.run_review(m,c,END+3600000)["status"],"BLOCKED")
    def test_missing_calendar_or_frame(self):
        m,c=fixture()
        self.assertEqual(self.run_review(m,{})["status"],"BLOCKED")
        del m["H4"]
        self.assertEqual(self.run_review(m,c)["status"],"BLOCKED")
    def test_incomplete_page_or_wrong_symbol(self):
        m,c=fixture()
        m["M15"]["hasMore"]=True
        self.assertEqual(self.run_review(m,c)["status"],"BLOCKED")
        m,c=fixture()
        m["H1"]["symbolId"]=3
        self.assertEqual(self.run_review(m,c)["status"],"BLOCKED")
