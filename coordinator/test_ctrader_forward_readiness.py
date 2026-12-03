import datetime as dt
import pathlib
import tempfile
import unittest
from ctrader_forward_readiness import FixtureScores,audit_alerts,BAR
from research_monitor import ResearchAlertMonitor
T=1800000000000//BAR*BAR
class Readiness(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup)
        self.path=pathlib.Path(self.d.name)/"scores.sqlite"
        self.s=FixtureScores(self.path,strategy_sha256="a"*64)
        self.addCleanup(self.s.close)
    def put(self,i,d="BUY",a="BUY"):
        t=T+i*BAR
        self.s.register(target_open_ms=t,decision_ms=t-1,direction=d,confidence=None if d=="WAIT" else 70)
        return self.s.resolve(target_open_ms=t,first_available_ms=t+BAR,as_of_ms=t+BAR,actual=a)
    def test_checkpoints(self):
        for i in range(101):
            r=self.put(i,"WAIT" if i==2 else "BUY","SELL" if i==4 else "BUY")
            if i==5:self.assertTrue(r["fivePredictionCheckpoint"])
        self.assertEqual(r["directional"],100)
        self.assertEqual(r["fixtureAccuracyPct"],99)
        self.assertTrue(r["hundredPredictionCheckpoint"])
        self.assertIsNone(r["realAccuracyPct"])
        self.assertFalse(r["executable"])
    def test_timing_and_duplicate(self):
        with self.assertRaises(ValueError):self.s.register(target_open_ms=T,decision_ms=T+1,direction="BUY",confidence=80)
        with self.assertRaises(ValueError):self.s.register(target_open_ms=T,decision_ms=T,direction="BUY",confidence=69)
        self.s.register(target_open_ms=T,decision_ms=T,direction="SELL",confidence=70)
        with self.assertRaises(ValueError):self.s.resolve(target_open_ms=T,first_available_ms=T+BAR-1,as_of_ms=T+BAR,actual="SELL")
        self.s.resolve(target_open_ms=T,first_available_ms=T+BAR,as_of_ms=T+BAR,actual="DOJI")
        self.assertEqual(self.s.summary()["correct"],0)
        with self.assertRaises(ValueError):self.put(0)
        with self.assertRaises(ValueError):self.s.register(target_open_ms=T+BAR,decision_ms=T+BAR,direction="BUY",confidence=80,mode="live")
    def test_restart_freeze(self):
        self.put(0)
        other=FixtureScores(self.path,strategy_sha256="a"*64)
        self.assertEqual(other.summary()["correct"],1);other.close()
        with self.assertRaises(ValueError):FixtureScores(self.path,strategy_sha256="b"*64)
    def test_monitor_existing_recovery(self):
        path=pathlib.Path(self.d.name)/"alerts.sqlite"
        m=ResearchAlertMonitor(path)
        now=dt.datetime(2026,12,3,tzinfo=dt.timezone.utc)
        try:
            first=audit_alerts(m,None,now=now)
            self.assertTrue(first["events"])
            self.assertFalse(first["realDataVerified"])
            self.assertEqual(audit_alerts(m,None,now=now)["events"],[])
            result=audit_alerts(m,{"status":"DEMO_OBSERVATIONS_RECEIVED","closedCounts":dict(M15=64,H1=64,H4=64),"validQuoteObservations":3},now=now)
            self.assertTrue(any(x["transition"]=="RECOVERED" for x in result["events"]))
            self.assertTrue(result["activeAlerts"])
            self.assertEqual(result["signal"],"WAIT")
        finally:m.close()
