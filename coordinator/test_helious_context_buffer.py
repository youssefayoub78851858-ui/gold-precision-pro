import datetime as dt
import unittest,json
from unittest.mock import patch
from helious_context_buffer import ContextBuffer
NOW=dt.datetime(2026,12,3,12,0,30,tzinfo=dt.timezone.utc)
def packet(at,price=100):
    return {"type":"prices","quotes":{s:{"price":price,"asof":at.isoformat()} for s in ("GOLD","DXY","US2Y","US10Y")}}
class TestBuffer(unittest.TestCase):
    def ready(self):
        b=ContextBuffer()
        b.receive({"type":"hello","mode":"live"},NOW)
        b.receive(packet(NOW),NOW)
        later=NOW+dt.timedelta(seconds=5)
        b.receive(packet(later,101),later)
        return b,later
    def test_two_vintages_reach_real_blocked_gate(self):
        with patch("xauusd_research_pipeline.subprocess.run",side_effect=AssertionError("no engine execution")):
            b,t=self.ready()
        r=b.last_review
        self.assertTrue(r["synchronizedBoard"])
        self.assertEqual(r["engineBoundaryStatus"],"WAIT_INTAKE_BLOCKED")
        self.assertEqual(set(r["engines"].values()),{"SKIPPED"})
        self.assertFalse(r["dailyYieldContractSatisfied"])
        self.assertFalse(r["paperOrdersAllowed"])
        self.assertNotIn("101",json.dumps(r))
    def test_duplicate_does_not_refresh(self):
        b,t=self.ready()
        b.receive(packet(t,101),t+dt.timedelta(seconds=90))
        self.assertFalse(b.review(t+dt.timedelta(seconds=121))["synchronizedBoard"])
    def test_conflicting_timestamp_locks(self):
        b,t=self.ready()
        b.receive(packet(t,102),t)
        self.assertTrue(b.locked);self.assertEqual(b.rows,{})
        self.assertFalse(b.review(t)["synchronizedBoard"])
    def test_stale_future_and_alias_collision(self):
        for msg in (packet(NOW-dt.timedelta(seconds=121)),packet(NOW+dt.timedelta(seconds=1)),
                    {"type":"prices","quotes":{"US2Y":{"price":4,"asof":NOW.isoformat()},"US02Y":{"price":4,"asof":NOW.isoformat()}}}):
            b=ContextBuffer();b.receive({"type":"hello","mode":"live"},NOW);b.receive(msg,NOW)
            self.assertTrue(b.locked)
    def test_delayed_disconnect(self):
        b,t=self.ready();b.receive({"type":"prices","mode":"delayed"},t)
        self.assertFalse(b.review(t)["synchronizedBoard"])
        b,t=self.ready();b.invalidate()
        self.assertEqual(b.rows,{})
if __name__=="__main__":unittest.main()
