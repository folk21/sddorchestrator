---
type: Reference Guide
title: Verification
description: Actual local check scripts, test ownership and deferred acceptance gates.
---
# Verification

## Check commands

The repository has two different scripts. Run them from the checkout root
with the developer dependencies installed in the active Python environment:

```sh
sh ./run-format.sh
sh ./run-tests.sh
```

`run-format.sh` runs `ruff check --fix` and `ruff format` over `src`, `tests`
and `scripts`; it **modifies** files and invalidates prior canonical check
evidence. `run-tests.sh` is intended to be read-only and runs, in order:

1. Standard-library `unittest` discovery for `tests/test_*.py`.
2. `pytest` for `tests` with its cache plugin disabled.
3. Ruff lint (`check --no-cache`) and formatting (`format --check`).
4. Pyright strict type check using `pyproject.toml`.

Both scripts use `python3` and require installed tools in that interpreter's
environment. Missing Ruff, Pyright or other dev dependencies fail rather
than silently skip. For a focused read-only run:

```sh
PYTHONPATH=src python3 -B -m unittest discover -s tests -p 'test_*.py' -v
python3 -B tools/specs/validate_docs.py
python3 -B tools/specs/validate_state.py
```

The structural SDD validators are separate checks; their PASS does not imply
passing application tests or `apatch CHK`. A local `apatch` configuration
determines the canonical `CHK` commands, which must be verified on the
installed tool and **final intended HEAD**.

## Manual local Ollama smoke test (explicit opt-in only)

The `tests/integration/ollama_smoke.py` script is intentionally **not** named
`test_*.py` and is excluded from both default `unittest` discovery and the
canonical `pytest` collection. Run it separately from the repository root only
when the developer explicitly wants to contact an installed local model:

```sh
python3 tests/integration/ollama_smoke.py --help
python3 tests/integration/ollama_smoke.py \
  --model qwen2.5:1.5b \
  --url http://127.0.0.1:11434 \
  --timeout 90
```

The equivalent environment defaults are `SDD_OLLAMA_MODEL`, `SDD_OLLAMA_URL`,
and `SDD_OLLAMA_TIMEOUT`. Only loopback HTTP origins are permitted. The script
creates an approved **synthetic** Git fixture under a private temporary directory,
passes a fixed synthetic prompt to Ollama without tools, then uses the actual
`TaskLoop`, `ChangeSetValidator`, `ChangeSetZipProducer` and SQLite store. A
correctly scoped proposal may yield `REVIEW_REQUIRED`; its ZIP is verified and
discarded with the fixture. Failed generation, transport errors and unsupported
paths are failures, not fallback-to-mock success. The script does not invoke
`apatch`, publish changes, execute generated code, read the real project as model
context, or authorize live Codex execution. A successful smoke test is not
proof of host isolation, accepted SDD state or safe agent tool use.

The real local model is an explicit external dependency; the canonical suite
remains deterministic and must not start Ollama implicitly.

## Coverage present in source

Tests exist for CLI/doctor, SDD task and plan selection, context assembly and
export, model reply handling and the blocked Codex executor, ChangeSet and ZIP
validation, local apatch status/recovery, SQLite run persistence, private
artifacts and the dependency-injected single-task loop. The module contracts
and `docs/specs/feature-cross-ref.yaml` identify the owning fixtures.
Their existence does **not** demonstrate successful execution, local Codex
eligibility, real installed-apatch compatibility or MVP acceptance.

The task loop's fixture adapters can exercise proposal/evidence flow without
calling an actual model. There is no live `task run` CLI to test yet. Live
Codex CLI tool-free isolation, model entitlement, and the batch logical
Luna/Sol profiles are **not live-verified** by these unit tests.

Additional focused regressions have been authored for the terminal `synced`
`apatch STS` read-only case (`tests/test_apatch_lifecycle.py`), rejection of
unfinished or unconfirmed SQLite attempt/review transitions
(`tests/test_run_persistence.py`), and stale or rebinding `NEEDS_CONTEXT`
responses (`tests/test_task_loop.py`). Their presence is not a passing check:
these follow-up changes have not received final clean-HEAD canonical `CHK`
evidence. The acceptance task must reconcile and execute these tests before
publication.

## Executor Foundation regression inventory (draft, not yet accepted)

The proposed Stage 2 foundation has deferred, mock-based test files:

- `tests/test_executor_plugins.py` for typed capability evidence, unknown states,
  terminal outcomes and fake plugin compatibility.
- `tests/test_codex_probe.py` for missing executables, version/help observations,
  executable drift, subprocess stream capture, output limits, timeout and
  restricted metadata-probe environment.
- `tests/test_executor_selection.py` for unregistered plugins, absent task
  authorization, stale evidence, installation drift, unsupported model/mode,
  forbidden Agent Mode and refusal even with forged positive capability claims.
- Existing `tests/test_codex_executor.py` and task-loop/integration regressions
  remain required to demonstrate that no unapproved live path was enabled.

These files have been authored as `DEVELOP`-stage candidates; their existence
is **not** a passing test result. `MVP02-EF-T05` is the proposed final `ACCEPT`
task for reconciling these regressions, running focused and full checks,
recording actual versions/outcomes and obtaining canonical `apatch CHK`
on the final clean HEAD. No real Codex invocation, entitlement test or
independent tool-free isolation proof is provided by the mock fixtures.
The active MVP-01 checkpoint and its existing acceptance rules are unchanged.

## Live Codex Pilot regression inventory (draft)

The unselected [Live Codex Pilot](specs/planned/codex-live-pilot/subspec.md)
adds candidate `DEVELOP` fixtures, not operational or accepted coverage:

- `tests/test_codex_pilot_security.py` exercises missing/expired containment
  claims, policy mismatch, task/mode authorization and refusal even when
  credential-like evidence is supplied.
- `tests/test_codex_pilot_transport.py` exercises bounded **offline** JSONL
  captures, invalid/contradictory events, terminal states, incomplete output,
  usage limits and refusal-only transport behavior. No live subprocess is run.
- `tests/test_task_loop.py` includes pilot review fixtures that inject
  a fake security result to exercise source/scope revalidation, including
  canonical filesystem-path equivalence, without granting live authority.
- `tests/integration/test_codex_live_pilot.py` exercises offline refusal,
  interruption, source drift, output limits and review-only handoff with a
  disposable Git fixture and real ChangeSet/ZIP validators.

These fixtures were authored during deferred `DEVELOP` work and checked later
in the acceptance pass. On 2026-11-24 the operator reported a successful
post-commit canonical `apatch CHK` for commit `42bc44fe4d5a` on
`feature/mvp02-codex-live-pilot-spec`; the accompanying `STS` reported phase
`committed` and a saved successful verification checkpoint. This is evidence
for that revision, **not** independent host containment or proof of live CLI
execution. This documentation update requires another final clean-HEAD `CHK`
before scoped offline publication.

The developer elected to release the offline foundation separately; the
[Live Pilot draft](specs/planned/codex-live-pilot/subspec.md#scoped-offline-foundation-release-decision-2026-11-24)
retains open isolation, authenticated CLI canary and full workstream acceptance
gates. Missing evidence remains `UNKNOWN` / `BLOCKED`. No live canary may be
started merely to complete the Python suite, and successful tests do not
approve the full workstream or SDD feature acceptance.

## Batch foundation regression inventory (not accepted)

The [batch sub-specification](specs/planned/batch-task-implementation/subspec.md)
contains the normative acceptance oracles `BT-A01`–`BT-A09`. Focused fixtures
are present for the offline foundation; the final acceptance matrix belongs to
[T10](specs/planned/batch-task-implementation/task_impl_plan_10_acceptance_tests.md).

| Fixture | Scope |
| --- | --- |
| `tests/test_batch_task_selection.py` | Normative metadata, eligibility, dependencies and authorization |
| `tests/test_batch_context_archive.py` | Bounded source-pinned context, direct dependency contracts and safe extensions |
| `tests/test_batch_codex_profiles.py` | Trusted alias resolution, capability drift and refusal-only transport |
| `tests/test_batch_candidate_handoff.py` | Candidate formats, exact source/write scope and trusted ZIP metadata |
| `tests/test_batch_apatch_recovery.py` | Local operation planning, bounded diagnostics and uncertain effects |
| `tests/test_batch_session_journal.py` | Schema migration, attempt budgets, private evidence and durable operation outcomes |
| `tests/test_batch_coordinator.py` | Distinct tasks, bounded repair/context, interrupted attempts and unauthorized advancement |
| `tests/test_batch_cli.py` | Bounded CLI arguments, default refusal, read-only status, trusted-envelope matching and existing command compatibility |

The operator reported successful local checks and commits through T08 after
its type-check correction. These are prior operational results, not fresh
verification of the final revision or proof of live isolation. The final
acceptance task must reconcile fixture coverage with every oracle and record
actual commands, versions, exact source identity and outcomes. Missing live
Codex containment/entitlement evidence and installed `apatch` automation
compatibility remain `BLOCKED` or `NOT_RUN`; fixture success cannot replace
those gates. A real canary requires separate authorization and an isolated
environment, not the ordinary Python suite.

## Active SDD-stage testing policy

- MVP-01 `GEN_CODE/CODE` (`DEVELOP`) authors focused regression tests but does not
  execute/debug them or run canonical `CHK` as part of the task.
- For an activated batch workstream, per-task `FMT`, `CHK` and `CMT` require
  explicit task and operation authorization; the final clean-HEAD `CHK` is not waived.
- `UPD_DOCS/DOCS` (`DEVELOP`, MVP-01 T10 / batch T09) reviews guide accuracy and links without
  running application tests, editing CODE-owned contracts or claiming acceptance.
- `GEN_TESTS/E2E_TESTS` (`ACCEPT`, MVP-01 T11 / batch T10) reconciles unit/integration coverage,
  runs the full suite and obtains a final clean-HEAD canonical `CHK` before an
  explicitly authorized merge. A failed check returns to the owning CODE
  task for a new follow-up change; changed source invalidates earlier evidence.

Developers may run checks independently for diagnosis, but a previously green
run cannot substitute for checks on the **final** revision. No commit, push,
mock-based test or ZIP means an SDD task or feature has been accepted. The
proposed FAST/SCOPED/FULL adaptive checks belong to an inactive v2
specification; they do not override this policy.

See [external apatch integration](APATCH.md) and the
[MVP-01 final acceptance plan](specs/active/task-execution-loop/task_impl_plan_11_acceptance_tests.md)
and the [batch final acceptance plan](specs/planned/batch-task-implementation/task_impl_plan_10_acceptance_tests.md).
