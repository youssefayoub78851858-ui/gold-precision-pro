import copy
import unittest
from barchart_macro_preflight import review_macro_fixture, SPEC

NOW = "2026-12-02T09:50:30Z"
def fixture():
    return {"sourceDataMode":"SYNTHETIC_TEST_ONLY", "items":{
        k:dict(symbol=s,kind=t,unit=u,frequency="INTRADAY",mode="R",
               value=100 if k=="DXY" else 4.0,
               observedUTC="2026-12-02T09:50:00Z",
               firstAvailableUTC="2026-12-02T09:50:05Z",
               receivedUTC="2026-12-02T09:50:10Z")
        for k,(s,t,u) in SPEC.items()}}

class TestMacro(unittest.TestCase):
    def check(self, f, reason=None, passed=False, now=NOW):
        r=review_macro_fixture(f,decision_utc=now)
        self.assertEqual(r["signal"],"WAIT")
        self.assertEqual(r["syntheticMacroShapePassed"],passed)
        for k in ("executable","paperOrdersAllowed","liveDataValidated",
                  "licenseVerified","independentFeedIdentityVerified","allLayersQualified"):
            self.assertIs(r[k],False)
        self.assertEqual(r["sourceRequestsMade"],0)
        if reason: self.assertIn(reason,r["blockingReasons"])
        for layer in r["perLayer"].values():
            self.assertNotIn("value",layer)
            self.assertFalse(layer["sourceQualified"])
    def test_plausible_still_blocked(self):
        self.check(fixture(),"SYNTHETIC_NOT_MARKET_EVIDENCE",True)
    def test_missing_and_untrusted(self):
        f=fixture();del f["items"]["US02Y"]
        self.check(f,"EXACT_SYNTHETIC_MACRO_LAYERS_REQUIRED")
        f=fixture();f["sourceDataMode"]="live"
        self.check(f,"EXACT_SYNTHETIC_MACRO_LAYERS_REQUIRED")
    def test_daily(self):
        f=fixture();f["items"]["US10Y"]["frequency"]="DAILY"
        self.check(f,"US10Y:DAILY_OR_UNSUPPORTED_FREQUENCY")
    def test_proxy_and_futures(self):
        for k,t in [("DXY","FX_BASKET_PROXY"),("US02Y","TREASURY_FUTURES_PRICE")]:
            f=fixture();f["items"][k]["kind"]=t
            self.check(f,k+":WRONG_INSTRUMENT_OR_UNIT")
    def test_wrong_unit(self):
        f=fixture();f["items"]["US10Y"]["unit"]="BASIS_POINTS"
        self.check(f,"US10Y:WRONG_INSTRUMENT_OR_UNIT")
    def test_delayed(self):
        f=fixture();f["items"]["DXY"]["mode"]="I"
        self.check(f,"DXY:DELAYED_OR_UNKNOWN_MODE")
    def test_invalid_values(self):
        for value in (True,float("nan"),float("inf"),"4",10**1000):
            f=fixture();f["items"]["US02Y"]["value"]=value
            self.check(f,"US02Y:INVALID_VALUE")
    def test_negative_yield_not_impossible(self):
        f=fixture();f["items"]["US02Y"]["value"]=-0.5
        self.check(f,passed=True)
    def test_stale_observed_with_fresh_receipt(self):
        f=fixture();f["items"]["DXY"]["observedUTC"]="2026-12-02T09:48:29Z"
        self.check(f,"DXY:STALE_EVENT")
    def test_late_and_prepublication_receipt(self):
        for stamp in ("2026-12-02T09:50:31Z","2026-12-02T09:50:01Z"):
            f=fixture();f["items"]["US10Y"]["receivedUTC"]=stamp
            self.check(f,"US10Y:LATE_OR_INVALID_EVENT_CLOCK")
    def test_skew(self):
        f=fixture();f["items"]["DXY"]["observedUTC"]="2026-12-02T09:48:59Z"
        self.check(f,"MACRO_CLOCK_SKEW")
    def test_clock_and_forged_rights(self):
        self.check(fixture(),"INVALID_DECISION_CLOCK",now="2026-12-02T09:50:30")
        f=fixture();f["items"]["DXY"]["licenseVerified"]=True
        self.check(f,"DXY:INVALID_CONTEXT_SHAPE")
if __name__=="__main__":
    unittest.main()
