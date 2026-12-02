"""Offline getQuote shape preflight. Not a market connector or admission gate.

Barchart documents bid/ask, mode, serverTimestamp (message generation)
and tradeTimestamp (last trade), not a separate BBO event clock in getQuote.
Even a fresh real-time-labelled mock response cannot prove BBO freshness.
"""
import datetime as dt
import math

SYMBOL = "TEST.GOLD.NOT_A_REAL_SYMBOL"

def _time(value):
    if not isinstance(value, str):
        return None
    try:
        t = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        return t.astimezone(dt.timezone.utc) if t.utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None

def _price(value):
    return type(value) in (float, int) and 0 < value <= 1e12 and math.isfinite(value)

def review_quote_fixture(fixture, *, received_utc):
    """Inspect a fictional single-symbol response; return only diagnostics."""
    report = {"signal": "WAIT", "executable": False, "paperOrdersAllowed": False,
              "liveDataValidated": False, "licenseVerified": False,
              "bboFreshnessVerified": False, "quoteShapePassed": False,
              "sourceRequestsMade": 0, "blockingReasons": []}
    reasons = report["blockingReasons"]
    def fail(reason):
        reasons.append(reason)
        return report
    if (not isinstance(fixture, dict) or
            set(fixture) != {"sourceDataMode", "response"} or
            fixture["sourceDataMode"] != "SYNTHETIC_TEST_ONLY"):
        return fail("OFFLINE_FIXTURE_REQUIRED")
    now = _time(received_utc)
    if now is None:
        return fail("INDEPENDENT_RECEIPT_CLOCK_REQUIRED")
    payload = fixture["response"]
    if not isinstance(payload, dict):
        return fail("RESPONSE_OBJECT_REQUIRED")
    status = payload.get("status")
    if not isinstance(status, dict) or type(status.get("code")) is not int or status["code"] != 200:
        return fail("PROVIDER_STATUS_NOT_SUCCESS")
    rows = payload.get("results")
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        return fail("EXACTLY_ONE_QUOTE_REQUIRED")
    row = rows[0]
    if row.get("symbol") != SYMBOL:
        return fail("FICTIONAL_SYMBOL_REQUIRED")
    mode = row.get("mode")
    if not isinstance(mode, str) or mode.upper() != "R":
        return fail("REALTIME_MODE_REQUIRED")
    if row.get("flag") not in ("", None):
        return fail("MARKET_STATE_NOT_OPEN_OR_UNKNOWN")
    bid, ask = row.get("bid"), row.get("ask")
    if not _price(bid) or not _price(ask) or bid > ask:
        return fail("INVALID_BID_ASK")
    server = _time(row.get("serverTimestamp"))
    if server is None or not 0 <= (now - server).total_seconds() <= 30:
        return fail("SERVER_MESSAGE_STALE_OR_FUTURE")
    # Do not substitute either documented timestamp for the BBO event time.
    report["quoteShapePassed"] = True
    reasons.extend(["BBO_EVENT_CLOCK_UNVERIFIED",
                    "SYNTHETIC_NOT_MARKET_EVIDENCE",
                    "PROVIDER_ENTITLEMENT_UNVERIFIED"])
    return report
