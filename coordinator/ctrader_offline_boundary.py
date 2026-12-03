"""Offline cTrader protocol boundary. No credentials, networking, orders or live promotion."""
PERIODS = {"M15": (7, 15), "H1": (9, 60), "H4": (10, 240)}
MAX_MS = 2147483646000

def integer(value, minimum=0, maximum=2**53-1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError("invalid integer")
    return value

def price(raw, digits):
    return round(integer(raw, 1) / 100000, integer(digits, 0, 5))

def identity(message, account, symbol):
    if integer(message.get("ctidTraderAccountId"), 1) != account or integer(message.get("symbolId"), 1) != symbol:
        raise ValueError("account or symbol mismatch")

def review_bars(message, *, account, symbol, period, digits, as_of_ms):
    """Decode complete, closed historical response only; no assumed bid/ask basis."""
    identity(message, account, symbol)
    enum, minutes = PERIODS[period]
    integer(as_of_ms, 1, MAX_MS)
    if message.get("period") != enum or type(message.get("period")) is not int:
        raise ValueError("period mismatch")
    if message.get("hasMore") is not False:
        raise ValueError("pagination incomplete or unverified")
    rows = message.get("trendbar")
    if not isinstance(rows, list) or not 0 < len(rows) <= 100000:
        raise ValueError("invalid rows")
    by_time = {}
    excluded = 0
    for bar in rows:
        if "period" in bar and bar["period"] != enum:
            raise ValueError("bar period mismatch")
        t = integer(bar.get("utcTimestampInMinutes"), 1, MAX_MS//60000) * 60000
        if t > as_of_ms:
            raise ValueError("future bar")
        low = integer(bar.get("low"), 1)
        dh, do, dc = (integer(bar.get(k)) for k in ("deltaHigh", "deltaOpen", "deltaClose"))
        if max(do, dc) > dh:
            raise ValueError("invalid OHLC")
        row = {"openTimeMs": t, "open": price(low+do, digits), "high": price(low+dh, digits),
               "low": price(low, digits), "close": price(low+dc, digits),
               "tickVolume": integer(bar.get("volume")), "priceBasis": "UNVERIFIED"}
        if t + minutes*60000 > as_of_ms:
            excluded += 1
            continue
        if t in by_time and by_time[t] != row:
            raise ValueError("conflicting duplicate")
        by_time[t] = row
    times = sorted(by_time)
    gaps = [(a, c) for a,c in zip(times,times[1:]) if c-a != minutes*60000]
    return {"source": "CTRADER_OFFLINE_REVIEW", "period": period, "bars": [by_time[t] for t in times],
            "excludedOpen": excluded, "unclassifiedGaps": gaps, "signal": "WAIT", "executable": False,
            "liveEnabled": False, "researchEligible": False}

class QuoteReview:
    """Independent quote timestamps. First snapshot is discarded; reset after reconnect."""
    def __init__(self, *, account, symbol, digits, max_age_ms=5000, max_skew_ms=2000):
        self.account = integer(account, 1)
        self.symbol = integer(symbol, 1)
        self.digits = integer(digits, 0, 5)
        self.max_age = integer(max_age_ms, 1, 60000)
        self.max_skew = integer(max_skew_ms, 0, 60000)
        self.reset()
    def reset(self):
        self.sides = {}
        self.last = None
    def ingest(self, event, *, now_ms):
        identity(event, self.account, self.symbol)
        now = integer(now_ms, 1, MAX_MS)
        ts = integer(event.get("timestamp"), 1, MAX_MS)
        if ts > now or now-ts > self.max_age or (self.last is not None and ts < self.last):
            self.reset()
            raise ValueError("stale, future or reordered quote")
        updates = {side: (integer(event[side], 1), ts) for side in ("bid","ask") if side in event}
        if not updates:
            raise ValueError("empty quote")
        if self.last is None:
            self.last = ts
            return self.snapshot(now)
        self.sides.update(updates)
        self.last = ts
        return self.snapshot(now)
    def snapshot(self, now_ms):
        now = integer(now_ms, 1, MAX_MS)
        result = {"signal":"WAIT", "executable":False, "liveEnabled":False, "quoteValid":False}
        if set(self.sides) != {"bid","ask"}:
            return result
        bid, bt = self.sides["bid"]
        ask, at = self.sides["ask"]
        if bid > ask or abs(bt-at)>self.max_skew or any(not 0<=now-t<=self.max_age for t in (bt,at)):
            return result
        return dict(result, quoteValid=True, bid=price(bid,self.digits), ask=price(ask,self.digits),
                    spread=round((ask-bid)/100000,self.digits), bidTimeMs=bt, askTimeMs=at)
