"""Owner-operated bounded read-only demo audit. Disabled unless explicitly armed.
No signals, no trade methods, no raw prices or account identifiers in result.
No automatic renewal, persistent token access, or public callback in this audit.
"""
import os
import json
import time
from dataclasses import dataclass, field
from ctrader_demo_transport import DemoTransport, supervisor_payload
from ctrader_stream_supervisor import Supervisor
from ctrader_runtime_rehearsal import normalize
from ctrader_offline_boundary import integer, MAX_MS, PERIODS, review_bars

@dataclass(frozen=True)
class AuditGate:
    enabled: bool=False
    approval_reference: str=""
    data_rights_reference: str=""
    owner_authorization_reference: str=""
    def ready(self):
        return self.enabled is True and all(isinstance(x,str) and 3<=len(x.strip())<=512 for x in (
            self.approval_reference,self.data_rights_reference,self.owner_authorization_reference))

@dataclass(frozen=True)
class Credentials:
    client_id: str=field(repr=False)
    client_secret: str=field(repr=False)
    access_token: str=field(repr=False)
    def __post_init__(self):
        for v in (self.client_id,self.client_secret,self.access_token):
            if not isinstance(v,str) or not 1<=len(v)<=8192 or any(c.isspace() for c in v):
                raise ValueError("invalid credentials")

def blocked(reason):
    return {"status":"WAIT","reason":reason,"signal":"WAIT","executable":False,
            "researchEligible":False,"realTradingEnabled":False}

def audit(gate, credentials, *, account, symbol, digits, name="XAUUSD", seconds=90,
          transport_factory=DemoTransport, monotonic=time.monotonic, wall=time.time):
    """Explicit one-shot audit, not a trading service. No reconnect on failure.
    Account must be the API id (not UI login). Exact symbol and digits must be verified.
    Output counts only; do not treat them as a data license or signal validation.
    """
    if not gate.ready():return blocked("APPROVAL_RIGHTS_OR_OWNER_ARMING_MISSING")
    if not isinstance(credentials,Credentials):return blocked("CREDENTIALS_MISSING")
    integer(seconds,15,120)
    s=Supervisor(account=account,symbol=symbol,digits=digits,expected_name=name)
    t=transport_factory(gate)
    start=monotonic();end=start+seconds
    counts={};quotes=0;requests=0;pending=None;last_request=None
    def ms():return max(1,int(monotonic()*1000))
    def utc():return integer(int(wall()*1000),1,MAX_MS)
    def send_commands(cmds):
        nonlocal requests
        for c in cmds:
            if c["type"]=="ProtoOAApplicationAuthReq":t.open()
            t.send(c["type"],supervisor_payload(c,account=account,symbol=symbol,
                client_id=credentials.client_id,client_secret=credentials.client_secret,
                access_token=credentials.access_token),now_ms=ms())
            requests+=1
    try:
        send_commands(s.start(now=ms()))
        while monotonic()<end:
            send_commands(s.tick(now=ms()))
            if s.phase in ("BLOCKED","BACKOFF") or t.ws is None:
                return dict(blocked("SESSION_REJECTED_OR_DISCONNECTED"),requestsSent=requests)
            if pending and monotonic()-last_request>=20:
                return dict(blocked("HISTORY_TIMEOUT"),requestsSent=requests)
            if s.phase=="STREAM" and not pending and len(counts)<3 and (last_request is None or monotonic()-last_request>=0.3):
                tf=next(x for x in PERIODS if x not in counts)
                cutoff=utc();width=PERIODS[tf][1]*60000
                # 64 time buckets; gaps/weekends may reduce the count, intentionally.
                stop=cutoff//width*width-1;begin=stop+1-64*width
                t.send("ProtoOAGetTrendbarsReq",dict(ctidTraderAccountId=account,symbolId=symbol,
                    period=PERIODS[tf][0],fromTimestamp=begin,toTimestamp=stop),now_ms=ms())
                pending=(tf,begin,stop,cutoff);last_request=monotonic();requests+=1
            event=t.receive(timeout=0.25)
            if event is None:continue
            kind=event["kind"];p=normalize(kind,event["payload"])
            if kind=="ProtoOAGetTrendbarsRes":
                if not pending or s.phase!="STREAM":raise ValueError("unexpected history")
                tf,a,b,cutoff=pending
                result=review_bars(p,account=account,symbol=symbol,period=tf,digits=digits,as_of_ms=cutoff)
                if any(not a<=x["openTimeMs"]<=b for x in result["bars"]):raise ValueError("out of range")
                counts[tf]=len(result["bars"]);pending=None;s.last_rx=ms()
            else:
                send_commands(s.receive(kind,p,generation=s.generation,now=ms(),utc_ms=utc()))
                if kind=="ProtoOASpotEvent" and s.phase=="STREAM" and s.quote.snapshot(utc())["quoteValid"]:
                    quotes+=1
            if s.phase=="STREAM" and len(counts)==3 and quotes>=3:
                return dict(blocked("INDEPENDENT_SESSION_BASIS_AND_HISTORY_AUDIT_REQUIRED"),
                    status="DEMO_OBSERVATIONS_RECEIVED",closedCounts=counts,validQuoteObservations=quotes,requestsSent=requests)
        return dict(blocked("BOUNDED_AUDIT_INCOMPLETE"),closedCounts=counts,validQuoteObservations=quotes,requestsSent=requests)
    except Exception:
        return dict(blocked("AUDIT_FAILED_CLOSED"),requestsSent=requests)
    finally:
        t.close()

def main():
    gate=AuditGate(os.environ.get("CTRADER_AUDIT_ENABLED")=="1",
        os.environ.get("CTRADER_APPROVAL_REFERENCE",""),os.environ.get("CTRADER_RIGHTS_REFERENCE",""),
        os.environ.get("CTRADER_OWNER_AUTH_REFERENCE",""))
    if not gate.ready():
        print(json.dumps(blocked("APPROVAL_RIGHTS_OR_OWNER_ARMING_MISSING")));return
    try:
        cred=Credentials(os.environ["CTRADER_CLIENT_ID"],os.environ["CTRADER_CLIENT_SECRET"],
                         os.environ["CTRADER_ACCESS_TOKEN"])
        out=audit(gate,cred,account=int(os.environ["CTRADER_DEMO_ACCOUNT_ID"]),
                  symbol=int(os.environ["CTRADER_SYMBOL_ID"]),digits=int(os.environ["CTRADER_SYMBOL_DIGITS"]),
                  name=os.environ.get("CTRADER_SYMBOL_NAME","XAUUSD"))
    except Exception:
        out=blocked("PRIVATE_CONFIGURATION_INVALID")
    print(json.dumps(out,sort_keys=True))

if __name__=="__main__":main()
