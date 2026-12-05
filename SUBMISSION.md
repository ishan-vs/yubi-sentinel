# Problem Number & Title: Problem 4 — AI Voice Agent Safety & Invariant Verification

Candidate Name: Ishan Sharma  
Institution & Roll Identifier: VIT Bhopal University | 23BCE11263  
GitHub Repository Link: https://github.com/ishan-vs/yubi-sentinel  
Target Commit Hash: 53002aa770a94b24fbb73b339430f16971190ddd

## 1. Problem Definition
Continuously assess autonomous voice-agent transcripts for policy violations and safety breaches, with evidence that reviewers can verify. The prototype audits supplied transcripts; it is not connected to live telephony.

## 2. Solution Approach with Use Case
A reviewer submits or selects a transcript, receives a deterministic audit with evidence and remediation, inspects the call, and records reviewed, false-positive, or escalated disposition. Deterministic rules provide repeatable hard-boundary checks without paid APIs. Context-sensitive language remains a limitation; conservative human review is preferable to treating a rule score as truth.

## 3. User Interface Design
Responsive dark operations dashboard with stored-record metrics, audit explorer, transcript testing lab, evidence detail, review workflow, policy library, and health view. Demo traffic is labeled simulated.

## 4. System Architecture & Technical Approach
FastAPI validates requests and exposes audit, batch, review, policy, and metrics APIs. A deterministic policy engine evaluates speaker-attributed lines against versioned regex rules. Findings contain rule/version, severity, evidence, offsets, rationale, and remediation. SQLite stores audit snapshots; the static frontend consumes the API. Risk is `min(100, sum(severity weights))`, with low/medium/high/critical weights 10/25/50/80. It is an ordinal triage score, not calibrated probability.

## 5. Invariants, Concurrency & Edge Conditions
Input must be nonempty and at most 200,000 characters; risk stays within 0–100; disabled policies do not trigger; deterministic inputs and policy versions yield deterministic results; customer utterances do not trigger agent-misconduct rules; findings include policy versions and source offsets; idempotency keys deduplicate retries; review disposition does not rewrite the audit snapshot. Tests include invalid/oversized inputs, Unicode, speaker attribution, missing disclosure, evidence offsets, retry behavior, and review flow. SQLite is intended for local single-instance use; multi-worker production concurrency needs PostgreSQL and load testing.

## 6. Empirical Benchmarks & Performance Metrics
Engine-only synthetic benchmark: 1,000 audits in 0.0409 s (24,425 audits/s), p50 0.034 ms, p95 0.063 ms, p99 0.095 ms; Windows 11 (10.0.26300), Python 3.13.2, 110-character transcript. This single local run excludes HTTP and database overhead and is not capacity evidence. Eleven automated tests passed locally. No labeled corpus is provided, so precision, recall, and F1 are omitted. 100,000 calls/day averages 1.16 calls/second; a 10× peak factor is a planning assumption, not measured traffic.

## 7. Trade-Off Analysis & Scalability Limits
Regex checks are fast, explainable, and reproducible but miss paraphrases and context. The exact first scaling bottleneck is synchronous in-request evaluation combined with SQLite's single-writer behavior; at 10× throughput, move ingestion to a bounded queue, run bounded workers, store records in indexed PostgreSQL, and add backpressure and transcript retention controls. Current prototype does not claim production scale.

## 8. AI Assistance Audit Log
OpenAI Codex was used to generate and revise the implementation. During API validation, the generated batch endpoint declared its payload with a query-oriented field helper; FastAPI rejected app startup during route registration. I diagnosed the request-body declaration mismatch, changed it to FastAPI `Body`, and reran the API and unit suite successfully. This is a framework integration defect caught during validation, not a safety-engine defect.
