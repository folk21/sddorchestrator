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
is syntax only; the selected Live Pilot manual alignment checkpoint is blocked for automated dispatch and does not authorize model execution or automated export.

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
repository's current `STATE.json` selects Live Codex Pilot T06 for manual offline alignment, not batch execution.

The context builder produces a reproducible ZIP with `manifest.json` and
numbered `files/*.txt` entries. Model dispatch independently validates actual
archive bytes, manifest identity and host-supplied `approved_read_paths`.
The manifest and repository navigation metadata are not read grants.
`NEEDS_CONTEXT` never enlarges the write scope. The archive is not an `apatch`
ZIP. See the [context contract](../src/sddorchestrator/mo_context/contract.md).

### Target layout and disclosure

The optional tracked `docs/specs/project-layout.json` configures source/test
roots and public entrypoints. For example, a Kotlin target can declare:

```json
{
  "source_roots": ["shared", "web"],
  "module_root": "shared",
  "import_package": null,
  "public_entrypoints": ["public/api.kt", "contract.md"],
  "test_roots": ["checks"]
}
```

Without this file, Python-oriented defaults apply. Batch declared mode requires
a committed `MODULES.md` at the module root, with immediate child modules,
explicit direct dependencies and the configured public entrypoints. Python mode
also checks static imports. The declared graph is not a language-level import
verification. Arbitrary multi-root module graphs are not supported.

The operator must independently review all paths to be disclosed, including
SDD fragments, rules, layout metadata and focused tests. Trusted library scope
inputs use exact files or directory prefixes ending in `/`; an empty grant
blocks model dispatch. Manual export is a local operation, not consent to send
its content externally. The schema-v2 task approval file alone does not grant
model read scope. No live CLI currently accepts or dispatches these grants.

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

## Live Codex Pilot boundaries

The [Live Codex Pilot](specs/active/codex-live-pilot/subspec.md)
approves native proposal-agent as the intended first live route, subject to separate installation-specific policy and invocation gates. Native
read-only protection is not tool-free isolation or a complete host sandbox.
A live call requires independent evidence for the installed CLI, source and
workspace protections, bounded process behavior, credentials, read disclosure,
cleanup and explicitly accepted residual risk. Strict Controlled Mode and
isolated Agent Mode have their own distinct gates.

Production preflight and executor remain refusal-only. Offline JSONL capture
classification and synthetic native review fixtures do not establish live
capability. There is no public `task run` CLI. See the
[model contract](../src/sddorchestrator/mo_models/contract.md) and
[orchestration contract](../src/sddorchestrator/mo_orchestration/contract.md).

## Developer checks

```sh
sh ./run-format.sh
sh ./run-tests.sh
```

`run-format.sh` mutates formatting; `run-tests.sh` is intended to be read-only.
Authorized `DEVELOP` stages run inexpensive static and focused checks early. Full canonical checks are required for acceptance; target operations still require explicit authorization. Final
clean-HEAD verification and separate developer acceptance still apply.
See [verification policy](TESTS.md) and [external apatch](APATCH.md).
