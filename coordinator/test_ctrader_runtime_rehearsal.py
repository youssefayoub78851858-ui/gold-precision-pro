import unittest
from ctrader_runtime_rehearsal import RuntimeRehearsal,normalize
from test_ctrader_demo_transport import Fake
from test_ctrader_research_handoff import fixture,END,SPEC

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.sockets=[]
        def factory():
            f=Fake();self.sockets.append(f);return f
        self.r=RuntimeRehearsal(socket_factory=factory,account=1,symbol=2,digits=2)
    def step(self,n):self.r.step(now=n,utc_ms=END)
    def connect(self):
        self.step(1);f=self.sockets[-1]
        flow=[(2101,{}),(2150,{"permissionScope":0,"ctidTraderAccount":[{"ctidTraderAccountId":"1","isLive":False}]}),(2103,{"ctidTraderAccountId":"1"}),(2115,{"ctidTraderAccountId":"1","symbol":[{"symbolId":"2","symbolName":"XAUUSD","enabled":True}]}),(2117,{"ctidTraderAccountId":"1","symbol":[{"symbolId":"2","digits":2}]}),(2128,{"ctidTraderAccountId":"1"})]
        for n,(pid,p) in enumerate(flow,2):
            f.reply(pid,p);self.step(n)
        self.assertEqual(self.r.s.phase,"STREAM")
        return f
    def test_full_history_handoff(self):
        f=self.connect();m,c=fixture()
        for n,tf in enumerate(SPEC,10):
            rows=m[tf]["trendbar"]
            start=min(x["utcTimestampInMinutes"] for x in rows)*60000
            self.r.request_history(tf,start=start,end=END,now=n*1000,utc_ms=END)
            f.reply(2138,m[tf]);self.step(n*1000)
        out=self.r.review(c,utc_ms=END)
        self.assertEqual(out["status"],"SYNTHETIC_HANDOFF_VALIDATED")
        self.assertFalse(out["executable"])
        self.assertFalse(self.r.status(utc_ms=END)["realConnectionEnabled"])
    def test_reconnect_and_stop(self):
        f=self.connect()
        f.inbox.append({"payloadType":2148,"payload":{}})
        self.step(10)
        self.assertEqual(self.r.s.phase,"BACKOFF")
        self.step(5009);self.assertEqual(len(self.sockets),1)
        self.step(5010);self.assertEqual(len(self.sockets),2)
        self.r.stop();self.step(6000)
        self.assertTrue(self.sockets[-1].closed)
        self.assertFalse(self.r.status(utc_ms=END)["syntheticQuoteValid"])
    def test_history_not_ready(self):
        with self.assertRaises(PermissionError):self.r.request_history("M15",start=1,end=2,now=1,utc_ms=END)
    def test_wrong_scope(self):
        self.step(1);f=self.sockets[0]
        f.reply(2101,{});self.step(2)
        f.reply(2150,{"permissionScope":1,"ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":False}]});self.step(3)
        self.assertEqual(self.r.s.phase,"BLOCKED")
        self.assertTrue(f.closed)
    def test_normalize_bool_not_integer(self):
        with self.assertRaises(ValueError):normalize("ProtoOASpotEvent",{"bid":True})
