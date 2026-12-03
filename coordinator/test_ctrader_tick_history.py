import unittest
from ctrader_tick_history import collect_fixture, decode_page, side_bars, WEEK
T=1800000000000//14400000*14400000
def response(req,rows,more=False):
    return {"request":req,"response":{"ctidTraderAccountId":1,"hasMore":more,"tickData":rows}}
def tick(t,p=400000000):return {"timestamp":t,"tick":p}

class TickTest(unittest.TestCase):
    def collect(self,f,start=T,end=T+899999,side="BID"):
        return collect_fixture(f,account=1,symbol=2,side=side,start=start,end=end,as_of=end+1)
    def test_delta_and_ties(self):
        self.assertEqual(decode_page([tick(T+10),tick(-5,100),tick(0,-20)],T,T+10),
                         [(T+5,400000080),(T+5,400000100),(T+10,400000000)])
        for bad in ([tick(T),tick(1,0)],[tick(T),tick(-1,0)],[tick(T),tick(0,-400000000)]):
            with self.assertRaises(ValueError):decode_page(bad,T,T+10)
    def test_split(self):
        calls=[]
        def f(req):
            calls.append(req)
            a,b=req["fromTimestamp"],req["toTimestamp"]
            return response(req,[],True) if b-a>1 else response(req,[tick(b),tick(-1,0)] if b>a else [tick(a)])
        x=self.collect(f,T,T+3)
        self.assertEqual([t for t,p in x["ticks"]],list(range(T,T+4)))
        self.assertEqual(len(calls),3)
        self.assertEqual(x["providerRequestsMade"],0)
    def test_week_limit(self):
        def f(req):
            self.assertLess(req["toTimestamp"]-req["fromTimestamp"],WEEK)
            return response(req,[])
        self.assertEqual(self.collect(f,T,T+WEEK)["fixtureRequests"],2)
    def test_truncation_and_correlation(self):
        with self.assertRaises(ValueError):self.collect(lambda req:response(req,[],True),T,T)
        with self.assertRaises(ValueError):self.collect(lambda req:response(dict(req,type="ASK"),[]))
    def test_bars(self):
        def f(req):return response(req,[tick(T+1000,400020000),tick(-500,-30000),tick(-500,10000)])
        x=self.collect(f)
        bar=side_bars(x,digits=2,as_of=T+900000)
        self.assertEqual(bar["frames"]["M15"][0]["open"],4000)
        self.assertEqual(bar["frames"]["M15"][0]["low"],3999.9)
        self.assertEqual(bar["frames"]["M15"][0]["close"],4000.2)
        self.assertEqual(bar["frames"]["H1"],[])
        self.assertFalse(bar["researchEligible"])
        self.assertFalse(bar["executable"])
    def test_no_fabrication_or_side_mix(self):
        x=self.collect(lambda req:response(req,[]),side="ASK")
        self.assertEqual(side_bars(x,digits=2,as_of=T+900000)["frames"]["M15"],[])
        self.assertEqual(x["side"],"ASK")
