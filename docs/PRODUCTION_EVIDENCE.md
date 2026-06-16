# Production Evidence and Limits

This document separates implemented capabilities from proven production behavior.

## Current Test Evidence

- Backend tests: unit and integration tests for API flow, ownership, security headers, PII redaction, guardrails, review, agent tool loop, eval suite, budget cap, job queue, worker processing, prompt registry, runtime manifest and source freshness.
- Frontend tests: TypeScript typecheck and HTML smoke test.
- AI evals: adversarial regression suite with visa certainty, source spoofing and prompt injection cases.

## Current Numbers

Latest local validation:

- Backend tests: 21 passed in the latest local run.
- AI evals: 17 cases after expansion.
- Frontend lint: TypeScript no-emit.
- E2E smoke: homepage contract check; passed in prior local validation, not rerun in the latest PDF-only pass.

## What Is Not Yet Proven

- No load test baseline yet.
- No p95 latency baseline under concurrent traffic.
- No real production error-rate baseline.
- No multi-region or multi-replica test.
- No long-running soak test for worker queue.
- No measured false-negative rate for PII redaction or prompt-injection detection.

## Known Scale Limits

- Postgres queue is appropriate for early production/small workloads, not high-throughput distributed task orchestration.
- Polling workers can create database churn if worker count is high.
- In-memory AI cache is per-process and disappears on restart.
- In-memory AI budget ledger is not suitable for multi-replica production.
- JSONL metrics are local logging, not full observability.

## Recommended Benchmarks Before Public Launch

- 30-minute smoke/load test at expected traffic.
- p50/p95/p99 latency for profile, recommendations, enqueue, pack retrieval.
- Worker throughput: jobs/minute and average job duration.
- AI provider failure simulation.
- Source freshness scheduled run.
- Red-team eval suite with at least 50-100 cases.
- Budget cap simulation across restart/multiple workers.

## Honest Status

The project is now a strong senior AI engineering scaffold with real working components. It is not yet proven at high production scale. The next proof step is measurement: load tests, error-rate baselines, larger eval sets, persistent budget ledger, and real observability backend.
