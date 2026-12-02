import copy
import unittest
from barchart_quote_preflight import review_quote_fixture, SYMBOL

NOW = "2026-12-02T09:50:30Z"
BASE = {"sourceDataMode": "SYNTHETIC_TEST_ONLY",
        "response": {"status": {"code": 200}, "results": [
            {"symbol": SYMBOL, "mode": "r", "flag": "", "bid": 100.0,
             "ask": 100.5, "serverTimestamp": "2026-12-02T04:50:20-05:00",
             "tradeTimestamp": "2026-12-02T09:50:20Z"}]}}

class TestQuotePreflight(unittest.TestCase):
    def check(self, fixture, reason=None, passed=False, now=NOW):
        r = review_quote_fixture(fixture, received_utc=now)
        self.assertEqual(r["quoteShapePassed"], passed)
        self.assertEqual(r["signal"], "WAIT")
        for field in ("executable", "paperOrdersAllowed", "liveDataValidated",
                      "licenseVerified", "bboFreshnessVerified"):
            self.assertIs(r[field], False)
        self.assertEqual(r["sourceRequestsMade"], 0)
        if reason:
            self.assertIn(reason, r["blockingReasons"])
        self.assertNotIn("bid", r)
        self.assertNotIn("ask", r)

    def test_valid_shape_still_blocked(self):
        self.check(BASE, "BBO_EVENT_CLOCK_UNVERIFIED", True)

    def test_bad_modes(self):
        for mode in ("i", "D", "", None, 1):
            with self.subTest(mode=mode):
                f = copy.deepcopy(BASE)
                f["response"]["results"][0]["mode"] = mode
                self.check(f, "REALTIME_MODE_REQUIRED")

    def test_bad_prices(self):
        for bid, ask in [(None, 101), (True, 101), (0, 101), (102, 101),
                         ("100", 101), (float("nan"), 101),
                         (100, float("inf")), (10**1000, 101)]:
            with self.subTest():
                f = copy.deepcopy(BASE)
                f["response"]["results"][0].update(bid=bid, ask=ask)
                self.check(f, "INVALID_BID_ASK")

    def test_bad_clocks(self):
        for stamp in ("2026-12-02T09:49:59Z", "2026-12-02T09:50:31Z",
                      "2026-12-02T09:50:20", None):
            f = copy.deepcopy(BASE)
            f["response"]["results"][0]["serverTimestamp"] = stamp
            self.check(f, "SERVER_MESSAGE_STALE_OR_FUTURE")
        self.check(BASE, "INDEPENDENT_RECEIPT_CLOCK_REQUIRED", now="2026-12-02T09:50:30")

    def test_no_fake_bbo_clock(self):
        f = copy.deepcopy(BASE)
        f["response"]["results"][0].update(bboTimestamp=NOW, tradeTimestamp=NOW)
        self.check(f, "BBO_EVENT_CLOCK_UNVERIFIED", True)

    def test_wrong_symbol_and_wrapper(self):
        f = copy.deepcopy(BASE)
        f["response"]["results"][0]["symbol"] = "XAUUSD"
        self.check(f, "FICTIONAL_SYMBOL_REQUIRED")
        f["sourceDataMode"] = "live"
        self.check(f, "OFFLINE_FIXTURE_REQUIRED")

    def test_failed_or_empty_response(self):
        f = copy.deepcopy(BASE)
        f["response"]["status"]["code"] = 403
        self.check(f, "PROVIDER_STATUS_NOT_SUCCESS")
        f = copy.deepcopy(BASE)
        f["response"]["results"] = []
        self.check(f, "EXACTLY_ONE_QUOTE_REQUIRED")

    def test_closed_or_preopen(self):
        for flag in ("c", "p", "s", "unknown"):
            f = copy.deepcopy(BASE)
            f["response"]["results"][0]["flag"] = flag
            self.check(f, "MARKET_STATE_NOT_OPEN_OR_UNKNOWN")

if __name__ == "__main__":
    unittest.main()
