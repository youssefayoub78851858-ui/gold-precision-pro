"""Private encrypted OAuth vault rehearsal; no provider or network calls.
Requires caller-provided Fernet key (never stored here). Linux private directory.
A committed pending marker precedes any mock exchange, so a crash blocks reuse.
"""
import json
import os
import sqlite3
import stat
from contextlib import contextmanager
from cryptography.fernet import Fernet, InvalidToken
from ctrader_oauth_rehearsal import Tokens, decode, REFRESH_MARGIN

class Vault:
    def __init__(self, directory, key):
        self._cipher = Fernet(key)
        self.path = os.path.join(os.fspath(directory), "ctrader-vault.sqlite3")
        os.makedirs(directory, mode=0o700, exist_ok=True)
        st = os.stat(directory, follow_symlinks=False)
        if not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
            raise ValueError("private owner-only directory required")
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
        try:
            st = os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077 or st.st_nlink != 1:
                raise ValueError("private owner-only file required")
        finally:
            os.close(fd)
        with self._tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS vault (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL, sealed BLOB)")
            db.execute("INSERT OR IGNORE INTO vault VALUES(1,'empty',NULL)")
    @contextmanager
    def _tx(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()
    def _seal(self, t):
        return self._cipher.encrypt(json.dumps({"a":t.access,"r":t.refresh,"e":t.expires_at}, separators=(",",":")).encode())
    def _open(self, blob):
        try:
            d=json.loads(self._cipher.decrypt(blob))
            if type(d["e"]) is not int or d["e"] <= 0:
                raise ValueError()
            return decode({"accessToken":d["a"],"refreshToken":d["r"],"expiresIn":1,"tokenType":"bearer"}, d["e"]-1)
        except (InvalidToken, ValueError, KeyError, TypeError):
            raise ValueError("vault authentication failed") from None
    def initialize_fixture(self, response, *, scope, now):
        if scope != "accounts":
            raise ValueError("read-only scope required")
        token=decode(response,now)
        with self._tx() as db:
            if db.execute("SELECT state FROM vault WHERE id=1").fetchone()[0] != "empty":
                raise ValueError("vault is not empty")
            db.execute("UPDATE vault SET state='ready',sealed=? WHERE id=1",(self._seal(token),))
    def fixture_access(self, *, now):
        """Fixture-only accessor; never exposes actual provider tokens."""
        if type(now) is not int or now<0: raise ValueError("invalid clock")
        with self._tx() as db:
            state,blob=db.execute("SELECT state,sealed FROM vault WHERE id=1").fetchone()
            if state!="ready":raise ValueError("vault blocked")
            t=self._open(blob)
            if now>=t.expires_at or not t.access.startswith("fixture_") or not t.refresh.startswith("fixture_"):
                raise ValueError("expired or non-fixture token")
            return t.access
    def status(self):
        with self._tx() as db:
            state,blob=db.execute("SELECT state,sealed FROM vault WHERE id=1").fetchone()
            expiry=None
            if state=="ready":
                expiry=self._open(blob).expires_at
            return {"status":state,"expiresAt":expiry,"signal":"WAIT","executable":False,
                    "liveEnabled":False,"providerRequestsMade":0}
    def refresh_fixture_if_due(self, mock_exchange, *, now):
        if type(now) is not int or now<0:
            raise ValueError("invalid clock")
        with self._tx() as db:
            state,blob=db.execute("SELECT state,sealed FROM vault WHERE id=1").fetchone()
            if state!="ready":
                return "BLOCKED_REAUTHORIZE_OR_IN_PROGRESS"
            old=self._open(blob)
            if now < old.expires_at-REFRESH_MARGIN:
                return "NOT_DUE"
            db.execute("UPDATE vault SET state='pending',sealed=NULL WHERE id=1")
        # The pending marker is durable BEFORE a token may be consumed.
        try:
            new=decode(mock_exchange({"grant_type":"refresh_token","refresh_token":old.refresh}),now)
            if new.refresh==old.refresh or new.access==old.access:
                raise ValueError("rotation not confirmed")
            sealed=self._seal(new)
            with self._tx() as db:
                changed=db.execute("UPDATE vault SET state='ready',sealed=? WHERE id=1 AND state='pending'",(sealed,)).rowcount
                if changed!=1:
                    return "BLOCKED_REAUTHORIZE"
            return "MOCK_ROTATED"
        except Exception:
            with self._tx() as db:
                db.execute("UPDATE vault SET state='blocked',sealed=NULL WHERE id=1 AND state='pending'")
            return "BLOCKED_REAUTHORIZE"
    def invalidate(self):
        with self._tx() as db:
            db.execute("UPDATE vault SET state='blocked',sealed=NULL WHERE id=1")
