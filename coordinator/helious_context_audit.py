"""Single documented Helious context GET, diagnostic booleans only."""
import datetime as dt
import json
import math
import os
import urllib.request
import urllib.error

URL="https://api.helious.io/v1/context"
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def positive(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0

def inspect(obj,now):
    r={"status":"SCHEMA_OR_ENTITLEMENT_UNVERIFIED","paidLiveMeta":False,
       "goldRowFound":False,"goldSpotLabel":False,"goldFutureLabel":False,
       "goldPricePresent":False,"goldBidAskPresent":False,
       "goldBidAskWithFreshRowClock":False,"signal":"WAIT",
       "paperOrdersAllowed":False,"executable":False}
    if not isinstance(obj,dict):
        return r
    meta=obj.get("meta")
    if not isinstance(meta,dict) or meta.get("tier") not in ("pro","ultimate") or type(meta.get("delay_sec")) is not int or meta["delay_sec"]!=0:
        return r
    r["paidLiveMeta"]=True
    data=obj.get("data")
    cross=data.get("cross_asset") if isinstance(data,dict) else None
    rows=cross.get("commodities") if isinstance(cross,dict) else None
    candidates=[]
    if isinstance(rows,list):
        candidates=[x for x in rows if isinstance(x,dict) and any(isinstance(x.get(k),str) and x[k].upper() in ("GOLD","XAUUSD","XAU/USD") for k in ("name","label","symbol","key"))]
    elif isinstance(rows,dict):
        candidates=[v for k,v in rows.items() if k.upper() in ("GOLD","XAUUSD","XAU/USD") and isinstance(v,dict)]
    if len(candidates)!=1:
        r["status"]="LIVE_META_GOLD_ROW_UNRESOLVED"
        return r
    x=candidates[0]
    r.update(goldRowFound=True,goldSpotLabel=x.get("instrument")=="spot",
             goldFutureLabel=x.get("instrument")=="future",
             goldPricePresent=positive(x.get("last")) or positive(x.get("price")))
    b,a=x.get("bid"),x.get("ask")
    r["goldBidAskPresent"]=positive(b) and positive(a) and b<=a
    try:
        stamp=dt.datetime.fromisoformat(x["asof"].replace("Z","+00:00"))
        age=(now-stamp).total_seconds()
        r["goldBidAskWithFreshRowClock"]=r["goldBidAskPresent"] and stamp.tzinfo is not None and 0<=age<=120 and x.get("delayed_to") is None
    except (KeyError,TypeError,AttributeError,ValueError,OverflowError):
        pass
    r["status"]="LIVE_CONTEXT_ROW_OBSERVED_ONLY"
    return r

def run(key,*,authorized=False,opener=None):
    out={"status":"BLOCKED","requestAttempts":0,"signal":"WAIT","paperOrdersAllowed":False,"executable":False}
    if authorized is not True or not isinstance(key,str) or len(key)!=36 or not key.startswith("hel_") or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        return out
    out["requestAttempts"]=1
    try:
        op=opener if opener is not None else urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        req=urllib.request.Request(URL,headers={"Authorization":"Bearer "+key,"Accept":"application/json"})
        with op.open(req,timeout=15) as response:
            raw=response.read(1048577)
            charge=response.headers.get("X-Credits-Charged")
            if response.status!=200 or len(raw)>1048576:
                return out
        out.update(inspect(json.loads(raw),dt.datetime.now(dt.timezone.utc)))
        out["creditsChargedReported"]=int(charge) if charge in ("0","1","5") else None
        return out
    except urllib.error.HTTPError as exc:
        out["status"]="HTTP_REJECTED"
        out["httpStatus"]=exc.code
        return out
    except Exception:
        out["status"]="TRANSPORT_OR_SCHEMA_REJECTED"
        return out

if __name__=="__main__":
    import sys
    r=run(os.environ.pop("HELIOUS_API_KEY",None),authorized="--one-context" in sys.argv)
    print(json.dumps(r,sort_keys=True))
    sys.exit(0 if r["status"]=="LIVE_CONTEXT_ROW_OBSERVED_ONLY" else 1)
