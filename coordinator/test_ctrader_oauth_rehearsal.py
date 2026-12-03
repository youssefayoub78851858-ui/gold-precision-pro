import unittest
from concurrent.futures import ThreadPoolExecutor
from ctrader_oauth_rehearsal import OfflineOAuth, decode

def response(n=1,ttl=3600):
    return dict(accessToken=f"fixture_access_{n}",refreshToken=f"fixture_refresh_{n}",tokenType="bearer",expiresIn=ttl)

class OAuth(unittest.TestCase):
    def setup(self):
        calls=[]
        def exchange(params):
            calls.append(params.copy())
            return response(len(calls))
        return OfflineOAuth(exchange), calls
    def test_scope_and_exchange(self):
        o,c=self.setup()
        self.assertEqual(o.authorize("fake",scope="trading",now=0)["status"],"AUTHORIZATION_BLOCKED")
        self.assertEqual(c,[])
        result=o.authorize("fake",scope="accounts",now=0)
        self.assertEqual(result["status"],"MOCK_AUTHORIZED")
        self.assertFalse(result["executable"])
        self.assertNotIn("fixture_",repr(result))
        self.assertNotIn("fixture_",repr(decode(response(),0)))
    def test_refresh_rotation(self):
        o,c=self.setup()
        o.authorize("fake",scope="accounts",now=0)
        self.assertEqual(o.refresh_if_due(now=3299)["status"],"NOT_DUE")
        self.assertEqual(o.refresh_if_due(now=3300)["status"],"MOCK_ROTATED")
        self.assertEqual(c[-1]["refresh_token"],"fixture_refresh_1")
        o.refresh_if_due(now=6600)
        self.assertEqual(c[-1]["refresh_token"],"fixture_refresh_2")
    def test_concurrent_refresh(self):
        o,c=self.setup()
        o.authorize("fake",scope="accounts",now=0)
        with ThreadPoolExecutor(4) as pool:
            outcomes=list(pool.map(lambda _:o.refresh_if_due(now=3300),range(8)))
        self.assertEqual(len(c),2)
        self.assertEqual(sum(x["status"]=="MOCK_ROTATED" for x in outcomes),1)
    def test_ambiguous_failure_no_retry(self):
        calls=[]
        def exchange(params):
            calls.append(params)
            if len(calls)>1: raise TimeoutError("private fixture")
            return response()
        o=OfflineOAuth(exchange)
        o.authorize("fake",scope="accounts",now=0)
        self.assertEqual(o.refresh_if_due(now=3300)["status"],"REAUTHORIZE_REQUIRED")
        self.assertEqual(o.refresh_if_due(now=3400)["status"],"REAUTHORIZE_REQUIRED")
        self.assertEqual(len(calls),2)
    def test_bad_response_and_rotation(self):
        for invalid in (dict(response(),expiresIn=True),dict(response(),tokenType="other"),{"errorCode":"x"}):
            with self.assertRaises(ValueError): decode(invalid,0)
        o=OfflineOAuth(lambda p:response())
        o.authorize("fake",scope="accounts",now=0)
        self.assertEqual(o.refresh_if_due(now=3300)["status"],"REAUTHORIZE_REQUIRED")
    def test_revoke(self):
        o,c=self.setup()
        o.authorize("fake",scope="accounts",now=0)
        o.invalidate()
        self.assertEqual(o.refresh_if_due(now=3600)["status"],"REAUTHORIZE_REQUIRED")
        self.assertEqual(len(c),1)
