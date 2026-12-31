import unittest

from fastapi.testclient import TestClient
from opsguard.api import create_app, MAX_BODY


class APITest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app())
        self.headers = self.new_session()

    def new_session(self):
        res = self.client.post("/api/session")
        self.assertEqual(res.status_code, 201)
        return {"X-Demo-Session": res.json()["session_token"]}

    def event(self, message="Dependency timed out", timestamp="2026-12-29T09:05:00Z", severity="ERROR", component="PAYMENT"):
        return {"timestamp_utc": timestamp, "severity": severity, "component": component, "message": message}

    def ingest(self, *events, headers=None):
        return self.client.post("/api/events", json={"fictional_demo": True, "events": events},
                                headers=self.headers if headers is None else headers)

    def get(self, route, headers=None):
        return self.client.get(route, headers=self.headers if headers is None else headers)

    def test_health_and_benchmark(self):
        self.assertEqual(self.client.get("/health").json()["mode"], "fictional_demo")
        report = self.client.get("/api/benchmark")
        self.assertEqual(report.status_code, 200)
        self.assertIn("selected_model", str(report.json()))

    def test_seeded_demo_and_cache(self):
        r = self.get("/api/events")
        self.assertEqual(r.headers["Cache-Control"], "no-store")
        self.assertEqual(len(r.json()["events"]), 3)
        incidents = self.get("/api/incidents").json()["incidents"]
        self.assertEqual(len(incidents), 2)
        self.assertTrue(all(i["source"] == "fictional_demo" for i in incidents))

    def test_session_isolation(self):
        self.assertEqual(self.get("/api/events", {}).status_code, 401)
        other = self.new_session()
        self.ingest(self.event())
        self.assertEqual(len(self.get("/api/events").json()["events"]), 4)
        self.assertEqual(len(self.get("/api/events", other).json()["events"]), 3)
        foreign = self.get("/api/incidents").json()["incidents"][0]["incident_id"]
        r = self.client.post(f"/api/incidents/{foreign}/review", json={"decision":"approve","evidence_version":1}, headers=other)
        self.assertEqual(r.status_code, 404)

    def test_dedupe_and_metrics(self):
        x = self.event()
        self.assertEqual(self.ingest(x, x).json(), {"accepted": 1, "duplicates": 1})
        self.assertEqual(self.ingest(x).json(), {"accepted": 0, "duplicates": 1})
        m = self.get("/api/metrics").json()
        self.assertEqual(m["duplicates"], 2)
        self.assertEqual(m["accepted"], 4)
        self.assertGreaterEqual(m["last_ingestion_processing_ms"], 0)

    def test_grouping_and_evidence(self):
        self.ingest(self.event("Dependency timed out at api.example"))
        result = self.ingest(self.event("memory high", timestamp="2026-12-29T09:11:00Z"))
        self.assertEqual(result.status_code, 200)
        incidents = self.get("/api/incidents").json()["incidents"]
        payment = [i for i in incidents if i["component"] == "PAYMENT"]
        self.assertEqual([i["event_count"] for i in payment], [2, 1])
        for incident in payment:
            ids = set(incident["event_ids"])
            self.assertTrue(ids)
            self.assertTrue(all(set(s["supporting_event_ids"]) <= ids for s in incident["suggestions"]))
            self.assertEqual(incident["execution"], "never_executed")
            self.assertIn("do not establish", incident["uncertainty"])

    def test_private_text_and_error_do_not_echo(self):
        raw = "secret=private-demo-value bob@example.com latency observed"
        self.assertEqual(self.ingest(self.event(raw)).status_code, 200)
        for endpoint in ("/api/events", "/api/incidents", "/api/audit", "/api/metrics"):
            result = self.get(endpoint)
            self.assertNotIn("private-demo-value", result.text)
            self.assertNotIn("bob@example.com", result.text)
        invalid = self.event(raw, component="private-demo-value")
        r = self.ingest(invalid)
        self.assertEqual(r.status_code, 422)
        self.assertNotIn("private-demo-value", r.text)

    def test_body_and_batch_bounds(self):
        r = self.client.post("/api/events", content=b"x" * (MAX_BODY+1),
                             headers={**self.headers, "Content-Type":"application/json"})
        self.assertEqual(r.status_code, 413)
        self.assertEqual(self.ingest(*[self.event()]*41).status_code, 422)
        self.assertEqual(self.ingest(self.event("x"*1001)).status_code, 422)
        self.assertEqual(self.ingest().status_code, 422)

    def test_wrong_source_and_extra_fields(self):
        r = self.client.post("/api/events", json={"fictional_demo": False, "events":[self.event()]}, headers=self.headers)
        self.assertEqual(r.status_code, 422)
        self.assertEqual(self.ingest({**self.event(), "alert": 1}).status_code, 422)
        self.assertEqual(self.ingest(self.event(timestamp="2026-12-29T09:05:00")).status_code, 422)
        self.assertEqual(self.ingest(self.event(timestamp="3000-01-01T00:00:00Z")).status_code, 422)

    def test_review_requires_session_and_idempotency(self):
        incident = self.get("/api/incidents").json()["incidents"][0]
        url = f'/api/incidents/{incident["incident_id"]}/review'
        self.assertEqual(self.client.post(url, json={"decision":"approve","evidence_version":1}).status_code, 401)
        r = self.client.post(url, json={"decision":"approve","evidence_version":1},headers=self.headers)
        self.assertEqual(r.json()["review_status"], "approved")
        self.assertEqual(r.json()["execution"], "never_executed")
        count = len(self.get("/api/audit").json()["events"])
        again = self.client.post(url, json={"decision":"approve","evidence_version":1},headers=self.headers)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json()["reviewed_at"],r.json()["reviewed_at"])
        self.assertEqual(len(self.get("/api/audit").json()["events"]),count)
        self.assertEqual(self.client.post(url,json={"decision":"reject","evidence_version":1},headers=self.headers).status_code,409)

    def test_new_evidence_reopens_approval(self):
        incident = next(i for i in self.get("/api/incidents").json()["incidents"] if i["component"] == "PAYMENT")
        url = f'/api/incidents/{incident["incident_id"]}/review'
        self.assertEqual(self.client.post(url,json={"decision":"approve","evidence_version":1},headers=self.headers).status_code,200)
        self.ingest(self.event("connection refused"))
        updated = next(i for i in self.get("/api/incidents").json()["incidents"] if i["incident_id"] == incident["incident_id"])
        self.assertEqual(updated["review_status"], "pending")
        self.assertIsNone(updated["reviewed_at"])
        audit = self.get("/api/audit").json()["events"]
        self.assertIn("review_reopened", [a["action"] for a in audit])
        self.assertEqual([a["sequence"] for a in audit], list(range(1,len(audit)+1)))

    def test_information_only_event_not_grouped(self):
        self.ingest(self.event("health check complete", severity="INFO", component="AUTH"))
        self.assertEqual(len(self.get("/api/incidents").json()["incidents"]),2)
        self.assertEqual(len(self.get("/api/events").json()["events"]),4)


if __name__ == "__main__":
    unittest.main()
