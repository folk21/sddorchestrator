---
type: Reference Guide
title: Local Installation
description: Python setup, available CLI commands and guarded manual context export.
---
# Local Installation

## Prerequisites

- Python 3.12+ and a local checkout when using Git-pinned task selection.
- Git for clean-HEAD task selection; `doctor` also accepts a non-Git scaffold.
- Runtime dependencies `PyYAML` and `jsonschema` are installed with the package; `.[dev]` adds repository check tools.
- External `apatch` only for separately authorized handoffs and Git operations.
  Codex CLI is **not** required for the currently supported CLI commands.

Use an isolated Python environment so `run-format.sh` and `run-tests.sh` do
not accidentally select a system interpreter without the required packages.
From the repository root:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
python -m sddorchestrator --version
python -m sddorchestrator doctor .
python -m sddorchestrator doctor . --json
```

The console-script aliases are `sddorchestrator` and `sddo`; both use the same entry point.
Refresh the editable installation with `python -m pip install -e '.[dev]'`
if the new `sddo` script is missing. `doctor` checks the
scaffold and discovers optional external tools; it neither runs a coding
model nor changes Git or the selected SDD task. Runtime SDD selection uses the installed package dependencies.

## Guarded manual context export

The supported command is:

```sh
sddorchestrator context export /path/to/checkout /private/task-context.txt \
  --authorization-file /private/task-approval.json \
  --owner src/sddorchestrator/mo_context \
  --dependency src/sddorchestrator/mo_sdd \
  --change-path src/sddorchestrator/mo_context/builder.py
```

This is **syntax illustration only**, not authorization for the current task.
`--owner`, `--dependency`, `--focused-test` and `--change-path` are repeatable;
`--no-feature-discovery` disables feature-index owner discovery. The selected
task always comes from `docs/specs/STATE.json` and the normative sub-spec, not
from the command-line owner or approval-file task ID.

The approval file must be independently supplied by the operator, be an
absolute path **outside the repository**, be a regular non-symlink file with
owner-only access (for example mode `0600`) and at most 4096 bytes, and contain
exactly the following JSON fields:

```json
{
  "schema_version": 2,
  "repository": "/absolute/canonical/target",
  "base_branch": "REPLACE_WITH_CURRENT_BRANCH",
  "workstream_id": "mvp-01-task-loop",
  "task_id": "MVP01-T01",
  "base_commit": "REPLACE_WITH_CURRENT_40_CHARACTER_GIT_SHA",
  "requirements_approved": true,
  "implementation_authorized": true,
  "verified_dependencies": []
}
```

The `base_commit` placeholder is intentionally **not** a valid SHA. Replace
values with independently verified authorization and current clean Git HEAD;
do not copy this sample as a claim of approval. The implementation checks the
record, file permissions, canonical repository, exact HEAD and branch at use
time, cleanliness, task status and prerequisites. Replace schema-v1 approval
files with independently authorized schema-v2 records; there is no automatic
upgrade. **A valid-looking file cannot authorize a DRAFT task.** The example
is syntax only; the stabilization checkpoint does not authorize model execution
or automated export.

Exported snapshots must use an unused `.txt` or `.md` destination outside the
checkout, in an existing writable directory. The command never overwrites a
file; the new snapshot has owner-only permissions and contains potentially
confidential full file contents. Review it before external sharing. Missing
approval, stale Git, invalid scopes and unsafe destinations return a `BLOCKED`
code, normally with exit status 2. No model, tests or `apatch` run during
export.

## Batch CLI (offline)

Run from the root of the **target** Git checkout, which may differ from the
checkout used to install the orchestrator. The command uses the current working
directory; there is no batch repository-path flag. All batch arguments are
case-sensitive `key=value` pairs. Unknown or duplicate keys are rejected.

```sh
sddo action=impl-tasks iterations=4 retryOnFail=2 executor=codex workModel=luna retryModel=sol mode=preview
sddo action=impl-tasks mode=status sessionId=ID
```

Replace `ID` with an existing session identifier (1–128 characters, starting
with an ASCII letter or digit; remaining characters may also include `_`, `-`
and `.`). Status accepts only `action`, `mode` and `sessionId`. Preview checks
syntax and Git checkout identity, but does not check task eligibility, profile
entitlement, isolation or operation authorization. A successful preview is
still `BLOCKED` / `BATCH_PREVIEW_ONLY`, not a successful task run.

### Execution parameters and budgets

The desired run syntax is shown below. **The installed default launcher refuses
this request** with `BATCH_LIVE_EXECUTION_UNAVAILABLE` before model or local
workflow dispatch. It does not create a session. Omitting `mode` means `run`.

```sh
sddo action=impl-tasks iterations=4 retryOnFail=2 executor=codex workModel=luna retryModel=sol
```

| Key | Accepted value or range | Default |
| --- | --- | --- |
| `iterations` | 1–32 distinct tasks | Required |
| `retryOnFail` | 0–8 extra corrective attempts per task | Required |
| `executor` | `codex` | Required |
| `workModel` | `luna` or `sol` | Required |
| `retryModel` | `luna` or `sol` | Required |
| `maxContextRounds` | 0–2 per attempt | 2 |
| `maxArchiveBytes` | 1–2097152 bytes | 1048576 |
| `maxSessionModelCalls` | 1–1024 | 128 |
| `maxSessionSeconds` | 1–86400 seconds | 3600 |
| `sessionId` | Existing session ID for resume (optional in run mode) | None |
| `mode` | `run`, `preview`, `status` | `run` |

These are parser limits, not grants. Trusted session/profile policy can impose
stricter limits. With `iterations=4 retryOnFail=2`, each eligible task starts
with the work profile and can have at most two additional attempts using the
retry profile after independently classified fixable failures. Context
extensions use a separate per-attempt budget and keep the current profile;
all calls consume the session call budget (including reserved uncertain calls).
The time limit is checked at stage boundaries; in-flight local operations also
need independently enforced adapter timeouts. A task limit is not a guarantee
that that many eligible tasks exist.

`luna` and `sol` are logical aliases, not Codex model IDs. Trusted host
configuration binds exact model IDs, installed identity, output protocol, mode
and resource limits. Both selected profiles must resolve to the same execution
mode. Profile parsing/resolution cannot authenticate an approval or demonstrate
containment. The built-in batch transport is refusal-only. No CLI argument or
configuration example enables live execution, supplies credentials or switches
to another executor or Agent Mode automatically.

### Trusted composition and context

An independently authorized host can inject `compose_batch_cli_service()`
with a pinned session request factory, trusted authorization/progress sources,
worker and local workflow adapters. The supplied envelope must match the CLI
request; it cannot be rebound by changing arguments. The target needs an
activated batch checkpoint, eligible individual tasks, explicit read/write
scopes, approved dependencies, current Git identity and permitted operations.
The default launcher has no such live composition or approval source. The
repository's current `STATE.json` selects stabilization, not batch execution.

The context builder produces a reproducible ZIP with `manifest.json` and
numbered `files/*.txt` entries. The manifest binds one task and plan, Git
revision/branch, module-map and per-entry hashes, inclusion reasons, explicit
write paths and extension ancestry. Context includes applicable `AGENTS.md`,
workstream constraints, full authorized owner modules and focused tests;
direct dependencies contribute only public `api.py`/`contract.md` files.
A missing `MODULES.md` permits only a bounded public-only fallback, not a
repository dump. Unsafe paths, stale or malformed maps, source drift and budget
excess are refused rather than silently truncated. `NEEDS_CONTEXT` requests
require a reason and independently allowed files or symbols; additional reads
never expand the candidate write scope. The archive is not an `apatch` ZIP.
See the [context contract](../src/sddorchestrator/mo_context/contract.md).

### Session evidence, status and resume

The batch runtime uses ignored `.sddo/runs.db` (SQLite schema v2), private
`.sddo/artifacts/` and, for terminal reports, `.sddo/reports/`. New private
directories use mode `0700` and files `0600`; unsafe or nonprivate paths and
concurrent legacy `.sddorchestrator-runtime/` state are refused. A separately
controlled migration is required for legacy runtime directories. Do not delete
or edit the journal or its sidecars to bypass a recovery gate.

Batch commands emit a JSON report on stdout. Important fields include
`status`, `error_code`, `session_id`, `current_task`, `attempted_tasks`,
`committed_tasks`, `remaining_tasks`, `retry_limit`, `tasks`, `report_path`,
`report_error` and `developer_acceptance`. Per-task entries report the latest
attempt number/status, recorded check/commit outcomes and remaining retries.
`remaining_tasks` counts uncommitted slots, not eligible tasks. Preview also
includes `requested_limits`. Exit 0 means a recorded `LIMIT_REACHED` result
without a report error; preview, incomplete, blocked, failed and uncertain
outcomes use exit 2. `developer_acceptance` is always `NOT_TRACKED`.

`status` uses a read-only transaction against an existing private schema-v2
rollback-mode database. It does not create runtime files, migrate the schema,
recover a journal, write terminal reports or inspect live `apatch STS`. Missing
state, unsupported schema/mode or journal/WAL sidecars block inspection.
An existing terminal report is returned only if it matches the journal; a
missing or conflicting report is not regenerated by status. `CONFIRMED` is
recorded operation evidence, `NOT_RUN` means no recorded operation for that
stage, and `UNKNOWN` is unresolved evidence, not success or rollback.

A trusted host may resume a recoverable session using the same pinned envelope
and `sessionId`, after reconciling Git, task authorization and external effects.
A partially recorded attempt stops as `UNKNOWN` rather than replaying effects.
A confirmed fixable check failure may leave the journal running while waiting
for authorized recovery to the original clean baseline; a correction requires
fresh context and a new ZIP. There is no built-in rollback or automatic recovery
of a dirty checkout. Terminal sessions are inspection-only. There is no public pause or cancel
command; status never resumes a session. See
[local recovery guidance](APATCH.md#batch-planning-and-recovery) and the
[storage contract](../src/sddorchestrator/mo_storage/contract.md).

## Optional Codex discovery

Codex CLI is not required for offline development, `doctor`, manual context
export or the Executor Foundation regression fixtures. If an independently
installed `codex` is present, the *library* can inspect its local version and
CLI help without asking the coding model to generate anything:

```sh
python3 - <<'PY'
from sddorchestrator.mo_models.codex_probe import CodexCliProbe

observed = CodexCliProbe().probe()
print("reason:", observed.error_code)
print("version:", observed.identity.version)
print("installation:", observed.identity.verification.state.value)
print("tool_free_isolation:", observed.tool_free_isolation.state.value)
PY
```

The probe invokes only `codex --version` and `codex exec --help` via a bounded
subprocess in a private temporary directory with a restricted environment.
It does **not** run a model, execute repository tests or invoke `apatch`.
`CODEX_NOT_FOUND` is an expected outcome when Codex is absent. A recognized
version and stat-based executable fingerprint show what was observed locally,
not executable authenticity, model entitlement or permission to execute.
Tool-free isolation remains `UNKNOWN` even when the CLI reports a read-only
sandbox. User-specific Codex configuration and manual smoke-test results are
not evidence of a general-purpose safe execution mode.

`mo_models.registry.TrustedExecutorRegistry` is an injectable, refusal-only
library boundary for the currently proposed `codex_cli` plugin. It requires
trusted SDD authorization and fresh installation evidence; even fully positive
plugin-reported capabilities cannot authorize Controlled Mode without an
independent, approved proof of tool-free isolation. There is no public
executor-selection or live `task run` CLI command.

## Draft Live Codex Pilot boundaries

The current [Live Codex Pilot draft](specs/planned/codex-live-pilot/subspec.md)
adds library-level preflight, offline JSONL classification and proposal review
interfaces, but no executable pilot command. For metadata-only inspection of
an independently installed Codex CLI, an operator can run:

```sh
codex --version
codex exec --help
```

An operator observation of `codex-cli 0.171.0` showed the `--json`,
`--output-schema`, `--ephemeral`, `--ignore-user-config`, `--sandbox` and `--cd`
options. This is CLI **help evidence only**; neither an actual JSONL session
nor the installed host's isolation or model entitlement has been validated.
These commands must not be confused with an authorized live pilot.

`mo_models.pilot_security.PilotSecurityPreflight` checks an authorized task's
claimed workspace hash, trusted issuer/policy labels and short-lived evidence.
It refuses with codes such as `PILOT_TASK_NOT_AUTHORIZED`,
`PILOT_ISOLATION_UNVERIFIED`, `PILOT_POLICY_NOT_APPROVED`,
`PILOT_WORKSPACE_CHANGED` or `PILOT_EXECUTION_NOT_AUTHORIZED`.
Even complete-looking evidence returns `BLOCKED`: the attestation is not
cryptographically authenticated and does not establish containment.

A future live boundary must independently verify the disposable workspace,
filesystem permissions, network and process constraints, executable identity,
credential isolation and cleanup. No host-side adapter or credential setup
procedure is provided. Never use an unrestricted `codex exec`, a prompt-only
policy, or Codex's `--sandbox read-only` flag as a substitute for this proof.
Missing isolation or usable credentials is a **blocking prerequisite**, not a
reason to relax permissions, inherit arbitrary environment variables or retry
outside containment.

`mo_models.pilot_transport.inspect_pilot_capture` accepts only **previously
captured private bytes** and classifies bounded events, terminal state and
reported usage. It never spawns Codex. The corresponding
`RefusalOnlyCodexPilotTransport` refuses before creating a workspace/process.
`mo_orchestration.pilot_review.PilotProposalReviewer` defaults to that same
refusal-only security boundary. A positive injected gate in tests does not
make it safe for production: only an independently approved host verifier
could become a trusted composition dependency. Preserve raw prompts, CLI output
and any credentials outside routine logs; normal diagnostics use bounded
codes and source-independent evidence. No live `task run` is supported.

## Other interfaces and limitations

`mo_orchestration.TaskLoop` is a **library** composition point for trusted,
injected model/validator/handoff/store adapters. It is not exposed as a live
CLI task runner; the concrete Codex adapter is currently blocked by an
unverified tool-free isolation capability. The Executor Foundation plugin
protocol, metadata-only probe and refusal-only selector exist as library
components; they are not selectable CLI options or approved live execution.
The legacy single-task store and private artifacts use caller-chosen paths.
The batch foundation separately provides trusted logical profile resolution
and read-only session status, as described above; live routing remains blocked.

In the injected library workflow, `NEEDS_CONTEXT` can request bounded,
allowlisted source context, but the resulting bundle must preserve the selected
task, Git revision, branch and authorized write scope. The SQLite store refuses
`REVIEW_REQUIRED` when the latest attempt is unfinished or external operations
are unresolved or unconfirmed. These are library-level safeguards, not CLI
commands or proof of live task execution. See the
[orchestration contract](../src/sddorchestrator/mo_orchestration/contract.md)
and [storage contract](../src/sddorchestrator/mo_storage/contract.md).

## Developer checks

```sh
sh ./run-format.sh
sh ./run-tests.sh
```

`run-format.sh` mutates formatting; `run-tests.sh` is intended to be read-only.
Authorized `DEVELOP` stages run inexpensive static and focused checks early. Full canonical checks are required for acceptance; target operations still require explicit authorization. Final
clean-HEAD verification and separate developer acceptance still apply.
See [verification policy](TESTS.md) and [external apatch](APATCH.md).
