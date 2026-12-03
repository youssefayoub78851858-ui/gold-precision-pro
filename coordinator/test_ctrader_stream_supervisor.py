import unittest
from ctrader_stream_supervisor import Supervisor, ALLOWED
T=1800000000000
class SupervisorTest(unittest.TestCase):
    def setUp(self):
        self.s=Supervisor(account=1,symbol=2,digits=2)
    def send(self,kind,payload,now,g=1,utc=T):
        return self.s.receive(kind,payload,generation=g,now=now,utc_ms=utc)
    def connect(self,start=1,g=1):
        self.assertEqual(self.s.start(now=start)[0]["type"],"ProtoOAApplicationAuthReq")
        flow=[("ProtoOAApplicationAuthRes",{}),("ProtoOAGetAccountListByAccessTokenRes",{"permissionScope":"SCOPE_VIEW","ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":False}]}),("ProtoOAAccountAuthRes",{"ctidTraderAccountId":1}),("ProtoOASymbolsListRes",{"ctidTraderAccountId":1,"symbol":[{"symbolName":"XAUUSD","symbolId":2,"enabled":True}]}),("ProtoOASymbolByIdRes",{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"digits":2}]}),("ProtoOASubscribeSpotsRes",{"ctidTraderAccountId":1})]
        for i,(k,p) in enumerate(flow,1):
            for cmd in self.send(k,p,start+i,g):
                self.assertIn(cmd["type"],ALLOWED)
        self.assertEqual(self.s.phase,"STREAM")
    def test_stream_and_heartbeat(self):
        self.connect()
        for i in range(3):
            self.send("ProtoOASpotEvent",dict(ctidTraderAccountId=1,symbolId=2,timestamp=T+i,bid=400000000,ask=400040000),8+i,utc=T+i)
        self.assertTrue(self.s.status(utc_ms=T+3)["syntheticQuoteValid"])
        self.assertFalse(self.s.status(utc_ms=T+6000)["syntheticQuoteValid"])
        self.assertEqual(self.s.tick(now=10001)[0]["type"],"ProtoHeartbeatEvent")
        self.assertFalse(self.s.status(utc_ms=T+3)["executable"])
    def test_disconnect_and_backoff(self):
        self.connect()
        self.s.disconnect(now=10)
        self.assertFalse(self.s.status(utc_ms=T)["syntheticQuoteValid"])
        self.assertEqual(self.s.tick(now=5009),[])
        self.assertEqual(self.s.tick(now=5010)[0]["generation"],2)
        self.assertEqual(self.send("ProtoOAApplicationAuthRes",{},5011,g=1),[])
        self.assertEqual(self.s.phase,"APP")
    def test_dead_connection(self):
        self.connect()
        self.s.tick(now=30007)
        self.assertEqual(self.s.phase,"BACKOFF")
    def test_heartbeat_does_not_extend_auth_deadline(self):
        self.s.start(now=1)
        self.send("ProtoHeartbeatEvent",{},19000)
        self.s.tick(now=20001)
        self.assertEqual(self.s.phase,"BACKOFF")
    def test_trade_or_live_scope_rejected(self):
        for scope,live in [("SCOPE_TRADE",False),("SCOPE_VIEW",True)]:
            self.s=Supervisor(account=1,symbol=2,digits=2)
            self.s.start(now=1)
            self.send("ProtoOAApplicationAuthRes",{},2)
            self.send("ProtoOAGetAccountListByAccessTokenRes",{"permissionScope":scope,"ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":live}]},3)
            self.assertEqual(self.s.phase,"BLOCKED")
            self.assertEqual(self.s.tick(now=100000),[])
    def test_wrong_response_and_symbol_change(self):
        self.s.start(now=1)
        self.send("ProtoOAAccountAuthRes",{},2)
        self.assertEqual(self.s.phase,"BLOCKED")
        self.s=Supervisor(account=1,symbol=2,digits=2)
        self.connect()
        self.send("ProtoOASymbolChangedEvent",{},8)
        self.assertEqual(self.s.phase,"BLOCKED")
