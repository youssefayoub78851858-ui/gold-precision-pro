"""Offline demo-session supervisor; symbolic commands only, no sockets or secrets."""
from ctrader_offline_boundary import QuoteReview, integer

ALLOWED = frozenset(("ProtoOAApplicationAuthReq","ProtoOAGetAccountListByAccessTokenReq",
    "ProtoOAAccountAuthReq","ProtoOASymbolsListReq","ProtoOASymbolByIdReq",
    "ProtoOASubscribeSpotsReq","ProtoHeartbeatEvent"))
FLOW = {
    "APP": ("ProtoOAApplicationAuthRes","ProtoOAGetAccountListByAccessTokenReq","ACCOUNTS"),
    "ACCOUNTS": ("ProtoOAGetAccountListByAccessTokenRes","ProtoOAAccountAuthReq","ACCOUNT"),
    "ACCOUNT": ("ProtoOAAccountAuthRes","ProtoOASymbolsListReq","SYMBOLS"),
    "SYMBOLS": ("ProtoOASymbolsListRes","ProtoOASymbolByIdReq","DETAIL"),
    "DETAIL": ("ProtoOASymbolByIdRes","ProtoOASubscribeSpotsReq","SUBSCRIBE"),
    "SUBSCRIBE": ("ProtoOASubscribeSpotsRes",None,"STREAM"),
}
class Supervisor:
    def __init__(self, *, account, symbol, digits, expected_name="XAUUSD"):
        self.account=integer(account,1)
        self.symbol=integer(symbol,1)
        self.digits=integer(digits,0,5)
        if not isinstance(expected_name,str) or not expected_name: raise ValueError("symbol name required")
        self.name=expected_name
        self.quote=QuoteReview(account=account,symbol=symbol,digits=digits)
        self.phase="IDLE";self.generation=0;self.failures=0
        self.retry_at=0;self.last_clock=-1;self.last_rx=0;self.last_hb=0;self.phase_at=0
    def _clock(self, now):
        integer(now,1)
        if now<self.last_clock: raise ValueError("monotonic clock regression")
        self.last_clock=now
    def _command(self, kind):
        if kind not in ALLOWED: raise ValueError("request prohibited")
        return {"type":kind,"generation":self.generation,"environment":"DEMO","offline":True}
    def start(self, *, now):
        self._clock(now)
        if self.phase not in ("IDLE","BACKOFF") or now<self.retry_at: return []
        self.generation+=1
        self.phase="APP";self.phase_at=now;self.last_rx=now;self.last_hb=now
        self.quote.reset()
        return [self._command("ProtoOAApplicationAuthReq")]
    def disconnect(self, *, now):
        self._clock(now)
        if self.phase in ("IDLE","BACKOFF","BLOCKED"):return
        self.phase="BACKOFF";self.quote.reset()
        self.failures=min(self.failures+1,7)
        self.retry_at=now+min(300000,5000*2**(self.failures-1))
    def _block(self):
        self.phase="BLOCKED";self.quote.reset()
        return []
    def receive(self, kind, payload, *, generation, now, utc_ms=None):
        self._clock(now)
        if generation!=self.generation or self.phase in ("IDLE","BACKOFF","BLOCKED"):return []
        if not isinstance(payload,dict):return self._block()
        if kind in ("ProtoOAAccountDisconnectEvent","ProtoOAClientDisconnectEvent"):
            self.disconnect(now=now);return []
        if kind in ("ProtoOAErrorRes","ProtoErrorRes","ProtoOAAccountsTokenInvalidatedEvent","ProtoOASymbolChangedEvent"):
            return self._block()
        if kind=="ProtoHeartbeatEvent":
            self.last_rx=now;return []
        if self.phase=="STREAM" and kind=="ProtoOASpotEvent":
            try:
                self.quote.ingest(payload,now_ms=utc_ms)
            except (ValueError,TypeError,AttributeError):
                self.quote.reset();return []
            self.last_rx=now
            if self.quote.snapshot(utc_ms)["quoteValid"]: self.failures=0
            return []
        expected, command, next_phase=FLOW.get(self.phase,(None,None,None))
        if kind!=expected:return self._block()
        try:
            if self.phase=="ACCOUNTS":
                # normalized protobuf enum, exact demo account, no live or trading scope
                rows=payload.get("ctidTraderAccount",[])
                if payload.get("permissionScope")!="SCOPE_VIEW" or len([x for x in rows if x.get("ctidTraderAccountId")==self.account and x.get("isLive") is False])!=1:
                    return self._block()
            if self.phase in ("ACCOUNT","SYMBOLS","DETAIL","SUBSCRIBE"):
                if integer(payload.get("ctidTraderAccountId"),1)!=self.account:return self._block()
            if self.phase=="SYMBOLS":
                matches=[x for x in payload.get("symbol",[]) if x.get("symbolName")==self.name]
                if len(matches)!=1 or matches[0].get("symbolId")!=self.symbol or matches[0].get("enabled") is not True:return self._block()
            if self.phase=="DETAIL":
                matches=[x for x in payload.get("symbol",[]) if x.get("symbolId")==self.symbol]
                if len(matches)!=1 or matches[0].get("digits")!=self.digits:return self._block()
        except (ValueError,TypeError,AttributeError):return self._block()
        self.phase=next_phase;self.phase_at=now;self.last_rx=now
        return [self._command(command)] if command else []
    def tick(self, *, now):
        self._clock(now)
        if self.phase in ("IDLE","BACKOFF"): return self.start(now=now)
        if self.phase=="BLOCKED":return []
        if now-self.last_rx>=30000 or (self.phase!="STREAM" and now-self.phase_at>=20000):
            self.disconnect(now=now);return []
        if now-self.last_hb>=10000:
            self.last_hb=now
            return [self._command("ProtoHeartbeatEvent")]
        return []
    def status(self, *, utc_ms):
        q=self.quote.snapshot(utc_ms) if self.phase=="STREAM" else {"quoteValid":False}
        return {"phase":self.phase,"generation":self.generation,"retryAtMs":self.retry_at,
                "syntheticQuoteValid":q["quoteValid"],"signal":"WAIT","executable":False,
                "liveEnabled":False,"providerRequestsMade":0}
