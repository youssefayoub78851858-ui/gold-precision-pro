"""Private managed worker entrypoint. Explicit opt-in, no default market calls."""
import fcntl
import json
import os
import pathlib
import signal
import time
from ctrader_connection_prep import Evidence
from ctrader_demo_audit import AuditGate
from ctrader_continuous_worker import StatusFile
from ctrader_durable_session import AuthorizedVault, ClosedArchive, ManagedSession

def enabled(env):
    return env.get("CTRADER_MANAGED_ENABLED")=="1"

def main(env=None):
    env=os.environ if env is None else env
    if not enabled(env):
        print(json.dumps({"status":"DISABLED","signal":"WAIT","executable":False}));return
    fd=None;archive=None;session=None
    try:
        gate=AuditGate(True,env.get("CTRADER_APPROVAL_REFERENCE",""),env.get("CTRADER_RIGHTS_REFERENCE",""),env.get("CTRADER_OWNER_AUTH_REFERENCE",""))
        evidence=Evidence(gate.ready(),bool(gate.data_rights_reference),
            env.get("CTRADER_PRIVATE_CALLBACK_VERIFIED")=="1",env.get("CTRADER_STATE_ECHO_VERIFIED")=="1",
            env.get("CTRADER_DEMO_ACCOUNT_VERIFIED")=="1",gate.ready())
        if not evidence.ready():raise PermissionError("approval evidence missing")
        until=int(env["CTRADER_LEASE_UNTIL"]);sec=int(time.time())
        if not sec<until<=sec+604800:raise PermissionError("invalid lease")
        root=pathlib.Path(env["CTRADER_PRIVATE_DIR"])
        if not root.is_absolute() or root!=root.resolve() or not root.is_relative_to("/var/data") or root==pathlib.Path("/var/data"):
            raise ValueError("private disk path required")
        store=StatusFile(root)
        if store.stopped():raise PermissionError("owner stop")
        fd=os.open(root/"worker.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        identity=dict(account=int(env["CTRADER_DEMO_ACCOUNT_ID"]),symbol=int(env["CTRADER_SYMBOL_ID"]),digits=int(env["CTRADER_SYMBOL_DIGITS"]))
        vault=AuthorizedVault(root/"vault",env["CTRADER_VAULT_KEY"].encode(),evidence=evidence)
        if vault.status()["status"]!="ready":
            store.write({"status":"REAUTHORIZE","signal":"WAIT","executable":False,"observedUTCms":int(time.time()*1000),"freshQuote":False});return
        archive=ClosedArchive(root/"archive",**identity)
        session=ManagedSession(vault=vault,archive=archive,gate=gate,until=until,
            client_id=env["CTRADER_CLIENT_ID"],client_secret=env["CTRADER_CLIENT_SECRET"],store=store,**identity)
        stopped=False
        def stop(*_):
            nonlocal stopped
            stopped=True
        signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
        while not stopped and not session.terminal:
            session.step(now=max(1,int(time.monotonic()*1000)),utc_ms=int(time.time()*1000))
            time.sleep(0.2)
    except Exception:
        print(json.dumps({"status":"PRIVATE_WORKER_BLOCKED","signal":"WAIT","executable":False}))
    finally:
        if session and not session.terminal:session.stop("PROCESS_STOPPED",int(time.time()*1000))
        if archive:archive.close()
        if fd is not None:os.close(fd)

if __name__=="__main__":main()
