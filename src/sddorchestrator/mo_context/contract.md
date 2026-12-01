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
ownership boundaries and shared project read/write classification are independently
enforced. Canonical operator metadata may be read within authorized scope, but
never changed by candidates. Case/Unicode-equivalent aliases are refused.

Feature-index ownership may supply known owners/tests. Explicit owners take
precedence; ambiguous ownership requires explicit selection. Additional reads
require an allowlist and bounded context round and cannot enlarge
`change_paths`. Readable dependency code is never implicitly editable.

## Integrity and export

Context enumeration uses the selected commit's Git tree, not a filesystem
walk. Each admitted regular UTF-8 file must match its committed blob bytes;
tracked symlinks, special files, source mismatch, secrets and protected paths
are refused. Untracked and ignored-only files are not admitted, even if
explicitly requested; ignored local metadata cannot configure the builder.
The source identity check does not authorize external sharing. Symlink-free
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
CODE module owners. The optional committed `docs/specs/project-layout.json`
contains exactly `source_roots` (a nonempty subset of `src`, `backend`,
`frontend`), `module_root` (a canonical path within those roots), and
`import_package` (a dotted Python package name). For example:

```json
{
  "source_roots": ["backend"],
  "module_root": "backend/services/acme",
  "import_package": "company.acme"
}
```

Without this file, the single-task builder uses the existing source roots;
the batch builder derives the module root from the common parent of explicit
owners and the Python package name from that parent's basename. Target layout
cannot expand global path or candidate permissions. The batch module root
contains immediate modules with `api.py` and `contract.md`; a committed
`MODULES.md` there declares direct public dependencies. The shared static Python import check resolves absolute and relative imports,
rejects non-public cross-module edges and detects stale or cyclic maps; it is
not a general language or dynamic import analyzer. A missing committed map permits bounded public-only fallback.
Malformed, stale or cyclic maps block archive creation. The archive embeds
the selected task, its plan and workstream-wide constraints without unrelated
task bodies, with a
reproducible ZIP, immutable manifest and Git/source digests.

Additional file or symbol requests require an independent read allowlist,
reason, round and byte budgets; they never enlarge the candidate write scope
or replace the original owner/dependency context.
Archive creation remains read-only and cannot execute a model or `apatch`.
