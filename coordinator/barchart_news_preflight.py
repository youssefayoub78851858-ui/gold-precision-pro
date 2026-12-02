"""Fictional news/calendar point-in-time contract, NOT a Barchart API schema.

Heartbeat proves only synthetic transport freshness, never full news coverage.
No NLP directional vote, no real releases, network, entitlement or execution.
"""
import math
from barchart_quote_preflight import _time

CATEGORIES = {"ECONOMIC", "CENTRAL_BANK", "POLITICAL", "GEOPOLITICAL"}
EVENTS = {"CPI", "PPI", "NFP", "FOMC", "PCE", "GDP", "RETAIL_SALES", "JOBLESS_CLAIMS"}

def _numeric(v):
    return type(v) in (float, int) and -1e12 <= v <= 1e12 and math.isfinite(v)

def _identity(v):
    return isinstance(v,str) and v.startswith("TEST.") and 5 < len(v) <= 100

def _chronology(record, fields, cutoff):
    times = [_time(record[k]) for k in fields]
    if any(t is None for t in times) or times != sorted(times) or times[-1] > cutoff:
        raise ValueError("INVALID_OR_FUTURE_RECEIPT")
    return times

def review_news_fixture(fixture, *, decision_utc):
    out = dict(signal="WAIT", executable=False, paperOrdersAllowed=False,
               liveDataValidated=False, licenseVerified=False,
               fullNewsCoverageVerified=False, completeCalendarVerified=False,
               directionalVote=False, sourceRequestsMade=0,
               syntheticShapePassed=False, syntheticCounts=None,
               knownEventWindowVeto=False, blockingReasons=[])
    def fail(reason):
        out["blockingReasons"].append(reason)
        return out
    now=_time(decision_utc)
    if now is None:
        return fail("INVALID_DECISION_CLOCK")
    if (not isinstance(fixture,dict) or
        set(fixture)!={"sourceDataMode","newsCheckedUTC","calendarCheckedUTC","headlines","events"}
        or fixture["sourceDataMode"]!="SYNTHETIC_TEST_ONLY"):
        return fail("OFFLINE_NEWS_FIXTURE_REQUIRED")
    for key in ("newsCheckedUTC","calendarCheckedUTC"):
        t=_time(fixture[key])
        if t is None or not 0 <= (now-t).total_seconds() <= 1800:
            return fail("STALE_OR_FUTURE_FEED_CHECK")
    headlines,events=fixture["headlines"],fixture["events"]
    if any(not isinstance(x,list) or len(x)>1000 for x in (headlines,events)):
        return fail("INVALID_RECORD_LIST")
    seen=set()
    released=scheduled=revisions=0
    near=False
    try:
        for h in headlines:
            if (not isinstance(h,dict) or set(h)!={"id","category","publishedUTC","availableUTC","receivedUTC"}
                or not _identity(h["id"]) or not isinstance(h["category"],str)
                or h["category"] not in CATEGORIES):
                raise ValueError("INVALID_HEADLINE_SHAPE")
            if h["id"] in seen:
                raise ValueError("DUPLICATE_RECORD")
            seen.add(h["id"])
            _chronology(h,("publishedUTC","availableUTC","receivedUTC"),now)
        for e in events:
            fields={"id","kind","currency","scheduledUTC","scheduleKnownUTC","scheduleReceivedUTC",
                    "forecast","forecastKnownUTC","forecastReceivedUTC","previous",
                    "actual","publishedUTC","receivedUTC","revisedActual","revisionPublishedUTC","revisionReceivedUTC"}
            if (not isinstance(e,dict) or set(e)!=fields or not _identity(e["id"])
                or not isinstance(e["kind"],str) or e["kind"] not in EVENTS
                or e["currency"]!="USD"):
                raise ValueError("INVALID_CALENDAR_SHAPE")
            if e["id"] in seen:
                raise ValueError("DUPLICATE_RECORD")
            seen.add(e["id"])
            due=_time(e["scheduledUTC"])
            if due is None:
                raise ValueError("INVALID_SCHEDULE")
            _chronology(e,("scheduleKnownUTC","scheduleReceivedUTC"),now)
            if e["previous"] is not None and not _numeric(e["previous"]):
                raise ValueError("INVALID_PREVIOUS")
            if e["forecast"] is not None:
                if not _numeric(e["forecast"]):
                    raise ValueError("INVALID_FORECAST")
                _,frecv=_chronology(e,("forecastKnownUTC","forecastReceivedUTC"),now)
                if frecv>=due:
                    raise ValueError("POST_RELEASE_FORECAST")
            elif e["forecastKnownUTC"] is not None or e["forecastReceivedUTC"] is not None:
                raise ValueError("FORECAST_TIMESTAMP_WITHOUT_VALUE")
            if e["actual"] is None:
                if any(e[k] is not None for k in ("publishedUTC","receivedUTC","revisedActual","revisionPublishedUTC","revisionReceivedUTC")):
                    raise ValueError("RESULT_METADATA_WITHOUT_ACTUAL")
                scheduled+=1
            else:
                if not _numeric(e["actual"]):
                    raise ValueError("INVALID_ACTUAL")
                pub,recv=_chronology(e,("publishedUTC","receivedUTC"),now)
                if pub<due:
                    raise ValueError("PRE_RELEASE_ACTUAL")
                released+=1
                if e["revisedActual"] is not None:
                    if not _numeric(e["revisedActual"]):
                        raise ValueError("INVALID_REVISION")
                    rp,rr=_chronology(e,("revisionPublishedUTC","revisionReceivedUTC"),now)
                    if rp<pub or rr<recv:
                        raise ValueError("REVISION_BEFORE_ORIGINAL")
                    revisions+=1
                elif e["revisionPublishedUTC"] is not None or e["revisionReceivedUTC"] is not None:
                    raise ValueError("REVISION_TIMESTAMP_WITHOUT_VALUE")
            if abs((due-now).total_seconds())<=1800:
                near=True
    except ValueError as exc:
        return fail(str(exc))
    out["syntheticShapePassed"]=True
    out["syntheticCounts"]=dict(headlines=len(headlines),scheduled=scheduled,released=released,revisions=revisions)
    out["knownEventWindowVeto"]=near
    out["blockingReasons"]=["SYNTHETIC_NOT_MARKET_EVIDENCE","REAL_RELEASE_CLOCK_AND_NEWS_RIGHTS_UNVERIFIED",
                            "COMPLETE_COVERAGE_UNVERIFIED"]
    return out
