"""Bounded offline runtime integration. No default real socket or credential loader."""
from ctrader_connection_prep import Evidence
from ctrader_demo_transport import DemoTransport, supervisor_payload
from ctrader_stream_supervisor import Supervisor
from ctrader_offline_boundary import PERIODS, MAX_MS, integer, review_bars
from ctrader_research_handoff import review_handoff

def normalize(kind, payload):
    """Strictly normalize documented numeric/string enum and int64 representations."""
    def number(v):
        if isinstance(v,str) and v.isascii() and v.isdecimal() and len(v)<=16:
            v=int(v)
        return integer(v)
    p=dict(payload)
    for k in ("ctidTraderAccountId","symbolId","timestamp","bid","ask"):
        if k in p:p[k]=number(p[k])
    if kind=="ProtoOAGetAccountListByAccessTokenRes":
        if type(p.get("permissionScope")) is int and p["permissionScope"]==0:
            p["permissionScope"]="SCOPE_VIEW"
        p["ctidTraderAccount"]=[dict(x,ctidTraderAccountId=number(x["ctidTraderAccountId"])) for x in p.get("ctidTraderAccount",[])]
    if kind in ("ProtoOASymbolsListRes","ProtoOASymbolByIdRes"):
        p["symbol"]=[dict(x,symbolId=number(x["symbolId"])) for x in p.get("symbol",[])]
    if kind=="ProtoOAGetTrendbarsRes":
        def period(v):
            if isinstance(v,str) and v in PERIODS:return PERIODS[v][0]
            return number(v)
        p["period"]=period(p["period"])
        rows=[]
        for x in p.get("trendbar",[]):
            row=dict(x)
            for k in ("utcTimestampInMinutes","low","deltaHigh","deltaOpen","deltaClose","volume"):
                if k in row:row[k]=number(row[k])
            if "period" in row:row["period"]=period(row["period"])
            rows.append(row)
        p["trendbar"]=rows
    return p

class RuntimeRehearsal:
    """One tick of single-owner orchestration per call. Fixture socket mandatory.
    Never deployed or scheduled; no real token source or provider evidence.
    """
    def __init__(self, *, socket_factory, account, symbol, digits, fixture_token="fixture_token"):
        if not isinstance(fixture_token,str) or not fixture_token.startswith("fixture_"):
            raise ValueError("fixture token required")
        self._fixture_token=fixture_token
        self.t=DemoTransport(Evidence(True,True,True,True,True,True),factory=socket_factory)
        self.s=Supervisor(account=account,symbol=symbol,digits=digits)
        self.stopped=False;self.history={};self.pending_history=None
    def _send(self, commands, now):
        for command in commands:
            if command["type"]=="ProtoOAApplicationAuthReq":self.t.open()
            payload=supervisor_payload(command,account=self.s.account,symbol=self.s.symbol,
                client_id="fixture_client",client_secret="fixture_secret",access_token=self._fixture_token)
            self.t.send(command["type"],payload,now_ms=now)
    def _clear(self):
        self.t.close();self.history.clear();self.pending_history=None
    def step(self, *, now, utc_ms):
        if self.stopped:return
        try:
            integer(utc_ms,1,MAX_MS)
            if self.pending_history is not None and now-self.pending_history[4]>=20000:
                self._clear();self.s.disconnect(now=now);return
            cmds=self.s.tick(now=now)
            if self.s.phase in ("BACKOFF","BLOCKED"):self._clear()
            self._send(cmds,now)
            if self.t.ws is None:return
            event=self.t.receive(timeout=0)
            if event is None:return
            kind=event["kind"];p=normalize(kind,event["payload"])
            if kind=="ProtoOAGetTrendbarsRes":
                if self.s.phase!="STREAM" or self.pending_history is None:raise ValueError("unexpected history")
                tf,a,b,cutoff,_=self.pending_history
                decoded=review_bars(p,account=self.s.account,symbol=self.s.symbol,period=tf,digits=self.s.digits,as_of_ms=cutoff)
                if any(not a<=row["openTimeMs"]<=b for row in decoded["bars"]):raise ValueError("history outside window")
                self.history[tf]=(p,cutoff);self.pending_history=None
                self.s.last_rx=now
            else:
                cmds=self.s.receive(kind,p,generation=self.s.generation,now=now,utc_ms=utc_ms)
                if self.s.phase in ("BACKOFF","BLOCKED"):self._clear()
                else:self._send(cmds,now)
        except (ValueError,RuntimeError,PermissionError,TypeError,KeyError,AttributeError,OSError):
            self._clear()
            self.s.disconnect(now=now)
    def request_history(self, tf, *, start, end, now, utc_ms):
        if self.stopped or self.s.phase!="STREAM" or self.pending_history is not None:
            raise PermissionError("stream not ready")
        integer(utc_ms,1,MAX_MS);integer(start,1,utc_ms);integer(end,start,utc_ms)
        if end-start>28*86400000 or tf not in PERIODS:raise ValueError("invalid history request")
        self.history.pop(tf,None)
        self.t.send("ProtoOAGetTrendbarsReq",{"ctidTraderAccountId":self.s.account,
          "symbolId":self.s.symbol,"period":PERIODS[tf][0],"fromTimestamp":start,"toTimestamp":end},now_ms=now)
        self.pending_history=(tf,start,end,utc_ms,now)
    def review(self, calendar, *, utc_ms):
        if self.stopped or self.s.phase!="STREAM" or self.pending_history is not None:
            return {"status":"BLOCKED","signal":"WAIT","executable":False}
        if set(self.history)!=set(PERIODS) or any(cutoff>utc_ms for _,cutoff in self.history.values()):
            return {"status":"BLOCKED","signal":"WAIT","executable":False}
        return review_handoff({k:v[0] for k,v in self.history.items()},calendar,
          account=self.s.account,symbol=self.s.symbol,digits=self.s.digits,as_of_ms=utc_ms)
    def stop(self):
        self.stopped=True;self._clear();self.s._block()
    def status(self, *, utc_ms):
        return dict(self.s.status(utc_ms=utc_ms),stopped=self.stopped,historyFrames=sorted(self.history),
                    runtimeDeployed=False,realConnectionEnabled=False)
