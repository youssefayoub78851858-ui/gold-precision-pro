"""Standby-only launcher for cTrader private child on the same coordinator disk.
No provider calls, no automatic restart, no secret logging.
"""
import os
import pathlib
import subprocess

FLAGS=("CTRADER_MANAGED_ENABLED","CTRADER_PRIVATE_CALLBACK_VERIFIED","CTRADER_STATE_ECHO_VERIFIED","CTRADER_DEMO_ACCOUNT_VERIFIED")
FIELDS=("CTRADER_APPROVAL_REFERENCE","CTRADER_RIGHTS_REFERENCE","CTRADER_OWNER_AUTH_REFERENCE","CTRADER_LEASE_UNTIL",
"CTRADER_PRIVATE_DIR","CTRADER_DEMO_ACCOUNT_ID","CTRADER_SYMBOL_ID","CTRADER_SYMBOL_DIGITS","CTRADER_CLIENT_ID","CTRADER_CLIENT_SECRET","CTRADER_VAULT_KEY")
def launch(*,mode,env=None,spawn=None):
    source=os.environ if env is None else env
    if mode!="standby" or source.get("CUTOVER_MODE","standby")!="standby" or any(source.get(k)!="1" for k in FLAGS):
        return None
    if source.get("CTRADER_SHARED_COORDINATOR_APPROVED")!="1":return None
    # No coexistence with another active collection worker until separately reviewed.
    if source.get("PRIVATE_EODHD_REVIEW_WORKER_ENABLED")=="1" or source.get("GPP_BIQUOTE_PRIVATE_FORWARD_ARCHIVE")=="APPROVED_READONLY_PRIVATE_NO_TRADING":
        return None
    if any(not isinstance(source.get(k),str) or not source[k].strip() for k in FIELDS):return None
    root=pathlib.Path(source["CTRADER_PRIVATE_DIR"])
    # Dedicated subtree, separate from existing gold-live and BiQuote archives.
    if root!=pathlib.Path("/var/data/ctrader-private") or root.resolve()!=root:return None
    if (root/"STOP").exists():return None
    child={k:source[k] for k in FLAGS+FIELDS}
    child["PATH"]=os.defpath
    script=pathlib.Path(__file__).resolve().with_name("ctrader_managed_entrypoint.py")
    return (subprocess.Popen if spawn is None else spawn)(
        ["/opt/ctrader-venv/bin/python",str(script)],cwd=str(script.parent),env=child,
        stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,close_fds=True)

def stop(process):
    if process is None or process.poll() is not None:return
    process.terminate()
    try:process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        process.kill();process.wait(timeout=5)
