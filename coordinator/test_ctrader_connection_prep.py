import unittest
import json
from urllib.parse import urlsplit,parse_qs,urlencode
from ctrader_connection_prep import CallbackRehearsal,TokenTransport,Evidence,REDIRECT,TOKEN_HOST,status

OK=Evidence(True,True,True,True,True,True)
class Fake:
    def __init__(self,status=200,data=None):
        self.status=status;self.data=data if data is not None else {"accessToken":"fixture","refreshToken":"fixture2"}
        self.calls=[];self.closed=False
    def request(self,*args,**kw):self.calls.append((args,kw))
    def getresponse(self):return self
    def read(self,n):return json.dumps(self.data).encode()[:n]
    def close(self):self.closed=True

class Connection(unittest.TestCase):
    def test_default_gate(self):
        def denied(*a,**kw):self.fail("network forbidden")
        with self.assertRaises(PermissionError):TokenTransport(connection_factory=denied).exchange(client_id="x",client_secret="y",code="z")
        with self.assertRaises(PermissionError):CallbackRehearsal().begin("x",owner_session="owner",now=1)
        self.assertFalse(status()["executable"])
    def test_callback_scope_and_replay(self):
        c=CallbackRehearsal()
        url=c.begin("fixture",owner_session="owner",now=1,evidence=OK)
        q=parse_qs(urlsplit(url).query)
        self.assertEqual(q["scope"],["accounts"])
        self.assertEqual(q["redirect_uri"],[REDIRECT])
        cb=REDIRECT+"?"+urlencode({"code":"fixture_code","state":q["state"][0]})
        with self.assertRaises(ValueError):c.consume(cb,owner_session="other",now=2)
        with self.assertRaises(ValueError):c.consume(cb+"&code=second",owner_session="owner",now=2)
        self.assertEqual(c.consume(cb,owner_session="owner",now=2),"fixture_code")
        with self.assertRaises(ValueError):c.consume(cb,owner_session="owner",now=2)
    def test_expired_or_wrong_redirect(self):
        c=CallbackRehearsal()
        url=c.begin("fixture",owner_session="owner",now=1,evidence=OK)
        q=parse_qs(urlsplit(url).query)
        cb=REDIRECT+"?"+urlencode({"code":"x","state":q["state"][0]})
        with self.assertRaises(ValueError):c.consume(cb.replace("https://","http://"),owner_session="owner",now=2)
        with self.assertRaises(ValueError):c.consume(cb,owner_session="owner",now=302)
    def test_fixed_host_and_grants(self):
        fake=Fake()
        def factory(host,port,**kw):
            self.assertEqual((host,port),(TOKEN_HOST,443))
            self.assertTrue(kw["context"].check_hostname)
            return fake
        t=TokenTransport(OK,connection_factory=factory)
        t.exchange(client_id="x",client_secret="secret+&",code="c")
        args,_=fake.calls[-1]
        self.assertEqual(args[0],"GET")
        self.assertEqual(parse_qs(urlsplit(args[1]).query)["client_secret"],["secret+&"])
        self.assertTrue(fake.closed)
        t.exchange(client_id="x",client_secret="s",refresh_token="r")
        self.assertEqual(fake.calls[-1][0][0],"POST")
        with self.assertRaises(ValueError):t.exchange(client_id="x",client_secret="s",code="c",refresh_token="r")
    def test_redirect_and_failure(self):
        for status in (301,302,429,500):
            fake=Fake(status=status)
            t=TokenTransport(OK,connection_factory=lambda *a,**kw:fake)
            with self.assertRaisesRegex(RuntimeError,"do not blindly retry"):
                t.exchange(client_id="x",client_secret="fixture_secret",code="c")
            self.assertEqual(len(fake.calls),1)
            self.assertTrue(fake.closed)
