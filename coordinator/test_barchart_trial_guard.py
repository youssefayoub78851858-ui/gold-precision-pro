import unittest
from unittest.mock import patch
import socket
from barchart_trial_guard import OfflineTrialGuard
from test_barchart_combined_preflight import bundle,NOW

def event():
    return dict(kind="BUNDLE",bundle=bundle(),cost=dict(
        dataOrigin="SYNTHETIC_TEST_ONLY",contractOuncesPerLot=100,lots=0.01,
        spreadUsdPerOunce=0.4,entrySlippageUsdPerOunce=0.1,
        exitSlippageUsdPerOunce=0.1,commissionRoundTripUsdPerLot=7,
        stopDistanceUsdPerOunce=1,targetNetUsd=5,equityUsd=500,
        riskFraction=0.005,dailyLossFraction=0.02,dailyLossUsedUsd=0))

class TrialGuardTests(unittest.TestCase):
    def check(self,g,e,reason,now=NOW):
        with patch.object(socket,"socket",side_effect=AssertionError("NO_NETWORK")),patch(
            "xauusd_research_pipeline.subprocess.run",side_effect=AssertionError("NO_ENGINES")):
            r=g.inspect(e,decision_utc=now)
        self.assertEqual(r["reason"],reason)
        self.assertEqual(r["signal"],"WAIT")
        for k in ("executable","paperOrdersAllowed","liveOrdersAllowed","paperRunning",
                  "purchaseRecommended","realBrokerCostsVerified","liveDataValidated","ledgerCreated"):
            self.assertIs(r[k],False)
        self.assertEqual(r["sourceRequestsMade"],0)
        return r
    def test_safe_risk_but_news_veto(self):
        r=self.check(OfflineTrialGuard(),event(),"KNOWN_EVENT_WINDOW_VETO")
        self.assertTrue(r["syntheticRiskWithinBudget"])
        self.assertFalse(r["locked"])
    def test_stop_risk(self):
        e=event();e["cost"]["stopDistanceUsdPerOunce"]=10
        self.assertTrue(self.check(OfflineTrialGuard(),e,"STOP_AND_COST_EXCEED_RISK_BUDGET")["locked"])
    def test_daily_loss(self):
        e=event();e["cost"]["dailyLossUsedUsd"]=10
        self.check(OfflineTrialGuard(),e,"STOP_AND_COST_EXCEED_RISK_BUDGET")
    def test_fixed_lot(self):
        e=event();e["cost"]["lots"]=0.02
        self.check(OfflineTrialGuard(),e,"FIXED_SYNTHETIC_LOT_REQUIRED")
    def test_failed_layer(self):
        e=event();e["bundle"]["macro"]["sourceDataMode"]="live"
        self.check(OfflineTrialGuard(),e,"COMBINED_PREFLIGHT_FAILED")
    def test_outage_latches(self):
        g=OfflineTrialGuard()
        self.check(g,event(),"KNOWN_EVENT_WINDOW_VETO")
        self.check(g,{"kind":"OUTAGE"},"SOURCE_UNAVAILABLE")
        self.check(g,event(),"REQUALIFICATION_REQUIRED")
    def test_missed_heartbeat(self):
        g=OfflineTrialGuard();self.check(g,event(),"KNOWN_EVENT_WINDOW_VETO")
        self.check(g,event(),"HEARTBEAT_GAP_OR_CLOCK_ROLLBACK",now="2026-12-02T09:51:01Z")
    def test_clock_rollback(self):
        g=OfflineTrialGuard();self.check(g,event(),"KNOWN_EVENT_WINDOW_VETO")
        self.check(g,event(),"HEARTBEAT_GAP_OR_CLOCK_ROLLBACK",now="2026-12-02T09:50:29Z")
    def test_cost_provenance(self):
        e=event();e["cost"]["dataOrigin"]="recorded"
        self.check(OfflineTrialGuard(),e,"INVALID_SYNTHETIC_RISK_INPUT")
if __name__=="__main__":
    unittest.main()
