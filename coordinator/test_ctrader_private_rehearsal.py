import tempfile
import unittest
from urllib.parse import urlsplit,parse_qs,urlencode
from cryptography.fernet import Fernet
from ctrader_private_rehearsal import PrivateRehearsal
from ctrader_connection_prep import REDIRECT
from test_ctrader_demo_transport import Fake
from test_ctrader_connection_prep import Fake as HTTP
T=1800000000000

class PrivateTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.dir=d.name;self.key=Fernet.generate_key();self.sockets=[];self.http=[]
        self.fail_refresh=False
        def sock():
            f=Fake();self.sockets.append(f);return f
        def http(*a,**kw):
            n=len(self.http)+1
            f=HTTP(status=500 if self.fail_refresh else 200,data=dict(accessToken=f"fixture_access_{n}",refreshToken=f"fixture_refresh_{n}",expiresIn=3600,tokenType="bearer"))
            self.http.append(f);return f
        self.args=dict(directory=self.dir,key=self.key,http_factory=http,socket_factory=sock,account=1,symbol=2,digits=2)
        self.p=PrivateRehearsal(**self.args)
    def authorize(self):
        u=self.p.begin(owner_session="owner",now=T//1000)
        state=parse_qs(urlsplit(u).query)["state"][0]
        self.p.complete(REDIRECT+"?"+urlencode(dict(state=state,code="fixture_code")),owner_session="owner",now=T//1000)
    def test_full_cycle(self):
        self.p.step(now_ms=1,utc_ms=T)
        self.assertEqual(self.sockets,[])
        self.authorize()
        self.p.step(now_ms=2,utc_ms=T)
        self.assertEqual(len(self.sockets),1)
        self.sockets[-1].reply(2101,{})
        self.p.step(now_ms=3,utc_ms=T)
        self.assertEqual(self.sockets[-1].sent[-1]["payload"]["accessToken"],"fixture_access_1")
        self.p.step(now_ms=4,utc_ms=T+3300000)
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(len(self.sockets),2)
        self.sockets[-1].reply(2101,{})
        self.p.step(now_ms=5,utc_ms=T+3300000)
        self.assertEqual(self.sockets[-1].sent[-1]["payload"]["accessToken"],"fixture_access_2")
        self.assertNotIn("fixture_",repr(self.p.status()))
        self.assertFalse(self.p.status()["executable"])
        self.p.stop()
        self.assertTrue(self.sockets[-1].closed)
    def test_refresh_failure(self):
        self.authorize();self.p.step(now_ms=1,utc_ms=T)
        self.fail_refresh=True
        self.p.step(now_ms=2,utc_ms=T+3300000)
        self.assertTrue(self.sockets[0].closed)
        self.assertEqual(self.p.status()["vaultState"],"blocked")
        self.p.step(now_ms=3,utc_ms=T+3400000)
        self.assertEqual(len(self.http),2)
    def test_restart(self):
        self.authorize()
        self.p.stop()
        p=PrivateRehearsal(**self.args)
        p.step(now_ms=1,utc_ms=T)
        self.assertEqual(len(self.http),1)
        self.assertTrue(p.status()["runtimePresent"])
        p.stop()
