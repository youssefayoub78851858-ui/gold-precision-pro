import unittest
from unittest.mock import Mock
from ctrader_shared_launcher import launch,stop,FLAGS,FIELDS
class SharedTests(unittest.TestCase):
    def test_default(self):
        self.assertIsNone(launch(mode="standby",env={},spawn=lambda *a,**k:self.fail("spawn")))
    def test_gate_and_secret_isolation(self):
        env={k:"1" for k in FLAGS+FIELDS}
        env.update(CTRADER_PRIVATE_DIR="/var/data/ctrader-private",CTRADER_SHARED_COORDINATOR_APPROVED="1",BROKER_TOKEN="unrelated",CTRADER_CLIENT_SECRET="fixture_secret")
        runner=Mock()
        launch(mode="standby",env=env,spawn=runner)
        self.assertEqual(runner.call_count,1)
        args,kw=runner.call_args
        self.assertNotIn("fixture_secret",repr(args))
        self.assertNotIn("BROKER_TOKEN",kw["env"])
        self.assertEqual(kw["env"]["CTRADER_CLIENT_SECRET"],"fixture_secret")
        for key,value in [("CUTOVER_MODE","live"),("PRIVATE_EODHD_REVIEW_WORKER_ENABLED","1"),("GPP_BIQUOTE_PRIVATE_FORWARD_ARCHIVE","APPROVED_READONLY_PRIVATE_NO_TRADING"),("CTRADER_SHARED_COORDINATOR_APPROVED","0")]:
            self.assertIsNone(launch(mode="standby",env=dict(env,**{key:value}),spawn=runner))
        self.assertEqual(runner.call_count,1)
    def test_shutdown(self):
        p=Mock();p.poll.return_value=None;stop(p)
        p.terminate.assert_called_once();p.wait.assert_called_once_with(timeout=15)
