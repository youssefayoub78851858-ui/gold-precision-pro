import json
import tempfile
import unittest
from ctrader_continuous_worker import Lease,StatusFile,Worker
from ctrader_demo_audit import AuditGate,Credentials
from ctrader_demo_transport import DemoTransport
from test_ctrader_demo_transport import Fake
T=1800000000000
class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup)
        self.store=StatusFile(self.d.name);self.sockets=[]
        self.lease=Lease(AuditGate(True,"fixture approved","fixture rights","fixture owner"),T//1000+7200,T//1000+3600)
        def factory(g):
            f=Fake();self.sockets.append(f);return DemoTransport(g,factory=lambda:f)
        self.w=Worker(self.lease,Credentials("fixture_id","fixture_secret","fixture_token"),account=1,symbol=2,digits=2,store=self.store,transport_factory=factory)
    def step(self,n,utc=T):self.w.step(now=n,utc_ms=utc)
    def connect(self):
        self.step(1);f=self.sockets[-1]
        flow=[(2101,{}),(2150,{"permissionScope":0,"ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":False}]}),(2103,{"ctidTraderAccountId":1}),(2115,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"symbolName":"XAUUSD","enabled":True}]}),(2117,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"digits":2}]}),(2128,{"ctidTraderAccountId":1})]
        for n,(pid,p) in enumerate(flow,2):f.reply(pid,p);self.step(n)
        self.assertEqual(self.w.s.phase,"STREAM")
        return f
    def test_disabled(self):
        self.w.lease=Lease(AuditGate(),0,0);self.step(1)
        self.assertEqual(self.sockets,[])
        self.assertEqual(self.w.terminal,"AUTHORIZATION_OR_TOKEN_LEASE_BLOCKED")
    def test_stream_stale_and_stop(self):
        f=self.connect()
        for i in range(3):
            f.inbox.append(dict(payloadType=2131,payload=dict(ctidTraderAccountId=1,symbolId=2,timestamp=T+i,bid=400000000,ask=400040000)))
            self.step(8+i,T+i)
        self.assertTrue(self.w.snapshot(T+3)["freshQuote"])
        self.assertFalse(self.w.snapshot(T+6000)["freshQuote"])
        (self.store.directory/"STOP").touch();self.step(6000,T+6000)
        self.assertTrue(f.closed)
        text=(self.store.directory/"status.json").read_text()
        self.assertNotIn("fixture_",text);self.assertNotIn("400000000",text)
        self.assertFalse(json.loads(text)["executable"])
    def test_expiry_and_disconnect(self):
        f=self.connect();f.inbox.append(dict(payloadType=2148,payload={}))
        self.step(10);self.assertTrue(f.closed)
        self.step(5009);self.assertEqual(len(self.sockets),1)
        self.step(5010);self.assertEqual(len(self.sockets),2)
        self.step(5011,T+3300000)
        self.assertEqual(self.w.terminal,"AUTHORIZATION_OR_TOKEN_LEASE_BLOCKED")
        self.assertTrue(self.sockets[-1].closed)
