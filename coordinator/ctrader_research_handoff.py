"""Offline cTrader -> existing XAUUSD intake contract rehearsal, never a live feed."""
import datetime as dt
from ctrader_offline_boundary import review_bars, integer, MAX_MS
from xauusd_feed_gate import SourcePolicy, intake_payload, check_m15_parent_ohlc_parity

INTERVALS = {"M15": "15min", "H1": "1h", "H4": "4h"}
MINIMUM = {"M15": 50, "H1": 50, "H4": 50}

def utc(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc)

def iso(ms):
    return utc(ms).isoformat().replace("+00:00", "Z")

def review_handoff(messages, fixture_calendar, *, account, symbol, digits, as_of_ms):
    """Only synthetic decoded historical fixtures, even if caller claims live rights.
    Calendar must be supplied separately; it is not verified as a real broker calendar.
    No prices returned, no network, no engine evaluation or paper order.
    """
    result = {"status": "BLOCKED", "signal": "WAIT", "executable": False,
              "researchEligible": False, "engineInvoked": False,
              "sourceRequestsMade": 0, "liveEnabled": False,
              "rightsVerified": False, "bidBasisVerified": False,
              "closedCounts": {}, "blockingReasons": []}
    try:
        integer(as_of_ms, 1, MAX_MS)
        if not isinstance(messages, dict) or set(messages) != set(INTERVALS):
            raise ValueError("ALL_THREE_FRAMES_REQUIRED")
        if not isinstance(fixture_calendar, dict) or set(fixture_calendar) != set(INTERVALS):
            raise ValueError("SEPARATE_FIXTURE_CALENDAR_REQUIRED")
        frames = {}
        for tf, interval in INTERVALS.items():
            decoded = review_bars(messages[tf], account=account, symbol=symbol,
                                  period=tf, digits=digits, as_of_ms=as_of_ms)
            rows = decoded["bars"]
            result["closedCounts"][tf] = len(rows)
            frames[interval] = {
                "candles": [{"openTime": iso(row["openTimeMs"]),
                             **{k: row[k] for k in ("open", "high", "low", "close")}}
                            for row in rows],
                "expectedOpenTimes": fixture_calendar[tf],
            }
        intake = intake_payload({"provider": "CTRADER", "instrument": "XAU/USD",
                                 "mode": "synthetic", "receivedUTC": iso(as_of_ms),
                                 "frames": frames}, utc(as_of_ms), SourcePolicy())
        if intake["status"] != "SYNTHETIC_TEST_ONLY":
            result["blockingReasons"] = intake["blockingReasons"]
            return result
        parity = check_m15_parent_ohlc_parity(intake["frames"])
        result["parity"] = parity
        if any(not p["allProvidedParentBarsCovered"] for p in parity.values()):
            result["blockingReasons"].append("CROSS_FRAME_PARITY_OR_COVERAGE_FAILED")
        if any(result["closedCounts"][tf] < MINIMUM[tf] for tf in MINIMUM):
            result["blockingReasons"].append("INDICATOR_WARMUP_INSUFFICIENT")
        if not result["blockingReasons"]:
            result["status"] = "SYNTHETIC_HANDOFF_VALIDATED"
        result["blockingReasons"].append("REAL_RIGHTS_SESSION_AND_BID_BASIS_NOT_VERIFIED")
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as error:
        result["blockingReasons"] = ["INVALID_OFFLINE_INPUT:" + type(error).__name__]
    return result
