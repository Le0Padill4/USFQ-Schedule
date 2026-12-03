"""No confiar en IP reenviada salvo en el adaptador explícito de Vercel."""
import unittest
from types import SimpleNamespace

from api.client_ip import client_ip


class ClientIpTests(unittest.TestCase):
    def request(self, peer, forwarded):
        return SimpleNamespace(client=SimpleNamespace(host=peer), headers={"x-vercel-forwarded-for": forwarded})

    def test_direct_client_cannot_supply_forwarded_ip(self):
        self.assertEqual(client_ip(self.request("192.0.2.1", "198.51.100.4")), "192.0.2.1")

    def test_vercel_adapter_accepts_only_one_valid_ip(self):
        self.assertEqual(client_ip(self.request("192.0.2.1", "2001:db8::1"), vercel=True), "2001:db8::1")
        for value in ("198.51.100.4, 203.0.113.7", "invalid", ""):
            with self.subTest(value=value):
                self.assertEqual(client_ip(self.request("192.0.2.1", value), vercel=True), "192.0.2.1")


if __name__ == "__main__":
    unittest.main()
