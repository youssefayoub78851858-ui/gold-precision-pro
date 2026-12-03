"""Metadata-only cTrader status reader. Never opens vault or prices."""
import json
import os
import stat
import pathlib

STATES={"IDLE","APP","ACCOUNTS","ACCOUNT","SYMBOLS","DETAIL","SUBSCRIBE","STREAM","BACKOFF","BLOCKED",
"OWNER_STOP","OWNER_OR_LEASE_STOP","AUTHORIZATION_OR_TOKEN_LEASE_BLOCKED","SESSION_REJECTED",
"PROCESS_STOPPED","REAUTHORIZE","PRIVATE_SESSION_BLOCKED","ROTATION"}
def read_status(directory,*,now_ms):
    out={"provider":"CTRADER","status":"WAIT_NOT_CONNECTED","signal":"WAIT","executable":False,
         "researchEligible":False,"freshQuote":False,"validQuoteUpdates":None}
    if not directory:return out
    try:
        p=pathlib.Path(directory)
        if not p.is_absolute() or p.resolve()!=p:raise ValueError()
        st=p.lstat()
        if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077:raise ValueError()
        fd=os.open(p/"status.json",os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd,"rb") as f:
            st=os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o077 or st.st_size>8192:raise ValueError()
            data=json.loads(f.read(8193))
        if data.get("signal")!="WAIT" or data.get("executable") is not False or data.get("status") not in STATES:raise ValueError()
        stamp=data.get("observedUTCms")
        if type(stamp) is not int or type(now_ms) is not int or not 0<=now_ms-stamp<=15000:
            return dict(out,status="WAIT_STALE")
        n=data.get("validQuoteUpdatesThisRun")
        return dict(out,status=data["status"],freshQuote=data["status"]=="STREAM" and data.get("freshQuote") is True and now_ms-stamp<=5000,
                    validQuoteUpdates=n if type(n) is int and 0<=n<=1000000000 else None)
    except FileNotFoundError:return out
    except (OSError,ValueError,TypeError,AttributeError):return dict(out,status="WAIT_STATUS_INVALID")
