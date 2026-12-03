import unittest
import json
from ctrader_demo_transport import DemoTransport,supervisor_payload,URL
from ctrader_connection_prep import Evidence
from ctrader_stream_supervisor import Supervisor
OK=Evidence(True,True,True,True,True,True)
class Fake:
    def __init__(self):self.sent=[];self.inbox=[];self.closed=False
    def send(self,raw):self.sent.append(json.loads(raw))
    def recv(self,timeout):
        if not self.inbox:raise TimeoutError()
        return json.dumps(self.inbox.pop(0))
    def close(self):self.closed=True
    def reply(self,pid,payload):self.inbox.append(dict(clientMsgId=self.sent[-1]["clientMsgId"],payloadType=pid,payload=payload))
class TransportTests(unittest.TestCase):
    def setup_transport(self):
        f=Fake();t=DemoTransport(OK,factory=lambda:f);t.open();return t,f
    def test_default_and_order(self):
        with self.assertRaises(PermissionError):DemoTransport(factory=lambda:self.fail("network")).open()
        t,f=self.setup_transport()
        with self.assertRaises(ValueError):t.send("ProtoOANewOrderReq",{},now_ms=0)
        self.assertEqual(f.sent,[])
        self.assertEqual(URL,"wss://demo.ctraderapi.com:5036")
    def test_supervisor_wire_roundtrip(self):
        t,f=self.setup_transport();s=Supervisor(account=1,symbol=2,digits=2)
        cmds=s.start(now=1)
        flow=[(2101,{}),(2150,{"permissionScope":"SCOPE_VIEW","ctidTraderAccount":[{"ctidTraderAccountId":1,"isLive":False}]}),(2103,{"ctidTraderAccountId":1}),(2115,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"symbolName":"XAUUSD","enabled":True}]}),(2117,{"ctidTraderAccountId":1,"symbol":[{"symbolId":2,"digits":2}]}),(2128,{"ctidTraderAccountId":1})]
        for n,(pid,payload) in enumerate(flow,2):
            self.assertEqual(len(cmds),1)
            cmd=cmds[0];p=supervisor_payload(cmd,account=1,symbol=2,client_id="fixture",client_secret="fixture",access_token="fixture")
            t.send(cmd["type"],p,now_ms=n)
            f.reply(pid,payload)
            reply=t.receive()
            cmds=s.receive(reply["kind"],reply["payload"],generation=1,now=n)
        self.assertEqual(s.phase,"STREAM")
        self.assertTrue(f.sent[-1]["payload"]["subscribeToSpotTimestamp"])
        self.assertIsNone(t.receive())
        f.inbox.append({"payloadType":2131,"payload":dict(ctidTraderAccountId=1,symbolId=2,timestamp=1800000000000,bid=400000000)})
        self.assertEqual(t.receive()["kind"],"ProtoOASpotEvent")
    def test_correlation(self):
        t,f=self.setup_transport()
        t.send("ProtoOAApplicationAuthReq",{},now_ms=1)
        f.inbox.append({"payloadType":2101,"clientMsgId":"wrong","payload":{}})
        with self.assertRaises(RuntimeError):t.receive()
        self.assertTrue(f.closed)
    def test_rate(self):
        t,f=self.setup_transport()
        p=dict(fromTimestamp=1,toTimestamp=2,type=1)
        for n in range(4):
            t.send("ProtoOAGetTickDataReq",p,now_ms=n)
            f.reply(2146,{});t.receive()
        with self.assertRaises(ValueError):t.send("ProtoOAGetTickDataReq",p,now_ms=4)
        t.send("ProtoOAGetTickDataReq",p,now_ms=1000)
    def test_invalid_history_and_timestamp(self):
        t,f=self.setup_transport()
        for p in (dict(fromTimestamp=1,toTimestamp=604800002,type=1),dict(fromTimestamp=1,toTimestamp=2,type=3)):
            with self.assertRaises(ValueError):t.send("ProtoOAGetTickDataReq",p,now_ms=1)
        with self.assertRaises(ValueError):t.send("ProtoOASubscribeSpotsReq",{},now_ms=1)
        self.assertEqual(f.sent,[])
    def test_disconnect(self):
        t,f=self.setup_transport()
        f.inbox.append({"payloadType":2148,"payload":{}})
        self.assertEqual(t.receive()["kind"],"ProtoOAClientDisconnectEvent")
        self.assertTrue(f.closed)
