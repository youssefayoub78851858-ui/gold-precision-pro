import datetime as dt
import io
import json
import unittest
from unittest.mock import Mock,patch
import urllib.error
from realmarketapi_readonly_probe import inspect,probe,NoRedirect

NOW=dt.datetime(2026,1,1,12,0,30,tzinfo=dt.timezone.utc)
SAMPLE=dict(symbolCode="XAUUSD",openPrice=2000,closePrice=2001,highPrice=2002,
            lowPrice=1999,volume=10,openTime="2026-01-01T12:00:00Z",bid=2001,ask=2001.14)
class Response(io.BytesIO):
    status=200
class ProbeTests(unittest.TestCase):
    def check(self,r):
        self.assertEqual(r["signal"],"WAIT")
        for k in ("executable","researchEligible","paperOrdersAllowed","realQuoteTimestampVerified","closedCandleVerified","priceBasisVerified","upstreamRightsVerified","rawPricesStored"):
            self.assertIs(r[k],False)
    def test_default_no_network(self):
        op=Mock()
        r=probe(key="private-test-key",opener=op)
        op.open.assert_not_called()
        self.assertEqual(r["sourceRequestsMade"],0);self.check(r)
    def test_missing_key(self):
        op=Mock()
        self.check(probe(authorized=True,key="",opener=op))
        op.open.assert_not_called()
    def test_one_mock_get(self):
        op=Mock();op.open.return_value=Response(json.dumps(SAMPLE).encode())
        r=probe(authorized=True,key="private-test-key",opener=op,clock=lambda:NOW)
        self.check(r);self.assertEqual(r["status"],"RESPONSE_SHAPE_OK_RESEARCH_ONLY")
        self.assertEqual(r["spreadUsdPerOunce"],0.14)
        self.assertTrue(r["withinOpenMinute"]);op.open.assert_called_once()
        request=op.open.call_args.args[0]
        self.assertEqual(request.get_method(),"GET")
        self.assertNotIn("private-test-key",json.dumps(r))
    def test_stale_future(self):
        for delta in (-31,181):
            r=inspect(SAMPLE,NOW.replace(second=0)+dt.timedelta(seconds=delta))
            self.check(r);self.assertEqual(r["status"],"BLOCKED")
    def test_invalid_rows(self):
        for extra in (dict(ask=1999),dict(highPrice=1998),dict(volume=True),
                      dict(bid=float("nan")),dict(symbolCode="EURUSD"),
                      dict(openTime="2026-01-01T12:00:01Z")):
            r=inspect(dict(SAMPLE,**extra),NOW);self.check(r);self.assertEqual(r["status"],"BLOCKED")
    def test_429_no_retry(self):
        op=Mock();op.open.side_effect=urllib.error.HTTPError("secret-url",429,"secret",{},None)
        r=probe(authorized=True,key="private-test-key",opener=op)
        self.check(r);self.assertEqual(r["httpStatus"],429);op.open.assert_called_once()
        self.assertNotIn("secret",json.dumps(r))
    def test_exception_redaction(self):
        op=Mock();op.open.side_effect=RuntimeError("private-test-key")
        r=probe(authorized=True,key="private-test-key",opener=op)
        self.check(r);self.assertNotIn("private-test-key",json.dumps(r))
    def test_no_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,None,None,None,None))
    def test_oversize(self):
        op=Mock();op.open.return_value=Response(b"x"*16385)
        self.assertEqual(probe(authorized=True,key="key",opener=op)["reason"],"HTTP_OR_SIZE_REJECTED")
if __name__=="__main__":
    unittest.main()
