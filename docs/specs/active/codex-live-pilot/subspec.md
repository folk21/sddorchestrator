---
type: Specification
title: MVP-02 — Live Codex Pilot
description: Approved bounded native Codex invocation with explicit trust, file protection and independent proposal review.
---
# MVP-02 — Live Codex Pilot

- **Stage:** `MVP-02` (selected Stage 2 workstream).
- **Workstream:** `mvp-02-codex-live-pilot`.
- **Status:** APPROVED for bounded implementation on 2026-12-02; alignment amendment approved on 2026-12-09. Manual offline alignment precedes native transport consolidation; production execution remains blocked.
- **Requirements approval:** APPROVED on 2026-12-02 for LP-R01–LP-R08 and LP-A01–LP-A06; alignment requirements LP-R09–LP-R12 and oracles LP-A07–LP-A10 approved on 2026-12-09.
- **Implementation authorization:** GRANTED for `MVP02-LP-T01`, `MVP02-LP-T06`, `MVP02-LP-T07`, `MVP02-LP-T08`, `MVP02-LP-T02`, `MVP02-LP-T03`, `MVP02-LP-T04`, and `MVP02-LP-T05` under the amended sequence below. Offline alignment is manual; policy/risk approval, live invocation, acceptance and publication remain separate.
- **Acceptance:** PENDING.
- **Roadmap:** [Umbrella delivery stages](../../umbrella_spec_sddorchestrator.md#20-delivery-stages).
- **Predecessor:** [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md), including its independent acceptance and authorization decisions.
- **Feature candidates:** `EXECUTION.AGENT`, `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`, `CLI.HEALTH`, `SDD.TASK_DISCOVERY`, `CONTEXT.RULE_BASED`.

The developer accepted the offline [Executor Foundation](../../archive/workstreams/executor-foundation/subspec.md) and approved this workstream. The December 9 alignment decision retains the existing modules and workstream, adds three bounded offline tasks, and prioritizes a real review-only vertical slice. [STATE.json](../../STATE.json) selects the next manual alignment task in `BLOCKED` to prevent automated dispatch. T01's production policy decision remains unresolved. The [engineering history](../../archive/engineering-history.md) preserves prior decisions and the consumed synthetic attempt. No new model invocation is authorized.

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

The initial synthetic experiment used expendable data, not a real task or
private repository. Direct API fallback and unattended publication are excluded.

### Consumed synthetic transport experiment

The separately approved December 4 one-shot exception has been consumed. The
operator reported a matching launch review and `FAILED / PILOT_USAGE_INVALID`;
reported usage was unknown. The [historical authorization and observation](../../archive/engineering-history.md#2026-12-09--reconcile-the-first-synthetic-attempt-and-align-delivery)
record the original limits and evidence. This is not successful transport
acceptance, verified effective exec policy, or current model entitlement.
Preserve the private attempt receipt; no reset, retry or second synthetic call
is authorized. Existing fixed restrictions remain in force until the experiment
is retired. Any later live experiment needs separate exact invocation approval.

### Finite native eligibility decision

The required trust model is a reviewed native proposal agent, not universal host
isolation. A production positive decision must come from a trusted host-side
verification boundary, independent of the model and target configuration. The
following matrix defines the complete decision questions for the first supported
installation and exact invocation; it is not a positive attestation.

| Question | Required evidence before task execution |
| --- | --- |
| Installation and policy identity | Independently trusted installation; content identities of the actual executable, launcher and relevant execution components; non-secret policy inputs and managed configuration bound to the selected profile and exact effective invocation. Detect drift before launch and before handoff. Do not read or hash credentials. |
| File protection | Independent native enforcement evidence for the actual execution policy, with positive reads and denied create/modify/delete on protected synthetic paths; verify applicability to the authorized target and protected paths and reconcile state before and after. |
| Effective tool and approval policy | Version-matched evidence of the actual effective exec configuration or independent enforcement of every required restriction, including approval denial and unapproved integrations. Requested flags, separate metadata commands and model claims are insufficient alone. |
| Authentication and model eligibility | Independently established authorized ChatGPT login and evidence supporting the exact selected model for the installation/account; catalog alone is insufficient. Revalidate identity, model and authorization at launch. |
| Scope, bounds and cleanup | Verified private scratch, source-pinned read/write grants, exact schema and invocation, finite process/output/workspace/usage limits and cleanup/state reconciliation. Sampled workspace and retrospective token limits are not hard quotas. |
| Authority and residual exposure | Separate task and invocation authorization plus explicit acceptance of the exact remaining read, credential, process and network exposure. Risk approval cannot substitute for technical enforcement. |

Use existing evidence first and perform one focused version-specific feasibility
review of the remaining enforcement questions. Do not extend text diagnostics
without an identified missing observation and a supported way to obtain it. If
all required controls can be independently established, implement a bounded
host-side evidence producer and verify the positive and negative paths. If any
required control cannot be established, report the exact missing control and
stop: choose an independently enforceable alternative or seek a separate
explicit amendment to the native trust boundary. Do not silently treat an
unknown as verified or remove a refusal to make progress. The same rule applies
if model eligibility cannot be established without an invocation: an exact,
separately approved experiment is required, not implicit retry authority.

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
  The consumed synthetic exception is historical; no current exception permits
  a new invocation without the required evidence.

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
  fixtures and fake subprocesses, then separately approved disposable live
  verification. The first synthetic attempt failed; no replay is granted. Full acceptance includes
  canonical checks on a clean HEAD and a separate developer decision. No
  automatic GitHub publication or full-agent fallback is permitted.

- **LP-R09 — Semantic clarity:** Audit all existing production modules for
  non-obvious literals and duplicated semantic values. Give each protocol,
  limit, state, error, schema and parser marker an authoritative named and
  documented representation; prefer enums for closed sets and preserve existing
  serialized values. Do not externalize mandatory invariants as user overrides
  or create a global constants module. Preserve behavior and module boundaries.
- **LP-R10 — Cohesive parsing:** Make parser grammar, field/column semantics,
  interpretation and validation explicit and independently testable. Remove
  repeated work and unrelated responsibilities without loosening rejection of
  malformed, ambiguous, out-of-scope or over-budget input. No generic parser
  framework or new top-level module.
- **LP-R11 — Project-independent diagnostics:** Separate target structure,
  Git identity/marker discovery, host tool availability, configuration and report
  composition. Obtain project-specific paths and required files from validated
  target configuration, and tool requirements from trusted host configuration.
  Reuse the existing target layout and Git identity boundaries where appropriate.
  Keep `doctor` non-executing by default; distinguish marker discovery from
  verified Git identity. Configuration must not grant read/write/execution scope
  or weaken mandatory safety limits. A non-Python target must not need this
  repository's filenames or language manifest.
- **LP-R12 — Consolidate before live integration:** Reuse the common bounded
  subprocess machinery within `mo_models`, the existing version-specific
  protocol adapter and the shared task lifecycle. Separate temporary experiment
  policy from reusable runtime and retire the consumed wrapper after its evidence
  and regression obligations are preserved; never reset the old receipt. Preserve
  bounded sanitized attempt identity, duration, exit, observed bytes, workspace
  and reported usage where available, independently of candidate acceptance.
  Unknown evidence stays unknown. Reuse existing storage for task runs; no new
  execution journal or independent production pipeline.

## Acceptance oracles

- **LP-A01 — Preflight refusal:** Missing operator approval, unselected task,
  stale source, changed executable, unknown model entitlement or unverified
  native protection policy each block before any live coding-model task process.
  The consumed synthetic exception does not permit task dispatch.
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

- **LP-A07 — Semantic preservation:** Inventory the twelve production modules;
  document semantic constants and closed-set types at their owners, retain
  external values and behavior, and verify existing positive/negative fixtures.
- **LP-A08 — Parser clarity:** Named grammar and cohesive parsing stages retain
  equivalent results and refusal codes for valid, malformed, ambiguous and
  boundary inputs; no duplicate parser or new dependency cycle.
- **LP-A09 — Independent inspection:** Python and independently configured
  non-Python fixtures receive correct structural reports; malformed/unsafe
  configuration refuses, missing tools do not masquerade as missing files, and
  a Git marker never proves a checkout. Default doctor launches no commands.
- **LP-A10 — Consolidated lifecycle and evidence:** Native process/diagnostic
  adapters share bounded mechanics without changing their separate privileges;
  consumed experiment code is retired or isolated from runtime, historical receipt
  is preserved, and task evidence persists via the existing lifecycle and storage.
  Missing evidence, unknown effects and replay attempts remain non-success.

## Authorized task sequence

APPROVED denotes implementation authorization, not acceptance or permission to
invoke a live model. The December 9 alignment is eight delivery increments:
manual governance and the finite T01 decision boundary; T06 semantic constants;
T07 parsing; T08 configuration and inspection; completion of T01/T02 native
infrastructure; T03 first real task; T04 documentation; T05 acceptance. The
normative task IDs remain stable; the table is topologically ordered, not
numerically ordered. T06–T08 are explicitly authorized manual offline work that
can proceed while T01's live evidence remains unresolved. T02/T03 may not
advance to live execution until their prerequisites are independently verified.
No automated model dispatch is authorized by the alignment selection.

| Task | Type | Area | Run type | Advisory plan | Dependencies | Status |
| --- | --- | --- | --- | --- | --- | --- |
| [MVP02-LP-T01](#mvp02-lp-t01) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_01_security_feasibility.md) | None | APPROVED |
| [MVP02-LP-T06](#mvp02-lp-t06) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_06_semantic_constants.md) | None | APPROVED |
| [MVP02-LP-T07](#mvp02-lp-t07) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_07_parser_readability.md) | MVP02-LP-T06 | APPROVED |
| [MVP02-LP-T08](#mvp02-lp-t08) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_08_project_inspection.md) | MVP02-LP-T07 | APPROVED |
| [MVP02-LP-T02](#mvp02-lp-t02) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_02_bounded_transport.md) | MVP02-LP-T01, MVP02-LP-T08 | APPROVED |
| [MVP02-LP-T03](#mvp02-lp-t03) | `GEN_CODE` | `CODE` | `DEVELOP` | [Plan](task_impl_plan_03_guarded_integration.md) | MVP02-LP-T01, MVP02-LP-T02 | APPROVED |
| [MVP02-LP-T04](#mvp02-lp-t04) | `UPD_DOCS` | `DOCS` | `DEVELOP` | [Plan](task_impl_plan_04_documentation_sync.md) | MVP02-LP-T01, MVP02-LP-T02, MVP02-LP-T03 | APPROVED |
| [MVP02-LP-T05](#mvp02-lp-t05) | `GEN_TESTS` | `E2E_TESTS` | `ACCEPT` | [Plan](task_impl_plan_05_acceptance_tests.md) | MVP02-LP-T01, MVP02-LP-T06, MVP02-LP-T07, MVP02-LP-T08, MVP02-LP-T02, MVP02-LP-T03, MVP02-LP-T04 | APPROVED |

### MVP02-LP-T01

**Task:** Native Codex CLI feasibility and security policy · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** None. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`. · **Advisory plan:** [task_impl_plan_01_security_feasibility.md](task_impl_plan_01_security_feasibility.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`.

**Execution prerequisites:** Independent Executor Foundation acceptance and developer-approved pilot prerequisites.

#### Required outcome

Establish the exact CLI evidence, native protection requirements, explicit
trust/risk policy and preflight refusal conditions. Demonstrate required file
protections on harmless fixtures and resolve the finite eligibility matrix above;
no live model process is authorized by this task. A failed feasibility decision
remains blocked and requires an explicit alternative design decision.

### MVP02-LP-T06

**Task:** Semantic Constants and Type Safety · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** None. · **Requirements:** `LP-R09`. · **Advisory plan:** [task_impl_plan_06_semantic_constants.md](task_impl_plan_06_semantic_constants.md).

**Feature IDs:** `CHANGES.ZIP_HANDOFF`, `EXECUTION.PLUGINS`, `CLI.HEALTH`.

**Acceptance oracles:** `LP-A07`.

#### Required outcome

Audit all production modules and replace unexplained semantic literals with
owner-local documented constants or closed-set types. Preserve serialized
values, rejection behavior and public contracts; do not rewrite parsers or
configuration semantics during this task.

### MVP02-LP-T07

**Task:** Parser Readability and Responsibility · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T06`. · **Requirements:** `LP-R09`, `LP-R10`. · **Advisory plan:** [task_impl_plan_07_parser_readability.md](task_impl_plan_07_parser_readability.md).

**Feature IDs:** `SDD.TASK_DISCOVERY`, `CONTEXT.RULE_BASED`, `CHANGES.ZIP_HANDOFF`, `EXECUTION.PLUGINS`.

**Acceptance oracles:** `LP-A07`, `LP-A08`.

#### Required outcome

Separate grammar extraction, parsing, interpretation and validation at existing
owners; preserve supported formats, error codes and bounds. Use focused
equivalence and adversarial tests, not a new parser framework.

### MVP02-LP-T08

**Task:** Project Configuration and Inspection · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T07`. · **Requirements:** `LP-R11`. · **Advisory plan:** [task_impl_plan_08_project_inspection.md](task_impl_plan_08_project_inspection.md).

**Feature IDs:** `CLI.HEALTH`, `CONTEXT.RULE_BASED`.

**Acceptance oracles:** `LP-A09`.

#### Required outcome

Deliver project-independent configured inspection with separate structural,
Git-marker and host-tool observations. Preserve the read-only non-executing
default; any public diagnostic schema/label correction must be explicit and
covered by regression tests. Do not enable execution or generalize the apatch
application lifecycle in this task.

### MVP02-LP-T02

**Task:** Bounded native Codex subprocess transport · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T08`. · **Requirements:** `LP-R02`, `LP-R03`, `LP-R04`, `LP-R07`, `LP-R12`. · **Advisory plan:** [task_impl_plan_02_bounded_transport.md](task_impl_plan_02_bounded_transport.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A03`, `LP-A05`, `LP-A10`.

#### Required outcome

Expose an injectable bounded transport and disposable-workspace lifecycle that
refuse to spawn a model for task execution without verified native policy, approved authentication
and separate live authorization. Consolidate bounded process mechanics and
protocol parsing; preserve the failed synthetic outcome and retire the consumed
experiment wrapper only after its remaining regression/evidence obligations
are met. Represent malformed, partial and indeterminate CLI outcomes without
fallback. No replay is authorized.

### MVP02-LP-T03

**Task:** Guarded single-task proposal integration · **type:** `GEN_CODE` · **area:** `CODE` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`. · **Requirements:** `LP-R01`, `LP-R05`, `LP-R06`, `LP-R07`. · **Advisory plan:** [task_impl_plan_03_guarded_integration.md](task_impl_plan_03_guarded_integration.md).

**Feature IDs:** `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`.

**Acceptance oracles:** `LP-A01`, `LP-A04`, `LP-A05`.

#### Required outcome

Connect only an independently authorized and source-pinned candidate to the
existing TaskLoop, shared dispatch, validation, review-only handoff and
durable evidence. Demonstrate one separately authorized real Codex task on a
disposable target; no additional executor lifecycle. Agent workspace changes and CLI
messages cannot write the target checkout, invoke `apatch` or accept a task.

### MVP02-LP-T04

**Task:** Pilot operator documentation sync · **type:** `UPD_DOCS` · **area:** `DOCS` · **rtype:** `DEVELOP` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T02`, `MVP02-LP-T03`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R07`, `LP-R08`. · **Advisory plan:** [task_impl_plan_04_documentation_sync.md](task_impl_plan_04_documentation_sync.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`.

**Acceptance oracles:** `LP-A04`, `LP-A06`.

#### Required outcome

Document only observed and reviewed pilot capabilities, their refusal codes,
native protection, authentication and residual-risk prerequisites, review-only output and verification
steps. Reconcile suspended MVP-01 governance and outdated task-file references
without reactivating it or changing unapproved semantics; any changes of
normative scope require an explicit decision. Keep history out of active plans.
Do not describe an unapproved live runner as available.

### MVP02-LP-T05

**Task:** Native protection and integration acceptance · **type:** `GEN_TESTS` · **area:** `E2E_TESTS` · **rtype:** `ACCEPT` · **Status:** APPROVED.

**Dependencies:** `MVP02-LP-T01`, `MVP02-LP-T06`, `MVP02-LP-T07`, `MVP02-LP-T08`, `MVP02-LP-T02`, `MVP02-LP-T03`, `MVP02-LP-T04`. · **Requirements:** `LP-R01`, `LP-R02`, `LP-R03`, `LP-R04`, `LP-R05`, `LP-R06`, `LP-R07`, `LP-R08`, `LP-R09`, `LP-R10`, `LP-R11`, `LP-R12`. · **Advisory plan:** [task_impl_plan_05_acceptance_tests.md](task_impl_plan_05_acceptance_tests.md).

**Feature IDs:** `EXECUTION.PLUGINS`, `EXECUTION.TASK_LOOP`, `CHANGES.VALIDATION`, `CHANGES.ZIP_HANDOFF`, `OBS.USAGE`.

**Acceptance oracles:** `LP-A01`, `LP-A02`, `LP-A03`, `LP-A04`, `LP-A05`, `LP-A06`, `LP-A07`, `LP-A08`, `LP-A09`, `LP-A10`.

#### Required outcome

Reconcile native protection and explicit trust-policy evidence, fake-process regressions and any
separately approved disposable canary; perform the full checks and final
clean-HEAD `apatch CHK` before a distinct developer acceptance decision.
Missing required protection or authorization is a blocking result, not a waiver.

The existing Codex refusal gates remain operative. The manual alignment checkpoint
blocks automated dispatch; T01 is not accepted. The consumed December 4 decision
does not authorize any new invocation; neither approved task metadata nor a
positive fixture is sufficient for task dispatch.

## Explicit non-goals

- No unverified `CONTROLLED_PROPOSAL` or claims that `read-only` disables tools.
- No local coding agent acting directly on the developer's real checkout.
- No automatic privilege escalation, model fallback, retries, commits, Git
  pushes, pull requests, merges or SDD acceptance.
- No scheduler, multi-task agent, dynamic plugin loading, direct API transport,
  remote worker provisioning or general agent workspace product.
- No universal apatch application, new top-level modules, storage redesign,
  generalized target graph providers, new model providers or speculative
  optimization; those follow the first verified review-only vertical slice.

## Remaining production live activation decisions

1. Verify the installed CLI identity and effective native sandbox, file-protection,
   authentication and tool/config policy; record remaining exposure and obtain
   explicit operator acceptance of the exact policy and residual risks. Mandatory
   containerization is not a prerequisite.
2. Separately approve the bounded live invocation, synthetic fixture, exact model,
   usage budget and authorized mode after the required protections are established.
   The December 4 invocation was consumed; a new approval is required.
3. Verify source identity and task eligibility at the point of execution; no
   automated progression, product feature acceptance or remote publication is
   granted by this workstream's approval.
