"""Process-local Helious observation buffer and existing engine admission boundary.

Only candidate board observations, never licensed engine evidence. No storage,
price export, or implied continuous uptime. Intraday yield board values are
not the frozen r2 daily DGS2/DGS10 inputs. No OHLC from sampled board prices.
"""
import datetime as dt
import json
import os
from helious_stream_audit import SYMBOLS, ALIASES, positive, run
from xauusd_feed_gate import SourcePolicy, parse_utc
from xauusd_research_pipeline import run_research_pipeline

class ContextBuffer:
    def __init__(self):
        self.live=False
        self.locked=False
        self.last_receipt=None
        self.rows={}
        self.frames=0
        self.last_review=None

    def invalidate(self):
        self.live=False
        self.locked=True
        self.rows.clear()

    def receive(self,msg,received):
        if self.locked:
            return
        try:
            received=parse_utc(received.isoformat())
        except (TypeError,ValueError,AttributeError):
            self.invalidate();return
        if self.last_receipt is not None and received<self.last_receipt:
            self.invalidate();return
        self.last_receipt=received
        if not isinstance(msg,dict):
            self.invalidate();return
        if msg.get("delayed_to") is not None or msg.get("mode")=="delayed":
            self.invalidate();return
        kind=msg.get("type")
        if kind=="hello":
            if self.live or msg.get("mode")!="live":
                self.invalidate();return
            self.live=True
            return
        if not self.live:
            self.invalidate();return
        if kind!="prices":
            return
        quotes=msg.get("quotes")
        if not isinstance(quotes,dict):
            self.invalidate();return
        # Apply complete price-board message atomically. No duplicate aliases.
        staged=dict(self.rows)
        seen=set()
        for label,row in quotes.items():
            symbol=ALIASES.get(label,label)
            if symbol not in SYMBOLS:
                continue
            if symbol in seen or not isinstance(row,dict) or row.get("delayed_to") is not None:
                self.invalidate();return
            seen.add(symbol)
            try:
                observed=parse_utc(row.get("asof"))
                value=row.get("price")
                if not positive(value) or not 0<=(received-observed).total_seconds()<=120:
                    raise ValueError()
                old=staged.get(symbol,())
                if old and observed<old[-1][0]:
                    raise ValueError()
                if old and observed==old[-1][0]:
                    if value!=old[-1][2]:
                        raise ValueError()
                    # Repeated snapshots never refresh first receipt or event.
                    continue
                staged[symbol]=(*old[-1:],(observed,received,value))
            except (ValueError,TypeError,OverflowError):
                self.invalidate();return
        self.rows=staged
        self.frames+=1
        self.last_review=self.review(received)

    def review(self,decision):
        now=parse_utc(decision.isoformat())
        usable={}
        for symbol in SYMBOLS:
            rows=self.rows.get(symbol,())
            usable[symbol]=bool(self.live and not self.locked and len(rows)==2
                and 0<=(now-rows[-1][0]).total_seconds()<=120
                and 0<=(now-rows[-1][1]).total_seconds()<=120
                and 0<(rows[-1][0]-rows[0][0]).total_seconds()<=300)
        times=[self.rows[s][-1][0] for s in SYMBOLS if usable[s]]
        synchronized=len(times)==4 and (max(times)-min(times)).total_seconds()<=60
        # Invoke the real intake path, with no fabricated candles, no fabricated
        # authorization and no mapping of unqualified quotes into either engine.
        gate=run_research_pipeline(
            {"provider":"Helious","instrument":"UNQUALIFIED_GOLD_BOARD",
             "mode":"live","receivedUTC":now.isoformat(),"frames":{}},
            now,SourcePolicy(),{"v3Feeds":{},"r2Feeds":{}},
            allow_synthetic_simulation=False)
        return {"status":"OBSERVATION_CONTEXT_ONLY" if synchronized else "INCOMPLETE_CONTEXT",
                "twoDistinctFreshObservations":usable,"synchronizedBoard":synchronized,
                "sourceRightsVerified":False,"upstreamIdentityVerified":False,
                "dailyYieldContractSatisfied":False,"goldBidAskHistoryQualified":False,
                "comexQualified":False,"engineBoundaryStatus":gate["status"],
                "engines":gate["engines"],"signal":"WAIT","executable":False,
                "paperOrdersAllowed":False,"rawPricesStored":False}

def trial(key):
    buf=ContextBuffer()
    transport=run(key,authorized=True,observer=buf.receive,duration=45)
    # This is the last decision DURING the connection, not a current quote.
    last=buf.last_review if not buf.locked else None
    buf.invalidate()
    return {"transportStatus":transport["status"],"priceFramesProcessed":buf.frames,
            "lastInSessionReview":last,"connectedNow":False,
            "signal":"WAIT","executable":False,"paperOrdersAllowed":False}

if __name__=="__main__":
    import sys
    key=os.environ.pop("HELIOUS_API_KEY",None)
    r=trial(key) if "--bounded-observation" in sys.argv else {"signal":"WAIT","executable":False}
    print(json.dumps(r,sort_keys=True))
    sys.exit(0 if r.get("transportStatus")=="LIVE_LANE_OBSERVED_ONLY" and (r.get("lastInSessionReview") or {}).get("synchronizedBoard") is True else 1)
