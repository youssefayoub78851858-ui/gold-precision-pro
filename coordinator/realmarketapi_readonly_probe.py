"""Explicit one-shot RealMarketAPI XAUUSD M1 diagnostic.

Research only. No live admission, no candles committed, no trading, no retries.
The vendor requires apiKey in the HTTPS query; never log URL or exceptions.
"""
import argparse
import datetime as dt
import json
import math
import os
import urllib.parse
import urllib.request
import urllib.error

BASE="https://api.realmarketapi.com/api/v1/price"
FIELDS={"symbolCode","openPrice","closePrice","highPrice","lowPrice","volume","openTime","bid","ask"}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def base_result():
    return dict(status="BLOCKED",signal="WAIT",executable=False,
                researchEligible=False,paperOrdersAllowed=False,
                realQuoteTimestampVerified=False,closedCandleVerified=False,
                priceBasisVerified=False,upstreamRightsVerified=False,
                sourceRequestsMade=0,rawPricesStored=False)

def inspect(payload, received):
    out=base_result()
    try:
        if not isinstance(payload,dict) or not FIELDS.issubset(payload) or payload["symbolCode"]!="XAUUSD":
            raise ValueError()
        vals=[payload[k] for k in FIELDS-{"symbolCode","openTime"}]
        if any(type(v) not in (float,int) or not math.isfinite(v) for v in vals):
            raise ValueError()
        o,c,h,l,b,a,v=(payload[k] for k in ("openPrice","closePrice","highPrice","lowPrice","bid","ask","volume"))
        if not 0<l<=min(o,c)<=max(o,c)<=h or not 0<b<=a or v<0:
            raise ValueError()
        stamp=dt.datetime.fromisoformat(payload["openTime"].replace("Z","+00:00"))
        if stamp.utcoffset()!=dt.timedelta(0) or stamp.second or stamp.microsecond or received.utcoffset()!=dt.timedelta(0):
            raise ValueError()
        age=(received-stamp).total_seconds()
        if not 0<=age<=180:
            return dict(out,reason="CANDLE_TIME_OUTSIDE_DIAGNOSTIC_WINDOW")
        return dict(out,status="RESPONSE_SHAPE_OK_RESEARCH_ONLY",candleAgeSeconds=round(age,2),
                    spreadUsdPerOunce=round(a-b,8),withinOpenMinute=age<60,
                    reason="BBO_EVENT_CLOCK_AND_CANDLE_FINALITY_UNVERIFIED")
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return dict(out,reason="INVALID_RESPONSE")

def probe(*, authorized=False, key=None, opener=None, clock=None):
    out=base_result()
    if authorized is not True:
        return dict(out,reason="EXPLICIT_AUTHORIZATION_REQUIRED")
    if not isinstance(key,str) or not key.strip() or len(key)>512 or any(c.isspace() for c in key):
        return dict(out,reason="PRIVATE_KEY_REQUIRED")
    # No automatic proxy environment credentials, redirects, retry, or URL output.
    out["sourceRequestsMade"]=1
    try:
        op=opener if opener is not None else urllib.request.build_opener(
            urllib.request.ProxyHandler({}),NoRedirect())
        url=BASE+"?"+urllib.parse.urlencode(dict(apiKey=key,symbolCode="XAUUSD",timeFrame="M1"))
        with op.open(urllib.request.Request(url,headers={"Accept":"application/json"}),timeout=12) as response:
            raw=response.read(16385)
            if response.status!=200 or len(raw)>16384:
                return dict(out,reason="HTTP_OR_SIZE_REJECTED")
        received=(clock or (lambda:dt.datetime.now(dt.timezone.utc)))()
        return dict(inspect(json.loads(raw),received),sourceRequestsMade=1)
    except urllib.error.HTTPError as exc:
        return dict(out,reason="HTTP_REJECTED",httpStatus=exc.code)
    except Exception:
        return dict(out,reason="TRANSPORT_OR_JSON_REJECTED")

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--one-request",action="store_true")
    args=parser.parse_args()
    print(json.dumps(probe(authorized=args.one_request,key=os.environ.get("REALMARKETAPI_KEY")),sort_keys=True))
