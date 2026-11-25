---
type: Module Contract
title: Model Execution Boundary Contract
description: Provider-neutral structured replies and fail-closed Codex CLI eligibility.
---
# Model Execution Boundary Contract

## Public API

`mo_models.api` defines immutable `ModelRequest`, `ModelReply`, `ModelResult`,
`TokenUsage`, the `ReplyKind` and `RunStatus` enums, `ModelProtocolError`, and
`ModelExecutorProtocol`. Requests bind a validated `mo_context.api.ContextBundle`
to a selected model and explicit timeout/output budgets. Provider adapters
must not reselect tasks, expand read/write permissions or mutate the checkout.

`mo_models.codec` validates exactly one UTF-8 JSON object with keys `kind`,
`payload`, and `base_commit`. Supported kinds are `PATCH`, `NEEDS_CONTEXT`,
`BLOCKED`. The base commit must match the selected context; duplicate keys,
empty payloads, unsupported kinds, extra fields, and excessive output fail
closed. A `PATCH` response is **untrusted proposed content**, not an applied
edit or a validated ChangeSet. `mo_changes` owns change application.

`TransportCapture` and `decode_capture` classify already-captured exit, timeout,
cancellation, invalid response and success without running a command or storing
stderr. `reported_usage` understands documented `turn.completed.usage` fields
when supplied by a future verified adapter. Missing or malformed usage stays
`unknown` with null counts; unknown tokens are never treated as zero.

## Executor plugin foundation (MVP02-EF-T01 candidate)

`ExecutorPlugin` is a public structural protocol with a read-only `probe()`
returning `ExecutorCapabilities` and an `execute(ModelRequest)` returning the
existing `ModelResult`. The protocol is an injection boundary, **not** a
registry, an execution permission or a new Codex invocation implementation.
Existing `ModelExecutorProtocol` consumers and all model request/reply/usage
DTOs remain unchanged.

`ExecutorIdentity` records a plugin ID and optional observed executable path
and version, with separate `verification` evidence. Unavailable fields stay
`None`, and unknown installation verification stays `UNKNOWN`. Each
`CapabilityEvidence` carries an explicit `CapabilityState`, observation source,
optional stable reason code and optional numeric limit. Relevant observations
cover controlled proposal, isolated agent, tool-free isolation, structured
output, usage reporting and exact model IDs. The states are `SUPPORTED`,
`UNSUPPORTED` and `UNKNOWN`; they cannot be used implicitly as booleans.
Absent or conflicting model entries return `UNKNOWN` through
`ExecutorCapabilities.model_evidence()`. `mode_evidence()` returns only a
mode observation, never a runnable-mode decision. An observed version or a supported
sandbox setting is never by itself tool-free-isolation proof.

Capability DTOs are descriptions of observations, not independently verified
permissions. Their creation does not authorize an executor, bless its evidence,
permit use of a model ID or change task scope/budgets. Installation probing,
evidence freshness, trust registration and fail-closed executor selection remain
separate future tasks. A fake plugin can implement the public protocol in tests
without invoking any process or implying that a real provider is available.


## Local Codex discovery (MVP02-EF-T02 candidate)

`mo_models.codex_probe.CodexCliProbe.probe()` inspects only the locally resolved
`codex` executable through fixed `--version` and `exec --help` arguments. It
accepts an injected `ProbeTransportProtocol`, executable locator and UTC clock
for deterministic fixtures. The default `LocalCodexProbeTransport` uses no
shell, no model request, no repository working directory and no interactive
input; it starts in a disposable private directory with a reduced environment
without inherited credentials or user configuration paths. It captures private
stdout/stderr up to a fixed combined limit, enforces a short timeout and
terminates the subprocess group when needed. After output overflow, it allows
a brief bounded wait for a metadata command that is already exiting. If group
termination is denied, it attempts to reap the direct child and still reports
a bounded cleanup failure rather than claiming verified process-group cleanup.
Commands are metadata probes, not evidence that the executable itself is harmless
or unable to use tools.

`ExecutorIdentity` additionally records a stat-based installation fingerprint
and an observed UTC time. The fingerprint covers the resolved path, device,
inode, size and modification time; it **is not** a digest of executable contents
or a code-signature assertion. The probe checks the fingerprint before, between
and after commands, invalidating all evidence if the observed file changes.
Neither the timestamp nor the fingerprint independently grants freshness or
permission; the later selection boundary must revalidate the actual installation.
Symlinks may resolve to a regular executable, but discovered symlink aliases
are not trusted indefinitely.

A successful version/help probe verifies only the local CLI identity and its
observed version. Even help text mentioning `--json` remains `UNKNOWN` for
structured-output behavior. Model entitlement, `CONTROLLED_PROPOSAL`,
`ISOLATED_AGENT`, tool-free isolation and usage telemetry remain `UNKNOWN`.
Missing executable, unrecognized version, timeout, excessive output, failed
help, invalid clock and executable drift return bounded reason codes with an
unverified identity and no runnable capability. The private transport additionally
records an optional `unavailable_reason` containing only a failure phase and
system errno mnemonic (or `SUBPROCESS_ERROR`), never exception text, paths,
credentials or CLI output. This diagnostic does not alter capability eligibility. No credential inspection,
`codex login`, `codex exec` task invocation, network discovery, Git changes,
`apatch` action, task-state change or automatic fallback is part of probing.
This is a library adapter, not a new CLI command or a trusted plugin registry.

`tests/test_codex_probe.py` contains deferred fake-transport cases covering
missing CLI, local version evidence, executable replacement, bounded failures,
unchanged repository files and disallowed command arguments. Real installation
compatibility and safe tool-free execution remain unverified by those tests.


## Trusted pre-execution selection (MVP02-EF-T03 candidate)

`mo_models.api.ExecutorSelectionRequest` binds an explicit plugin ID and execution
mode to an existing `ModelRequest`, a previously selected `SelectedTask` and an
independently obtained `TaskAuthorization`. `ExecutorSelectionResult` is an
immutable outcome with a bounded refusal code and no executable capability.
`ExecutorSelectionProtocol` is a selection-only composition port; it cannot
execute a model or grant a new task, scope, privilege or budget.

`mo_models.registry.TrustedExecutorRegistry` is constructed by trusted application
code with at most one explicitly injected `codex_cli` plugin. There is no
runtime registration method, repository-supplied plugin loading, dynamic imports
or provider fallback. The default `CodexCliPlugin` composes a new metadata-only
`CodexCliProbe` and the existing blocked `CodexCliExecutor`. The registry first
requires a matching approved task and operator decision, verified prerequisite
IDs, and matching pinned task/context identity. Unknown plugin IDs and Agent
Mode are refused before a probe runs. A fresh `probe()` is required for each
controlled-mode decision; cached caller claims are never accepted as evidence.

The selector requires a recognized installation ID and version, a UTC observation
no older than 60 seconds and not in the future, and a rechecked stat fingerprint
of the exact resolved executable path, using the probe module's shared
`fingerprint_executable()` helper. A changed path, changed file, malformed
observation, failed probe or ambiguous identity is blocked. The fingerprint is
only stat-based drift detection, not content signing or a trust attestation.
Even for a trusted plugin, exact requested-model support, mode support and
structured-output evidence must each explicitly be `SUPPORTED`; absent or
contradictory fields are refused. Merely listing a model or setting `--sandbox
read-only` does not establish entitlement or tool-free execution.

The **current selector has no live eligibility success path**. Even a test fake
reporting every capability as `SUPPORTED` receives
`CONTROLLED_PROOF_NOT_AUTHORIZED`: there is no independent, approved
installation-specific tool-isolation attestation yet. No API method in this
module invokes a model through selection. Making a mode eligible or enabling
actual dispatch requires a new approved task and verified isolation policy.
Selection does not change the current `STATE.json`, publish artifacts, run
checks, invoke Git, or replace independent ChangeSet/apatch gates. This draft
implementation does not activate the planned workstream or mark it accepted.

`tests/test_executor_selection.py` contains deferred fake-plugin and fake CLI
observations for unknown plugins, absent authorization, stale observations,
install drift, unverified model/mode/output evidence, forbidden Agent Mode and
refusal even with forged positive isolation evidence. The final acceptance task
must run these tests and canonical checks on the exact final intended HEAD.

## Codex CLI safety gate

`CodexCliExecutor.execute` currently returns `BLOCKED` with
`TOOL_FREE_ISOLATION_UNVERIFIED` and **does not spawn any process**. The installed
Codex version, model access, tool-free isolation and actual output envelope have
not been verified in the developer environment. Read-only sandbox behavior
is not evidence that tools are disabled. Supplying a string, mock version or
untrusted caller flag must never bypass this gate. Introducing a real process
runner requires independently recorded T01 capability evidence, a reviewed
non-bypassable isolation mechanism and separate developer authorization.

The module is transport-neutral: future independently approved providers may
implement `ModelExecutorProtocol`, but none inherits privileges from the
existence of a context bundle or an SDD task plan. No direct API, Agent Mode,
`apatch` invocation, Git operation, tool execution, test execution, or remote
publication is performed here.


## Live Codex Pilot feasibility boundary (MVP02-LP-T01 candidate)

`mo_models.api.PilotSecurityInspectorProtocol` and
`default_pilot_security_inspector()` expose the default refusal-only gate
through the public module boundary; other modules do not import the private
`pilot_security` implementation. The factory does not authenticate host
containment or authorize a model invocation.

`PilotContainmentAttestation`, `PilotSecurityRequest` and
`PilotSecurityResult` are immutable public data contracts for examining a
**claimed** independent host containment policy. `PilotSecurityPreflight` is a
pure, refusal-only inspector; it never launches Codex, reads ambient credentials,
performs Git operations or changes executor selection. The inspection requires
an already authorized and source-bound task, an `ISOLATED_AGENT` selection, a
SHA-256 workspace identity, and short-lived attestation metadata naming an
issuer, policy, workspace and evidence digest. The maximum evidence lifetime
for this candidate is 60 seconds.

An attestation's issuer/policy fields and digests are untrusted input, not
signatures or proof of containment. Configuring expected identifiers only
checks claim consistency; it does not verify the issuer, the filesystem,
network, process or credential boundary. Even a well-formed, fresh claim yields
`PILOT_EXECUTION_NOT_AUTHORIZED`. Missing approval, stale evidence, mismatched
workspace or unsupported mode yields stable refusal codes. Future host-side
verification requires independent developer approval, actual isolation evidence,
and a separately reviewed launch gate; it cannot be inferred from this DTO.

`TrustedExecutorRegistry` still refuses Agent Mode, and `CodexCliExecutor`
still returns `TOOL_FREE_ISOLATION_UNVERIFIED`. The draft pilot specification
and selected MVP-01 checkpoint are unchanged. The focused regressions in
`tests/test_codex_pilot_security.py` are **authored but not run** under the
`DEVELOP` test-deferral policy.

## Bounded Live Pilot event inspection (MVP02-LP-T02 candidate)

`mo_models.api` defines `PilotTransportLimits`, `PilotWorkspaceLease`,
`PilotCapturedProcess`, `PilotTransportRequest`, `PilotTransportObservation`,
`PilotCaptureStatus` and injectable workspace, process-capture and event-transport
protocols. These are data contracts, **not** host attestations or runnable
implementations. `PilotWorkspaceLease` is only an opaque claim; a digest alone
cannot prove process, filesystem, credential or network isolation. No host
workspace provider or live Codex process adapter is shipped in this task.

`pilot_transport.RefusalOnlyCodexPilotTransport.execute()` calls the existing
T01 `PilotSecurityPreflight` and returns `BLOCKED` for every candidate. It never
calls a capture source or workspace lifecycle, starts a process, resolves Codex
credentials, loads user configuration or enables a model plugin. A forged
positive preflight result also cannot open a launch path. Existing
`TrustedExecutorRegistry` and `CodexCliExecutor` refusal gates are unchanged.

`pilot_transport.inspect_pilot_capture()` is a **pure offline decoder** for
already captured, private JSONL. A synthetic `COMPLETED` means only that the
provided event bytes appear consistent; it cannot authorize execution,
validate model-generated changes or advance the SDD state. A trusted future
host adapter must independently enforce all limits before and during a process.
The decoder checks one attempt, bounded output, elapsed time, workspace size,
per-event and total event limits, UTF-8/JSON validity, duplicate keys, known
event names, ordering and a unique terminal turn event. It distinguishes
failed, cancelled, timed-out, blocked and cleanup-uncertain outcomes. Missing
exit/cleanup/size evidence is `UNKNOWN`. CLI usage is recorded only when the
terminal event includes nonnegative provider token counts; absent usage is
`UNKNOWN`, not zero. Reported token counts above configured limits fail.

Captured raw stdout must remain in private, bounded storage, never in normal
logs or diagnostics. Observations contain only stable error codes, event count,
terminal type and optional reported usage; they do not contain prompt, source,
provider text, filesystem paths or credentials. This candidate does not verify
Codex 0.171.0 event compatibility, authenticate runtime containment, create a
workspace, or launch a live canary. Its regressions in
`tests/test_codex_pilot_transport.py` are authored but **not run** during the
`DEVELOP` stage; acceptance and canonical clean-HEAD checks remain deferred.
