from __future__ import annotations

import unittest
from fastapi.testclient import TestClient

from app.incidents import enable, disable, status, reset
from app.main import app


class IncidentsTests(unittest.TestCase):
    def setUp(self) -> None:
        reset()

    def tearDown(self) -> None:
        reset()

    def test_enable_and_disable_incidents(self) -> None:
        self.assertFalse(status()["rag_slow"])
        
        enable("rag_slow")
        self.assertTrue(status()["rag_slow"])
        
        disable("rag_slow")
        self.assertFalse(status()["rag_slow"])

    def test_unknown_incident_raises_key_error(self) -> None:
        with self.assertRaises(KeyError):
            enable("unknown_incident")
        with self.assertRaises(KeyError):
            disable("unknown_incident")

    def test_reset_clears_all_incidents(self) -> None:
        enable("rag_slow")
        enable("tool_fail")
        self.assertTrue(status()["rag_slow"])
        self.assertTrue(status()["tool_fail"])
        
        reset()
        self.assertFalse(status()["rag_slow"])
        self.assertFalse(status()["tool_fail"])

    def test_incidents_api_endpoints(self) -> None:
        with TestClient(app) as client:
            res = client.get("/incidents")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json(), {"rag_slow": False, "tool_fail": False, "cost_spike": False})

            enable_res = client.post("/incidents/rag_slow/enable")
            self.assertEqual(enable_res.status_code, 200)
            self.assertTrue(enable_res.json()["incidents"]["rag_slow"])

            health_res = client.get("/health")
            self.assertEqual(health_res.status_code, 200)
            self.assertTrue(health_res.json()["ok"])
            self.assertTrue(health_res.json()["incidents"]["rag_slow"])

            disable_res = client.post("/incidents/rag_slow/disable")
            self.assertEqual(disable_res.status_code, 200)
            self.assertFalse(disable_res.json()["incidents"]["rag_slow"])

            invalid_res = client.post("/incidents/invalid/enable")
            self.assertEqual(invalid_res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
