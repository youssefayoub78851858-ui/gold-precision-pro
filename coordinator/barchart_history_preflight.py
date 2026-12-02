"""Synthetic historical BID/ASK geometry rehearsal, not Barchart API schema.

Do not map getHistory last-price OHLC into this contract. A future verified
quote replay or separate side histories must supply the data and provenance.
No network, credentials, real data admission or order execution.
"""
import datetime as dt
from barchart_quote_preflight import SYMBOL, _price, _time

FRAMES = {"M15": 1, "H1": 4, "H4": 16}
FIELDS = ("open", "high", "low", "close")

def _slot(value):
    t = _time(value)
    if t is None or t.microsecond or t.second or t.minute % 15:
        raise ValueError("UTC_SLOT_INVALID")
    return t

def _bar(value):
    if not isinstance(value, dict) or set(value) != set(FIELDS):
        raise ValueError("SEPARATE_SIDE_OHLC_REQUIRED")
    if not all(_price(value[k]) for k in FIELDS):
        raise ValueError("INVALID_SIDE_PRICE")
    if not value["low"] <= min(value["open"], value["close"]) <= max(value["open"], value["close"]) <= value["high"]:
        raise ValueError("INVALID_OHLC_GEOMETRY")
    return value

def _aggregate(rows):
    return {"open": rows[0]["open"], "high": max(r["high"] for r in rows),
            "low": min(r["low"] for r in rows), "close": rows[-1]["close"]}

def review_history_fixture(fixture, *, start_utc, end_utc, as_of_utc):
    """Audit a bounded contiguous fictional test window. No session inference."""
    report = {"signal": "WAIT", "executable": False, "paperOrdersAllowed": False,
              "liveDataValidated": False, "licenseVerified": False,
              "marketHistoryVerified": False, "sessionCalendarVerified": False,
              "sourceRequestsMade": 0, "historyGeometryPassed": False,
              "completeClosedBarCounts": dict.fromkeys(FRAMES, 0),
              "blockingReasons": []}
    def fail(reason):
        report["blockingReasons"].append(reason)
        return report
    if (not isinstance(fixture, dict) or
        set(fixture) != {"sourceDataMode", "symbol", "priceBasis", "rows"} or
        fixture["sourceDataMode"] != "SYNTHETIC_TEST_ONLY" or
        fixture["symbol"] != SYMBOL or fixture["priceBasis"] != "SYNTHETIC_SEPARATE_BID_ASK"):
        return fail("OFFLINE_SEPARATE_SIDE_FIXTURE_REQUIRED")
    try:
        start, end = _slot(start_utc), _slot(end_utc)
    except ValueError as e:
        return fail(str(e))
    as_of = _time(as_of_utc)
    span = int((end - start).total_seconds())
    if as_of is None or end > as_of or span <= 0 or span > 900 * 10000:
        return fail("INVALID_OR_UNCLOSED_WINDOW")
    rows = fixture["rows"]
    count = span // 900
    if not isinstance(rows, list) or len(rows) != count:
        return fail("WINDOW_MISSING_OR_EXTRA_BARS")
    validated = []
    try:
        for i, row in enumerate(rows):
            if not isinstance(row, dict) or set(row) != {"openTime", "bid", "ask"}:
                raise ValueError("SEPARATE_SIDE_OHLC_REQUIRED")
            stamp = _slot(row["openTime"])
            if stamp != start + dt.timedelta(minutes=15*i):
                raise ValueError("MISSING_DUPLICATE_OR_REVERSED_SLOT")
            bid, ask = _bar(row["bid"]), _bar(row["ask"])
            if any(bid[k] > ask[k] for k in FIELDS):
                raise ValueError("BID_ASK_SIDE_ORDER_INVALID")
            validated.append((stamp, bid, ask))
    except ValueError as e:
        return fail(str(e))
    counts = {}
    for frame, width in FRAMES.items():
        groups = {}
        for stamp, bid, ask in validated:
            seconds = int(stamp.timestamp())
            key = seconds // (900 * width) * (900 * width)
            groups.setdefault(key, []).append((stamp, bid, ask))
        total = 0
        for key, entries in groups.items():
            if len(entries) != width or int(entries[0][0].timestamp()) != key:
                continue
            b, a = (_aggregate([e[side] for e in entries]) for side in (1, 2))
            if any(b[k] > a[k] for k in FIELDS):
                return fail("AGGREGATED_SIDE_ORDER_INVALID")
            total += 1
        counts[frame] = total
    report["completeClosedBarCounts"] = counts
    report["historyGeometryPassed"] = True
    report["synthetic50H4GeometryMet"] = counts["H4"] >= 50
    report["blockingReasons"] = ["SYNTHETIC_NOT_MARKET_HISTORY",
        "HISTORICAL_SIDE_ENTITLEMENT_AND_SOURCE_CLOCK_UNVERIFIED",
        "REAL_SESSION_CALENDAR_AND_SOURCE_PARITY_UNVERIFIED"]
    return report
