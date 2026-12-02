"""Fictional normalized macro context audit; NOT a Barchart response schema.

Require an explicitly identified ICE index and cash Treasury yields, not
futures, proxies or daily references. All identity and timing claims in this
fixture are synthetic; the result can never admit a live context layer.
"""
import math
from barchart_quote_preflight import _time

SPEC = {
    "DXY": ("TEST.ICE.DXY", "ICE_US_DOLLAR_INDEX", "INDEX_POINTS"),
    "US02Y": ("TEST.US02Y", "US_TREASURY_CASH_2Y_YIELD", "PERCENT"),
    "US10Y": ("TEST.US10Y", "US_TREASURY_CASH_10Y_YIELD", "PERCENT"),
}
FIELDS = {"symbol", "kind", "unit", "frequency", "mode", "value",
          "observedUTC", "firstAvailableUTC", "receivedUTC"}

def review_macro_fixture(fixture, *, decision_utc):
    result = {"signal": "WAIT", "executable": False, "paperOrdersAllowed": False,
              "liveDataValidated": False, "licenseVerified": False,
              "independentFeedIdentityVerified": False,
              "allLayersQualified": False, "sourceRequestsMade": 0,
              "syntheticMacroShapePassed": False, "perLayer": {},
              "blockingReasons": []}
    def fail(reason):
        result["blockingReasons"].append(reason)
        return result
    decision = _time(decision_utc)
    if decision is None:
        return fail("INVALID_DECISION_CLOCK")
    if (not isinstance(fixture, dict) or set(fixture) != {"sourceDataMode", "items"}
            or fixture["sourceDataMode"] != "SYNTHETIC_TEST_ONLY"
            or not isinstance(fixture["items"], dict)
            or set(fixture["items"]) != set(SPEC)):
        return fail("EXACT_SYNTHETIC_MACRO_LAYERS_REQUIRED")
    observations = []
    for name, (symbol, kind, unit) in SPEC.items():
        item = fixture["items"][name]
        reason = "PLAUSIBLE_SYNTHETIC_ONLY"
        if not isinstance(item, dict) or set(item) != FIELDS:
            reason = "INVALID_CONTEXT_SHAPE"
        elif (item["symbol"], item["kind"], item["unit"]) != (symbol, kind, unit):
            reason = "WRONG_INSTRUMENT_OR_UNIT"
        elif item["frequency"] != "INTRADAY":
            reason = "DAILY_OR_UNSUPPORTED_FREQUENCY"
        elif item["mode"] != "R":
            reason = "DELAYED_OR_UNKNOWN_MODE"
        else:
            v = item["value"]
            low, high = (0, 10000) if name == "DXY" else (-100, 100)
            if (type(v) not in (int, float) or not low <= v <= high
                    or not math.isfinite(v) or (name == "DXY" and v == 0)):
                reason = "INVALID_VALUE"
            else:
                observed, available, received = (_time(item[k]) for k in
                    ("observedUTC", "firstAvailableUTC", "receivedUTC"))
                if (None in (observed, available, received)
                        or not observed <= available <= received <= decision):
                    reason = "LATE_OR_INVALID_EVENT_CLOCK"
                elif (decision-observed).total_seconds() > 120:
                    reason = "STALE_EVENT"
                else:
                    observations.append(observed)
        result["perLayer"][name] = {"status": reason, "sourceQualified": False}
        if reason != "PLAUSIBLE_SYNTHETIC_ONLY":
            result["blockingReasons"].append(name + ":" + reason)
    if len(observations) == len(SPEC):
        if (max(observations)-min(observations)).total_seconds() > 60:
            result["blockingReasons"].append("MACRO_CLOCK_SKEW")
        else:
            result["syntheticMacroShapePassed"] = True
    result["blockingReasons"].extend(["SYNTHETIC_NOT_MARKET_EVIDENCE",
        "REAL_INSTRUMENT_ENTITLEMENT_AND_SOURCE_CLOCK_UNVERIFIED"])
    return result
