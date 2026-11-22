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
