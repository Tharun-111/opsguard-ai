"""Bounded fictional-demo incident triage. No production log storage or actions."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from pathlib import Path
import re
import secrets
from threading import RLock
from time import monotonic
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime, field_validator

ROOT = Path(__file__).resolve().parents[2]
MAX_BODY = 32_768
MAX_SESSIONS = 100
MAX_EVENTS = 500
SESSION_TTL = 60 * 60
WINDOW = timedelta(minutes=10)
SEVERITIES = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
COMPONENTS = ("CHECKOUT", "PAYMENT", "DATABASE", "AUTH", "API", "QUEUE", "CACHE")
# Only these fixed, original descriptions are retained; no raw user text.
INDICATORS = {
    "latency": (r"\b(?:latency|slow response)\b", "Latency language was present", "Check recent request latency and dependency health."),
    "timeout": (r"\b(?:timeout|timed out)\b", "Timeout language was present", "Review dependency timeouts and recent request traces."),
    "connection": (r"\b(?:connection refused|connection reset|connection failed)\b", "Connection failure language was present", "Review service reachability and connection-pool metrics."),
    "resource": (r"\b(?:memory|disk|cpu|capacity)\b", "Resource-related language was present", "Inspect resource utilization, saturation, and trends."),
    "health": (r"\b(?:health probe|health check)\b", "Health-check language was present", "Compare health-check history with request errors."),
}
DEFAULT_CHECK = "Review the related events, recent changes and service metrics before considering a response."


def now():
    return datetime.now(timezone.utc)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EventInput(Strict):
    timestamp_utc: AwareDatetime
    severity: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
    component: Literal["CHECKOUT", "PAYMENT", "DATABASE", "AUTH", "API", "QUEUE", "CACHE"]
    message: str = Field(min_length=1, max_length=1000)

    @field_validator("timestamp_utc")
    @classmethod
    def sane_timestamp(cls, stamp):
        if not (datetime(2000, 1, 1, tzinfo=timezone.utc) <= stamp <= datetime(2100, 1, 1, tzinfo=timezone.utc)):
            raise ValueError("timestamp outside demo range")
        return stamp.astimezone(timezone.utc)


class Batch(Strict):
    fictional_demo: Literal[True]
    events: list[EventInput] = Field(min_length=1, max_length=40)

    @field_validator("fictional_demo", mode="before")
    @classmethod
    def explicit_consent(cls, value):
        if value is not True:
            raise ValueError("Only explicitly fictional input is supported.")
        return value


class Review(Strict):
    decision: Literal["approve", "reject"]
    # Review only the exact evidence count shown at confirmation. Evidence is
    # append-only within a group, so this is a monotonic review-version token.
    evidence_version: int = Field(strict=True, ge=1, le=MAX_EVENTS)


def event_summary(item: EventInput):
    # Raw text is inspected transiently for a fixed vocabulary, then discarded.
    # No exact user text, identifiers, arbitrary labels or secret values returned.
    keys = sorted(key for key, (pattern, _, _) in INDICATORS.items()
                  if re.search(pattern, item.message, flags=re.I))
    return {"event_id": uuid4().hex, "timestamp_utc": item.timestamp_utc.isoformat(),
            "severity": item.severity, "component": item.component,
            "source": "fictional_demo", "indicators": keys,
            "evidence": [INDICATORS[key][1] for key in keys],
            "ingested_at": now().isoformat()}


def fingerprint(item: EventInput, key: bytes):
    # Hash is only used transiently inside the isolated session. Do not expose it.
    return hmac.new(key, item.model_dump_json().encode(), hashlib.sha256).hexdigest()


@dataclass
class Session:
    created: float = field(default_factory=monotonic)
    events: dict = field(default_factory=dict)
    seen: set = field(default_factory=set)
    dedupe_key: bytes = field(default_factory=lambda: secrets.token_bytes(32), repr=False)
    incidents: dict = field(default_factory=dict)
    audit: list = field(default_factory=list)
    accepted: int = 0
    duplicates: int = 0
    batches: int = 0
    latency_ms: float = 0.0

    def append_audit(self, action, target):
        self.audit.append({"sequence": len(self.audit)+1, "action": action,
                           "target": target, "actor": "demo_session_owner",
                           "timestamp_utc": now().isoformat()})

    def ingest(self, events):
        started = monotonic()
        unique = {}
        for item in events:
            key = fingerprint(item, self.dedupe_key)
            if key not in self.seen:
                unique.setdefault(key, item)
        if len(self.events) + len(unique) > MAX_EVENTS:
            raise HTTPException(409, "Demo capacity reached; create a new session.")
        new = []
        for key, item in unique.items():
            summary = event_summary(item)
            self.events[summary["event_id"]] = summary
            self.seen.add(key)
            new.append(summary)
        self.accepted += len(new)
        self.duplicates += len(events) - len(new)
        self.batches += 1
        # Assign new warnings/errors to fixed UTC buckets. The group lookup key
        # derives from component and window, not raw text.
        for event in new:
            if SEVERITIES.index(event["severity"]) < 2:
                continue
            stamp = datetime.fromisoformat(event["timestamp_utc"])
            bucket = stamp.replace(minute=(stamp.minute // 10) * 10, second=0, microsecond=0)
            key = f'{event["component"]}:{bucket.isoformat()}'
            if key not in self.incidents:
                self.incidents[key] = {"incident_id": uuid4().hex, "component": event["component"],
                                       "window_start": bucket.isoformat(), "window_end": (bucket + WINDOW).isoformat(),
                                       "event_ids": [], "review_status": "pending", "reviewed_at": None}
                self.append_audit("incident_created", self.incidents[key]["incident_id"])
            incident = self.incidents[key]
            incident["event_ids"].append(event["event_id"])
            if incident["review_status"] != "pending":
                # A reviewed draft is invalidated when fresh evidence arrives.
                incident["review_status"] = "pending"
                incident["reviewed_at"] = None
                self.append_audit("review_reopened", incident["incident_id"])
        if new:
            self.append_audit("batch_ingested", str(len(new)))
        self.latency_ms = round((monotonic() - started) * 1000, 3)
        return {"accepted": len(new), "duplicates": len(events) - len(new)}

    def detail(self, incident):
        events = sorted((self.events[key] for key in incident["event_ids"]),
                        key=lambda event: (event["timestamp_utc"], event["event_id"]))
        evidence = {}
        for event in events:
            for key in event["indicators"]:
                evidence.setdefault(key, []).append(event["event_id"])
        suggestions = [{"investigation": INDICATORS[key][2], "supporting_event_ids": ids,
                        "basis": INDICATORS[key][1]} for key, ids in sorted(evidence.items())]
        if not suggestions:
            suggestions = [{"investigation": DEFAULT_CHECK, "supporting_event_ids": [e["event_id"] for e in events],
                            "basis": "Warning or error severity was supplied; no specific indicator matched."}]
        return {**incident, "event_ids": [e["event_id"] for e in events],
                "event_count": len(events), "evidence_version": len(events),
                "severity": max((e["severity"] for e in events), key=SEVERITIES.index),
                "evidence": events, "suggestions": suggestions,
                "uncertainty": "Heuristic grouping and text indicators do not establish a real incident or root cause.",
                "execution": "never_executed", "source": "fictional_demo"}


class BodyLimit:
    """ASGI request bound, including streaming/chunked bodies, before parsing."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["method"] not in {"POST", "PUT", "PATCH", "DELETE"}:
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            if len(body) + len(msg.get("body", b"")) > MAX_BODY:
                return await JSONResponse({"detail": "Request body too large."}, status_code=413)(scope, receive, send)
            body.extend(msg.get("body", b""))
            if not msg.get("more_body", False):
                break
        delivered = False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()
        return await self.app(scope, replay, send)


def create_app(static_dir: Path | None = None):
    app = FastAPI(title="OpsGuard AI", version="0.4.0",
                  description="Fictional demo only; do not submit real logs.",
                  docs_url=None, redoc_url=None)
    app.add_middleware(BodyLimit)
    lock = RLock()
    sessions: dict[str, Session] = {}

    @app.exception_handler(RequestValidationError)
    async def invalid_input(_request: Request, _exc: RequestValidationError):
        # Pydantic validation details normally echo rejected input; avoid that.
        return JSONResponse({"detail": "Invalid demo input; check the schema and allowed values."}, status_code=422)

    @app.middleware("http")
    async def security_headers(request, call_next):
        # Prevent browser cross-site writes, including anonymous session allocation.
        # Direct CLI/API clients remain allowed; this is not a general abuse limiter.
        if (request.url.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}
                and request.headers.get("sec-fetch-site") == "cross-site"):
            response = JSONResponse({"detail": "Cross-site mutation denied."}, status_code=403)
        else:
            response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'")
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    def lookup(token):
        if not token or len(token) != 43 or token not in sessions:
            raise HTTPException(401, "A valid demo session is required.")
        session = sessions[token]
        if monotonic() - session.created > SESSION_TTL:
            del sessions[token]
            raise HTTPException(401, "Demo session expired.")
        return session

    def seed(session):
        file = ROOT / "artifacts" / "demo_events.json"
        for event in json.loads(file.read_text())["events"]:
            assert event["source"] == "DEMO"
            session.ingest([EventInput.model_validate({k: event[k] for k in ("timestamp_utc", "severity", "component", "message")})])

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "fictional_demo", "production_ready": False}

    @app.post("/api/session", status_code=201)
    def new_session():
        with lock:
            for token in list(sessions):
                if monotonic() - sessions[token].created > SESSION_TTL:
                    del sessions[token]
            if len(sessions) >= MAX_SESSIONS:
                raise HTTPException(503, "Demo session capacity reached. Try again later.")
            token = secrets.token_urlsafe(32)
            session = Session()
            seed(session)
            sessions[token] = session
            return {"session_token": token, "expires_in_seconds": SESSION_TTL,
                    "mode": "fictional_demo", "notice": "Use only fictional messages. No real infrastructure actions are possible."}

    @app.delete("/api/session")
    def end_session(x_demo_session: str | None = Header(default=None)):
        with lock:
            lookup(x_demo_session)
            del sessions[x_demo_session]
            return {"released": True}

    @app.post("/api/events")
    def ingest(batch: Batch, x_demo_session: str | None = Header(default=None)):
        with lock:
            return lookup(x_demo_session).ingest(batch.events)

    @app.get("/api/events")
    def list_events(x_demo_session: str | None = Header(default=None)):
        with lock:
            return {"events": sorted(lookup(x_demo_session).events.values(), key=lambda e: e["timestamp_utc"])}

    @app.get("/api/incidents")
    def list_incidents(x_demo_session: str | None = Header(default=None)):
        with lock:
            session = lookup(x_demo_session)
            return {"incidents": [session.detail(i) for i in sorted(session.incidents.values(), key=lambda i: (i["window_start"], i["component"]))]}

    @app.post("/api/incidents/{incident_id}/review")
    def review(incident_id: str, body: Review, x_demo_session: str | None = Header(default=None)):
        with lock:
            session = lookup(x_demo_session)
            incident = next((i for i in session.incidents.values() if i["incident_id"] == incident_id), None)
            if incident is None:
                raise HTTPException(404, "Incident not found in this session.")
            if body.evidence_version != len(incident["event_ids"]):
                raise HTTPException(409, "Draft evidence changed; refresh and review the latest version.")
            decision = "approved" if body.decision == "approve" else "rejected"
            if incident["review_status"] == decision:
                return session.detail(incident)
            if incident["review_status"] != "pending":
                raise HTTPException(409, "Review already recorded; new evidence is required to reopen.")
            incident["review_status"], incident["reviewed_at"] = decision, now().isoformat()
            session.append_audit("review_" + decision, incident_id)
            return session.detail(incident)

    @app.get("/api/audit")
    def audit(x_demo_session: str | None = Header(default=None)):
        with lock:
            return {"events": lookup(x_demo_session).audit.copy()}

    def metrics_of(session):
        return {"source": "fictional_demo", "events": len(session.events), "incidents": len(session.incidents),
                    "events_by_severity": dict(Counter(e["severity"] for e in session.events.values())),
                    "review_status": dict(Counter(i["review_status"] for i in session.incidents.values())),
                    "accepted": session.accepted, "duplicates": session.duplicates,
                    "batches": session.batches, "last_ingestion_processing_ms": session.latency_ms}

    @app.get("/api/metrics")
    def metrics(x_demo_session: str | None = Header(default=None)):
        with lock:
            return metrics_of(lookup(x_demo_session))

    @app.get("/api/snapshot")
    def snapshot(x_demo_session: str | None = Header(default=None)):
        # One lock provides a coherent set: no cross-endpoint snapshot skew.
        with lock:
            session = lookup(x_demo_session)
            return {"events": sorted(session.events.values(), key=lambda e: e["timestamp_utc"]),
                    "incidents": [session.detail(i) for i in sorted(session.incidents.values(),
                                      key=lambda i: (i["window_start"], i["component"]))],
                    "audit": session.audit.copy(), "metrics": metrics_of(session)}

    @app.get("/api/benchmark")
    def benchmark():
        return json.loads((ROOT / "artifacts" / "sample_evaluation.json").read_text())

    # Route all API endpoints first. Serve the built React client from the same
    # origin, without introducing wildcard CORS or a second deployment.
    assets = static_dir if static_dir is not None else ROOT / "frontend" / "dist"
    if (assets / "index.html").is_file():
        app.mount("/", StaticFiles(directory=assets, html=True), name="dashboard")

    return app


app = create_app()
