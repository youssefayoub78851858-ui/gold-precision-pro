import datetime as dt
import unittest
from unittest.mock import Mock
from helious_context_audit import inspect,run
NOW=dt.datetime(2026,12,3,12,0,30,tzinfo=dt.timezone.utc)
class TestContext(unittest.TestCase):
    def sample(self,**row):
        return {"meta":{"tier":"pro","delay_sec":0},"data":{"cross_asset":{"commodities":[dict({"name":"Gold","instrument":"spot","last":2000},**row)]}}}
    def test_spot_without_bidask(self):
        r=inspect(self.sample(),NOW)
        self.assertTrue(r["goldSpotLabel"])
        self.assertFalse(r["goldBidAskPresent"])
        self.assertFalse(r["executable"])
    def test_bidask_fresh(self):
        r=inspect(self.sample(bid=1999,ask=2001,asof="2026-12-03T12:00:00Z"),NOW)
        self.assertTrue(r["goldBidAskWithFreshRowClock"])
    def test_crossed(self):
        self.assertFalse(inspect(self.sample(bid=2001,ask=1999),NOW)["goldBidAskPresent"])
    def test_delayed(self):
        x=self.sample();x["meta"]["delay_sec"]=3600
        self.assertFalse(inspect(x,NOW)["paidLiveMeta"])
    def test_no_network_default(self):
        op=Mock();self.assertEqual(run("hel_"+"x"*32,opener=op)["requestAttempts"],0);op.open.assert_not_called()
if __name__=="__main__":unittest.main()
