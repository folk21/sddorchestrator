---
type: Specification
title: MVP-02 — Live Codex Pilot (Draft)
description: Candidate bounded native Codex invocation with explicit trust, file protection and independent proposal review.
---
# MVP-02 — Live Codex Pilot (Draft)

- **Stage:** `MVP-02` (candidate Stage 2 workstream; not selected).
- **Workstream:** `mvp-02-codex-live-pilot` (proposed).
- **Status:** DRAFT; requirements approval is pending.
- **Requirements approval:** NOT GRANTED.
- **Implementation authorization:** NOT GRANTED.
- **Acceptance:** PENDING.
- **Roadmap:** [Umbrella delivery stages](../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Predecessor:** [Executor Foundation draft](../../active/executor-foundation/subspec.md), including its independent acceptance and authorization decisions.
- **Feature candidates:** `EXECUTION.AGENT`, `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

Execution planning remains on hold after [architecture stabilization](../../archive/workstreams/architecture-stabilization/subspec.md) while the selected Executor Foundation is reviewed. Existing approval history is retained; no task is selected here and no live execution is authorized.

## Purpose and entry conditions

Define the smallest independently authorized pilot that can invoke a local Codex
CLI from `sddorchestrator`, observe its actual outcome, and produce only a
reviewable candidate for the existing ChangeSet/ZIP handoff path. The first
pilot uses an expendable fixture project. A real SDD task is eligible only
after independently verified task authorization, source identity and
verified native protection policy; the fixture run does not constitute acceptance of a real task.

The former `MVP01-T01` checkpoint is suspended; MVP-01 approval boundaries and the separate Executor Foundation draft remain unaccepted. Reported passing tests for
Executor Foundation do not prove an accepted workstream, a merged branch, or
an authorized live run. Entry into implementation requires explicit developer
requirements approval, a selected and valid SDD task/plan, evidence for the
exact installed CLI, and a reviewed native protection and residual-risk policy. A new task cannot be
selected by this draft alone.

The existing `CodexCliExecutor` and `TrustedExecutorRegistry` deliberately
block live execution. The pilot must never bypass or remove those blocks merely
because CLI metadata discovery or a manual smoke test succeeded.

## Scoped offline foundation release decision (2026-11-24)

The developer chose to release the **offline-only foundation** separately from
this proposed live pilot. This is a scoped publication decision, not approval
of the requirements below, authorization of any `MVP02-LP` task, acceptance
of the entire workstream, or acceptance of the associated feature IDs.

The bounded offline deliverable consists of refusal-only containment preflight,
inspection of previously captured bounded JSONL, and independent source/scope
validation followed by review-only ChangeSet/ZIP handoff in synthetic fixtures.
The built-in security gate still blocks every live invocation; test-injected
positive decisions are not production containment evidence. Operator-reported
post-commit checks for this offline subset are recorded in the
[engineering history](../../archive/engineering-history.md#2026-11-24--offline-codex-foundation-scoped-release-decision).

**Still open:** native file-protection and process-policy evidence (`LP-A02`), authorized real CLI transport/canary evidence
(`LP-A03`), the predecessor's acceptance, and complete `LP-A06` workstream
acceptance. A release of the offline subset cannot waive the applicable approval and evidence requirements. The native policy below supersedes the earlier mandatory independent isolation design for this candidate only.
The original five candidate tasks remain `DRAFT`; `STATE.json` and feature
acceptance are unchanged. Final publication of the scoped subset requires a
new successful canonical `apatch CHK` on the exact clean HEAD **after** this
release-documentation change, followed by developer review and the separate
`apatch` push/PR/merge/sync lifecycle. Any later live work requires its own
SDD approvals, verified native protections and a fresh source baseline.

## Candidate operating mode

The developer decision of 2026-11-30 removes mandatory containers and virtual
machines from the MVP. Propose a distinct `NATIVE_PROPOSAL_AGENT` mode using
local Codex CLI and its existing ChatGPT authentication. This is a trusted-tool
proposal mode, not `CONTROLLED_PROPOSAL` or `ISOLATED_AGENT`. The name is a
candidate API value, not an implemented capability. Strict tool-free mode
retains its existing refusal; independently isolated agents remain optional
future work. No fallback between modes is permitted.

Run the CLI from a private disposable directory outside the target checkout,
with a read-only Codex sandbox and verified additional native file protections
as needed. A scoped input bundle limits supplied context, not all possible
reads. Native CLI and its sandbox are trusted components; residual access to
other readable files, authentication and network must be assessed and explicitly
accepted by the operator before any live attempt. Do not claim comprehensive
host, credential or network isolation. Refuse when required protections cannot
be verified, when the operator requires stronger guarantees than the mode offers,
or when authorization is missing. Only the controller may validate proposals and
invoke external `apatch` under separate authority.

The initial live canary uses expendable synthetic data, not a real task or
private repository. Direct API fallback and unattended publication are excluded.

## Candidate requirements (not operative)

- **LP-R01 — Independent authorization:** A live attempt requires an explicit
  developer-approved mode/policy, operator-provided task authorization, the
  exact selected task and plan, pinned clean source identity and a finite
  model/time/output budget. A plugin capability claim, a smoke test or an
  executable version cannot supply these approvals.
- **LP-R02 — Native workspace and file protection:** Prepare a private, bounded
  disposable working directory outside the checkout with only allowlisted task
  material; do not copy `.git`, runtime records, user configuration or secrets.
  Use the verified read-only Codex sandbox and a reviewed native write policy
  covering the target checkout, Git metadata and protected paths. Independently
  test denied writes on synthetic fixtures before approval; a digest check
  detects changes but does not prevent them. A temporary directory or prompt
  alone is insufficient. Reconcile source and protected state before and after
  the attempt; any drift or uncertain side effect blocks handoff and retry.
- **LP-R03 — Native authentication and tool policy:** Revalidate the executable
  and installed CLI behavior. Use the existing operator-authorized ChatGPT login
  without reading, exporting or copying credentials into context or logs. Pass
  an explicit minimal environment; disable unapproved integrations, hooks,
  rules/config inheritance and network-enabled tools where supported and verify
  the effective configuration. Do not use sandbox/approval bypass flags. Record
  remaining readable-file, credential, process and network risks and obtain
  explicit operator acceptance of the exact policy; an unacceptable or unknown
  required protection blocks execution. Do not infer model entitlement from login.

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
  any workspace changes as untrusted. Only a separate validated ChangeSet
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
  canary if the approved native protection and CLI contracts pass. Full acceptance includes
  canonical checks on a clean HEAD and a separate developer decision. No
  automatic GitHub publication or full-agent fallback is permitted.

## Candidate acceptance oracles (not yet approved)

- **LP-A01 — Preflight refusal:** Missing operator approval, unselected task,
  stale source, changed executable, unknown model entitlement or unverified
  native protection policy each block before any live coding-model process.
- **LP-A02 — Native protection evidence:** Harmless local probes and synthetic
  fixtures verify the effective native sandbox, denied writes to protected
  fixture paths, bounded context delivery and unchanged protected state. Test
  required tool/config restrictions and report remaining read, credential and
  network exposure honestly. A missing required protection or residual-risk
  approval yields `BLOCKED`; flags and model claims alone are insufficient.
  No container, VM or universal host-isolation proof is required for this mode.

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

## Proposed task sequence (not selected or authorized)

The following task definitions and plans are **DRAFT**. They do not select an SDD
checkpoint, authorize live Codex execution, approve a native execution policy or
accept the Executor Foundation predecessor. Each candidate must receive a
separate developer authorization before implementation.

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP02-LP-T01](#mvp02-lp-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_security_feasibility.md) | None | DRAFT |
| [MVP02-LP-T02](#mvp02-lp-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_bounded_transport.md) | MVP02-LP-T01 | DRAFT |
| [MVP02-LP-T03](#mvp02-lp-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_guarded_integration.md) | MVP02-LP-T01, MVP02-LP-T02 | DRAFT |
| [MVP02-LP-T04](#mvp02-lp-t04) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_04_documentation_sync.md) | MVP02-LP-T01, MVP02-LP-T02, MVP02-LP-T03 | DRAFT |
| [MVP02-LP-T05](#mvp02-lp-t05) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_05_acceptance_tests.md) | MVP02-LP-T01, MVP02-LP-T02, MVP02-LP-T03, MVP02-LP-T04 | DRAFT |

### MVP02-LP-T01

**Task:** Native Codex CLI feasibility and security policy · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT.

**Dependencies:** None. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`. · **Advisory plan:** [task_impl_plan_01_security_feasibility.md](task_impl_plan_01_security_feasibility.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`.

**Execution prerequisites:** Independent Executor Foundation acceptance and developer-approved pilot prerequisites.

#### Required outcome

Establish the exact CLI evidence, native protection requirements, explicit
trust/risk policy and preflight refusal conditions. Demonstrate required file
protections on harmless fixtures; no live model process is authorized by this task.

### MVP02-LP-T02

**Task:** Bounded native Codex subprocess transport · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT.

**Dependencies:** `MVP02-LP-T01`. · **Requirements:** `LP-R02`, `LP-R03`, `LP-R04`, `LP-R07`. · **Advisory plan:** [task_impl_plan_02_bounded_transport.md](task_impl_plan_02_bounded_transport.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A03`, `LP-A05`.

#### Required outcome

Expose an injectable bounded transport and disposable-workspace lifecycle that
refuse to spawn a model without verified native policy, approved authentication
and separate live authorization.
Represent malformed, partial and indeterminate CLI outcomes without fallback.

### MVP02-LP-T03

**Task:** Guarded single-task proposal integration · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** DRAFT.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`. · **Requirements:** `LP-R01`, `LP-R05`, `LP-R06`, `LP-R07`. · **Advisory plan:** [task_impl_plan_03_guarded_integration.md](task_impl_plan_03_guarded_integration.md).

**Feature IDs:** `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`.

**Acceptance oracles:** `LP-A01`, `LP-A04`, `LP-A05`.

#### Required outcome

Connect only an independently authorized and source-pinned candidate to the
existing validation and review-only handoff. Agent workspace changes and CLI
messages cannot write the target checkout, invoke `apatch` or accept a task.

### MVP02-LP-T04

**Task:** Pilot operator documentation sync · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** DRAFT.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R07`, `LP-R08`. · **Advisory plan:** [task_impl_plan_04_documentation_sync.md](task_impl_plan_04_documentation_sync.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`.

**Acceptance oracles:** `LP-A04`, `LP-A06`.

#### Required outcome

Document only observed and reviewed pilot capabilities, their refusal codes,
native protection, authentication and residual-risk prerequisites, review-only output and verification
steps. Do not describe an unapproved live runner as available.

### MVP02-LP-T05

**Task:** Native protection and integration acceptance · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** DRAFT.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`, `MVP02-LP-T04`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`, `LP-R05`, `LP-R06`, `LP-R07`, `LP-R08`. · **Advisory plan:** [task_impl_plan_05_acceptance_tests.md](task_impl_plan_05_acceptance_tests.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`, `LP-A04`, `LP-A05`, `LP-A06`.

#### Required outcome

Reconcile native protection and explicit trust-policy evidence, fake-process regressions and any
separately approved disposable canary; perform the full checks and final
clean-HEAD `apatch CHK` before a distinct developer acceptance decision.
Missing required protection or authorization is a blocking result, not a waiver.

This suspended sequence does not alter the selected Executor Foundation checkpoint, feature
traceability status, the existing Codex refusal gates or the `DEVELOP` test
deferral. Stage-aware selection and activation are separate developer-approved
changes; this draft is not executable through task selection.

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
2. Approve the exact native sandbox and file-protection policy, auth use and
   residual read/tool/network risks after harmless local tests; otherwise keep
   the pilot blocked. Mandatory containerization is not a prerequisite.
3. Approve the bounded live invocation, fixture data, model/usage budget and
   authorized execution mode, independently from SDD task authorization.
4. Confirm the current SDD checkpoint and branch transition, then approve the
   task-level implementation plan and validation updates. This draft does not
   modify `STATE.json`, `AGENTS.md` or feature cross-reference status.
