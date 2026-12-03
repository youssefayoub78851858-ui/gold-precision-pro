"""Standby is the default; LIVE requires separate operator approval and handoff gates."""
import hmac,json,os,signal,threading,sys,pathlib
import datetime
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
pause_path=os.path.join(os.environ.get('DATA_DIR','/var/data/gold-live'),'PAUSE_LIVE')
mode='standby' if os.path.exists(pause_path) else os.environ.get('CUTOVER_MODE','standby')
if mode=='live':
 os.execv(sys.executable,[sys.executable,os.path.join(os.path.dirname(__file__),'supervise.py')])
if mode!='standby':raise SystemExit('Unknown CUTOVER_MODE')
token=os.environ.get('BROKER_TOKEN','')
if len(token)<32:raise SystemExit('Strong internal token required')
from eodhd_private_readiness import read_private_status
from eodhd_review_monitor import poll_private_review
from private_review_watchdog import read_audit_state,run_until_stopped
from paper_admission_gate import assess_paper_gate
from fxcm_mobile_readiness import read_fxcm_review_status
from private_eodhd_worker import launch_review_worker,stop_review_worker
# BiQuote is public read-only, isolated from broker and trade interfaces.
# Its optional probe is imported without executing any provider requests.
from biquote_24h_observer import observe_24h, AUTHORIZATION_ENV, AUTHORIZATION_VALUE
from biquote_public_one_shot import one_shot_probe
from biquote_private_forward_vault import (
    START as FORWARD_START, APPROVAL_ENV as FORWARD_APPROVAL_ENV,
    APPROVAL as FORWARD_APPROVAL, ingest as forward_ingest,
    load_vault as load_forward_vault,
    inspect_vault_metadata as inspect_forward_snapshot,
)
from biquote_forward_shadow_review import shadow_review as forward_shadow_review
from biquote_seven_day_review import (
    run_seven_days, SEVEN_DAY_ENV, SEVEN_DAY_VALUE,
    RENEWAL_START_ENV,
)
from ultimate_batch_acceptance import review_batch as four_stage_batch_review
from xauusd_feed_gate import parse_utc
from ctrader_status_reader import read_status as ctrader_status
from ctrader_shared_launcher import launch as launch_ctrader, stop as stop_ctrader
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*_):pass
 def do_GET(self):
  if self.path=='/api/v3/monitor/dashboard':
   page=os.path.join(os.path.dirname(__file__),'private_mobile_dashboard.html')
   with open(page,'rb') as f:data=f.read()
   self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8')
   self.send_header('Cache-Control','no-store')
   self.send_header('Content-Security-Policy',"default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
   self.send_header('X-Content-Type-Options','nosniff')
   self.send_header('Referrer-Policy','no-referrer')
   self.end_headers();self.wfile.write(data);return
  authenticated=hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode())
  health=authenticated and self.path=='/health'
  feed_ready=authenticated and self.path=='/api/v3/eodhd/readiness'
  monitor_ready=authenticated and self.path=='/api/v3/monitor/status'
  viewer_secret=os.environ.get('MONITOR_READONLY_TOKEN','')
  viewer_authorized=(self.path=='/api/v3/monitor/status'
    and len(viewer_secret)>=32 and not hmac.compare_digest(viewer_secret,token)
    and hmac.compare_digest(self.headers.get('X-Monitor-Viewer','').encode(),viewer_secret.encode()))
  status=401 if not (authenticated or viewer_authorized) else 200 if health or feed_ready or monitor_ready or viewer_authorized else 503
  body={'status':'standby','providerAccess':False,'paperRunning':False} if health else {'status':'error','message':'Unauthorized' if not authenticated else 'Coordinator awaiting approved cutover'}
  if authenticated and self.path=='/api/v3/research':body={'engine':'V3','signal':'WAIT','executable':False,'dataStatus':'STANDBY','reason':'Coordinator in standby; provider access disabled'}
  if feed_ready:body=read_private_status(os.environ.get('DATA_DIR','/var/data/gold-live'))
  if monitor_ready or viewer_authorized:
   now=datetime.datetime.now(datetime.timezone.utc)
   body=poll_private_review(audit_root,now)
   body['audit']=read_audit_state(audit_root,now,enabled=audit_enabled)
   body['paperGate']=assess_paper_gate(body,body['audit'])
   body['fxcmReview']=read_fxcm_review_status()
   cdir=os.environ.get('CTRADER_PRIVATE_DIR','')
   body['ctraderReview']=ctrader_status(cdir if cdir=='/var/data/ctrader-private' else '',now_ms=int(now.timestamp()*1000))
   if forward_capture_enabled:
    try:
     # One atomically replaced, checksum-verified owner-only snapshot.
     # No raw price/quote record enters the HTTP response or Render logs.
     sealed=load_forward_vault(forward_vault_dir)
     metadata=inspect_forward_snapshot(sealed,now_utc=now)
     body['biquotePrivateForwardVault']=metadata
     # The V3 analysis and four-stage gate reuse the identical captured
     # history, avoiding false "contradictory count" errors during writes.
     body['biquoteForwardShadow']=forward_shadow_review(
         forward_vault_dir,now_utc=now,
         vault_metadata=metadata,sealed_vault=sealed)
     # Four-stage acceptance reuses the SAME owner-authenticated status.
     # No extra HTTP calls, vault writes, broker order or second V3 run.
     body['ultimateFourStageBatch']=four_stage_batch_review(
         forward_vault_dir,
         vault_metadata=body['biquotePrivateForwardVault'],
         shadow_status=body['biquoteForwardShadow'],
         now_utc=now)
    except (OSError,ValueError,TypeError):
     body['biquotePrivateForwardVault']={'status':'VAULT_METADATA_UNAVAILABLE',
                                         'signal':'WAIT','executable':False}
     body['biquoteForwardShadow']={'mode':'BIQUOTE_PRIVATE_FORWARD_V3_SHADOW_ONLY',
        'signal':'WAIT','executable':False,'paperOrdersAllowed':False,
        'tradeEligible':False,'researchEligible':False,'brokerOrdersSent':0,
        'sourceRequestsMade':0,'technicalWatch':'NONE','approvedDirection':'NONE',
        'signalReady':False,'reasonCodes':['VAULT_UNAVAILABLE_OR_TAMPERED']}
  data=json.dumps(body).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
audit_root=os.environ.get('DATA_DIR','/var/data/gold-live')
audit_enabled=os.environ.get('PRIVATE_REVIEW_AUDIT_ENABLED')=='1'
audit_stop=threading.Event()
# Only the explicit review opt-in starts any BiQuote public GETs. This
# background monitor shares no state with strategy execution or paper trades.
# No source approval is read from vendor payloads. A 24h result still has WAIT.
biquote_review_enabled=(mode=='standby'
 and os.environ.get(AUTHORIZATION_ENV)==AUTHORIZATION_VALUE
 and bool(os.environ.get('GPP_BIQUOTE_REVIEW_START_UTC','').strip()))
forward_vault_dir=os.environ.get('GPP_BIQUOTE_FORWARD_VAULT_DIR','')
forward_capture_enabled=(biquote_review_enabled
 and os.environ.get(FORWARD_APPROVAL_ENV)==FORWARD_APPROVAL
 and forward_vault_dir.startswith('/var/data/')
 and '..' not in pathlib.Path(forward_vault_dir).parts)
# Seven-day review must be separately opted in; import or deployment alone
# never starts capture, and it cannot alter the live trading cutover.
biquote_seven_day_enabled=(forward_capture_enabled
 and os.environ.get(SEVEN_DAY_ENV)==SEVEN_DAY_VALUE)
def run_biquote_readonly_review():
 try:
  start=parse_utc(os.environ['GPP_BIQUOTE_REVIEW_START_UTC'])
  print('BIQUOTE_REVIEW24H_START '+json.dumps({'startUTC':start.isoformat(),
          'mode':'READONLY_STANDBY','signal':'WAIT','executable':False}),flush=True)
  # Capture and review are ONE worker using the SAME four GETs per slot;
  # never run a second archive polling thread alongside the review thread.
  if biquote_seven_day_enabled:
   # Original fixed start remains unchanged by default. A new, exact
   # seven-day anchor requires a SECOND reviewed opt-in in the worker.
   renewal=os.environ.get(RENEWAL_START_ENV,'').strip()
   anchor=parse_utc(renewal) if renewal else start
   result=run_seven_days(forward_vault_dir,anchor=anchor)
   print('BIQUOTE_SEVEN_DAY_REVIEW_FINISHED '+json.dumps({
       'status':result['status'],'windowsCompleted':result['windowsCompleted'],
       'signal':'WAIT','executable':False}),flush=True)
   return
  if forward_capture_enabled:
   if start < FORWARD_START:
    raise ValueError('FORWARD_CAPTURE_START_BEFORE_HOLDOUT')
   def archive_received(packet,received):
    return forward_ingest(forward_vault_dir,packet,
        received_utc=received.isoformat(timespec='milliseconds').replace('+00:00','Z'))
   def one_shared_poll():
    return one_shot_probe(private_snapshot_sink=archive_received)
   result=observe_24h(start,probe=one_shared_poll)
  else:
   result=observe_24h(start)
  print('BIQUOTE_REVIEW24H_FINISHED '+json.dumps({'samplesObserved':result['samplesObserved'],
          'completed24hWindow':result['completed24hWindow'],'signal':'WAIT',
          'executable':False}),flush=True)
 except Exception as error:
  # Never print provider payloads or any environment secrets.
  print('BIQUOTE_REVIEW24H_BLOCKED '+type(error).__name__,flush=True)
server=ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('BROKER_PORT','3110'))),Handler)
if audit_enabled:
 threading.Thread(target=run_until_stopped,args=(audit_root,audit_stop),
                  daemon=True,name='private-review-audit').start()
if biquote_review_enabled:
 threading.Thread(target=run_biquote_readonly_review,
                  daemon=True,name='biquote-public-24h-review').start()
# Explicitly disabled unless private review worker, source rights, connection and
# credentials are approved. Never auto-connect because a token already exists.
try:
 eodhd_worker=launch_review_worker(audit_root,mode=mode)
except (OSError,ValueError) as error:
 eodhd_worker=None
 print('EODHD private review worker blocked by local preflight',flush=True)
try:
 ctrader_worker=launch_ctrader(mode=mode)
except (OSError,ValueError):
 ctrader_worker=None
 print('cTrader private worker blocked by local preflight',flush=True)
def shutdown(*_):
 audit_stop.set()
 threading.Thread(target=server.shutdown,daemon=True).start()
signal.signal(signal.SIGTERM,shutdown)
try:server.serve_forever()
finally:
 audit_stop.set()
 stop_review_worker(eodhd_worker)
 stop_ctrader(ctrader_worker)
 server.server_close()
