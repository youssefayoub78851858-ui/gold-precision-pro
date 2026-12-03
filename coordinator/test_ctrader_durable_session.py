import tempfile
import pathlib
import unittest
from cryptography.fernet import Fernet
from ctrader_durable_session import AuthorizedVault,ClosedArchive,ManagedSession
from ctrader_connection_prep import Evidence
from ctrader_continuous_worker import StatusFile
from ctrader_demo_audit import AuditGate
from ctrader_demo_transport import DemoTransport
from test_ctrader_demo_transport import Fake
T=1800000000000
def token(n):return dict(accessToken="fixture_access_"+str(n),refreshToken="fixture_refresh_"+str(n),tokenType="bearer",expiresIn=3600)
def bar(t):return dict(ctidTraderAccountId=1,symbolId=2,period=7,hasMore=False,trendbar=[dict(utcTimestampInMinutes=t//60000,low=400000000,deltaOpen=0,deltaClose=1,deltaHigh=1,volume=3)])
class DurableTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);self.p=pathlib.Path(d.name)
        self.key=Fernet.generate_key();self.e=Evidence(True,True,True,True,True,True)
        self.v=AuthorizedVault(self.p/"vault",self.key,evidence=self.e)
        self.v.import_grant(token(1),scope="accounts",now=T//1000)
        self.a=ClosedArchive(self.p/"archive",account=1,symbol=2,digits=2)
        self.addCleanup(self.a.close)
    def test_pending_rotation_and_failure(self):
        calls=[]
        def exchange(r):
            calls.append(r)
            self.assertEqual(self.v.status()["status"],"pending")
            return token(2)
        self.assertEqual(self.v.rotate(exchange,now=T//1000+3300),"ROTATED")
        self.assertEqual(self.v.access(now=T//1000+3300).access,"fixture_access_2")
        self.assertEqual(len(calls),1)
        self.assertEqual(self.v.rotate(lambda r:None,now=T//1000+6600),"REAUTHORIZE")
        self.assertEqual(self.v.status()["status"],"blocked")
    def test_archive_restart_revision(self):
        t=T//900000*900000-900000
        def ingest(p):return self.a.ingest(p,tf="M15",start=t,end=t+899999,received_ms=t+900000)
        self.assertEqual(ingest(bar(t))["counts"]["M15"],1)
        self.assertEqual(ingest(bar(t))["counts"]["M15"],1)
        bad=bar(t);bad["trendbar"][0]["volume"]=4
        with self.assertRaises(ValueError):ingest(bad)
        b=ClosedArchive(self.p/"archive",account=1,symbol=2,digits=2)
        try:self.assertEqual(b.summary()["counts"]["M15"],1)
        finally:b.close()
        self.assertFalse(self.a.summary()["researchEligible"])
    def test_managed_rotation_closes_socket(self):
        sockets=[]
        def factory(g):
            f=Fake();sockets.append(f);return DemoTransport(g,factory=lambda:f)
        m=ManagedSession(vault=self.v,archive=self.a,gate=AuditGate(True,"approved fixture","rights fixture","owner fixture"),
            until=T//1000+7200,client_id="fixture_id",client_secret="fixture_secret",
            store=StatusFile(self.p/"status"),account=1,symbol=2,digits=2,
            exchange=lambda r:token(2),transport_factory=factory)
        m.step(now=1,utc_ms=T)
        self.assertEqual(len(sockets),1)
        m.step(now=2,utc_ms=T+3300000)
        self.assertTrue(sockets[0].closed)
        self.assertEqual(len(sockets),2)
        sockets[-1].reply(2101,{})
        m.step(now=3,utc_ms=T+3300000)
        self.assertEqual(sockets[-1].sent[-1]["payload"]["accessToken"],"fixture_access_2")
        m.stop("TEST_STOP",T+3300000)
