"""Fictional normalized GC tape + MBP snapshot rehearsal, NOT vendor schema.

Sequence is a synthetic merged-stream counter, not a CME channel sequence.
No network, real contract admission, inferred aggressor, or trading.
CVD is relative to fixture start, not a verified exchange session.
"""
from barchart_quote_preflight import _time

CONTRACT = "TEST.GC.DATED"
MAX = 10**9

def _positive_int(v):
    return type(v) is int and 0 < v <= MAX

def _levels(rows, reverse):
    if not isinstance(rows, list) or not 2 <= len(rows) <= 10:
        raise ValueError("MULTILEVEL_BOOK_REQUIRED")
    for row in rows:
        if not isinstance(row, list) or len(row) != 2 or not all(_positive_int(v) for v in row):
            raise ValueError("INVALID_DEPTH_LEVEL")
    prices = [r[0] for r in rows]
    if prices != sorted(set(prices), reverse=reverse):
        raise ValueError("INVALID_DEPTH_ORDER")
    return rows

def review_gc_fixture(fixture, *, decision_utc):
    out = dict(signal="WAIT", executable=False, paperOrdersAllowed=False,
               liveDataValidated=False, licenseVerified=False,
               orderFlowQualified=False, exchangeContinuityVerified=False,
               sourceRequestsMade=0, syntheticShapePassed=False,
               syntheticMetrics=None, blockingReasons=[])
    def fail(reason):
        out["blockingReasons"].append(reason)
        return out
    decision = _time(decision_utc)
    if decision is None:
        return fail("INVALID_DECISION_CLOCK")
    if (not isinstance(fixture, dict)
        or set(fixture) != {"sourceDataMode","contract","events"}
        or fixture["sourceDataMode"] != "SYNTHETIC_TEST_ONLY"
        or fixture["contract"] != CONTRACT):
        return fail("OFFLINE_DATED_CONTRACT_FIXTURE_REQUIRED")
    events=fixture["events"]
    if not isinstance(events,list) or not 2 <= len(events) <= 10000:
        return fail("INVALID_EVENT_COUNT")
    common={"kind","contract","sequence","eventUTC","receivedUTC"}
    prev_event=prev_recv=last_book=None
    footprint={}
    cvd=buys=sells=trades=0
    trace=[]
    dom=None
    try:
        for i,e in enumerate(events,1):
            if not isinstance(e,dict) or e.get("contract") != CONTRACT:
                raise ValueError("CONTRACT_MISMATCH")
            kind=e.get("kind")
            if kind not in ("BOOK","TRADE"):
                raise ValueError("UNSUPPORTED_EVENT")
            extra={"bids","asks"} if kind=="BOOK" else {"aggressor","priceTicks","size"}
            if set(e) != common|extra:
                raise ValueError("INVALID_EVENT_SHAPE")
            if type(e["sequence"]) is not int or e["sequence"] != i:
                raise ValueError("SYNTHETIC_SEQUENCE_GAP_OR_DUPLICATE")
            t,r=_time(e["eventUTC"]),_time(e["receivedUTC"])
            if (t is None or r is None or not t <= r <= decision
                or (prev_event is not None and (t<prev_event or r<prev_recv))):
                raise ValueError("INVALID_EVENT_CHRONOLOGY")
            prev_event,prev_recv=t,r
            if kind=="BOOK":
                bids,asks=_levels(e["bids"],True),_levels(e["asks"],False)
                if bids[0][0]>=asks[0][0]:
                    raise ValueError("CROSSED_BOOK")
                last_book=t
                dom={"bidLevels":len(bids),"askLevels":len(asks),
                     "bidSize":sum(x[1] for x in bids),"askSize":sum(x[1] for x in asks)}
            else:
                if last_book is None or (t-last_book).total_seconds()>60:
                    raise ValueError("MISSING_OR_STALE_BOOK")
                side,p,q=e["aggressor"],e["priceTicks"],e["size"]
                if side not in ("BUY","SELL"):
                    raise ValueError("UNKNOWN_AGGRESSOR")
                if not _positive_int(p) or not _positive_int(q):
                    raise ValueError("INVALID_TRADE_PRICE_SIZE")
                level=footprint.setdefault(p,{"buy":0,"sell":0})
                level[side.lower()]+=q
                buys+=q if side=="BUY" else 0
                sells+=q if side=="SELL" else 0
                cvd=buys-sells
                trades+=1
                trace.append(cvd)
        if trades==0 or last_book is None:
            raise ValueError("TRADE_AND_DEPTH_REQUIRED")
        if (decision-last_book).total_seconds()>60 or (decision-prev_event).total_seconds()>120:
            raise ValueError("STALE_FINAL_CONTEXT")
    except ValueError as exc:
        return fail(str(exc))
    out["syntheticShapePassed"]=True
    out["syntheticMetrics"]={"tradeCount":trades,"buyVolume":buys,"sellVolume":sells,
        "delta":cvd,"fixtureRelativeCVD":trace,
        "footprint":[{"priceTicks":p,**v,"delta":v["buy"]-v["sell"]}
                     for p,v in sorted(footprint.items())],
        "lastSnapshotDOM":dom}
    out["blockingReasons"]=["SYNTHETIC_NOT_MARKET_EVIDENCE",
        "REAL_CONTRACT_AGGRESSOR_SEQUENCE_AND_DEPTH_SCHEMA_UNVERIFIED",
        "EXCHANGE_SESSION_AND_LICENSE_UNVERIFIED"]
    return out
