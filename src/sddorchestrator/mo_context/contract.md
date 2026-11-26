---
type: Module Contract
title: Bounded Context Assembly Contract
description: Read-only task context selection, source boundaries and manual snapshot export.
---
# Bounded Context Assembly Contract

## Context selection

`ContextBuilderProtocol` builds a deterministic `ContextBundle` for an already
authorized `SelectedTask` at one clean Git HEAD and branch; it does not select
or authorize tasks. It includes exactly the selected normative task section,
its plan, applicable `AGENTS.md`, scoped owning source, focused tests and only
`api.py`/`contract.md` for dependency modules. CODE, DOCS and E2E_TESTS
ownership boundaries are independently enforced.

Feature-index ownership may supply known owners/tests. Explicit owners take
precedence; ambiguous ownership requires explicit selection. Additional reads
require an allowlist and bounded context round and cannot enlarge
`change_paths`. Readable dependency code is never implicitly editable.

## Integrity and export

Files must be canonical regular UTF-8 sources within the allowed checkout,
not symlinks, secrets, protected paths or unrelated task plans. Symlink-free
OS ancestor aliases may resolve to the same checkout. Limits on files, bytes
and rounds are enforced without truncating required context. Missing contracts,
unsafe paths, invalid source or Git drift fail with stable `ContextError` codes.
Each included fragment has a reason and SHA-256; the bundle has ordered content
and a deterministic manifest digest.

`ManualContextExporterProtocol` renders this source-pinned bundle as UTF-8 and
creates only a new private (`0600`) file outside the repository. The module
does not invoke models or `apatch`, change Git/source, run tests or authorize
external sharing.

## Batch context archive

`BatchContextArchiveBuilder` accepts a trusted `BatchSelectedTask` and explicit
CODE module owners. A verified `MODULES.md` supplies only direct public
dependencies; a missing map permits a bounded public-only fallback. Malformed,
stale or cyclic maps block archive creation. It embeds the selected task, its
plan and workstream-wide constraints without unrelated task bodies, with a
reproducible ZIP, immutable manifest and Git/source digests.

Additional file or symbol requests require an independent read allowlist,
reason, round and byte budgets; they never enlarge the candidate write scope.
Archive creation remains read-only and cannot execute a model or `apatch`.
