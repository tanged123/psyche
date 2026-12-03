---
name: backend
description: Rules for backend services, APIs, data pipelines and infrastructure code (HTTP/gRPC services, databases, queues, workers, CLIs that talk to them). Use when designing, writing, reviewing or verifying server-side code, schemas, migrations or deployments.
---

# Backend services

## API boundaries

- Validate and parse input at the edge into typed domain values; reject with
  specific, actionable errors. Never trust client-provided IDs or roles.
- Explicit contracts (OpenAPI, protobuf, JSON Schema) are the source of truth;
  generate clients and types from them rather than hand-syncing.
- Backward-compatible by default: additive changes, versioned breaks, and a
  deprecation path. Pagination, limits and timeouts on every list or call.

## Correctness under concurrency and failure

- Writes are idempotent (idempotency keys, upserts) so retries are safe.
- Transactions own consistency; no read-modify-write races. Prefer database
  constraints over application checks for invariants.
- Every external call has a timeout, bounded retries with backoff and jitter,
  and a defined failure response. No silent fallbacks.
- Background jobs are restartable, observable and safe to run twice.

## Data

- Schema changes are migrations in the repo, reviewed, reversible where
  possible, and safe to run during a rolling deploy (expand, migrate,
  contract).
- Time in UTC with explicit types; money and quantities never as floats.
- Personal and secret data minimized, encrypted where required, and never logged.

## Operability

- Structured logs with request IDs, metrics for rate/errors/latency, traces
  across service hops. Health and readiness endpoints that mean something.
- Configuration through typed, validated settings loaded once at startup;
  secrets from a secret store, never the repo.
- Reproducible builds and deploys from the same pinned environment CI uses.

## Verify

Run the service against real dependencies (containers or a local stack), hit
the changed endpoints with real requests, and test failure paths: timeouts,
duplicate requests, partial writes, migrations on a copy of realistic data.
Load-test before claiming performance. See `verify`.
