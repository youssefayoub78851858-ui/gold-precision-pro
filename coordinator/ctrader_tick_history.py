"""Offline tick history rehearsal. No network, credentials, orders or live data claims."""
from ctrader_offline_boundary import integer, price, MAX_MS

WEEK=604800000
WIDTHS={"M15":900000,"H1":3600000,"H4":14400000}
MAX_ROWS=200000
MAX_CALLS=256

def decode_page(rows, start, end):
    """Newest first; first timestamp/price absolute, subsequent signed deltas.
    Signed delta convention must be confirmed on real broker samples before activation.
    Keep equal-timestamp ticks in provider order; never deduplicate by timestamp.
    """
    if not isinstance(rows,list) or len(rows)>MAX_ROWS: raise ValueError("invalid page")
    out=[]
    ts=raw=0
    for i,row in enumerate(rows):
        if not isinstance(row,dict): raise ValueError("invalid tick")
        if i==0:
            ts=integer(row.get("timestamp"),start,end)
            raw=integer(row.get("tick"),1)
        else:
            ts+=integer(row.get("timestamp"),-WEEK,0)
            raw+=integer(row.get("tick"),-(2**53-1),2**53-1)
        integer(ts,start,end);integer(raw,1)
        out.append((ts,raw))
    return list(reversed(out))

def collect_fixture(fetch, *, account, symbol, side, start, end, as_of):
    """Mock transport supplies correlated envelopes; actual response lacks symbol/side.
    Inclusive millisecond windows are a fixture convention, not verified server semantics.
    Truncated pages discarded; split ranges until complete or fail closed.
    """
    integer(account,1);integer(symbol,1)
    integer(as_of,1,MAX_MS);integer(start,1,as_of);integer(end,start,as_of)
    if side not in ("BID","ASK"): raise ValueError("side")
    if end-start+1>WEEK*4: raise ValueError("bounded rehearsal only")
    calls=0;out=[]
    def visit(a,b):
        nonlocal calls
        calls+=1
        if calls>MAX_CALLS: raise ValueError("request budget")
        req=dict(ctidTraderAccountId=account,symbolId=symbol,type=side,fromTimestamp=a,toTimestamp=b)
        envelope=fetch(req.copy())
        if not isinstance(envelope,dict) or envelope.get("request")!=req:
            raise ValueError("request correlation")
        res=envelope.get("response")
        if not isinstance(res,dict) or res.get("ctidTraderAccountId")!=account or type(res.get("hasMore")) is not bool:
            raise ValueError("invalid response")
        if res["hasMore"]:
            if a==b: raise ValueError("truncated millisecond")
            mid=(a+b)//2
            visit(a,mid);visit(mid+1,b)
        else:
            out.extend(decode_page(res.get("tickData"),a,b))
            if len(out)>MAX_ROWS: raise ValueError("archive budget")
    a=start
    while a<=end:
        b=min(end,a+WEEK-1)
        visit(a,b);a=b+1
    return {"ticks":out,"side":side,"start":start,"end":end,"fixtureRequests":calls,
            "providerRequestsMade":0,"signal":"WAIT","executable":False,"liveEnabled":False}

def side_bars(archive, *, digits, as_of):
    """Independent quote-update OHLC, not synchronized midpoint or executable fills.
    Emit only fully covered closed UTC buckets with observed ticks. No gap filling.
    """
    integer(digits,0,5);integer(as_of,1,MAX_MS)
    start=integer(archive["start"],1,as_of);end=integer(archive["end"],start,as_of)
    if archive.get("side") not in ("BID","ASK"):raise ValueError("side")
    ticks=archive["ticks"]
    if not isinstance(ticks,list) or len(ticks)>MAX_ROWS:raise ValueError("ticks")
    last=start
    for ts,raw in ticks:
        integer(ts,last,end);integer(raw,1);last=ts
    result={}
    for tf,w in WIDTHS.items():
        groups={}
        for ts,raw in ticks:
            bucket=ts//w*w
            if bucket<start or bucket+w-1>end or bucket+w>as_of:continue
            p=price(raw,digits)
            if bucket not in groups:groups[bucket]=dict(openTimeMs=bucket,open=p,high=p,low=p,close=p,quoteUpdates=1)
            else:
                row=groups[bucket];row["high"]=max(row["high"],p);row["low"]=min(row["low"],p);row["close"]=p;row["quoteUpdates"]+=1
        result[tf]=list(groups.values())
    return {"frames":result,"side":archive["side"],"basis":"FIXTURE_QUOTE_UPDATES_ONLY",
            "sessionVerified":False,"researchEligible":False,"signal":"WAIT","executable":False}
