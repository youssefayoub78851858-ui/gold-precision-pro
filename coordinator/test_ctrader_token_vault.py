import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from cryptography.fernet import Fernet
from ctrader_token_vault import Vault

def response(n):
    return dict(accessToken=f"fixture_access_{n}",refreshToken=f"fixture_refresh_{n}",expiresIn=3600,tokenType="bearer")

class VaultTests(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.key=Fernet.generate_key()
        self.v=Vault(self.d.name,self.key)
        self.v.initialize_fixture(response(1),scope="accounts",now=0)
    def test_restart_and_rotation(self):
        v=Vault(self.d.name,self.key)
        self.assertEqual(v.status()["expiresAt"],3600)
        self.assertEqual(v.refresh_fixture_if_due(lambda _:response(2),now=3300),"MOCK_ROTATED")
        self.assertEqual(Vault(self.d.name,self.key).status()["expiresAt"],6900)
        with open(v.path,"rb") as f:
            self.assertNotIn(b"fixture_",f.read())
        self.assertEqual(os.stat(v.path).st_mode & 0o777,0o600)
        with self.assertRaises(ValueError):
            Vault(self.d.name,Fernet.generate_key()).status()
    def test_parallel(self):
        calls=[]
        def exchange(p):
            calls.append(p)
            return response(2)
        with ThreadPoolExecutor(4) as pool:
            results=list(pool.map(lambda _:Vault(self.d.name,self.key).refresh_fixture_if_due(exchange,now=3300),range(8)))
        self.assertEqual(len(calls),1)
        self.assertEqual(results.count("MOCK_ROTATED"),1)
    def test_crash_pending(self):
        def crash(_): raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.v.refresh_fixture_if_due(crash,now=3300)
        v=Vault(self.d.name,self.key)
        self.assertEqual(v.status()["status"],"pending")
        self.assertEqual(v.refresh_fixture_if_due(lambda _:self.fail("retry"),now=3400),"BLOCKED_REAUTHORIZE_OR_IN_PROGRESS")
    def test_timeout(self):
        def fail(_): raise TimeoutError()
        self.assertEqual(self.v.refresh_fixture_if_due(fail,now=3300),"BLOCKED_REAUTHORIZE")
        self.assertEqual(Vault(self.d.name,self.key).status()["status"],"blocked")
    def test_invalidate_during_rotation(self):
        def exchange(_):
            self.v.invalidate()
            return response(2)
        self.assertEqual(self.v.refresh_fixture_if_due(exchange,now=3300),"BLOCKED_REAUTHORIZE")
        self.assertEqual(self.v.status()["status"],"blocked")
    def test_private_dir(self):
        os.chmod(self.d.name,0o755)
        with self.assertRaises(ValueError): Vault(self.d.name,self.key)
        os.chmod(self.d.name,0o700)
