# Deployment and verification guide

The public demo is a single web service: FastAPI serves the React production
assets from the same origin. The Dockerfile builds Vite in a Node stage and
copies only the API source, two approved aggregate/fictional JSON artifacts,
and generated assets into a non-root Python runtime image. It does not include
the private BGL dataset or training dependencies. Its startup command binds
all interfaces to the platform-provided `PORT` (default 8000), uses one worker,
and disables access logging.

## Local container test

With Docker installed:

```sh
docker build -t opsguard-demo:local .
docker run --rm -p 127.0.0.1:8000:8000 opsguard-demo:local
```

Visit the loopback port 8000 in a browser. Check `GET /health`, the dashboard
and its complete workflow. The included CI workflow builds and checks the image
and verifies a non-root user and the private-data exclusion. CI itself does not
deploy anything or authorize account changes.

## Free Render web service (when capacity allows)

- Connect the tested repository and select a Docker web service using the
  repository-root Dockerfile. Choose the user's approved free workspace and
  region. Verify a free instance type before creating or changing anything.
- Health-check path: `/health`. No API keys or database credentials are needed.
  Do not create paid services, autoscaling or persistent disk.
- Keep one API worker and one instance because state is process-local.
- After deployment, validate the actual live URL with the complete interactive
  workflow: seed, approval, reopen on new evidence, dedupe, rejection, timeline,
  audit, benchmark, reset and responsive layout. Do not send real logs.
- Record actual host limits and any cold-start behavior. If the account is at
  capacity, keep the tested source and Docker instructions; do not delete
  unrelated projects or upgrade a paid plan to make space.

The project exposes no external endpoints, production tools, user accounts or
execution capability. Session tokens are not general user authentication.
Raw fictional messages are processed transiently; indicator summaries and
session-keyed dedupe hashes expire on the next lookup/creation after the TTL,
are deleted on reset, or are lost on service restart. This is not guaranteed
continuous background erasure, durable state or availability.

## Public-demo limits to communicate

- Free instances may sleep, restart and have limited CPU/RAM. Session state
  disappears on restart. The research report is immutable aggregate JSON.
- Up to 100 short-lived sessions, 500 events/session (seeded events included),
  40 events/batch, 32 KiB write body, 1,000 characters/event. Session capacity
  does not rate-limit direct abusive API clients.
- Same-origin browser restrictions and response headers are defense-in-depth,
  not full authentication, DLP, abuse mitigation or production authorization.
- Before any real deployment: add authenticated tenancy, durable append-only
  decision history, measured rate limits and request timeouts, monitoring,
  production telemetry governance and a formally scoped review policy.
