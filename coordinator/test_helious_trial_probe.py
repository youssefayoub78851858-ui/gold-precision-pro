import io,json,unittest,urllib.error
from unittest.mock import Mock
from helious_trial_probe import probe,NoRedirect
class R(io.BytesIO):
    status=200
def response(obj):
    return R(json.dumps(obj).encode())
class Tests(unittest.TestCase):
    def test_default(self):
        op=Mock();r=probe(key="hel_test",opener=op)
        op.open.assert_not_called();self.assertEqual(r["requestAttempts"],0)
    def test_success(self):
        op=Mock();op.open.side_effect=[response({"plan":"pro","secret":"hel_test"}),response({"rates":[1]}),response({"events":[1]}),response({"news":[1]})]
        r=probe(authorized=True,key="hel_test",opener=op)
        self.assertEqual(r["requestAttempts"],4)
        self.assertEqual(r["status"],"REST_RESPONSES_OBSERVED_ONLY")
        self.assertFalse(r["marketDataValidated"]);self.assertFalse(r["paperOrdersAllowed"])
        self.assertNotIn("hel_test",json.dumps(r))
        for call in op.open.call_args_list:
            req=call.args[0]
            self.assertEqual(req.get_method(),"GET")
            self.assertNotIn("hel_test",req.full_url)
            self.assertEqual(req.get_header("Authorization"),"Bearer hel_test")
    def test_forbidden(self):
        op=Mock();op.open.side_effect=urllib.error.HTTPError("secret",403,"secret",{},None)
        r=probe(authorized=True,key="hel_test",opener=op)
        self.assertEqual(r["requestAttempts"],1);self.assertNotIn("secret",json.dumps(r))
    def test_free(self):
        op=Mock();op.open.return_value=response({"plan":"free"})
        self.assertEqual(probe(authorized=True,key="hel_test",opener=op)["requestAttempts"],1)
    def test_application_error(self):
        op=Mock();op.open.return_value=response({"error":"private"})
        r=probe(authorized=True,key="hel_test",opener=op)
        self.assertEqual(r["requestAttempts"],1);self.assertNotIn("private",json.dumps(r))
    def test_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None,None,None,None,None,None))
if __name__=="__main__":unittest.main()
