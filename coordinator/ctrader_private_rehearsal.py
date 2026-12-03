"""End-to-end offline private runtime lifecycle. No actual network or secrets."""
from ctrader_token_vault import Vault
from ctrader_connection_prep import CallbackRehearsal, TokenTransport, Evidence
from ctrader_runtime_rehearsal import RuntimeRehearsal

_FIXTURE_EVIDENCE=Evidence(True,True,True,True,True,True)

class PrivateRehearsal:
    """Injected fake HTTP and WebSocket factories only, generated fixture tokens.
    No real activation path, no automatic scheduler, no public callback.
    """
    def __init__(self, *, directory, key, http_factory, socket_factory, account, symbol, digits):
        self.vault=Vault(directory,key)
        self.callback=CallbackRehearsal()
        self.http=TokenTransport(_FIXTURE_EVIDENCE,connection_factory=http_factory)
        self.socket_factory=socket_factory
        self.identity=dict(account=account,symbol=symbol,digits=digits)
        self.runtime=None
        self._token=None
        self.stopped=False
    def begin(self, *, owner_session, now):
        if self.stopped or self.vault.status()["status"]!="empty":
            raise PermissionError("authorization blocked")
        return self.callback.begin("fixture_client",owner_session=owner_session,now=now,evidence=_FIXTURE_EVIDENCE)
    @staticmethod
    def _fixture_response(response):
        if not isinstance(response,dict) or any(not isinstance(response.get(k),str) or not response[k].startswith("fixture_") for k in ("accessToken","refreshToken")):
            raise ValueError("fixture response required")
        return response
    def complete(self, callback_url, *, owner_session, now):
        if self.stopped or self.vault.status()["status"]!="empty":raise PermissionError("authorization blocked")
        code=self.callback.consume(callback_url,owner_session=owner_session,now=now)
        if not code.startswith("fixture_"):raise ValueError("fixture code required")
        response=self._fixture_response(self.http.exchange(client_id="fixture_client",client_secret="fixture_secret",code=code))
        self.vault.initialize_fixture(response,scope="accounts",now=now)
    def _close(self):
        if self.runtime:self.runtime.stop()
        self.runtime=None;self._token=None
    def step(self, *, now_ms, utc_ms):
        if self.stopped:return
        now=utc_ms//1000
        try:
            status=self.vault.status()
            if status["status"]!="ready":self._close();return
            if now>=status["expiresAt"]-300:
                self._close()
                result=self.vault.refresh_fixture_if_due(lambda p:self._fixture_response(self.http.exchange(
                    client_id="fixture_client",client_secret="fixture_secret",refresh_token=p["refresh_token"])),now=now)
                if result!="MOCK_ROTATED":return
            token=self.vault.fixture_access(now=now)
            if token!=self._token or self.runtime is None:
                self._close()
                self.runtime=RuntimeRehearsal(socket_factory=self.socket_factory,fixture_token=token,**self.identity)
                self._token=token
            self.runtime.step(now=now_ms,utc_ms=utc_ms)
            if self.runtime.s.phase=="BLOCKED":
                self.vault.invalidate();self._close()
        except (ValueError,RuntimeError,PermissionError,OSError):
            self._close()
    def stop(self):
        self.stopped=True;self._close()
    def status(self):
        return {"status":"OFFLINE_PRIVATE_REHEARSAL","vaultState":self.vault.status()["status"],
                "runtimePresent":self.runtime is not None,"signal":"WAIT","executable":False,
                "realConnectionEnabled":False,"providerRequestsMade":0,"deployed":False}
