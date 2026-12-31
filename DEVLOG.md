# Development log

## 2026-12-29 — milestone 1, data foundation

- Set up Python package and explicit command-line entry point; implemented
  secure-bounded acquisition, sample checksum, archive content safeguards,
  typed BGL parser and strict feature isolation from the annotation field.
- Full official archive returned HTTP 403. Retrieved the official 2k GitHub
  sample; verified byte-identical pinned commit and SHA-256; raw file remains
  ignored, local-only. No full-corpus or actual incident/outage claims.
- Ran a real 2,000-record chronological experiment: 117 train, 17 validation,
  9 test positives. Comparative severity baseline and two logistic models;
  message model reduced held-out false positives from 20 to 5 while retaining
  all nine positives in this tiny sample. Treat perfect AP as fragile.
- Built a reproducible aggregate JSON report and original fictional event
  sample for future UI tests; no raw sample data or derived message text in
  public artifacts.
- Tested parsing, checksum and source verification, no implicit fallback,
  secret-pattern normalization, label invariance, whole-day separation, baseline,
  validation threshold and actual CLI aggregate output. All 12 network-free
  regression tests passed (including full ZIP fixture streaming and archive-member
  rejection). Fresh actual pinned sample fetch also succeeded; the evaluation
  report was reproducible.
- Next: implement typed FastAPI service, event/evidence data model, and
  explicit approval audit trail. React dashboard, live deployment and robust
  security validation remain future milestones.

## 2026-12-29 — milestone 2, local backend and evidence review

- Implemented FastAPI health, demo session creation, bounded ingestion, event
  view, incident grouping, evidence-linked original investigation suggestions,
  explicit approve/reject decision, audit, observed demo metrics and research
  benchmark endpoints. No action execution or external network requests.
- Short-lived independent session tokens; fixed schema and size/capacity
  bounds; raw messages discarded after fixed indicator extraction; session-keyed
  dedupe; generic non-echoing validation errors. New evidence resets a reviewed
  incident to pending, and duplicate review is idempotent.
- The real BGL evaluation remains separate from synthetic demo events. This
  avoids unsupported out-of-domain ML claims. Suggestions are deterministic
  runbook snippets, not generated root causes.
- Added 11 API tests; total 23 tests passed (12 benchmark/data + 11 API).
  Next: React dashboard, richer evidence retrieval and integration, security
  and deployment checks. No repository push or live deployment yet.


## 2026-12-30 — milestone 3 (integrated local React dashboard)

- Added React/Vite client with investigation queue, status/component/severity
  filters, component and UTC window details, exact linked event IDs, review
  confirmation and record-only approvals/rejections.
- Added fixed fictional PAYMENT escalation and DATABASE pressure presets; raw
  user-entered log input omitted intentionally. Event timeline, session-local
  audit and honest observed metrics are API-backed.
- Research page explicitly separates BGL aggregate metrics from fictional
  triage: chronological splits, raw confusion counts, AP and nine-positive
  limitation; no fabricated incident scores or predicted outage claims.
- Added accessibility focus states, keyboard-operable native controls, status
  announcements and responsive layouts; session token remains in memory.
- Same-origin static mount serves production Vite bundle via FastAPI. The API
  still starts without a frontend build. Added lockfile, nine Node regression
  tests and two backend static routing/real bundle tests.
- Verified local production build and all 25 Python + 9 Node tests.
- Verified browser smoke using Chromium through Playwright Core against real
  running FastAPI: approval, payment evidence reopening, exact duplicate
  handling, rejection, filters, event timeline, audit, benchmark, session reset,
  and 390px viewport overflow/control visibility; no page errors. This is not
  exhaustive accessibility or cross-browser testing. Hosted deployment remains pending.

## 2026-12-31 — milestone 4 (local safety and verification)

- Added strict evidence-version confirmation to prevent stale human reviews
  from authorizing newly arrived evidence. Retained same-version idempotency,
  review reopen on new evidence, and no execution path.
- Replaced four independently read UI endpoints with one atomic snapshot,
  added explicit session release on reset and tightened strict fictional
  input validation. Included cross-site browser mutation denial and security
  headers; interactive third-party-script API docs disabled.
- Eight additional Python regressions cover stale versions, strict types,
  concurrent snapshot consistency, atomic capacity failure, session release,
  expiry, cross-site restrictions, streaming body bound and headers. All 33
  Python tests and ten Node tests passed after the changes; the
  Vite build succeeded.
- Measured the actual local Uvicorn HTTP entry point with eight concurrent
  fictional clients, 1,600 accepted inputs over 80 batches and 192 requests.
  All expected data and session release checks passed; observed request p50
  67.83 ms and p95 163.43 ms. This is one local smoke run, not an SLA.
- Added a non-root, demo-only multi-stage Dockerfile, Docker ignore boundary,
  GitHub Actions test specification, model card, deployment and interview guides.
  Docker executable unavailable locally, so container and remote CI runs are
  still unverified. 
- Re-ran the full real local Chromium workflow through Uvicorn with a
  temporary npm-distributed Chromium 158 binary (local system Chromium
  missing and official Playwright download unavailable). Verified approval,
  reopen, dedupe, rejection, filters, timeline/activity, research, reset
  releasing previous token, a simulated concurrent event rejecting stale
  approval, refresh, mobile viewport, and no page/CSP errors. This is not a
  claim of exhaustive browser/device coverage. Hosted deployment remains pending.


## 2026-12-31 — v0.4.0 source release

- Tested source release published at
  https://github.com/Tharun-111/opsguard-ai/releases/tag/v0.4.0, explicitly
  marked pre-release/non-production. The release commit contains curated
  source, tests, docs, aggregate research metrics and fictional examples only.
- GitHub Actions application and container jobs independently verified success
  for the release commit: https://github.com/Tharun-111/opsguard-ai/actions/runs/52954874353.
  This verifies the Docker entry point, non-root runtime and absence of private
  data in the image, plus the entire application test suite and browser smoke.
- Added screenshots captured from the actual local dashboard. The existing
  free hosting workspace is full; do not confuse the source release and local
  screenshots with a persistent public deployment.
