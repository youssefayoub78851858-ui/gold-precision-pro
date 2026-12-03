"""Gated durable demo token lifecycle and private closed-bar archive.
Not started by entrypoint; no real credentials or market calls in tests.
"""
import os
import sqlite3
import stat
import json
import pathlib
from ctrader_token_vault import Vault
from ctrader_oauth_rehearsal import decode, REFRESH_MARGIN
from ctrader_connection_prep import Evidence, TokenTransport
from ctrader_offline_boundary import review_bars, PERIODS, MAX_MS, integer
from ctrader_continuous_worker import Worker, Lease
from ctrader_demo_audit import Credentials

class AuthorizedVault(Vault):
    """Separate directory required. Caller must verify actual grant and rights."""
    def __init__(self,directory,key,*,evidence):
        if not isinstance(evidence,Evidence) or not evidence.ready():
            raise PermissionError("authorization evidence required")
        super().__init__(directory,key)
        self.evidence=evidence
    def import_grant(self,response,*,scope,now):
        if scope!="accounts":raise PermissionError("read only required")
        # The private operator supplies the response from a verified owner grant.
        # No callback or credential provisioning occurs here.
        self.initialize_fixture(response,scope=scope,now=now)
    def access(self,*,now):
        with self._tx() as db:
            state,blob=db.execute("SELECT state,sealed FROM vault WHERE id=1").fetchone()
            if state!="ready":raise ValueError("vault blocked")
            t=self._open(blob)
            if not 0<=now<t.expires_at:raise ValueError("expired")
            return t
    def rotate(self,exchange,*,now):
        if type(now) is not int or now<0 or not self.evidence.ready():raise ValueError("blocked")
        with self._tx() as db:
            state,blob=db.execute("SELECT state,sealed FROM vault WHERE id=1").fetchone()
            if state!="ready":return "REAUTHORIZE"
            old=self._open(blob)
            if now<old.expires_at-REFRESH_MARGIN:return "NOT_DUE"
            db.execute("UPDATE vault SET state='pending',sealed=NULL WHERE id=1")
        try:
            new=decode(exchange(old.refresh),now)
            if new.refresh==old.refresh or new.access==old.access or new.expires_at<=now+REFRESH_MARGIN:
                raise ValueError("rotation not confirmed")
            with self._tx() as db:
                if db.execute("UPDATE vault SET state='ready',sealed=? WHERE id=1 AND state='pending'",(self._seal(new),)).rowcount!=1:
                    return "REAUTHORIZE"
            return "ROTATED"
        except Exception:
            self.invalidate()
            return "REAUTHORIZE"

class ClosedArchive:
    """Atomic immutable source-specific history; no price data in summaries.
    Price basis and session remain unverified. Never submit to trade admission.
    """
    def __init__(self,directory,*,account,symbol,digits,limit=50000):
        p=pathlib.Path(directory)
        p.mkdir(mode=0o700,parents=True,exist_ok=True)
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077:
            raise ValueError("private archive directory required")
        path=p/"ctrader-closed.sqlite3"
        fd=os.open(path,os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW,0o600)
        try:
            s=os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_nlink!=1:
                raise ValueError("private archive file required")
        finally:os.close(fd)
        self.identity=(integer(account,1),integer(symbol,1),integer(digits,0,5))
        self.limit=integer(limit,1,50000)
        self.db=sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS identity(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT);
        CREATE TABLE IF NOT EXISTS bars(tf TEXT,t INTEGER,payload TEXT,first_seen INTEGER,
        PRIMARY KEY(tf,t));
        """)
        key=json.dumps(self.identity)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO identity VALUES(1,?)",(key,))
            if self.db.execute("SELECT value FROM identity WHERE id=1").fetchone()[0]!=key:
                raise ValueError("archive identity mismatch")
    def ingest(self,message,*,tf,start,end,received_ms):
        a,s,d=self.identity
        integer(received_ms,1,MAX_MS);integer(start,1,received_ms);integer(end,start,received_ms)
        result=review_bars(message,account=a,symbol=s,period=tf,digits=d,as_of_ms=received_ms)
        width=PERIODS[tf][1]*60000
        if result["excludedOpen"]:raise ValueError("open candle in closed request")
        rows=result["bars"]
        with self.db:
            for row in rows:
                t=row["openTimeMs"]
                if t%width or not start<=t<=end or t+width>received_ms:raise ValueError("invalid archive window")
                payload=json.dumps(row,sort_keys=True,separators=(",",":"))
                old=self.db.execute("SELECT payload FROM bars WHERE tf=? AND t=?",(tf,t)).fetchone()
                if old and old[0]!=payload:raise ValueError("historical revision")
                self.db.execute("INSERT OR IGNORE INTO bars VALUES(?,?,?,?)",(tf,t,payload,received_ms))
            if self.db.execute("SELECT COUNT(*) FROM bars").fetchone()[0]>self.limit:
                raise ValueError("archive capacity")
        return self.summary()
    def summary(self):
        counts=dict(self.db.execute("SELECT tf,COUNT(*) FROM bars GROUP BY tf"))
        return {"counts":{tf:counts.get(tf,0) for tf in PERIODS},"source":"CTRADER_DEMO_UNVERIFIED",
                "signal":"WAIT","executable":False,"researchEligible":False}
    def close(self):self.db.close()

class ManagedSession:
    """Owner-only orchestration. Renew before expiry, rebuild session on rotation.
    No automatic launch; initial approval/grant and private disk are external.
    """
    def __init__(self,*,vault,archive,gate,until,client_id,client_secret,store,account,symbol,digits,
                 exchange=None,transport_factory=None):
        self.vault=vault;self.archive=archive;self.gate=gate;self.until=until
        self.client_id=client_id;self.client_secret=client_secret;self.store=store
        self.identity=dict(account=account,symbol=symbol,digits=digits)
        self.exchange=exchange or (lambda refresh:TokenTransport(vault.evidence).exchange(
            client_id=client_id,client_secret=client_secret,refresh_token=refresh))
        self.factory=transport_factory;self.worker=None;self.terminal=None
    def stop(self,reason,utc_ms):
        self.terminal=reason
        if self.worker:self.worker.stop(reason,utc_ms)
        self.worker=None
        self.store.write({"status":reason,"signal":"WAIT","executable":False,"observedUTCms":utc_ms,"freshQuote":False})
    def step(self,*,now,utc_ms):
        if self.terminal:return
        sec=integer(utc_ms,1,MAX_MS)//1000
        if self.store.stopped() or not self.gate.ready() or not sec<self.until<=sec+7*86400:
            self.stop("OWNER_OR_LEASE_STOP",utc_ms);return
        try:
            status=self.vault.status()
            if status["status"]!="ready":self.stop("REAUTHORIZE",utc_ms);return
            if sec>=status["expiresAt"]-REFRESH_MARGIN:
                if self.worker:self.worker.stop("ROTATION",utc_ms);self.worker=None
                if self.vault.rotate(self.exchange,now=sec)!="ROTATED":
                    self.stop("REAUTHORIZE",utc_ms);return
            token=self.vault.access(now=sec)
            if self.worker is None:
                opts={} if self.factory is None else {"transport_factory":self.factory}
                self.worker=Worker(Lease(self.gate,self.until,token.expires_at),
                    Credentials(self.client_id,self.client_secret,token.access),store=self.store,
                    archive=self.archive,**self.identity,**opts)
            self.worker.step(now=now,utc_ms=utc_ms)
            if self.worker.terminal:
                if self.worker.terminal=="SESSION_REJECTED":self.vault.invalidate()
                self.stop(self.worker.terminal,utc_ms)
        except Exception:
            self.stop("PRIVATE_SESSION_BLOCKED",utc_ms)
