import unittest
from unittest.mock import patch
from ctrader_demo_audit import AuditGate,Credentials,audit,main
from ctrader_demo_transport import DemoTransport
from test_ctrader_demo_transport import Fake

class Clock:
    def __init__(self):self.x=100
    def mono(self):self.x+=0.01;return self.x
    def wall(self):return 1800000000+self.x

class AutoSocket(Fake):
    def send(self,raw):
        super().send(raw)
        p=self.sent[-1]["payload"];pid=self.sent[-1]["payloadType"]
        responses={2100:(2101,{}),2149:(2150,{"permissionScope":0,"ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":False}]}),
          2102:(2103,{"ctidTraderAccountId":1}),2114:(2115,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"symbolName":"XAUUSD","enabled":True}]}),
          2116:(2117,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"digits":2}]}),
          2127:(2128,{"ctidTraderAccountId":1})}
        if pid in responses:
            self.reply(*responses[pid])
        elif pid==2137:
            self.reply(2138,{"ctidTraderAccountId":1,"symbolId":2,"period":p["period"],"hasMore":False,
                "trendbar":[dict(utcTimestampInMinutes=p["fromTimestamp"]//60000,low=400000000,deltaOpen=0,deltaHigh=1,deltaClose=1,volume=3)]})
        elif pid!=51:raise AssertionError("unexpected operation")

class AuditTest(unittest.TestCase):
    def test_gate(self):
        out=audit(AuditGate(),None,account=1,symbol=2,digits=2,
                  transport_factory=lambda _:self.fail("must not construct transport"))
        self.assertEqual(out["reason"],"APPROVAL_RIGHTS_OR_OWNER_ARMING_MISSING")
    def test_armed_mock_counts_only(self):
        clock=Clock();f=AutoSocket()
        gate=AuditGate(True,"fixture approval","fixture rights","fixture owner")
        out=audit(gate,Credentials("fixture_id","fixture_secret","fixture_token"),
                  account=1,symbol=2,digits=2,seconds=15,
                  transport_factory=lambda g:DemoTransport(g,factory=lambda:f),
                  monotonic=clock.mono,wall=clock.wall)
        self.assertEqual(out["closedCounts"],{"M15":1,"H1":1,"H4":1})
        self.assertFalse(out["executable"]);self.assertTrue(f.closed)
        self.assertNotIn("fixture_",repr(out))
    def test_cli_default(self):
        with patch.dict("os.environ",{},clear=True),patch("builtins.print") as p:
            main()
        self.assertIn("APPROVAL_RIGHTS_OR_OWNER_ARMING_MISSING",p.call_args.args[0])
