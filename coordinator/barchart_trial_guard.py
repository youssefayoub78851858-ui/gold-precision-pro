"""Barchart pre-purchase risk/continuity rehearsal, not a trading service.

Reuses the existing cost calculation and five-layer quarantine. A process-local
latch demonstrates rejection after failure; not a persistent production monitor.
No credentials, paper ledger, orders, or provider transport.
"""
from barchart_quote_preflight import _time
from barchart_combined_preflight import inspect_combined_fixture
from paper_cost_preflight import synthetic_scenario_cost

class OfflineTrialGuard:
    def __init__(self):
        self._locked = False
        self._last = None

    def inspect(self, event, *, decision_utc):
        out = dict(signal="WAIT", executable=False, paperOrdersAllowed=False,
                   liveOrdersAllowed=False, paperRunning=False, purchaseRecommended=False,
                   realBrokerCostsVerified=False, liveDataValidated=False,
                   sourceRequestsMade=0, ledgerCreated=False, syntheticRiskWithinBudget=False,
                   status="BLOCKED", locked=self._locked, reason=None)
        def fail(reason):
            self._locked=True
            out.update(locked=True, reason=reason)
            return out
        if self._locked:
            return fail("REQUALIFICATION_REQUIRED")
        now=_time(decision_utc)
        if now is None:
            return fail("INVALID_CLOCK")
        if self._last is not None and not 0 <= (now-self._last).total_seconds() <= 30:
            return fail("HEARTBEAT_GAP_OR_CLOCK_ROLLBACK")
        self._last=now
        if not isinstance(event,dict) or event.get("kind")!="BUNDLE":
            return fail("SOURCE_UNAVAILABLE")
        if set(event)!={"kind","bundle","cost"}:
            return fail("INVALID_EVENT")
        try:
            audit=inspect_combined_fixture(event["bundle"],decision_utc=decision_utc)
            if audit.get("status")!="OFFLINE_FIVE_LAYER_HANDOFF_PASSED":
                return fail("COMBINED_PREFLIGHT_FAILED")
            cost=event["cost"]
            if not isinstance(cost,dict) or type(cost.get("lots")) not in (int,float) or cost["lots"]!=0.01:
                return fail("FIXED_SYNTHETIC_LOT_REQUIRED")
            result=synthetic_scenario_cost(cost)
            if result.get("hypotheticalRiskWithinBudget") is not True:
                return fail("STOP_AND_COST_EXCEED_RISK_BUDGET")
            out["syntheticRiskWithinBudget"]=True
            out["status"]="SYNTHETIC_RISK_CHECKED"
            out["reason"]=("KNOWN_EVENT_WINDOW_VETO" if audit.get("knownEventWindowVeto") is True
                           else "REAL_FEED_COSTS_AND_PAPER_ACTIVATION_UNVERIFIED")
            return out
        except (TypeError,ValueError,OverflowError,KeyError,AttributeError):
            return fail("INVALID_SYNTHETIC_RISK_INPUT")
