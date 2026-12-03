"""Offline OAuth lifecycle rehearsal. No network, secrets from environment, or trading.
A future private transport and durable token vault must be reviewed before activation.
"""
from dataclasses import dataclass, field
from threading import Lock

REFRESH_MARGIN = 300

@dataclass(frozen=True)
class Tokens:
    access: str = field(repr=False)
    refresh: str = field(repr=False)
    expires_at: int = 0

def decode(response, now):
    if type(now) is not int or now < 0:
        raise ValueError("invalid clock")
    if not isinstance(response, dict) or response.get("errorCode") or response.get("error"):
        raise ValueError("token response rejected")
    if response.get("tokenType") != "bearer":
        raise ValueError("invalid token type")
    a, r, ttl = (response.get(k) for k in ("accessToken", "refreshToken", "expiresIn"))
    if any(not isinstance(v, str) or not 1 <= len(v) <= 8192 or any(c.isspace() for c in v) for v in (a,r)):
        raise ValueError("invalid token")
    if type(ttl) is not int or not 0 < ttl <= 31536000:
        raise ValueError("invalid expiry")
    return Tokens(a, r, now + ttl)

class OfflineOAuth:
    """Injected mock exchange only. No actual credentials, URL or HTTP implementation.
    Never retries a potentially consumed one-use authorization or refresh token.
    """
    def __init__(self, mock_exchange):
        self._exchange = mock_exchange
        self._lock = Lock()
        self._tokens = None
        self._blocked = False
    def _request(self, params, now):
        try:
            candidate = decode(self._exchange(params), now)
            if self._tokens is not None and (candidate.refresh == self._tokens.refresh
                                           or candidate.access == self._tokens.access):
                raise ValueError("rotation not confirmed")
            self._tokens = candidate
        except Exception:
            self._tokens = None
            self._blocked = True
    def authorize(self, code, *, scope, now):
        with self._lock:
            if scope != "accounts" or self._blocked or self._tokens is not None:
                return self._status("AUTHORIZATION_BLOCKED")
            if not isinstance(code, str) or not code or any(c.isspace() for c in code):
                return self._status("INVALID_CODE")
            self._request({"grant_type":"authorization_code","code":code},now)
            return self._status("MOCK_AUTHORIZED" if self._tokens else "REAUTHORIZE_REQUIRED")
    def refresh_if_due(self, *, now):
        with self._lock:
            if self._blocked or self._tokens is None:
                return self._status("REAUTHORIZE_REQUIRED")
            if type(now) is not int or now < 0:
                return self._status("INVALID_CLOCK")
            if now < self._tokens.expires_at - REFRESH_MARGIN:
                return self._status("NOT_DUE")
            self._request({"grant_type":"refresh_token","refresh_token":self._tokens.refresh},now)
            return self._status("MOCK_ROTATED" if self._tokens else "REAUTHORIZE_REQUIRED")
    def invalidate(self):
        with self._lock:
            self._tokens = None
            self._blocked = True
            return self._status("REAUTHORIZE_REQUIRED")
    def _status(self, status):
        return {"status":status,"scope":"accounts","expiresAt":self._tokens.expires_at if self._tokens else None,
                "signal":"WAIT","executable":False,"liveEnabled":False,"providerRequestsMade":0,
                "durableVaultReady":False}
