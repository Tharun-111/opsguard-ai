"""Bounded loopback demo load smoke; not a production throughput benchmark."""
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from urllib.parse import urlparse
import argparse
import json
import statistics
import httpx


def run(base: str, workers: int, rounds: int):
    if urlparse(base).hostname not in {"127.0.0.1", "::1", "localhost"}:
        raise ValueError("Load smoke is restricted to a local demonstration server.")
    started = perf_counter()

    def client_work(client_number):
        timings = []
        with httpx.Client(base_url=base, timeout=15, trust_env=False) as client:
            def request(method, path, **kwargs):
                t = perf_counter()
                response = client.request(method, path, **kwargs)
                timings.append((path, (perf_counter()-t)*1000))
                response.raise_for_status()
                return response.json()
            token = request("POST", "/api/session")["session_token"]
            headers = {"X-Demo-Session": token}
            try:
                for batch in range(rounds):
                    # Deliberately synthetic input; each batch is distinct.
                    events = [{"timestamp_utc": "2026-12-29T09:05:00Z",
                               "severity": "ERROR", "component": "PAYMENT",
                               "message": f"Fictional timeout {client_number}-{batch}-{i}"}
                              for i in range(20)]
                    accepted = request("POST", "/api/events", headers=headers,
                                       json={"fictional_demo": True, "events": events})
                    assert accepted == {"accepted": 20, "duplicates": 0}, accepted
                    snapshot = request("GET", "/api/snapshot", headers=headers)
                    assert len(snapshot["events"]) == 3+(batch+1)*20
                    assert snapshot["metrics"]["events"] == len(snapshot["events"])
                    assert len(snapshot["incidents"]) == snapshot["metrics"]["incidents"]
                    payment = next(x for x in snapshot["incidents"] if x["component"] == "PAYMENT")
                    assert payment["event_count"] == payment["evidence_version"]
                    assert payment["event_count"] == 1+(batch+1)*20
                    assert all(set(s["supporting_event_ids"]) <= set(payment["event_ids"])
                               for s in payment["suggestions"])
                final = request("GET", "/api/snapshot", headers=headers)
                payment = next(x for x in final["incidents"] if x["component"] == "PAYMENT")
                review = request("POST", f"/api/incidents/{payment['incident_id']}/review",
                                 headers=headers, json={"decision":"approve",
                                 "evidence_version": payment["evidence_version"]})
                assert review["execution"] == "never_executed"
            finally:
                request("DELETE", "/api/session", headers=headers)
        return timings

    with ThreadPoolExecutor(max_workers=workers) as pool:
        measured = [pair for work in pool.map(client_work, range(workers)) for pair in work]
    duration = perf_counter() - started
    def summary(values):
        values.sort()
        return {"requests": len(values), "p50_ms": round(statistics.median(values), 2),
                "p95_ms": round(values[max(0, (len(values)*95+99)//100-1)], 2)}
    endpoints = {route: summary([ms for path, ms in measured
                                if path == route or (route == "/api/incidents/{id}/review" and path.endswith("/review"))])
                 for route in ("/api/session", "/api/events", "/api/snapshot", "/api/incidents/{id}/review")}
    return {"scope": "single local server, synthetic data, no production capacity claims",
            "clients": workers, "rounds_per_client": rounds, "events_accepted": workers*rounds*20,
            "duration_seconds": round(duration, 3), "http_requests": len(measured),
            "request_latency": summary([ms for _, ms in measured]), "endpoints": endpoints,
            "result": "all expected responses, invariants and session release passed"}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", default="http://127.0.0.1:8000")
    p.add_argument("--clients", type=int, choices=range(1, 9), default=8)
    p.add_argument("--rounds", type=int, choices=range(1, 21), default=10)
    args = p.parse_args()
    print(json.dumps(run(args.url, args.clients, args.rounds), indent=2))
