# MVP01-T08 — Persist durable runs, evidence and usage (Draft Task)

- **Status:** DRAFT — requirements approval PENDING; implementation authorization NOT GRANTED.
- **Workstream:** [`MVP-01`](subspec.md).
- **Task ID:** `MVP01-T08`.
- **Normative requirements:** `MVP01-R07`.
- **Dependencies:** `MVP01-T02`.
- **Implementation plan:** [task_impl_plan_08_durable_evidence.md](task_impl_plan_08_durable_evidence.md).

## Required outcome

Persist a minimal lifecycle of task attempts, external operations, bounded structured logs and evidence references so an interrupted process can be inspected after restart and documentation change history can later be reconstructed.

## Constraints

- Track each run by project, task, plan revision, baseline SHA and attempts.
- Preserve `UNKNOWN`/`INTERRUPTED` for uncertain external side effects and never fabricate token or monetary costs.
- Keep secrets and source contents out of routine logs; store private artifacts with restricted access and hashes.

## Non-goals

- No distributed queue, cloud telemetry service or global model-prompt archive.

## Acceptance oracles

- **MVP01-T08-A01:** After restart, a run retains exact IDs, attempts, operation outcomes and evidence identities.
- **MVP01-T08-A02:** Interrupted/unknown operations cannot be marked successful; missing telemetry and private data are handled safely.
