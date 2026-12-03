"""Read-only cTrader demo streaming worker, disabled unless explicitly authorized.
No order messages, raw-price persistence, signal engine or automatic token refresh.
An owner-approved time-limited lease and verified token expiry are mandatory.
"""
import json
import os
import pathlib
import signal
import stat
import tempfile
import time
from dataclasses import dataclass
from ctrader_demo_audit import AuditGate, Credentials
from ctrader_demo_transport import DemoTransport, supervisor_payload
from ctrader_runtime_rehearsal import normalize
from ctrader_stream_supervisor import Supervisor
from ctrader_offline_boundary import integer, MAX_MS, PERIODS

@dataclass(frozen=True)
class Lease:
    gate: AuditGate
    until: int
    token_expires: int
    def ready(self):
        return self.gate.ready()
    def valid(self, now):
        return (self.ready() and type(now) is int and type(self.until) is int
                and type(self.token_expires) is int and
                now < min(self.until, self.token_expires-300) and self.until-now<=7*86400)

class StatusFile:
    """Bounded, owner-only metadata, atomic replacement; no prices or secrets."""
    def __init__(self, directory):
        self.directory=pathlib.Path(directory)
        self.directory.mkdir(mode=0o700,parents=True,exist_ok=True)
        st=self.directory.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:
            raise ValueError("private status directory required")
    def stopped(self):
        return (self.directory/"STOP").exists()
    def write(self, payload):
        data=json.dumps(payload,sort_keys=True,separators=(",",":")).encode()
        if len(data)>8192:raise ValueError("status limit")
        fd,path=tempfile.mkstemp(dir=self.directory)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            os.replace(path,self.directory/"status.json")
            d=os.open(self.directory,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(d)
            finally:os.close(d)
        finally:
            if os.path.exists(path):os.unlink(path)

class Worker:
    """One owner process; caller supplies monotonic and UTC clocks.
    No implicit network on construction. Status always WAIT and non-executable.
    """
    def __init__(self, lease, credentials, *, account, symbol, digits, store,
                 name="XAUUSD", transport_factory=DemoTransport, archive=None):
        self.lease=lease;self.cred=credentials;self.store=store
        self.s=Supervisor(account=account,symbol=symbol,digits=digits,expected_name=name)
        self.factory=transport_factory;self.t=None;self.terminal=None
        self.valid_updates=0;self.last_write=-1
        self.archive=archive;self.pending=None;self.history_index=0;self.next_history=0
    def _close(self):
        if self.t is not None:self.t.close()
        self.t=None;self.pending=None;self.history_index=0;self.next_history=0
    def _send(self, commands, now):
        for c in commands:
            if c["type"]=="ProtoOAApplicationAuthReq":
                self._close()
                self.t=self.factory(self.lease)
                self.t.open()
            self.t.send(c["type"],supervisor_payload(c,account=self.s.account,symbol=self.s.symbol,
                client_id=self.cred.client_id,client_secret=self.cred.client_secret,
                access_token=self.cred.access_token),now_ms=now)
    def snapshot(self, utc_ms):
        fresh=self.terminal is None and self.s.phase=="STREAM" and self.t is not None and self.s.quote.snapshot(utc_ms)["quoteValid"]
        return {"status":self.terminal or self.s.phase,"observedUTCms":utc_ms,
                "freshQuote":bool(fresh),"validQuoteUpdatesThisRun":self.valid_updates,
                "connectionGeneration":self.s.generation,"signal":"WAIT","executable":False,
                "researchEligible":False,"rawPricesPersisted":self.archive is not None,"tradingEnabled":False}
    def stop(self, reason, utc_ms):
        self.terminal=reason;self._close();self.s._block()
        self.store.write(self.snapshot(utc_ms))
    def step(self, *, now, utc_ms):
        if self.terminal:return
        integer(utc_ms,1,MAX_MS)
        if self.store.stopped():
            self.stop("OWNER_STOP",utc_ms);return
        if not self.lease.valid(utc_ms//1000) or not isinstance(self.cred,Credentials):
            self.stop("AUTHORIZATION_OR_TOKEN_LEASE_BLOCKED",utc_ms);return
        phase_before=self.s.phase
        try:
            cmds=self.s.tick(now=now)
            if self.s.phase in ("BACKOFF","BLOCKED"):self._close()
            self._send(cmds,now)
            if self.pending and now-self.pending[3]>=20000:
                raise ValueError("history timeout")
            if self.archive is not None and self.s.phase=="STREAM" and self.pending is None and now>=self.next_history:
                tf=list(PERIODS)[self.history_index]
                width=PERIODS[tf][1]*60000
                end=utc_ms//width*width-1;start=end+1-64*width
                self.t.send("ProtoOAGetTrendbarsReq",dict(ctidTraderAccountId=self.s.account,
                    symbolId=self.s.symbol,period=PERIODS[tf][0],fromTimestamp=start,toTimestamp=end),now_ms=now)
                self.pending=(tf,start,end,now)
            if self.t is not None:
                event=self.t.receive(timeout=0.25)
                if event:
                    kind=event["kind"];p=normalize(kind,event["payload"])
                    if kind=="ProtoOAGetTrendbarsRes":
                        if self.pending is None or self.s.phase!="STREAM":raise ValueError("unexpected history")
                        tf,a,b,_=self.pending
                        self.archive.ingest(p,tf=tf,start=a,end=b,received_ms=utc_ms)
                        self.pending=None;self.history_index=(self.history_index+1)%3
                        self.next_history=now+(900000 if self.history_index==0 else 1000)
                        self.s.last_rx=now
                    else:
                        self._send(self.s.receive(kind,p,generation=self.s.generation,now=now,utc_ms=utc_ms),now)
                    if self.s.phase=="BLOCKED":
                        self.stop("SESSION_REJECTED",utc_ms);return
                    if self.s.phase=="BACKOFF":self._close()
                    if kind=="ProtoOASpotEvent" and self.s.phase=="STREAM" and self.s.quote.snapshot(utc_ms)["quoteValid"]:
                        self.valid_updates+=1
        except (RuntimeError,OSError,ValueError,TypeError,AttributeError,KeyError):
            self._close()
            self.s.disconnect(now=now)
        if phase_before!=self.s.phase or self.last_write<0 or now-self.last_write>=5000:
            self.store.write(self.snapshot(utc_ms));self.last_write=now

def main():
    # Disabled mode does not read credentials or create a socket.
    gate=AuditGate(os.environ.get("CTRADER_STREAM_ENABLED")=="1",
        os.environ.get("CTRADER_APPROVAL_REFERENCE",""),os.environ.get("CTRADER_RIGHTS_REFERENCE",""),
        os.environ.get("CTRADER_OWNER_AUTH_REFERENCE",""))
    if not gate.ready():
        print(json.dumps({"status":"DISABLED","signal":"WAIT","executable":False}));return
    # Private disk only; no deployment or secret provisioning here.
    try:
        root=pathlib.Path(os.environ["CTRADER_PRIVATE_DIR"])
        if not root.is_absolute() or not root.resolve().is_relative_to("/var/data") or root.resolve()==pathlib.Path("/var/data"):
            raise ValueError("private disk path required")
        store=StatusFile(root)
        lease=Lease(gate,int(os.environ["CTRADER_LEASE_UNTIL"]),int(os.environ["CTRADER_TOKEN_EXPIRES"]))
        cred=Credentials(os.environ["CTRADER_CLIENT_ID"],os.environ["CTRADER_CLIENT_SECRET"],os.environ["CTRADER_ACCESS_TOKEN"])
        worker=Worker(lease,cred,account=int(os.environ["CTRADER_DEMO_ACCOUNT_ID"]),
            symbol=int(os.environ["CTRADER_SYMBOL_ID"]),digits=int(os.environ["CTRADER_SYMBOL_DIGITS"]),
            name=os.environ.get("CTRADER_SYMBOL_NAME","XAUUSD"),store=store)
        stop=False
        def finish(*_):
            nonlocal stop
            stop=True
        signal.signal(signal.SIGTERM,finish);signal.signal(signal.SIGINT,finish)
        try:
            while not stop and worker.terminal is None:
                worker.step(now=max(1,int(time.monotonic()*1000)),utc_ms=int(time.time()*1000))
                time.sleep(0.1 if worker.t is not None else 1)
        finally:
            if worker.terminal is None:worker.stop("PROCESS_STOPPED",int(time.time()*1000))
    except Exception:
        print(json.dumps({"status":"PRIVATE_WORKER_BLOCKED","signal":"WAIT","executable":False}))
if __name__=="__main__":main()
