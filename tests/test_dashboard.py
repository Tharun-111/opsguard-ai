"""Backend routing regression; tests use real built asset if it is present."""
import tempfile
from pathlib import Path
import unittest
from fastapi.testclient import TestClient
from opsguard.api import create_app, ROOT


class DashboardRouting(unittest.TestCase):
    def test_static_ui_does_not_shadow_api(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "index.html").write_text("<html><title>Dashboard fixture</title></html>")
            client = TestClient(create_app(path))
            self.assertIn("Dashboard fixture", client.get("/").text)
            self.assertEqual(client.get("/health").json()["status"], "ok")
            self.assertEqual(client.get("/api/events").status_code, 401)
            self.assertEqual(client.get("/api/missing").status_code, 404)
            self.assertEqual(client.get("/api/benchmark").json()["population"]["valid"], 2000)
            self.assertEqual(client.get("/").headers["cache-control"], "no-store")

    @unittest.skipUnless((ROOT / "frontend" / "dist" / "index.html").exists(), "build frontend first")
    def test_actual_bundle_and_assets(self):
        import re
        client = TestClient(create_app())
        home = client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("OpsGuard AI", home.text)
        assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', home.text)
        self.assertGreaterEqual(len(assets), 2)
        for asset in assets:
            response = client.get(asset)
            self.assertEqual(response.status_code, 200)
            self.assertGreater(len(response.content), 1000)


if __name__ == "__main__":
    unittest.main()
