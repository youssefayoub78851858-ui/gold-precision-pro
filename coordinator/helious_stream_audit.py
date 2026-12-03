"""Bounded Helious streaming audit. No quote storage, orders, or market admission."""
import datetime as dt
import json
import math
import os
import time

SYMBOLS=("GOLD","DXY","US02Y","US10Y")
ALIASES={"US2Y":"US02Y"}
URL="wss://api.helious.io/v1/stream"

def positive(v):
    return type(v) in (int,float) and math.isfinite(v) and v>0

def fresh(value, now):
    try:
        t=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
        return t.tzinfo is not None and 0 <= (now-t).total_seconds() <= 120
    except (ValueError, TypeError, AttributeError, OverflowError):
        return False

def report():
    return {"status":"BLOCKED","liveLaneConfirmed":False,
            "receivedPriceFrames":0,"feedMessages":0,"calendarMessages":0,
            "symbols":{s:{"observed":0,"freshPrice":0,"freshBidAsk":0,"distinctFreshTimes":0} for s in SYMBOLS},
            "signal":"WAIT","paperOrdersAllowed":False,"executable":False,
            "upstreamIdentityVerified":False,"historicalCandlesVerified":False}

class Audit:
    def __init__(self):
        self.result=report()
        self.times={s:set() for s in SYMBOLS}
    def consume(self,msg,now):
        r=self.result
        if not isinstance(msg,dict):
            return
        kind=msg.get("type")
        if not r["liveLaneConfirmed"]:
            if kind=="hello" and msg.get("mode")=="live":
                r["liveLaneConfirmed"]=True
            return
        if msg.get("delayed_to") is not None or msg.get("mode")=="delayed":
            r["liveLaneConfirmed"]=False
            r["status"]="DELAYED_LANE_BLOCKED"
            return
        if kind=="feed":
            r["feedMessages"]+=1
        if kind=="calendar":
            r["calendarMessages"]+=1
        if kind!="prices":
            return
        r["receivedPriceFrames"]+=1
        quotes=msg.get("quotes")
        if not isinstance(quotes,dict):
            return
        for name,row in quotes.items():
            s=ALIASES.get(name,name)
            if s not in SYMBOLS or not isinstance(row,dict):
                continue
            counts=r["symbols"][s]
            counts["observed"]+=1
            stamp=row.get("asof")
            if row.get("delayed_to") is not None or not fresh(stamp,now):
                continue
            if positive(row.get("price")):
                counts["freshPrice"]+=1
                self.times[s].add(stamp)
            b,a=row.get("bid"),row.get("ask")
            if positive(b) and positive(a) and b<=a:
                counts["freshBidAsk"]+=1
                self.times[s].add(stamp)
            counts["distinctFreshTimes"]=len(self.times[s])
    def finish(self):
        r=self.result
        if r["liveLaneConfirmed"]:
            r["status"]="LIVE_LANE_OBSERVED_ONLY"
        return r

def run(key,*,authorized=False,connect=None,duration=45,observer=None):
    a=Audit()
    if authorized is not True or not isinstance(key,str) or len(key)!=36 or not key.startswith("hel_") or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        return a.result
    if connect is None:
        from websockets.sync.client import connect
    try:
        with connect(URL,additional_headers={"Authorization":"Bearer "+key},proxy=None,open_timeout=10,close_timeout=2,max_size=1048576) as ws:
            first=json.loads(ws.recv(timeout=10))
            received=dt.datetime.now(dt.timezone.utc)
            a.consume(first,received)
            if observer is not None:
                observer(first,received)
            if not a.result["liveLaneConfirmed"]:
                a.result["status"]="LIVE_HELLO_NOT_CONFIRMED"
                return a.result
            end=time.monotonic()+min(45,max(1,duration))
            count=0
            while time.monotonic()<end and count<1000:
                try:
                    raw=ws.recv(timeout=min(5,max(.01,end-time.monotonic())))
                except TimeoutError:
                    continue
                count+=1
                try:
                    obj=json.loads(raw)
                except (ValueError,TypeError):
                    continue
                received=dt.datetime.now(dt.timezone.utc)
                a.consume(obj,received)
                if observer is not None:
                    observer(obj,received)
                if not a.result["liveLaneConfirmed"]:
                    break
    except Exception:
        a.result["status"]="TRANSPORT_OR_PROTOCOL_INCOMPLETE"
        return a.result
    return a.finish()

if __name__=="__main__":
    import sys
    try:
        r=run(os.environ.pop("HELIOUS_API_KEY",None),authorized="--one-stream" in sys.argv)
    except Exception:
        r=report()
        r["status"]="RUNTIME_UNAVAILABLE"
    print(json.dumps(r,sort_keys=True))
    sys.exit(0 if r["status"]=="LIVE_LANE_OBSERVED_ONLY" else 1)
