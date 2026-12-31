# Architecture and development contract

## Milestone 1 — implemented

```mermaid
flowchart LR
  S[Official LogHub BGL source] --> V[Checksum verification]
  V --> P[Typed parser and normalization]
  P --> H[Hard feature whitelist]
  H --> T[Whole-day chronological train/validation/test]
  T --> B[Severity-rate baseline]
  T --> L[Metadata and message classifiers]
  B --> E[Validation-selected thresholds]
  L --> E
  E --> R[Aggregate held-out report]
  R --> A[Public metrics artifact]
```

Source records and local provenance files live in ignored private storage;
only aggregate evaluation and separately marked fictional demo records are
published. No model artifact is persisted. The benchmark handles same-event
annotation classification, not prediction of future outages or determination
of causes.

## Milestone 2 — implemented local API

```mermaid
flowchart LR
  S[Fictional session token] --> V[Bounded schema + session validation]
  V --> H[Session-keyed dedupe]
  H --> I[Fixed indicator extraction; discard raw text]
  I --> G[Component + 10-minute UTC grouping]
  G --> E[Evidence IDs + original runbook snippets]
  E --> R[Human review state]
  R --> A[Session-local audit]
  I --> M[Observed demo metrics]
  B[Separate BGL benchmark artifact] --> M2[Research evaluation endpoint]
```

The API uses short-lived isolated in-memory sessions, not production account
authorization or a durable audit database. The client is explicitly limited
to fictional demo text. Only known components/severities and fixed indicator
descriptions persist; new incident evidence invalidates previous review.
The approval endpoint records a decision only and has no execution path.
No BGL inference is applied to the unrelated fictional domains.

## Milestone 3 — integrated local dashboard

React/Vite talks to the FastAPI endpoints through the same origin after build.
For development Vite uses a local API proxy. State lives in the browser tab's
React memory; the short-lived session token is never persisted in browser
storage, URLs, rendered content or logs. Fixed fictional scenarios are the
only UI ingestion inputs. The investigation and research views are deliberately
separate: no inference score or benchmark predictions are fabricated for the
fictional demos. Human review records a decision and cannot trigger actions.

## Milestone 4 — local safety and operational checks

The backend provides an atomic state snapshot rather than four independently
timed responses. The client displays a review confirmation tied to the exact
evidence version; new evidence changes the version and causes older requests
to be rejected with HTTP 409, even if the draft had already been reopened.
The same lock serializes ingestion, snapshot collection and review decisions.
A same-version repeated decision is idempotent. A session reset explicitly
releases the prior session, falling back to expiry for abandoned tabs. The
demo rejects cross-site browser mutations, enforces a strict fictional-input
flag and includes a restrictive CSP plus no-store/no-frame response headers.

These controls are tested for session capacity, expiry, streaming body limit,
atomic rejection of an over-capacity batch, snapshot coherence under
concurrent writes, cross-session access and stale approval. This remains a
single-worker, transient demo without authenticated roles, persistent
storage, production abuse mitigation or operational root-cause diagnosis.

## Remaining milestones — planned

| Layer | Intended behavior | Acceptance gate |
|---|---|---|
| FastAPI ingestion | Implemented as bounded demo ingestion; extend production ingestion only after access, tenancy and retention design | validation, dedupe, payload and no-echo regression tests pass |
| Incident evidence | Implemented fixed component/window grouping and linked original runbook snippets; more advanced retrieval and evidence alternatives remain future work | evidence references tested; no causal claims |
| Approval workflow | Local demo review state and audit implemented; production roles and durable append-only storage not implemented | cross-session review denied, state transitions, evidence version and idempotency tested; no execution path |
| React experience | Implemented incidents/filters/evidence/queue/research page and demo badge; no unsupported model scoring for fictional data | responsive design, keyboard/accessibility checks and flow tested through UI; report any test limits |
| Monitoring | Aggregate ingest rate, malformed share, alert count and latency; classification scores separated from confirmed human outcomes, measure drift only with observed evidence | metrics and bounded local HTTP load smoke verified; no fabricated uptime or detection accuracy; labeled model/split versions visible |
| Deployment | Free-hosting demo with fictional events and aggregate sample evaluation, no real account or credential collection by default | tested health, safe source boundary, clear cold-start and host limits, no paid service without permission |

### Privacy and security design

Use non-production synthetic events for a public demo. BGL dataset mode stays
research-only and raw data stays outside the Git repository. Sanitization is a
bounded defensive layer, not a claim of DLP correctness. Avoid printing inputs
on error or in traces; discard original node IDs and log labels from inference
features. Future user-supplied ingestion must enforce access boundaries,
tenant separation and retention controls before accepting actual organizational
logs. Do not suggest irreversible production changes in an automated workflow.

### Evidence and approval contract

An eventual diagnosis should be phrased as an evidence-supported hypothesis,
not a definitive cause. Each hypothesis includes supporting event IDs, the
specific observed evidence, alternatives, uncertainty and a proposed reversible
investigation. A human explicitly approves a draft before anything could be
acted on; this prototype must never carry out live remediation. Keep
prediction score, operational severity, observed outcome and human decision
as separate fields.
