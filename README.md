# OpsGuard AI

**Evidence-first incident triage and log analytics — v0.4.0 (tested portfolio prototype)**

OpsGuard AI is a portfolio research project for enterprise-style incident
detection and investigation. The goal is to bring validated log ingestion,
an honest alert-classification benchmark and evidence-based human review into
a React + FastAPI dashboard. The CLI, ML evaluation, bounded fictional-demo backend and React dashboard now work together locally. Live deployment is not yet complete. This is not a production monitoring product.

[![Build and test](https://github.com/Tharun-111/opsguard-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/Tharun-111/opsguard-ai/actions/workflows/ci.yml)
[Download the tested source release v0.4.0](https://github.com/Tharun-111/opsguard-ai/releases/tag/v0.4.0)

**Deployment status:** locally runnable and Docker verified in CI. A persistent
public full-stack deployment is not available yet; the current free hosting
workspace is at capacity. Screenshots below are from the actual local app,
not a hosted service or mockup.

## Dashboard preview

![Local OpsGuard investigation dashboard with fictional events and linked review evidence](docs/screenshots/investigation.png)

![Local OpsGuard historical BGL annotation benchmark showing held-out metrics and the small-sample limitation](docs/screenshots/benchmark.png)

## Run the integrated dashboard

Requires Python 3.12 and Node 22–24.

```bash
python -m pip install -e '.[test]'
cd frontend
npm ci
npm test
npm run build
cd ..
python -m uvicorn opsguard.api:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/** for the local application. FastAPI serves
the built React assets and API from one origin; unbuilt frontend environments
continue to expose the API only. For frontend development, run the backend
on port 8000 and `npm run dev` from `frontend/`; Vite proxies the API.

### Guided workflow

1. A new isolated session starts with three seeded fictional events and two
   investigation groups. Filter by component, severity or review status; the
   list prioritizes pending groups by severity.
2. Select PAYMENT and inspect the fixed UTC bucket, linked evidence IDs,
   indicator descriptions and deterministic runbook checks. Approve or reject
   a draft only after an explicit confirmation. **No remediation executes.**
3. Add Payment escalation: two new fictional events enter the same bucket,
   increasing severity and reopening a prior review. Repeat the same preset:
   it is deduplicated. Database pressure creates a separate group.
4. Browse the sanitized event timeline and session-local audit trail. Metrics
   show accepted events, grouping, pending reviews, duplicates and last
   server-side ingestion processing latency.
5. Open ML benchmark to inspect actual aggregate BGL test metrics and the
   small-sample limitations. It is **not applied to the simulated events**.

Only fixed, original fictional scenarios can be submitted through this
interface. No free-text log input or upload; backend ingestion is bounded
and discards raw text. Session token stays in React memory and is sent only
in an API header. Refreshing the tab or clicking New session starts a new
session; the prior server session expires after one hour. The New session button first releases the previous session (best effort); abandoned sessions expire after one hour and are removed on lookup/creation. No credentials are
collected, and real infrastructure is never contacted.

### Verify the dashboard

Run `npm test` under `frontend/`, then build and run
`python -m unittest discover -s tests -v` with the package installed.
For a real local browser smoke test (the server must be running):

```bash
cd frontend
BROWSER_EXECUTABLE=/path/to/chromium OPSGUARD_URL=http://127.0.0.1:8000 npm run test:browser
```

The optional browser script uses Playwright Core with an installed Chromium
binary. Verified the full workflow against the actual same-origin FastAPI
entry point: approve, reopen, deduplicate, reject, filter, timeline, audit,
benchmark, reset releasing the previous token and stale-review conflict/recovery;
390px viewport checked for horizontal page overflow and visible review controls.
33 Python and 10 Node checks passed. Chromium smoke found no page/CSP errors. It does not constitute exhaustive accessibility
or cross-browser/device validation.

## Run the backend prototype

```bash
python -m pip install -e '.[test]'
python -m uvicorn opsguard.api:app --host 127.0.0.1 --port 8000
```

The machine-readable contract is available at `http://127.0.0.1:8000/openapi.json`. Interactive Swagger/ReDoc pages are disabled to avoid external scripts in the public demo.
Create a session with `POST /api/session` and pass its session token in the
`X-Demo-Session` header for all demo endpoints. **Do not submit real logs.**
Three original fictional events are seeded in each isolated in-memory session.

| Endpoint | Purpose |
|---|---|
| GET /health | Mode and service health |
| POST /api/session | Create isolated, 1-hour demo session |
| DELETE /api/session | Release the caller’s session |
| GET /api/snapshot | Coherent event, group, audit and metrics snapshot |
| POST /api/events | Add a bounded array of fictional log events |
| GET /api/events | View fixed, sanitized event summaries |
| GET /api/incidents | Review severity-based time-window groups, evidence IDs and suggested investigations |
| POST /api/incidents/{incident_id}/review | Approve or reject a draft; nothing is executed |
| GET /api/audit | Session-local review and ingest history |
| GET /api/metrics | Observed demo counts and last ingestion processing time |
| GET /api/benchmark | Separate real BGL sample aggregate evaluation |

For ingestion use `{"fictional_demo":true,"events":[{"timestamp_utc":"2026-12-29T09:05:00Z","severity":"ERROR","component":"PAYMENT","message":"Synthetic dependency timed out"}]}`.
Review accepts `{"decision":"approve","evidence_version":1}` (or `reject`), where
`evidence_version` is read from the exact incident snapshot being reviewed. A
stale version returns HTTP 409; repeating the same decision against the same
version is idempotent.
Warnings and errors are grouped by component and fixed UTC ten-minute
windows, not an ML incident prediction. A new event reopens previously
reviewed evidence. Suggestions are original, deterministic runbook snippets
linked to actual demo evidence IDs, not a generative diagnosis.
Session tokens are independent, 100 sessions maximum, 500 events per
session, 40 per request, 32 KiB maximum body, 1,000-character message limit.
Raw text is discarded after extraction of five fixed indicator categories;
errors never echo input. Dedupe uses session-keyed hashes. Cross-site browser mutations are denied;
responses include no-store, CSP, no-framing and restrictive permissions headers.
These are limited defense-in-depth controls, not production authorization. No production
identity, durable audit, cross-service telemetry or autonomous remediation is
implemented. The BGL benchmark is deliberately separate from unrelated demo
events; extrapolating its research score to them would be misleading.

## Run the benchmark

Python 3.12; tested with Python 3.12.16, NumPy 2.3.5, pandas 2.2.3 and
scikit-learn 1.8.0.

```bash
python -m venv .venv
# Linux or macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e .
opsguard fetch --mode sample
opsguard inspect --mode sample
opsguard evaluate --mode sample --output artifacts/sample_evaluation.json
python -m unittest discover -s tests -v
```

Without package installation, from the repository root on Linux:
`PYTHONPATH=src python -m opsguard.cli evaluate --mode sample`.

The installer and benchmark need Internet only for package and first-time
dataset download; subsequent runs checksum and reuse the private local copy.
The sample download is pinned to an upstream commit and verified with SHA-256.
No dataset files are included in Git. Read [data usage and attribution](docs/DATA_LICENSE.md).

### Full-corpus path (not evaluated yet)

```bash
opsguard fetch --mode full
opsguard evaluate --mode full --fraction 0.01 --output artifacts/full_evaluation.json
```

The official full archive download returned HTTP 403 in the current environment.
The reported results are therefore **only for the official 2,000-record sample**.
The full downloader checks the published archive MD5 and computes a local SHA-256
and streams the log rather than extracting it; when available, the default
1% deterministic record sample bounds memory and reports both population and
retained counts. Use a larger fraction on appropriately sized hardware.
The explicit full-mode command never silently falls back to the sample.

## Evaluation methodology

BGL messages contain an annotation field. A non-dash first field is the positive
target, and the model only uses observed severity, source, component, and a
bounded normalized message. Node IDs, timestamps, original alert tag, and
alert subtypes are excluded from features. Timestamps are used **only to split
by whole calendar day**. The 70/15/15 ordered split uses observed dates; sparse
date sampling leads to uneven row counts. Normalize numeric values, IPs, emails
and selected credential or identifier patterns; text is hashed into fixed
features, never exported. This is not a comprehensive secret scrubber.

- Baseline: severity-level smoothed alert prevalence learned on training data;
  this is deliberately stronger than an always-normal classifier.
- Metadata-only logistic regression and message + metadata logistic regression
  use balanced class weights; feature preprocessing is fitted on training only.
- Pick model by validation average precision; choose each alert threshold by
  maximum validation F2 to favor recall. Apply fixed model/threshold once to held-out
  test; report AP, balanced accuracy, ROC AUC, precision, recall, F2 and raw counts.
- Inspect known vs unseen normalized-message test subgroups. Scores are not
  calibrated probabilities. Repeat messages can still cause optimistic findings.

## Verified result: official sample

All 2,000 records parsed; 143 alert annotations, zero malformed. This sample
spans 2005-06-03 to 2006-01-03, with 171 observed dates.

| Split | Rows | Alerts | Observed dates |
|---|---:|---:|---|
| Train | 1,514 | 117 | Jun 3–Oct 20, 2005 |
| Validation | 275 | 17 | Oct 21–Nov 24, 2005 |
| Test | 211 | 9 | Nov 25, 2005–Jan 3, 2006 |

The message + metadata model was selected by validation AP (0.9790); validation
threshold = 0.2162. Held-out results:

| Model | Test AP | Precision | Recall | TP / FP / FN / TN |
|---|---:|---:|---:|---|
| Severity-rate baseline | 0.3103 | 31.0% | 100% | 9 / 20 / 0 / 182 |
| Metadata logistic | 0.2917 | 31.0% | 100% | 9 / 20 / 0 / 182 |
| Message + metadata logistic | 1.0000 | 64.3% | 100% | 9 / 5 / 0 / 197 |
| Prior-only context | 0.0427 | 0.0% | 0.0% | 0 / 0 / 9 / 202 |

**Interpret cautiously:** nine test positives, one sparse historical sample,
and labels assigned to the same log messages mean that perfect test ranking is
not evidence of generalizable performance. Although all nine test alerts had
unseen normalized message text, related wording may recur, and alert annotations
can closely track severity or message semantics. This benchmark classifies
already emitted log records; it does not predict downtime, prove an actual
incident, or establish root cause. An operational system needs representative
modern telemetry, incident outcomes, separate environments, prospective
validation, calibrated scoring and human review. The full data route and live public deployment are still unfinished.

Machine-generated, reproducible metrics: [artifacts/sample_evaluation.json](artifacts/sample_evaluation.json).

## Current layout

```text
src/opsguard/api.py      # bounded isolated demo API and built UI serving
src/opsguard/data.py     # explicit verified data acquisition, bounded parsing
src/opsguard/model.py    # feature contract, day split, models and evaluation
src/opsguard/cli.py      # fetch, inspect, evaluate commands
frontend/               # React/Vite investigation UI and Node tests
tests/                  # network-free synthetic fixture regression tests
artifacts/              # aggregate sample metrics, fictional demo events
docs/DATA_LICENSE.md    # provenance, source and data-use conditions
docs/ARCHITECTURE.md    # planned service/UX/evidence gates
DEVLOG.md               # incremental decisions and verified milestones
```

## Reproducible checks and deployment

```sh
python -m pip install -e '.[test]'
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
python -m unittest discover -s tests -v
# Start the local API in a separate terminal before the two smoke tests:
# python -m uvicorn opsguard.api:app --host 127.0.0.1 --port 8000 --no-access-log
python scripts/benchmark_demo.py --clients 8 --rounds 10
# In a Chromium-ready environment:
BROWSER_EXECUTABLE=/path/to/chromium npm --prefix frontend run test:browser
```

The bounded load smoke exercises the actual local HTTP entry point, uses 8
independent clients, accepts 1,600 synthetic events in 80 batches, checks
consistent state and releases each session. One local run passed 192
requests, request p50 67.83 ms and p95 163.43 ms; these are one machine/run,
not production capacity or an SLA.

A single-service [Dockerfile](Dockerfile) builds the React client and runs
the API as a non-root user without raw data; [CI](.github/workflows/ci.yml)
defines Python/Node, real browser, load and container smoke checks. Both application and container jobs passed on the
[release commit's GitHub Actions run](https://github.com/Tharun-111/opsguard-ai/actions/runs/52954874353),
including remote Chromium end-to-end and bounded local HTTP smoke, container
startup and health, non-root user and private-data boundary. Persistent hosted
deployment is still pending.

- [Architecture and acceptance gates](docs/ARCHITECTURE.md)
- [Deployment and security limits](docs/DEPLOYMENT.md)
- [Model card and evaluation limits](docs/MODEL_CARD.md)
- [Placement interview walkthrough](docs/INTERVIEW_GUIDE.md)

No autonomous remediation or private organizational logs in the public demo.
