import unittest

from fastapi.testclient import TestClient

from backend.main import app


class ApiDetailTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_canonical_detail_route_returns_xquik(self):
        response = self.client.get("/api/apis/xquik-api")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["api"]["id"], "xquik-api")

    def test_legacy_detail_route_remains_compatible(self):
        response = self.client.get("/api/ap/xquik-api")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["api"]["id"], "xquik-api")


if __name__ == "__main__":
    unittest.main()
