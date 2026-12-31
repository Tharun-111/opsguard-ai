"""Fictional demo safety, limits, and consistency regression coverage."""
from concurrent.futures import ThreadPoolExecutor
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from opsguard.api import create_app, MAX_BODY, ROOT


class HardeningTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())
        self.headers = self.session()

    def session(self):
        response = self.client.post("/api/session")
        self.assertEqual(response.status_code, 201)
        return {"X-Demo-Session": response.json()["session_token"]}

    def data(self):
        response = self.client.get("/api/snapshot", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def event(self, n=1):
        return {"timestamp_utc": "2026-12-29T09:05:00Z", "severity": "ERROR",
                "component": "PAYMENT", "message": f"Fictional timeout {n}"}

    def ingest(self, *events):
        return self.client.post("/api/events", headers=self.headers,
                                json={"fictional_demo": True, "events": events})

    def group(self):
        return next(i for i in self.data()["incidents"] if i["component"] == "PAYMENT")

    def review(self, item, decision="approve", **kwargs):
        return self.client.post(f"/api/incidents/{item['incident_id']}/review",
            headers=self.headers, json={"decision": decision,
                                        "evidence_version": item["evidence_version"], **kwargs})

    def assert_coherent(self, data):
        self.assertEqual(len(data["events"]), data["metrics"]["events"])
        self.assertEqual(len(data["incidents"]), data["metrics"]["incidents"])
        event_ids = {e["event_id"] for e in data["events"]}
        for group in data["incidents"]:
            self.assertEqual(group["evidence_version"], len(group["event_ids"]))
            self.assertEqual(group["event_count"], len(group["evidence"]))
            self.assertTrue(set(group["event_ids"]) <= event_ids)
            self.assertTrue(all(set(s["supporting_event_ids"]) <= set(group["event_ids"])
                                for s in group["suggestions"]))
        self.assertEqual([e["sequence"] for e in data["audit"]], list(range(1, len(data["audit"])+1)))

    def test_stale_review_cannot_authorize_new_evidence(self):
        stale = self.group()
        self.assertEqual(self.ingest(self.event()).status_code, 200)
        self.assertEqual(self.review(stale).status_code, 409)
        current = self.group()
        self.assertEqual(current["review_status"], "pending")
        self.assertEqual(current["evidence_version"], stale["evidence_version"]+1)
        approved = self.review(current)
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["execution"], "never_executed")
        self.assertEqual(self.review(current).status_code, 200)

    def test_review_requires_typed_version(self):
        item = self.group()
        for version in (None, True, "1", 0, 501):
            self.assertEqual(self.review(item, evidence_version=version).status_code, 422)
        result = self.client.post(f"/api/incidents/{item['incident_id']}/review",
            headers=self.headers, json={"decision": "approve"})
        self.assertEqual(result.status_code, 422)
        self.assertEqual(self.group()["review_status"], "pending")

    def test_snapshot_coherent_under_concurrent_ingest(self):
        def write(n):
            self.assertEqual(self.ingest(self.event(n)).status_code, 200)
        def read(_):
            self.assert_coherent(self.data())
        with ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(write if n%2==0 else read, n) for n in range(20)]
            for f in futures:
                f.result()
        final = self.data()
        self.assert_coherent(final)
        self.assertEqual(final["metrics"]["events"], 13)

    def test_capacity_is_atomic_and_duplicates_still_readable(self):
        with patch("opsguard.api.MAX_EVENTS", 5):
            self.assertEqual(self.ingest(self.event(1), self.event(2)).status_code, 200)
            before = self.data()
            self.assertEqual(self.ingest(self.event(1), self.event(3)).status_code, 409)
            self.assertEqual(before, self.data())
            self.assertEqual(self.ingest(self.event(1)).json(), {"accepted": 0, "duplicates": 1})

    def test_session_capacity_release_and_expiry(self):
        with patch("opsguard.api.MAX_SESSIONS", 2):
            other = self.session()
            self.assertEqual(self.client.post("/api/session").status_code, 503)
            self.assertEqual(self.client.delete("/api/session").status_code, 401)
            self.assertEqual(self.client.delete("/api/session", headers=other).json(), {"released": True})
            self.assertEqual(self.client.get("/api/snapshot", headers=other).status_code, 401)
            new = self.session()
            self.assertNotEqual(new, other)
        # Patch the TTL only to avoid sleeps and check the expired-token response.
        with patch("opsguard.api.SESSION_TTL", -1):
            self.assertEqual(self.client.get("/api/snapshot", headers=self.headers).status_code, 401)

    def test_cross_site_mutations_denied_without_cross_origin_access(self):
        headers = {**self.headers, "Sec-Fetch-Site": "cross-site", "Origin": "https://untrusted.invalid"}
        self.assertEqual(self.client.post("/api/session", headers=headers).status_code, 403)
        self.assertEqual(self.client.delete("/api/session", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/api/snapshot", headers=self.headers).status_code, 200)
        response = self.client.options("/api/events", headers={
            "Origin": "https://untrusted.invalid", "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-demo-session"})
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_strict_fictional_flag_and_stream_body_limit(self):
        for flag in (1, "true", False):
            response = self.client.post("/api/events", headers=self.headers,
                json={"fictional_demo": flag, "events": [self.event()]})
            self.assertEqual(response.status_code, 422)
        body = (chunk for chunk in (b"x" * 16_384, b"x" * 16_384, b"x"))
        response = self.client.post("/api/events", content=body, headers=self.headers)
        self.assertEqual(response.status_code, 413)
        self.assertEqual(len(self.data()["events"]), 3)

    def test_headers_on_normal_and_error_responses(self):
        routes = [self.client.get("/health"), self.client.get("/api/snapshot"),
                  self.client.post("/api/events", content=b"x"*(MAX_BODY+1), headers=self.headers)]
        if (ROOT/"frontend/dist/index.html").exists():
            routes.append(self.client.get("/"))
        for response in routes:
            self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])
            self.assertEqual(response.headers["x-frame-options"], "DENY")
            self.assertEqual(response.headers["x-content-type-options"], "nosniff")
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
        self.assertEqual(self.client.get("/docs").status_code, 404)
        self.assertEqual(self.client.get("/redoc").status_code, 404)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)


if __name__ == "__main__":
    unittest.main()
