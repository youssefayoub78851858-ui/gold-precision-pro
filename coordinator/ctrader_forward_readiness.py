"""Offline cTrader readiness alerts and next-M15 scoring rehearsal.
No provider access, executable signals or admission of real observations.
Synthetic scores are never real performance. Existing historical walk-forward
and paper-account engines remain authoritative for eventual real evaluation.
"""
import datetime as dt
import re
import sqlite3
from ctrader_offline_boundary import integer, MAX_MS
from research_monitor import ResearchAlertMonitor

BAR=900000
FRAMES=("M15","H1","H4")
def audit_alerts(monitor, observation, *, now):
    """Adapt count-only audit result to existing persistent alert monitor."""
    reasons=[]
    if not isinstance(observation,dict) or observation.get("status")!="DEMO_OBSERVATIONS_RECEIVED":
        reasons.append("CTRADER_SOURCE_NOT_VERIFIED")
    if not isinstance(observation,dict):observation={}
    counts=observation.get("closedCounts",{})
    if not isinstance(counts,dict):counts={}
    for tf in FRAMES:
        n=counts.get(tf)
        if type(n) is not int or n<50:reasons.append(tf+"_HISTORY_MISSING")
    q=observation.get("validQuoteObservations")
    if type(q) is not int or q<3:reasons.append("CTRADER_BID_ASK_MISSING")
    # Count-only observations cannot establish rights, calendar, or price basis.
    reasons.append("CTRADER_INDEPENDENT_SESSION_AND_BID_BASIS_MISSING")
    out=monitor.observe({"status":"WAIT_SOURCE_NOT_ELIGIBLE",
        "reason":"cTrader remains unverified",
        "intake":{"blockingReasons":reasons}},now)
    return dict(out,realDataVerified=False,source="CTRADER_AUDIT_COUNTS_ONLY")

class FixtureScores:
    """Private SQLite synthetic-only forward scoring. No prices stored.
    Prediction is frozen before target candle opens; late decisions rejected.
    WAIT is counted as abstention, not success. Doji remains a miss for BUY/SELL.
    """
    def __init__(self,path,*,strategy_sha256):
        if not isinstance(strategy_sha256,str) or not re.fullmatch("[a-f0-9]{64}",strategy_sha256):
            raise ValueError("frozen strategy hash required")
        self.sha=strategy_sha256
        self.db=sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS fixture_scores(
          target INTEGER PRIMARY KEY, frozen INTEGER NOT NULL,
          strategy TEXT NOT NULL, direction TEXT NOT NULL, confidence INTEGER,
          actual TEXT, resolved INTEGER);
        """)
        hashes={r[0] for r in self.db.execute("SELECT DISTINCT strategy FROM fixture_scores")}
        if hashes and hashes!={self.sha}:
            self.db.close();raise ValueError("strategy changed")
    def close(self):self.db.close()
    def register(self,*,target_open_ms,decision_ms,direction,confidence,mode="synthetic"):
        if mode!="synthetic":raise ValueError("real observations not admitted")
        t=integer(target_open_ms,1,MAX_MS-BAR);d=integer(decision_ms,1,t)
        if t%BAR or d<t-BAR:raise ValueError("decision outside prior candle")
        if direction not in ("BUY","SELL","WAIT"):raise ValueError("direction")
        if direction=="WAIT":
            if confidence is not None:raise ValueError("WAIT confidence must be absent")
        else:integer(confidence,70,100)
        with self.db:
            last=self.db.execute("SELECT MAX(target) FROM fixture_scores").fetchone()[0]
            if last is not None and t<=last:raise ValueError("duplicate or retrospective prediction")
            self.db.execute("INSERT INTO fixture_scores VALUES(?,?,?,?,?,NULL,NULL)",(t,d,self.sha,direction,confidence))
    def resolve(self,*,target_open_ms,first_available_ms,as_of_ms,actual,mode="synthetic"):
        if mode!="synthetic":raise ValueError("real observations not admitted")
        t=integer(target_open_ms,1,MAX_MS-BAR)
        a=integer(first_available_ms,t+BAR,MAX_MS)
        n=integer(as_of_ms,a,MAX_MS)
        if actual not in ("BUY","SELL","DOJI"):raise ValueError("invalid actual")
        with self.db:
            row=self.db.execute("SELECT actual FROM fixture_scores WHERE target=?",(t,)).fetchone()
            if row is None or row[0] is not None:raise ValueError("unknown or resolved prediction")
            # Resolve in target order; a missing outcome is not silently omitted.
            if self.db.execute("SELECT 1 FROM fixture_scores WHERE target<? AND actual IS NULL",(t,)).fetchone():
                raise ValueError("earlier outcome pending")
            self.db.execute("UPDATE fixture_scores SET actual=?,resolved=? WHERE target=?",(actual,n,t))
        return self.summary()
    def summary(self):
        rows=self.db.execute("SELECT direction,actual FROM fixture_scores ORDER BY target").fetchall()
        settled=[(d,a) for d,a in rows if a is not None]
        directional=[(d,a) for d,a in settled if d!="WAIT"]
        wins=sum(d==a for d,a in directional)
        count=len(directional)
        return {"mode":"SYNTHETIC_ONLY","registered":len(rows),"pending":len(rows)-len(settled),
                "resolved":len(settled),"directional":count,"wait":len(settled)-count,
                "correct":wins,"fixtureAccuracyPct":round(100*wins/count,2) if count else None,
                "fivePredictionCheckpoint":count>0 and count%5==0,
                "hundredPredictionCheckpoint":count>=100,
                "realAccuracyPct":None,"profitabilityProven":False,"signal":"WAIT","executable":False}
