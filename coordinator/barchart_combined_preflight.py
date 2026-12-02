"""Combine five fictional preflights with actual research intake quarantine.

Not a Barchart connector. Context checks remain diagnostic and are not votes
in the frozen engines. No subprocess engine, provider request or paper journal.
"""
import datetime as dt
from barchart_quote_preflight import review_quote_fixture, _time
from barchart_history_preflight import review_history_fixture, _aggregate
from barchart_macro_preflight import review_macro_fixture
from barchart_gc_preflight import review_gc_fixture
from barchart_news_preflight import review_news_fixture
from xauusd_feed_gate import SourcePolicy, intake_payload, check_m15_parent_ohlc_parity
from xauusd_research_pipeline import run_research_pipeline

PROVIDER="BARCHART_SYNTHETIC_TEST_ONLY"
LAYERS=("quote","history","macro","gc","news")
SKIPPED={"v3":"SKIPPED","ultimateR2":"SKIPPED","diagnostics":"SKIPPED","paper":"SKIPPED"}

def inspect_combined_fixture(bundle, *, decision_utc):
    out=dict(status="BLOCKED",signal="WAIT",executable=False,
        researchEligible=False,paperOrdersAllowed=False,liveOrdersAllowed=False,
        licenseVerified=False,liveDataValidated=False,purchaseRecommended=False,
        sourceRequestsMade=0,paymentsMade=0,perLayer={},counts={},
        actualIntakeQuarantinePassed=False,relabelRejected=False,
        engines=dict(SKIPPED),blockingReasons=[])
    def fail(reason):
        out["blockingReasons"].append(reason)
        return out
    now=_time(decision_utc)
    if now is None:
        return fail("INVALID_DECISION_CLOCK")
    if (not isinstance(bundle,dict) or
        set(bundle)!={"sourceDataMode","historyStartUTC","historyEndUTC","historyReceivedUTC",*LAYERS}
        or bundle["sourceDataMode"]!="SYNTHETIC_TEST_ONLY"):
        return fail("COMPLETE_OFFLINE_BUNDLE_REQUIRED")
    receipt=_time(bundle["historyReceivedUTC"])
    end=_time(bundle["historyEndUTC"])
    latest=now.replace(minute=now.minute//15*15,second=0,microsecond=0)
    if receipt is None or end!=latest or not end<=receipt<=now or (now-receipt).total_seconds()>120:
        return fail("HISTORY_RECEIPT_OR_LATEST_CLOSE_INVALID")
    try:
        checks={
            "quote":(review_quote_fixture(bundle["quote"],received_utc=decision_utc),"quoteShapePassed"),
            "history":(review_history_fixture(bundle["history"],start_utc=bundle["historyStartUTC"],
                    end_utc=bundle["historyEndUTC"],as_of_utc=decision_utc),"historyGeometryPassed"),
            "macro":(review_macro_fixture(bundle["macro"],decision_utc=decision_utc),"syntheticMacroShapePassed"),
            "gc":(review_gc_fixture(bundle["gc"],decision_utc=decision_utc),"syntheticShapePassed"),
            "news":(review_news_fixture(bundle["news"],decision_utc=decision_utc),"syntheticShapePassed")}
        for name,(r,key) in checks.items():
            passed=(r.get(key) is True and r.get("signal")=="WAIT" and
                    r.get("executable") is False and r.get("paperOrdersAllowed") is False
                    and r.get("licenseVerified") is False and r.get("liveDataValidated") is False)
            out["perLayer"][name]="MOCK_SHAPE_OK" if passed else "BLOCKED"
            if not passed:
                out["blockingReasons"].append("LAYER_FAILED:"+name)
        if out["blockingReasons"]:
            return out
        history=checks["history"][0]
        if history.get("synthetic50H4GeometryMet") is not True:
            return fail("INSUFFICIENT_SYNTHETIC_H4")
        out["counts"]=history["completeClosedBarCounts"]
        # Convert only validated fictional BID rows; don't fabricate MID/ASK
        # or volume. Compare ASK separately in history preflight, never trade.
        rows=bundle["history"]["rows"]
        frames={}
        for interval,width in (("15min",1),("1h",4),("4h",16)):
            groups={}
            for row in rows:
                stamp=_time(row["openTime"])
                sec=int(stamp.timestamp())
                key=sec//(900*width)*(900*width)
                groups.setdefault(key,[]).append(row)
            bars=[]
            for key,parts in sorted(groups.items()):
                if len(parts)!=width or int(_time(parts[0]["openTime"]).timestamp())!=key:
                    continue
                bars.append({"openTime":dt.datetime.fromtimestamp(key,dt.timezone.utc).isoformat(),
                             **_aggregate([r["bid"] for r in parts])})
            frames[interval]={"candles":bars,"expectedOpenTimes":[x["openTime"] for x in bars]}
        packet=dict(provider=PROVIDER,instrument="XAU/USD",mode="synthetic",priceBasis="BID",
                    receivedUTC=receipt.isoformat(),frames=frames)
        policy=SourcePolicy(expected_provider=PROVIDER)
        gate=intake_payload(packet,now,policy)
        if gate.get("status")!="SYNTHETIC_TEST_ONLY":
            return fail("ACTUAL_INTAKE_REJECTED_MOCK")
        parity=check_m15_parent_ohlc_parity(gate["frames"])
        if not all(v["allProvidedParentBarsCovered"] is True for v in parity.values()):
            return fail("PARENT_PARITY_FAILED")
        down=run_research_pipeline(packet,now,policy,{},allow_synthetic_simulation=False)
        if (down.get("engines")!=SKIPPED or down.get("signal")!="WAIT"
            or down.get("researchEligible") is not False or down.get("executable") is not False
            or "paperSnapshot" in down):
            return fail("QUARANTINE_CONTRACT_FAILED")
        out["actualIntakeQuarantinePassed"]=True
        for mode in ("recorded","live"):
            renamed=dict(packet,provider="Barchart",mode=mode)
            r=intake_payload(renamed,now,SourcePolicy(expected_provider="Barchart"))
            if r.get("status")!="BLOCKED" or r.get("researchEligible") is not False:
                return fail("UNLICENSED_RELABEL_ACCEPTED")
        out["relabelRejected"]=True
        out["status"]="OFFLINE_FIVE_LAYER_HANDOFF_PASSED"
        out["knownEventWindowVeto"]=checks["news"][0]["knownEventWindowVeto"]
        out["blockingReasons"]=["REAL_VENDOR_SCHEMA_AND_ENTITLEMENT_UNVERIFIED",
            "ACTUAL_SOURCE_CLOCKS_AND_SESSION_UNVERIFIED","REAL_COSTS_AND_PAPER_PERFORMANCE_UNVERIFIED"]
        return out
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return fail("INVALID_SYNTHETIC_BUNDLE")
