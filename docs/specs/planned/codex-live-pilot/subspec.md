---
type: Specification
title: MVP-02 — Live Codex Pilot (Draft)
description: Candidate bounded first live Codex invocation through an explicitly isolated, authorized task path.
---
# MVP-02 — Live Codex Pilot (Draft)

- **Stage:** `MVP-02` (candidate Stage 2 workstream; not selected).
- **Workstream:** `mvp-02-codex-live-pilot` (proposed).
- **Status:** DRAFT; requirements approval is pending.
- **Requirements approval:** NOT GRANTED.
- **Implementation authorization:** NOT GRANTED.
- **Acceptance:** PENDING.
- **Roadmap:** [Umbrella delivery stages](../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Predecessor:** [Executor Foundation draft](../executor-foundation/subspec.md), including its independent acceptance and authorization decisions.
- **Feature candidates:** `EXECUTION.AGENT`, `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

## Purpose and entry conditions

Define the smallest independently authorized pilot that can invoke a local Codex
CLI from `sddorchestrator`, observe its actual outcome, and produce only a
reviewable candidate for the existing ChangeSet/ZIP handoff path. The first
pilot uses an expendable fixture project. A real SDD task is eligible only
after independently verified task authorization, source identity and
containment; the fixture run does not constitute acceptance of a real task.

The current `MVP01-T01` checkpoint, MVP-01 approval boundaries and the separate
Executor Foundation draft remain unchanged. Reported passing tests for
Executor Foundation do not prove an accepted workstream, a merged branch, or
an authorized live run. Entry into implementation requires explicit developer
requirements approval, a selected and valid SDD task/plan, evidence for the
exact installed CLI, and a reviewed isolation policy. A new task cannot be
selected by this draft alone.

The existing `CodexCliExecutor` and `TrustedExecutorRegistry` deliberately
block live execution. The pilot must never bypass or remove those blocks merely
because CLI metadata discovery or a manual smoke test succeeded.

## Candidate operating mode

Use **`ISOLATED_AGENT` only after separate approval** of an independently
enforced disposable execution boundary. The proposed pilot is not a
`CONTROLLED_PROPOSAL` implementation: a read-only Codex sandbox can still
allow tools and therefore is not proof of tool-free operation. The proposed
workspace boundary must constrain host filesystem reads, writes and command
side effects, not merely supply a temporary working directory. If the required
containment cannot be demonstrated with the installed CLI and execution host,
the pilot remains `BLOCKED` rather than falling back to an unisolated process.

An isolated fixture may establish transport feasibility; permission to operate
on a real task requires its own SDD and operator approval. Direct OpenAI API
fallback, model-initiated mode changes and unattended publication are excluded.

## Candidate requirements (not operative)

- **LP-R01 — Independent authorization:** A live attempt requires an explicit
  developer-approved mode/policy, operator-provided task authorization, the
  exact selected task and plan, pinned clean source identity and a finite
  model/time/output budget. A plugin capability claim, a smoke test or an
  executable version cannot supply these approvals.
- **LP-R02 — Contained disposable workspace:** Prepare a fresh fixture/workspace
  with only allowlisted task material. Independently restrict access to host
  repository files, Git metadata, unrelated directories, ambient credentials,
  network destinations and writable roots. A temporary directory, Codex
  `--sandbox read-only`, and prompt instructions alone are insufficient.
  Failure to establish or attest containment is an explicit refusal.
- **LP-R03 — Authenticated process separation:** The selected CLI and identity
  must be revalidated before invocation. Provide only the authentication
  mechanism needed by the approved runtime boundary; do not inherit broad user
  config, secrets, arbitrary environment variables, MCP integrations or tool
  privileges by default. Unsupported credential isolation blocks the pilot.
- **LP-R04 — Bounded machine-readable transport:** Determine the supported
  non-interactive command and its event/output contract on the developer's
  installed Codex version. Limit process lifetime, output and event size,
  attempts, workspace size and cumulative model usage. Invalid, incomplete or
  contradictory JSONL/structured output must produce an explicit non-success
  outcome and must not trigger another executor or a retry by default.
- **LP-R05 — Revalidated authorization and scope:** Bind any result to the
  authorized task ID, context manifest and base Git commit. Neither model
  messages nor workspace contents may broaden readable/editable paths, change
  SDD statuses or grant tools. A changed source base invalidates the result.
- **LP-R06 — Independent proposal validation:** Treat all model output and
  isolated workspace changes as untrusted. Only a separate validated ChangeSet
  for approved paths can enter the existing ZIP handoff; an agent's working
  tree, message, exit code or self-reported test result is never authoritative.
  No direct edits, commits or `apatch` commands on the target checkout.
- **LP-R07 — Honest terminal evidence:** Preserve distinct completed, blocked,
  failed, timed-out, cancelled and uncertain-external-effect outcomes. Capture
  only versioned, bounded, sanitized event evidence and actual reported usage;
  unknown token or monetary cost remains unknown. Protect source, prompts,
  credentials and raw provider output in private storage.
- **LP-R08 — Independent final gates:** Initial verification uses synthetic
  fixtures and fake subprocesses, then one explicitly approved disposable live
  canary if the containment and CLI contracts pass. Full acceptance includes
  canonical checks on a clean HEAD and a separate developer decision. No
  automatic GitHub publication or full-agent fallback is permitted.

## Candidate acceptance oracles (not yet approved)

- **LP-A01 — Preflight refusal:** Missing operator approval, unselected task,
  stale source, changed executable, unknown model entitlement or unverified
  workspace containment each block before any live coding-model process.
- **LP-A02 — Isolation evidence:** An authorized disposable canary demonstrates
  bounded workspace access and rejected attempts outside approved filesystem,
  command and network scope. Claims based only on CLI flags or model text do
  not pass; unavailable proof yields `BLOCKED`.
- **LP-A03 — Transport evidence:** The exact installed CLI can emit a bounded,
  independently parsed terminal event or produces a truthful unsupported,
  timeout, malformed-output or cancelled result. Usage counts are recorded only
  when the CLI actually reports them.
- **LP-A04 — Handoff separation:** A fixture task produces, at most, a
  source-pinned, independently validated review candidate; no change reaches
  the original repository, external `apatch`, SDD checkpoint or Git remote
  without the existing separate gates.
- **LP-A05 — Recovery and limits:** Kill, timeout, interrupted output,
  workspace drift and partial cleanup produce bounded diagnostics and no
  blind replay. Unknown external effects are not represented as successful
  retries.
- **LP-A06 — Regression and acceptance:** Existing blocked Controlled Mode,
  metadata-only probe, pre-execution selection and task-loop authorization
  remain intact. The final verification runs focused and complete checks and
  records the clean-HEAD canonical `apatch CHK` outcome before a separate
  developer acceptance decision.

## Proposed work sequence (not formal tasks)

1. **Security and CLI feasibility:** Reconcile predecessor acceptance, record
   installed Codex version and machine-readable behavior, evaluate containment
   and authentication boundary, and obtain a developer decision on isolated
   execution. No live task run is authorized by this research.
2. **Bounded isolated transport:** Add a replaceable Codex process adapter and
   disposable workspace lifecycle, with fake subprocesses and explicit refusal
   for unverified containment or credentials.
3. **Guarded single-task integration:** Wire an approved, pinned task/context
   to transport and independent ChangeSet/ZIP review gates; no direct target
   checkout changes or external publication.
4. **Documentation sync:** Update operator guidance only after implementation
   evidence exists.
5. **Acceptance:** Reconcile security and integration tests, run complete checks,
   and record exact evidence for a developer-controlled decision.

Before implementation, refine these steps into one normative task section and
one adjacent advisory `task_impl_plan_<nn>_<slug>.md` per task, with explicit
`type`/`area`/`rtype`, dependency and feature mappings. Align validation and
state-selection rules only after a developer-authorized activation decision.
The existing `DEVELOP` test deferral and final `ACCEPT` check policy remain in
force. No task in this sequence is active or authorized yet.

## Explicit non-goals

- No unverified `CONTROLLED_PROPOSAL` or claims that `read-only` disables tools.
- No local coding agent acting directly on the developer's real checkout.
- No automatic privilege escalation, model fallback, retries, commits, Git
  pushes, pull requests, merges or SDD acceptance.
- No scheduler, multi-task agent, dynamic plugin loading, direct API transport,
  remote worker provisioning or general agent workspace product.

## Decisions required before activation

1. Confirm completion and developer acceptance of the Executor Foundation
   workstream independently from its passing checks or pending Git lifecycle.
2. Decide whether an independently enforceable isolated runtime is available,
   including auth and network constraints; otherwise keep the pilot blocked.
3. Approve the bounded live invocation, fixture data, model/usage budget and
   authorized execution mode, independently from SDD task authorization.
4. Confirm the current SDD checkpoint and branch transition, then approve the
   task-level implementation plan and validation updates. This draft does not
   modify `STATE.json`, `AGENTS.md` or feature cross-reference status.
