# Placement interview walkthrough

## Two-minute introduction

OpsGuard AI is an evidence-first incident-triage prototype, not a production
monitor. It addresses the engineering problem of finding relevant signals in
large log streams without suggesting unsafe automatic actions. I built a
Python/FastAPI ingestion and review backend plus a React dashboard and ran a
separate reproducible ML experiment on the official LogHub BGL 2,000-record
sample.

The ML experiment compares a severity-aware baseline with metadata and
message-based logistic regression. It uses whole-day chronological splits
and selects both model and threshold on validation data. The selected model
caught the same nine held-out annotation positives as the severity baseline
and reduced false positives from 20 to five. Nine positives is too few for a
generalization claim. The experiment classifies existing log annotations; it
does not predict outages or prove root causes.

The demo deliberately uses fictional logs. It applies fixed time-window
grouping, maps text to five allowed indicators, discards the original text,
links suggestions to sanitized evidence IDs and records version-checked
human review decisions. It never executes commands or connects to production
systems. I would next validate on representative modern incident outcomes
and implement durable storage, real authorization, rate limits and tenancy.

## Demo sequence (3–5 minutes)

1. Open Investigations; explain the seeded example and the 10-minute UTC
   bucket, and distinguish severity from real incident impact.
2. Select PAYMENT and expand supporting evidence IDs. Point out that the
   suggestions are deterministic diagnostic checks, not LLM diagnoses.
3. Approve the draft and explain that the action only records a review.
4. Add Payment escalation. Show the new evidence reopening the review.
   Repeat it to show dedupe. Add Database pressure for another group.
5. Open Review activity and Event timeline. Explain session isolation,
   reset and expiry. Metrics show actual demo observations, not predicted
   uptime or validated detection accuracy.
6. Open ML benchmark. Explain the exact split, baseline, held-out confusion
   counts, average precision and small-sample limitation.
7. Show tests and privacy boundaries. Do not upload a real log or run a
   simulated suggestion on a real system.

## Common technical questions

| Question | Answer |
|---|---|
| Why not a random train/test split? | Logs are temporally correlated. Whole-day future holdout is a better proxy for deployment drift; still only a sparse historical sample. |
| How is target leakage reduced? | The first-field annotation, node identifiers and timestamps are excluded from model features. Feature transformations and fitted model use training data only; threshold and selection use validation, not test. |
| Why logistic regression? | Sparse hashed text features and metadata can separate this small data set efficiently with a simple baseline. Complex models are not automatically better; calibration and representative validation matter more. |
| Why average precision? | Annotations are rare; AP summarizes ranked positive retrieval without treating true negatives as a large source of accuracy. Actual precision/recall at an operational threshold and counts are still important. |
| Why optimize F2 on validation? | F2 emphasizes recall more than precision. It is an experiment choice, not a universal incident cost model. Operational alert costs should be studied separately. |
| What's genuinely AI here? | The reproducible sklearn classifier is statistical ML on BGL annotations. The fictional incident workflow is deterministic evidence retrieval; no generative AI model is required and no fabricated score is applied to the demo. |
| How does duplication work? | Session-keyed HMAC over canonical typed event data provides exact per-session dedupe. Semantically equivalent or near-duplicate messages are not merged. |
| What avoids a stale approval? | Evidence only appends within a group. The UI sends the count/version shown at confirmation; a server check and lock reject a decision if fresh evidence changed the version. |
| Why a single API snapshot? | It holds one state lock while collecting events, groups, audit and counters, avoiding inconsistent values from four concurrent endpoint responses. |
| Why one worker? | The demo intentionally uses in-memory process-local sessions. Multiple workers would produce missing or inconsistent session state. Production should separate stateless API workers from durable state. |
| Why not store logs? | Public demo receives fictional input only and retains bounded sanitized metadata so raw messages are not displayed. This is not a comprehensive DLP system. |
| Where is the database? | There is no database in this release. This is a bounded transient demo, not a durable audit or production deployment. A future system could use tenant-scoped relational metadata and restricted log storage. |
| What can break the demo? | Cold start, restart, capacity exhaustion, expired token, malformed data and network failure. Session expiry/release and clear error states are tested. A public endpoint needs proper rate limiting and availability monitoring. |
| How did you test performance? | A reproducible local eight-client synthetic HTTP load smoke checks responses and cross-view invariants, reporting request latency on that machine. It is not a stress-limit study or an SLA. |

## Honest résumé phrasing

- Implemented a FastAPI + React fictional incident-triage prototype with
  session-scoped dedupe, evidence-linked investigations, optimistic
  evidence-version review checks and an isolated audit timeline.
- Benchmarked annotation classification on 2,000 verified BGL records:
  nine held-out positive labels, 20→5 false positives against a
  severity baseline at equal observed recall; chronological split and
  explicit sample limitations.

Use only the final verified test and deployment status. Do not claim production
installation, commercial impact, outage prediction, autonomous remediation,
validated diagnosis, or experience with technologies not implemented here.
