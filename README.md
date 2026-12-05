# Yubi Sentinel

Deterministic, explainable transcript auditing for **Problem 4 — AI Voice Agent Safety & Invariant Verification**. This local product prototype accepts transcripts, evaluates configurable policy rules, stores audit evidence, and supports reviewer disposition. It is not connected to telephony or customer calls; generated sample calls are explicitly a simulation.

## Architecture

`src/backend/engine.py` evaluates speaker-attributed transcript lines against versioned policy definitions. Findings contain rule ID, version, severity, evidence text and character offsets, rationale, and remediation. Risk is the capped sum of severity weights (low 10, medium 25, high 50, critical 80); it is a prioritization score, not a probability. The FastAPI service persists immutable evaluation snapshots in SQLite, exposes ingestion, batch, exploration, review, policy, and aggregate metrics endpoints. `src/frontend` provides a responsive browser interface served by the same API. SQLite is suitable for reproducible local evaluation; production deployment should use PostgreSQL and a bounded queue/worker pool.

## Run

One-command run (Docker Engine required; initializes SQLite and seeds labeled demo records automatically):

```powershell
docker compose up --build
```

Open http://127.0.0.1:8000. Startup seeds six labeled synthetic calls once; the UI's **Run demo simulation** button can add them again after deletion.

For a local Python run (Python 3.11+):

```powershell
python -m pip install -r requirements.txt
$env:PYTHONPATH='.'
python -m uvicorn src.backend.main:app --reload
```

API docs are at `/docs`, health at `/api/health`. The Transcript Lab also accepts pasted and uploaded transcripts.

## Features and API

- `POST /api/audits` accepts `{ "call_id?", "agent_id?", "transcript" }`; `Idempotency-Key` makes retries safe.
- `POST /api/audits/batch` accepts up to 1,000 record objects and returns per-record outcomes.
- `GET /api/audits` supports search, status, severity, agent, limit, and offset; `GET /api/audits/{id}` returns transcript and evidence.
- `POST /api/audits/{id}/review` records disposition and reviewer note.
- `GET /api/policies`, `/api/metrics`, `/api/events`, `/api/health` expose policy definitions, stored-data aggregates, latest records, and health.
- UI includes overview metrics, audit explorer, transcript testing, evidence detail, review disposition, policy library, CSV/JSON export, and system health.

## Invariants

Nonempty transcripts up to 200,000 characters are accepted; invalid sizes fail validation. Same transcript and enabled policy snapshot yield deterministic findings. Risk is always 0–100. Disabled rules do not fire. Findings record policy versions and source offsets; customer speech is not classified as agent misconduct. Idempotency keys prevent duplicate records. Historical results store their original finding and policy-version snapshot. Review changes leave the original audit result intact. Redacted export is not yet implemented; exports contain original transcript evidence and should be handled as sensitive data.

## Validation and benchmarks

Runtime dependencies and transitive dependencies are pinned with hashes in `requirements.lock`, resolved for Python 3.12. Run `python -m pytest` (install dev tools with `python -m pip install pytest httpx`) and `python tests/performance/benchmark.py 1000`. The benchmark is a policy-engine microbenchmark and reports local observed throughput and percentiles; it is not a full API/load test or a claim of 100,000-call production capacity. No labeled evaluation corpus is included, so precision/recall/F1 are not reported. Workload arithmetic: 100,000 calls/day averages 1.16 calls/s; a 10× burst factor implies 11.6/s. Actual transcript size and peak profile must be measured with deployment data. At higher scale, replace SQLite with PostgreSQL, add bounded async workers and queue backpressure, partition/expire transcript storage, and benchmark end-to-end.

## Tests and security

Tests cover deterministic output, evidence offsets, disabled rules, customer speaker attribution, validation, missing disclosures, API health, idempotency, review, and metrics. No transcript text is logged by application code. Use TLS, authenticated reviewer roles, encrypted storage, and configured retention before production. CORS is permissive for local demo and must be restricted for deployment. Rule matching is deterministic and has no paid AI dependency. Current policy library is illustrative, not legal or regulatory advice.

## Submission

See `SUBMISSION.md`. Provide the final frozen commit SHA to the campus coordinator alongside the repository URL and candidate details.
