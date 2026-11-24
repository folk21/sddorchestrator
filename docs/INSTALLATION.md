---
type: Reference Guide
title: Local Installation
description: Python setup, available CLI commands and guarded manual context export.
---
# Local Installation

## Prerequisites

- Python 3.12+ and a local checkout when using Git-pinned task selection.
- Git for clean-HEAD task selection; `doctor` also accepts a non-Git scaffold.
- Developer dependencies for SDD selection/context export (`PyYAML` and
  `jsonschema`) and repository checks (`pytest`, `ruff`, `pyright`).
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

The console-script equivalent is `sddorchestrator`. `doctor` checks the
scaffold and discovers optional external tools; it neither runs a coding
model nor changes Git or the selected SDD task. Runtime imports for manual
SDD selection use `PyYAML` and `jsonschema`, currently installed by `.[dev]`.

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
  "schema_version": 1,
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
record, file permissions, exact HEAD and cleanliness, task status and
prerequisites. **A valid-looking file cannot authorize a DRAFT task.** With
the current normative T01 checkpoint, the illustrative T03 owner scope is not
an executable example.

Exported snapshots must use an unused `.txt` or `.md` destination outside the
checkout, in an existing writable directory. The command never overwrites a
file; the new snapshot has owner-only permissions and contains potentially
confidential full file contents. Review it before external sharing. Missing
approval, stale Git, invalid scopes and unsafe destinations return a `BLOCKED`
code, normally with exit status 2. No model, tests or `apatch` run during
export.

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
Luna/Sol routing is still proposed. The SQLite evidence store and private
artifact store require caller-chosen private runtime paths;
there is no default public CLI to manage them yet.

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
The SDD workflow's `DEVELOP` stages defer tests and canonical `CHK` until
final acceptance, even though operators can separately investigate failures.
See [verification policy](TESTS.md) and [external apatch](APATCH.md).
