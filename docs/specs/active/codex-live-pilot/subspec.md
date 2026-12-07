---
type: Specification
title: MVP-02 — Live Codex Pilot
description: Approved bounded native Codex invocation with explicit trust, file protection and independent proposal review.
---
# MVP-02 — Live Codex Pilot

- **Stage:** `MVP-02` (selected Stage 2 workstream).
- **Workstream:** `mvp-02-codex-live-pilot`.
- **Status:** APPROVED on 2026-12-02 for bounded implementation; T01 has operator-reported native evidence and a developer-approved candidate policy and residual-risk decision for preparation of one synthetic canary; one exact synthetic launch exception is approved on 2026-12-04; production effective exec evidence remains pending.
- **Requirements approval:** APPROVED on 2026-12-02 for LP-R01–LP-R08 and LP-A01–LP-A06.
- **Implementation authorization:** GRANTED on 2026-12-02 for `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`, `MVP02-LP-T04`, and `MVP02-LP-T05` in dependency order; live invocation, policy/risk approval and publication remain separate.
- **Acceptance:** PENDING.
- **Roadmap:** [Umbrella delivery stages](../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Predecessor:** [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md), including its independent acceptance and authorization decisions.
- **Feature candidates:** `EXECUTION.AGENT`, `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

The developer accepted the offline [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md) and approved this workstream. [STATE.json](../../STATE.json) selects T01 in `BLOCKED` pending complete effective-policy evidence. The developer approved preparation of one synthetic live canary under the candidate native policy and accepted the stated residual risks on 2026-12-02. This permits bounded feasibility work and canary design, not automated model dispatch. On 2026-12-04 the developer separately authorized the single synthetic experiment below. The production checkpoint remains blocked; neither the experiment nor its outcome grants task dispatch.

## Purpose and entry conditions

Define the smallest independently authorized pilot that can invoke a local Codex
CLI from `sddorchestrator`, observe its actual outcome, and produce only a
reviewable candidate for the existing ChangeSet/ZIP handoff path. The first
pilot uses an expendable fixture project. A real SDD task is eligible only
after independently verified task authorization, source identity and
verified native protection policy; the fixture run does not constitute acceptance of a real task.

The former `MVP01-T01` checkpoint remains suspended and its approval boundaries remain unchanged. The Executor Foundation predecessor is accepted in its offline scope only. Implementation proceeds in the authorized dependency order; evidence for the exact installed CLI and a reviewed native protection and residual-risk policy remain prerequisites for a live attempt.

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

**Historical release boundary:** the November 24 release did not authorize the five pilot tasks or advance feature acceptance. The December 2 approval supersedes that task-authorization decision only. Native file-protection and process-policy evidence (`LP-A02`), authorized real CLI transport/canary evidence (`LP-A03`) and complete `LP-A06` acceptance remain open. The scoped release is not proof of any live capability.

## Candidate operating mode

The developer decision of 2026-11-30 removes mandatory containers and virtual
machines from the MVP. Use a distinct `NATIVE_PROPOSAL_AGENT` mode using
local Codex CLI and its existing ChatGPT authentication. This is a trusted-tool
proposal mode, not `CONTROLLED_PROPOSAL` or `ISOLATED_AGENT`. The mode is represented in the API but has no production live eligibility path. Strict tool-free mode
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

### Approved synthetic canary preparation (2026-12-02)

The developer approved the candidate `NATIVE_PROPOSAL_AGENT` policy for the
observed Codex CLI 0.171.0 installation: a dedicated operator-owned CODEX_HOME,
read-only native sandbox, approval policy `never`, disabled unapproved tools,
one model call at most, 120 seconds, at most 65536 combined output bytes, no
retry, and synthetic input only. No target Git or `apatch` operation is allowed.
The developer accepted the stated residual readable-host-file, credential,
process and network risks of this mode. This decision approves preparation,
not a model launch or a waiver of any required control. Do not convert this
record into a positive runtime attestation or reuse it for real project data.
The exact model ID, usage budget, installation/policy digest, effective exec
controls and separate invocation permission must still be established.

### Approved single synthetic transport experiment (2026-12-04)

The operator reported `PILOT_LAUNCH_REVIEW_MATCHED` and an exact catalog
containing `gpt-6.2-sol`. The developer explicitly approved one synthetic
transport invocation of that model using the previously accepted candidate
native policy and residual risks. As a narrow exception to the pre-launch
entitlement and effective exec attestation requirements, this experiment may
proceed after fresh successful T01 metadata, catalog and native fixture
observations in the same private scratch environment, with the selected model
and installation/argv-template fingerprints recorded. This is not a T01
acceptance, an effective exec attestation, or a waiver for any real task.
The exception permits only the manual T02 experiment while the T01 automated
dispatch checkpoint remains blocked. All other T02/T03 eligibility and
predecessor requirements remain unchanged.

The operator-only entry point must use fixed synthetic stdin, the schema
requiring only `ok: true` as the expected result, Codex CLI 0.171.0 on macOS,
the approved `~/.sddo-codex` CODEX_HOME, read-only sandbox, explicit never-approve
and integration restrictions. It permits one `exec` process attempt, one
expected terminal turn, 120 seconds, 65536 combined output bytes, at most
128 events of 8192 bytes each, and 1048576 sampled workspace bytes. Reported
input/output usage must be at most 32768/2048 tokens respectively; these are
retrospective checks, not server-side quotas. The controller never retries or
falls back; provider-internal requests/retries are not independently bounded
by the subprocess attempt count. Do not run if that residual limitation is
unacceptable. No real source, task request, arbitrary prompt, ChangeSet, ZIP,
Git/apatch operation, or automatic SDD transition is authorized.

Require explicit operator invocation, unchanged synthetic fixture and schema,
unchanged observed executable/home identity, bounded valid JSONL, one exact
final reply, no reported tool events and confirmed cleanup. Atomically consume
one attempt in the approved dedicated home immediately before launch; retain
the private attempt receipt even on failure or unknown effect. Never reset it
or retry without a separate developer decision. The receipt is a local replay
guard, not tamper-proof authorization or proof of exactly one provider call.
A successful result establishes only observed synthetic transport behavior and
reported usage. Effective exec controls, unobserved tool activity, and
read/credential/process/network isolation must not be inferred from it.

## Normative requirements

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
  Only the explicitly scoped synthetic experiment above may proceed without
  prior model entitlement and complete effective exec attestation.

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
  canary under the explicitly approved synthetic experiment boundary above. Full acceptance includes
  canonical checks on a clean HEAD and a separate developer decision. No
  automatic GitHub publication or full-agent fallback is permitted.

## Acceptance oracles

- **LP-A01 — Preflight refusal:** Missing operator approval, unselected task,
  stale source, changed executable, unknown model entitlement or unverified
  native protection policy each block before any live coding-model task process.
  The sole operator-approved synthetic exception above does not permit task dispatch.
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

## Authorized task sequence

The developer approved these five tasks in dependency order. APPROVED denotes implementation authorization, not acceptance or permission to invoke a live model. T01 is selected for manual feasibility work; subsequent tasks remain dependent on verified predecessor results.

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP02-LP-T01](#mvp02-lp-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_security_feasibility.md) | None | APPROVED |
| [MVP02-LP-T02](#mvp02-lp-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_bounded_transport.md) | MVP02-LP-T01 | APPROVED |
| [MVP02-LP-T03](#mvp02-lp-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_guarded_integration.md) | MVP02-LP-T01, MVP02-LP-T02 | APPROVED |
| [MVP02-LP-T04](#mvp02-lp-t04) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_04_documentation_sync.md) | MVP02-LP-T01, MVP02-LP-T02, MVP02-LP-T03 | APPROVED |
| [MVP02-LP-T05](#mvp02-lp-t05) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_05_acceptance_tests.md) | MVP02-LP-T01, MVP02-LP-T02, MVP02-LP-T03, MVP02-LP-T04 | APPROVED |

### MVP02-LP-T01

**Task:** Native Codex CLI feasibility and security policy · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** None. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`. · **Advisory plan:** [task_impl_plan_01_security_feasibility.md](task_impl_plan_01_security_feasibility.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`.

**Execution prerequisites:** Independent Executor Foundation acceptance and developer-approved pilot prerequisites.

#### Required outcome

Establish the exact CLI evidence, native protection requirements, explicit
trust/risk policy and preflight refusal conditions. Demonstrate required file
protections on harmless fixtures; no live model process is authorized by this task.

### MVP02-LP-T02

**Task:** Bounded native Codex subprocess transport · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`. · **Requirements:** `LP-R02`, `LP-R03`, `LP-R04`, `LP-R07`. · **Advisory plan:** [task_impl_plan_02_bounded_transport.md](task_impl_plan_02_bounded_transport.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A03`, `LP-A05`.

#### Required outcome

Expose an injectable bounded transport and disposable-workspace lifecycle that
refuse to spawn a model for task execution without verified native policy, approved authentication
and separate live authorization. The separately approved single synthetic transport
experiment may run under the narrow exception above; it cannot advance task dispatch.
Represent malformed, partial and indeterminate CLI outcomes without fallback.

### MVP02-LP-T03

**Task:** Guarded single-task proposal integration · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`. · **Requirements:** `LP-R01`, `LP-R05`, `LP-R06`, `LP-R07`. · **Advisory plan:** [task_impl_plan_03_guarded_integration.md](task_impl_plan_03_guarded_integration.md).

**Feature IDs:** `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`.

**Acceptance oracles:** `LP-A01`, `LP-A04`, `LP-A05`.

#### Required outcome

Connect only an independently authorized and source-pinned candidate to the
existing validation and review-only handoff. Agent workspace changes and CLI
messages cannot write the target checkout, invoke `apatch` or accept a task.

### MVP02-LP-T04

**Task:** Pilot operator documentation sync · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R07`, `LP-R08`. · **Advisory plan:** [task_impl_plan_04_documentation_sync.md](task_impl_plan_04_documentation_sync.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`.

**Acceptance oracles:** `LP-A04`, `LP-A06`.

#### Required outcome

Document only observed and reviewed pilot capabilities, their refusal codes,
native protection, authentication and residual-risk prerequisites, review-only output and verification
steps. Do not describe an unapproved live runner as available.

### MVP02-LP-T05

**Task:** Native protection and integration acceptance · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`, `MVP02-LP-T04`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`, `LP-R05`, `LP-R06`, `LP-R07`, `LP-R08`. · **Advisory plan:** [task_impl_plan_05_acceptance_tests.md](task_impl_plan_05_acceptance_tests.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`, `LP-A04`, `LP-A05`, `LP-A06`.

#### Required outcome

Reconcile native protection and explicit trust-policy evidence, fake-process regressions and any
separately approved disposable canary; perform the full checks and final
clean-HEAD `apatch CHK` before a distinct developer acceptance decision.
Missing required protection or authorization is a blocking result, not a waiver.

The existing Codex refusal gates remain operative. The selected T01 checkpoint is blocked for automated dispatch while local feasibility evidence is outstanding. The December 4 decision authorizes only the fixed synthetic experiment above; neither approved task metadata nor a positive fixture is sufficient for task dispatch.

## Explicit non-goals

- No unverified `CONTROLLED_PROPOSAL` or claims that `read-only` disables tools.
- No local coding agent acting directly on the developer's real checkout.
- No automatic privilege escalation, model fallback, retries, commits, Git
  pushes, pull requests, merges or SDD acceptance.
- No scheduler, multi-task agent, dynamic plugin loading, direct API transport,
  remote worker provisioning or general agent workspace product.

## Remaining production live activation decisions

1. Verify the installed CLI identity and effective native sandbox, file-protection,
   authentication and tool/config policy; record remaining exposure and obtain
   explicit operator acceptance of the exact policy and residual risks. Mandatory
   containerization is not a prerequisite.
2. Separately approve the bounded live invocation, synthetic fixture, exact model,
   usage budget and authorized mode after the required protections are established.
3. Verify source identity and task eligibility at the point of execution; no
   automated progression, product feature acceptance or remote publication is
   granted by this workstream's approval.
