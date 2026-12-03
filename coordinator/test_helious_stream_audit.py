import unittest,datetime as dt,json
from unittest.mock import Mock, MagicMock
from helious_stream_audit import Audit,run
NOW=dt.datetime(2026,12,3,12,0,30,tzinfo=dt.timezone.utc)
STAMP="2026-12-03T12:00:00Z"
class Tests(unittest.TestCase):
    def test_disabled(self):
        c=Mock()
        r=run("hel_"+"x"*32,connect=c)
        c.assert_not_called()
        self.assertFalse(r["executable"])
    def test_live(self):
        a=Audit()
        a.consume({"type":"hello","mode":"live"},NOW)
        a.consume({"type":"prices","quotes":{"GOLD":{"price":2000,"bid":1999,"ask":2001,"asof":STAMP},"US2Y":{"price":4,"asof":STAMP},"DXY":{"price":100,"asof":STAMP}}},NOW)
        r=a.finish()
        self.assertEqual(r["symbols"]["GOLD"]["freshBidAsk"],1)
        self.assertEqual(r["symbols"]["US02Y"]["freshPrice"],1)
        self.assertEqual(r["symbols"]["US10Y"]["observed"],0)
        self.assertNotIn("1999",json.dumps(r))
        self.assertFalse(r["executable"])
    def test_stale_crossed(self):
        a=Audit();a.consume({"type":"hello","mode":"live"},NOW)
        a.consume({"type":"prices","quotes":{"GOLD":{"bid":2001,"ask":2000,"asof":STAMP},"DXY":{"price":100,"asof":"2026-12-03T11:00:00Z"}}},NOW)
        self.assertEqual(a.result["symbols"]["GOLD"]["freshBidAsk"],0)
        self.assertEqual(a.result["symbols"]["DXY"]["freshPrice"],0)
    def test_delayed(self):
        a=Audit();a.consume({"type":"hello","mode":"delayed"},NOW)
        self.assertFalse(a.result["liveLaneConfirmed"])
        a.consume({"type":"hello","mode":"live"},NOW)
        a.consume({"type":"prices","delayed_to":STAMP},NOW)
        self.assertFalse(a.result["liveLaneConfirmed"])
    def test_no_secret_in_error(self):
        c=Mock(side_effect=RuntimeError("private"))
        r=run("hel_"+"x"*32,authorized=True,connect=c)
        self.assertEqual(r["status"],"TRANSPORT_OR_PROTOCOL_INCOMPLETE")
        self.assertNotIn("private",json.dumps(r))
    def test_delayed_handshake_stops(self):
        c=MagicMock();ws=c.return_value.__enter__.return_value
        ws.recv.return_value='{"type":"hello","mode":"delayed"}'
        r=run("hel_"+"x"*32,authorized=True,connect=c)
        self.assertEqual(r["status"],"LIVE_HELLO_NOT_CONFIRMED")
        ws.recv.assert_called_once()
if __name__=="__main__":unittest.main()
