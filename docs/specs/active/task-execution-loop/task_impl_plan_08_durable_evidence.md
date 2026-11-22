---
type: GEN_CODE
title: MVP01-T08 — Task Implementation Plan (Draft)
description: Advisory technical plan and test inventory for MVP01-T08.
area: CODE
runType: DEVELOP
---
# MVP01-T08 — Task Implementation Plan (Draft)

- **Status:** DRAFT — proposal only; implementation NOT GRANTED.
- **Normative task:** [MVP01-T08](subspec.md#mvp01-t08).
- **Normative sub-spec:** [subspec.md](subspec.md).
- **Acceptance IDs:** `MVP01-T08-A01`, `MVP01-T08-A02`.

## Implementation design and file scope

### Files and persistence boundary

**Inspect:** `mo_logging/{api.py,contract.md,stderr.py}`, `mo_project/api.py`, `pyproject.toml`, `docs/TESTS.md`. **Propose:** `src/sddorchestrator/mo_storage/{api.py,contract.md,sqlite_store.py,schema.py}` and `src/sddorchestrator/mo_artifacts/{api.py,contract.md,local_store.py}` only when separate artifact ownership has real consumers. Add `tests/test_run_persistence.py` and `tests/test_artifact_store.py`.

### Minimal persistence schema (provisional)

```sql
CREATE TABLE run (
  run_id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL,
  task_id TEXT NOT NULL,
  base_commit TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE TABLE attempt (
  run_id TEXT NOT NULL,
  sequence INTEGER NOT NULL,
  status TEXT NOT NULL,
  external_stage TEXT,
  evidence_id TEXT,
  PRIMARY KEY (run_id, sequence)
);
```

Add operation journal and artifact metadata tables only as needed for real external-effect recovery. Persist journal **before** invoking `apatch` and after observing its result; use transactional writes and explicit schema version. Do not conflate SQLite status with the SDD checkpoint in a target Git repo.

### Logging, evidence and usage

Store bounded JSON events with project/task/run/attempt IDs, timestamps, state and error categories. Private diff/prompt/check output artifacts must have owner-only file permissions, length limits, SHA-256 and retention policy. Avoid raw tokens or prompts in normal stderr logging. Token fields remain nullable; distinguish `measured`, `estimated`, and `unknown` when Codex provides incomplete metrics.

### Test inventory

| Proposed test | Oracle and comment |
| --- | --- |
| `tests/test_run_persistence.py::test_transactional_run_survives_reopen` | `A01`: durable identity and attempts |
| `::test_crash_between_intent_and_result_is_unknown` | `A02`: no false successful external effects |
| `::test_duplicate_attempt_commit_is_idempotent` | `A02`: restart does not duplicate records |
| `tests/test_artifact_store.py::test_private_mode_and_sha256` | `A01`: stored content and digest match |
| `::test_secrets_redacted_and_output_bounded` | `A02`: private data absent from routine logs |
| `::test_missing_usage_remains_null` | `A02`: absent counts not reported as zero |

Do not invoke `run-tests.sh` or canonical `CHK` in this DEVELOP task; T11 owns execution.

## T08 implementation evidence (partial, verification deferred)

The local T08 increment adds `mo_storage` (`api.py`, `schema.py`,
`sqlite_store.py`, `contract.md`) and `mo_artifacts` (`api.py`,
`local_store.py`, `contract.md`) plus deferred regression tests
`tests/test_run_persistence.py` and `tests/test_artifact_store.py`.
The SQLite adapter stores versioned run/attempt/operation records, typed
nullable usage, bounded identifier-only events, a change-path index and
private artifact references. An external operation is `UNKNOWN` from the
moment its intent is persisted, and an explicit separately verified result
is required before it is `CONFIRMED`.

The artifact adapter creates owner-only files, verifies bytes and digests,
and supports explicit expiration cleanup. The two stores are not a single
transaction; T09 must coordinate artifact registration, runtime locks, intent
persistence, live `apatch STS` reconciliation and external execution.
No CLI wiring, local model invocation, automatic recovery, or SDD acceptance is
claimed. Tests and canonical CHK remain deferred by the effective policy.

## Proposed v2 durable execution economics (inactive)

Extend the approved persistence contract only after the target runtime exists:
record plugin identifier and version, effective model ID, logical Luna/Sol
profile, architect-assigned complexity, chosen minimum/effective verification,
context strategy and manifest, session identity where real, token/cache usage
with measured/estimated/unknown provenance, attempts and repair reasons.
Avoid persisting raw prompts, access tokens, or source files in ordinary logs.
Treat ChatGPT subscription usage as a separate quota signal, not automatically
as API dollars. Preserve external operation intent before invoking `apatch`.
Proposed tests: process restart with unknown cached-token fields; repeated
attempt records; invalidated context session after a public contract change;
and stable accounting per successfully accepted task.

## Deferred execution rule

Write the tests listed above as real deterministic assertions during this DEVELOP task,
but do **not** execute, debug or tune them to implementation results. Do not run
`run-tests.sh`, pytest, unittest or canonical `apatch CHK`; the final GEN_TESTS
task MVP01-T11 owns verification. When a prerequisite cannot be established
without an executable local feasibility probe, record it as BLOCKED and request
explicit authorization for that bounded research probe (not a test-suite run).
