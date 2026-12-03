import unittest
from ctrader_offline_boundary import review_bars, QuoteReview

T=1800000000000
def bar(t=T, **kw):
    return dict(utcTimestampInMinutes=t//60000, low=400000000, deltaOpen=10000,
                deltaClose=20000, deltaHigh=30000, volume=4, **kw)
def message(rows, period=7, more=False):
    return dict(ctidTraderAccountId=1,symbolId=2,period=period,hasMore=more,trendbar=rows)

class Boundary(unittest.TestCase):
    def bars(self, rows, period="M15", enum=7, more=False, now=T+900000):
        return review_bars(message(rows,enum,more),account=1,symbol=2,period=period,digits=2,as_of_ms=now)
    def test_frames_and_price(self):
        for p,e,n in [("M15",7,15),("H1",9,60),("H4",10,240)]:
            out=self.bars([bar()],p,e,now=T+n*60000)
            self.assertEqual(out["bars"][0]["open"],4000.1)
            self.assertEqual(out["bars"][0]["close"],4000.2)
            self.assertFalse(out["executable"])
    def test_open_and_duplicates(self):
        out=self.bars([bar(),bar(),bar(T+900000)])
        self.assertEqual(len(out["bars"]),1)
        self.assertEqual(out["excludedOpen"],1)
        self.assertEqual(out["signal"],"WAIT")
    def test_gaps(self):
        self.assertEqual(len(self.bars([bar(T-1800000),bar()])["unclassifiedGaps"]),1)
    def test_invalid(self):
        for rows in ([dict(bar(),deltaHigh=1)],[bar(),dict(bar(),volume=5)],[bar(T+1800000)]):
            with self.assertRaises(ValueError): self.bars(rows)
        with self.assertRaises(ValueError): self.bars([bar()],more=True)
        with self.assertRaises(ValueError): self.bars([bar()],enum=9)
    def test_quote(self):
        q=QuoteReview(account=1,symbol=2,digits=2)
        def event(t,**kw):
            return q.ingest(dict(ctidTraderAccountId=1,symbolId=2,timestamp=t,**kw),now_ms=t)
        self.assertFalse(event(T,bid=400000000,ask=400040000)["quoteValid"])
        self.assertFalse(event(T+100,bid=400000000)["quoteValid"])
        result=event(T+200,ask=400040000)
        self.assertTrue(result["quoteValid"])
        self.assertEqual(result["spread"],0.4)
        self.assertFalse(result["executable"])
        self.assertFalse(q.snapshot(T+6000)["quoteValid"])
        self.assertFalse(event(T+4000,ask=400050000)["quoteValid"])
        q.reset()
        self.assertFalse(event(T+5000,bid=400000000,ask=400040000)["quoteValid"])
    def test_crossed_and_reordered(self):
        q=QuoteReview(account=1,symbol=2,digits=2)
        for t in [T,T+1]:
            result=q.ingest(dict(ctidTraderAccountId=1,symbolId=2,timestamp=t,bid=400050000,ask=400040000),now_ms=t)
        self.assertFalse(result["quoteValid"])
        with self.assertRaises(ValueError):
            q.ingest(dict(ctidTraderAccountId=1,symbolId=2,timestamp=T,bid=400000000),now_ms=T+2)
        self.assertFalse(q.snapshot(T+2)["quoteValid"])

if __name__=="__main__": unittest.main()
