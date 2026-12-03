"""cTrader HTTPS/OAuth transport preparation. No automatic activation.
All tests use synthetic credentials and fake HTTP connections. No web route.
"""
import hmac
import http.client
import json
import secrets
import ssl
from dataclasses import dataclass
from threading import Lock
from urllib.parse import urlencode, parse_qs, urlsplit

AUTH = "https://id.ctrader.com/my/settings/openapi/grantingaccess/"
TOKEN_HOST = "openapi.ctrader.com"
DEMO_HOST = "demo.ctraderapi.com"
DEMO_PORT = 5035
# Proposed exact redirect, not registered or deployed. No public callback yet.
REDIRECT = "https://gold-precision-v3-review-demo.onrender.com/oauth/ctrader/callback"
MAX_BODY = 65536

@dataclass(frozen=True)
class Evidence:
    application_approved: bool = False
    rights_verified: bool = False
    callback_registered_and_private: bool = False
    provider_state_echo_verified: bool = False
    demo_account_verified: bool = False
    activation_authorized: bool = False
    def ready(self):
        return all(v is True for v in vars(self).values())

def _string(value):
    if not isinstance(value,str) or not 1 <= len(value) <= 8192 or any(c.isspace() or ord(c)<33 for c in value):
        raise ValueError("invalid credential or session input")
    return value

class CallbackRehearsal:
    """One-time, owner-session-bound state. Provider echo must be verified separately."""
    def __init__(self):
        self._lock = Lock()
        self._pending = None
    def begin(self, client_id, *, owner_session, now, evidence=Evidence()):
        if not evidence.ready():
            raise PermissionError("cTrader activation not authorized")
        _string(client_id); _string(owner_session)
        if type(now) is not int or now < 0: raise ValueError("invalid clock")
        with self._lock:
            state = secrets.token_urlsafe(32)
            self._pending = (state, owner_session, now+300)
        return AUTH + "?" + urlencode({"client_id":client_id,"redirect_uri":REDIRECT,
                    "scope":"accounts","product":"web","state":state})
    def consume(self, callback_url, *, owner_session, now):
        if type(now) is not int or now < 0: raise ValueError("invalid clock")
        try:
            u=urlsplit(callback_url)
            if u._replace(query="",fragment="").geturl()!=REDIRECT or u.fragment:
                raise ValueError()
            q=parse_qs(u.query,strict_parsing=True,max_num_fields=4)
            if set(q)!={"code","state"} or any(len(v)!=1 for v in q.values()):
                raise ValueError()
            code=_string(q["code"][0]); state=_string(q["state"][0]); _string(owner_session)
        except (ValueError,TypeError,AttributeError):
            raise ValueError("invalid callback") from None
        with self._lock:
            p=self._pending
            if p is None or not p[2]-300 <= now <= p[2] or not hmac.compare_digest(p[0],state) or not hmac.compare_digest(p[1],owner_session):
                raise ValueError("callback session expired or mismatch")
            self._pending=None
            return code

class TokenTransport:
    """Fixed-host HTTPS; no redirects, proxy routing, logging, retries or order operations.
    Constructing it does not connect. Explicit evidence gate is checked before secrets.
    """
    def __init__(self, evidence=Evidence(), *, connection_factory=http.client.HTTPSConnection):
        self._evidence=evidence
        self._factory=connection_factory
    def exchange(self, *, client_id, client_secret, code=None, refresh_token=None):
        if not self._evidence.ready():
            raise PermissionError("cTrader activation not authorized")
        if (code is None)==(refresh_token is None):
            raise ValueError("exactly one grant required")
        params={"client_id":_string(client_id),"client_secret":_string(client_secret)}
        if code is not None:
            method="GET"
            params.update(grant_type="authorization_code",code=_string(code),redirect_uri=REDIRECT)
        else:
            method="POST"
            params.update(grant_type="refresh_token",refresh_token=_string(refresh_token))
        con=None
        try:
            con=self._factory(TOKEN_HOST,443,timeout=8,context=ssl.create_default_context())
            con.request(method,"/apps/token?"+urlencode(params),headers={"Accept":"application/json","Content-Type":"application/json","Cache-Control":"no-store"})
            response=con.getresponse()
            if response.status != 200:
                raise ValueError()
            raw=response.read(MAX_BODY+1)
            if len(raw)>MAX_BODY: raise ValueError()
            data=json.loads(raw)
            if not isinstance(data,dict) or data.get("errorCode") or data.get("error"):
                raise ValueError()
            return data
        except Exception:
            raise RuntimeError("token exchange failed; do not blindly retry") from None
        finally:
            if con is not None:
                try: con.close()
                except Exception: pass

def status():
    return {"status":"WAIT_APPROVAL","signal":"WAIT","executable":False,"liveEnabled":False,
            "providerRequestsMade":0,"callbackDeployed":False,"demoSocketConnected":False}
