---
type: Module Contract
title: Model Execution Boundary Contract
description: Provider-neutral structured replies and fail-closed Codex CLI eligibility.
---
# Model Execution Boundary Contract

## Model replies and capabilities

`ModelExecutorProtocol.execute(ModelRequest)` returns a bounded `ModelResult`
for an already selected, source-pinned context. Executors cannot approve tasks,
change read/write scope, mutate the checkout or grant themselves tools.
`mo_models.codec` accepts exactly one UTF-8 JSON object containing `kind`,
`payload` and `base_commit`: `PATCH`, `NEEDS_CONTEXT` or `BLOCKED`. It rejects
missing/extra/duplicate fields, empty payloads, unsupported kinds, size excess
and mismatched base SHA. A `PATCH` remains untrusted until `mo_changes` validates
it. Captured transport failures, timeout and cancellation are distinguished
from successful replies; unavailable token usage remains unknown, not zero.

`ExecutorPlugin` exposes read-only `probe()` and `execute()` contracts.
Capability evidence distinguishes `SUPPORTED`, `UNSUPPORTED` and `UNKNOWN` for
modes (including the candidate `NATIVE_PROPOSAL_AGENT`), tool isolation,
structured output, usage and exact model IDs. Missing or
conflicting observations remain `UNKNOWN`. Observed capabilities and installation
identity are not permissions or isolation attestations.

## Codex discovery and selection

`CodexCliProbe` invokes only `codex --version` and `codex exec --help` without
a shell, model call or repository working directory. Its bounded subprocess
transport uses a private temporary directory, restricted environment, no
interactive stdin and output/time limits. Cleanup failures (including group
signal `EPERM`) remain bounded unavailable outcomes; direct-child reaping does
not falsely confirm process-group cleanup.

The probe records UTC observation time and a stat-based executable fingerprint
(path, device, inode, size and modification time). Fingerprints detect drift,
not executable authenticity. Version/help evidence does not prove entitlement,
structured output, Agent Mode or tool-free isolation; uncertain evidence fails
closed with stable codes and without exposing CLI output or credentials.

`TrustedExecutorRegistry` accepts only trusted, explicitly injected plugins and
matching authorized task/context identity. It rejects unknown IDs, isolated and native agent modes,
stale/future observations (over 60 seconds old), fingerprint drift, unsupported
model IDs or modes, and missing structured-output evidence. It has **no live
eligibility path**: even forged `SUPPORTED` capabilities return
`CONTROLLED_PROOF_NOT_AUTHORIZED`. `CodexCliExecutor.execute` returns `BLOCKED`
with `TOOL_FREE_ISOLATION_UNVERIFIED` without starting Codex. Selection does not
run models, mutate Git or grant `apatch` authority.

## Offline pilot boundaries

`PilotSecurityInspectorProtocol` and `default_pilot_security_inspector()`
expose a refusal-only preflight for mode-specific claims. Both candidate agent
modes require an authorized, pinned task and workspace digest. `ISOLATED_AGENT`
retains its existing containment-attestation checks. `NATIVE_PROPOSAL_AGENT`
requires separate native evidence, bound to the source commit, context manifest,
workspace, installation fingerprint and exact policy digest. Evidence from the
other mode cannot substitute. Issuer and policy must match trusted configuration;
evidence must be current UTC with a validity interval of at most 60 seconds.
Missing, malformed, mismatched, stale or negative evidence blocks with sanitized
codes. Required native claims cover private workspace, scoped input, read-only
sandbox, denied protected writes, unchanged protected state, minimal environment
and effective tool policy. A separately supplied host risk decision must match
the policy digest and installation fingerprint, explicitly approve ChatGPT auth
and accept residual read, credential, process and network risks. Ambient login
or credentials cannot supply that decision. Default construction supplies no
approved policy. Neither typed claims nor matching identifiers authenticate an
issuer, verify actual OS behavior, prove entitlement or authorize a live call.
Even fully consistent claims return `PILOT_EXECUTION_NOT_AUTHORIZED`. Native
proposal mode is neither tool-free nor independently isolated.

`RefusalOnlyCodexPilotTransport` always blocks without creating a workspace,
launching Codex, accessing credentials or calling a capture source.
`inspect_pilot_capture()` only classifies preexisting bounded JSONL: valid
UTF-8/JSON, unique fields, event order/type, single terminal turn, elapsed time,
output/workspace/event budgets and explicit exit/cleanup evidence. Missing
terminal events fail; uncertain cleanup remains `UNKNOWN`; failed/cancelled/timed-out and
blocked outcomes are distinct. Usage is recorded only from valid nonnegative
terminal token counts; missing usage is unknown and excessive counts fail.
Raw captures stay private; normal observations contain bounded diagnostics,
not prompts, source, paths, credentials or provider output. No pilot interface
authorizes live execution, applies changes or changes SDD acceptance.

## Batch profile and transport boundary

`parse_trusted_codex_profiles` validates bounded, explicitly host-supplied JSON
with exact model aliases, installed version/fingerprint, `codex_jsonl_v1`
protocol and finite attempt budgets. The caller must independently protect the
configuration source; parsing does not authenticate ownership, discover model
entitlement or trust model-authored configuration. `CodexBatchProfileResolver` verifies fresh
Codex identity and separately observed exact model, mode and output capability
evidence; `UNKNOWN`, installation drift and unsupported aliases fail closed.
Profile resolution is **not** permission to run a model. The existing batch
profile and request boundary does not admit `NATIVE_PROPOSAL_AGENT` until a
separately authorized integration defines its policy.

`prepare_batch_codex_request` binds a pinned archive and selected budgets to
a typed, read-only transport request. It checks the exact canonical archive
bytes through the shared context verifier, not just the asserted archive digest.
`RefusalOnlyBatchCodexTransport` always
returns `TOOL_FREE_ISOLATION_UNVERIFIED` without launching Codex or touching a
workspace. Trusted fake transports are test seams, not production isolation
proof; usage remains unknown unless a real transport reports it.

## Native candidate policy diagnostics

The explicit operator-only `inspect_local_candidate_policy()` library helper
runs bounded metadata commands (`--version`, `features list`, `mcp list`) in a
private scratch directory with no task input and no inherited API credentials.
It requires an independently trusted launcher and a canonical owner-private
CODEX_HOME disjoint from the default Codex home, scratch and target repository. It
checks launcher stat identity and dedicated directory identity around each
command. The candidate policy is scoped to the observed Codex 0.171.0 output
contract. Named disabled features and an empty MCP inventory must match;
failed, incomplete, contradictory, warning-bearing or unrecognized captures
are not successful. It reports only a reason code, never raw config or output.
The installed metadata commands may use their own dedicated local state; this
helper is not a host containment boundary or a credential-access verifier.

`PILOT_CANDIDATE_INVENTORY_MATCHED` is metadata-only evidence. The candidate
exec argument builder uses the same proposed explicit feature/config overrides.
The candidate pins the user approval reviewer, OpenAI provider and ChatGPT
login method in addition to the existing never-approve policy. This prevents
relying on the default headless approval policy when the upstream configuration
selects automatic review. These requested overrides do not prove that managed
configuration accepts or preserves them. The diagnostic does not prove their
effective exec semantics, full tool denial,
model entitlement, or risk acceptance. No metadata result is converted into a
positive `PilotSecurityResult` or authorizes live execution. The explicit
`inspect_local_native_canary()` helper additionally runs a fixed native sandbox
command after the metadata match. It exercises read and denied write operations
on two private synthetic fixtures, checks fixture identity and actual file
contents independently of output, and requires complete bounded process and
cleanup observations. It returns only a reason code; a fixture match does not
establish effective authenticated exec policy, credential isolation or model
entitlement. The default probe, registry, security inspector and transports
retain their refusal boundaries.

`inspect_local_launch_review()` composes those checks with bounded `doctor`
configuration-summary and `debug models` catalog observations in the same
private diagnostic environment. It reports only a sanitized `PilotLaunchReview`:
reason, bounded exact model IDs, and, on a matching review, executable stat
fingerprint and optional selected-model argv-template digest. The latter uses
a logical schema-path placeholder; it is not an effective configuration,
workspace, credential or launch attestation. A matching summary corroborates
configured authentication, an empty MCP inventory and restricted filesystem/
network with approval Never; other diagnostic warnings and unobserved controls
remain unresolved. The catalog is not entitlement evidence. Unknown summary
shapes, contradictory rows, malformed or oversized catalogs, unlisted model IDs,
identity drift or incomplete capture stop the review. The fixed metadata-only
model catalog command accepts at most 2 MiB combined output with empty stdin;
this ceiling does not apply to model execution or other commands. Catalog
failures distinguish capture, cleanup, timeout, cancellation, output, workspace,
exit and stderr failures without disclosing raw bytes. Diagnostic service calls
may access the network; no model-generation prompt, task source, raw diagnostics
or credentials are emitted by the helper. No successful review authorizes exec.

## Native transport development boundary

`NativePilotFixtureTransport` coordinates explicitly injected synthetic-fixture
verification, workspace preparation, capture, source-state revalidation and
cleanup. Without the complete trusted fixture composition it blocks; its
fixture decision is not a live authorization. Lease identity must match the
workspace, context manifest and native evidence. Missing or uncertain cleanup
or source integrity prevents returning a candidate. The existing production
security inspector, registry and executor remain refusal-only.

The private bounded POSIX capture mechanism accepts only host-prepared invocation
inputs and an owner-private scratch directory. It sends finite stdin without a
shell, caps combined output, bounds elapsed time and samples workspace size;
only stdout and stderr byte counts survive capture. It kills and reaps the
process group on termination, reports unconfirmed cleanup, and does not retry.
Workspace size sampling is not a filesystem quota, and group cleanup does not
prove that escaped descendants or other effects are absent. These mechanisms
are exercised by harmless process fixtures and the separate operator-only
synthetic experiment below. Task execution requires separate version-specific
effective-policy verification before live use.

Native proposal inspection requires a successful bounded capture and exactly one
completed agent-message candidate with a valid source-pinned reply schema.
The reply remains private and untrusted; invalid, ambiguous or stale messages
produce no candidate. The sanitized observation carries no source or provider
text. No candidate implies permission to apply changes. Usage limits based on
reported tokens are post-capture checks, not guaranteed provider-side quotas.

Trusted task authorization must match the canonical context repository, task,
source commit and branch. This evidence does not enable live dispatch.


## Scoped synthetic transport experiment

`run_local_synthetic_canary()` is a manual operator entry point, not a
registered executor. It requires explicit confirmation, a trusted macOS
Codex 0.171.0 installation, the approved `~/.sddo-codex` home and a fresh matching
selected-model launch review. It accepts no task or caller-supplied prompt,
model or limits. It attempts only the separately approved `gpt-6.2-sol`
synthetic invocation, with one process attempt, fixed schema, 120 seconds,
65536 combined output bytes and retrospective 32768/2048 token budgets.
An exclusive private receipt in the dedicated home prevents automatic replay;
it remains after a consumed or uncertain attempt. This is not a global
provider quota or a tamper-proof permission token. The fixture, schema,
receipt and observed installation identity must remain unchanged; incomplete
cleanup or drift is not success. The sanitized result contains the review
and terminal observation, not provider text or credentials. Exact reply,
reported usage and absence of reported tool events are required for success.
Neither success nor the receipt proves effective exec policy, universal tool
denial, host isolation, or authorization for any task, proposal or handoff.
