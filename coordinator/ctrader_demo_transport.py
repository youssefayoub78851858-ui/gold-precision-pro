"""Disabled-by-default cTrader demo JSON WebSocket transport.
No auto-start. No order messages. All tests inject a fake socket.
"""
import json
import ssl
import uuid
from collections import deque
from ctrader_connection_prep import Evidence
from ctrader_offline_boundary import integer, MAX_MS

URL="wss://demo.ctraderapi.com:5036"
REQUESTS={"ProtoOAApplicationAuthReq":(2100,2101),"ProtoOAGetAccountListByAccessTokenReq":(2149,2150),
          "ProtoOAAccountAuthReq":(2102,2103),"ProtoOASymbolsListReq":(2114,2115),
          "ProtoOASymbolByIdReq":(2116,2117),"ProtoOASubscribeSpotsReq":(2127,2128),
          "ProtoOAGetTrendbarsReq":(2137,2138),"ProtoOAGetTickDataReq":(2145,2146),
          "ProtoHeartbeatEvent":(51,None)}
EVENTS={51:"ProtoHeartbeatEvent",2131:"ProtoOASpotEvent",2120:"ProtoOASymbolChangedEvent",
        2147:"ProtoOAAccountsTokenInvalidatedEvent",2148:"ProtoOAClientDisconnectEvent",
        2164:"ProtoOAAccountDisconnectEvent",2142:"ProtoOAErrorRes",50:"ProtoErrorRes"}
HIST={2137,2145}
MAX_BYTES=16*1024*1024

def _connect():
    from websockets.sync.client import connect
    return connect(URL,ssl=ssl.create_default_context(),open_timeout=8,close_timeout=2,
                   max_size=MAX_BYTES,proxy=None,ping_interval=None)

class DemoTransport:
    """Single-thread owner. An external runtime must own session/auth and scheduling.
    Responses correlated with one outstanding request; unknown/late frames close socket.
    """
    def __init__(self, evidence=Evidence(), *, factory=_connect):
        self.evidence=evidence;self.factory=factory;self.ws=None;self.pending=None
        self.history=deque();self.other=deque();self.clock=-1
    def open(self):
        if not self.evidence.ready():raise PermissionError("activation blocked")
        if self.ws is not None:raise ValueError("already connected")
        self.ws=self.factory()
        self.pending=None
    def close(self):
        ws,self.ws=self.ws,None;self.pending=None
        if ws is not None:
            try:ws.close()
            except Exception:pass
    def send(self,kind,payload,*,now_ms):
        if self.ws is None:raise PermissionError("not connected")
        if kind not in REQUESTS or not isinstance(payload,dict):raise ValueError("request prohibited")
        pid,expected=REQUESTS[kind]
        if "payloadType" in payload:raise ValueError("nested payload type prohibited")
        if expected is not None and self.pending is not None:raise ValueError("request outstanding")
        integer(now_ms,0)
        if now_ms<self.clock:raise ValueError("clock regression")
        self.clock=now_ms
        bucket,limit=(self.history,4) if pid in HIST else (self.other,40)
        while bucket and now_ms-bucket[0]>=1000:bucket.popleft()
        if len(bucket)>=limit:raise ValueError("rate limited")
        if pid==2145:
            a=integer(payload.get("fromTimestamp"),0,MAX_MS);b=integer(payload.get("toTimestamp"),a,MAX_MS)
            if b-a>604800000 or payload.get("type") not in (1,2):raise ValueError("tick window or side")
        if pid==2127 and payload.get("subscribeToSpotTimestamp") is not True:raise ValueError("quote timestamp required")
        if pid==51 and payload:raise ValueError("heartbeat payload")
        mid=uuid.uuid4().hex
        raw=json.dumps({"clientMsgId":mid,"payloadType":pid,"payload":payload},allow_nan=False,separators=(",",":"))
        if len(raw.encode())>65536:raise ValueError("request too large")
        bucket.append(now_ms)
        try:self.ws.send(raw)
        except Exception:
            self.close();raise RuntimeError("send failed") from None
        if expected is not None:self.pending=(mid,expected,kind)
        return mid
    def receive(self,timeout=1):
        if self.ws is None:raise PermissionError("not connected")
        try:raw=self.ws.recv(timeout=timeout)
        except TimeoutError:return None
        except Exception:
            self.close();raise RuntimeError("receive failed") from None
        try:
            if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:raise ValueError()
            obj=json.loads(raw)
            pid=obj.get("payloadType");payload=obj.get("payload",{})
            if type(pid) is not int or not isinstance(payload,dict):raise ValueError()
            if "payloadType" in payload and payload["payloadType"]!=pid:raise ValueError()
            if pid in EVENTS:
                if pid in (50,2142,2147,2148,2164,2120):self.close()
                return {"kind":EVENTS[pid],"payload":payload,"requestKind":None}
            if self.pending is None or (obj.get("clientMsgId"),pid)!=self.pending[:2]:raise ValueError()
            kind=self.pending[2];self.pending=None
            return {"kind":kind[:-3]+"Res","payload":payload,"requestKind":kind}
        except Exception:
            self.close();raise RuntimeError("unverified response; connection closed") from None

def supervisor_payload(command,*,account,symbol,client_id,client_secret,access_token):
    """Convert symbolic supervisor command to actual wire fields, demo only."""
    if command.get("environment")!="DEMO" or command.get("offline") is not True:raise ValueError("unverified command")
    kind=command["type"]
    integer(account,1);integer(symbol,1)
    if kind=="ProtoOAApplicationAuthReq":return {"clientId":client_id,"clientSecret":client_secret}
    if kind=="ProtoOAGetAccountListByAccessTokenReq":return {"accessToken":access_token}
    if kind=="ProtoOAAccountAuthReq":return {"ctidTraderAccountId":account,"accessToken":access_token}
    if kind=="ProtoOASymbolsListReq":return {"ctidTraderAccountId":account,"includeArchivedSymbols":False}
    if kind=="ProtoOASymbolByIdReq":return {"ctidTraderAccountId":account,"symbolId":[symbol]}
    if kind=="ProtoOASubscribeSpotsReq":return {"ctidTraderAccountId":account,"symbolId":[symbol],"subscribeToSpotTimestamp":True}
    if kind=="ProtoHeartbeatEvent":return {}
    raise ValueError("unknown supervisor command")
