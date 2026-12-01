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
the configured public entrypoints (default `api.py`/`contract.md`) for dependency
modules. CODE, DOCS and E2E_TESTS
ownership boundaries and shared project read/write classification are independently
enforced. Canonical operator metadata may be read within authorized scope, but
never changed by candidates. Case/Unicode-equivalent aliases are refused.

Feature-index ownership may supply known owners/tests; duplicate keys, aliases
and merge keys in the index are refused. Explicit owners take
precedence; ambiguous ownership requires explicit selection. Additional reads
require an allowlist and bounded context round and cannot enlarge
`change_paths`. Readable dependency code is never implicitly editable.

## Integrity and export

Context enumeration uses the selected commit's Git tree, not a filesystem
walk. Each admitted regular UTF-8 file must match its committed blob bytes;
tracked symlinks, special files, source mismatch, secrets and protected paths
are refused. Untracked and ignored-only files are not admitted, even if
explicitly requested; ignored local metadata cannot configure the builder.
The source identity check does not authorize external sharing. Before model
delivery, `require_disclosure` checks every actual fragment against independently
provided file grants or explicit directory prefixes (trailing slash). Empty grants
refuse delivery. A grant covers fragments of the specified file, not siblings.
Fragment hashes, safe paths, reasons and hard limits are independently checked.
The single-task manifest digest is recomputed from the verified fragments. Symlink-free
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
CODE module owners. Both context builders use the same optional committed
`docs/specs/project-layout.json` protocol owned by `mo_project`. For example:

```json
{
  "source_roots": ["shared", "web"],
  "module_root": "shared",
  "import_package": null,
  "public_entrypoints": ["public/api.kt", "contract.md"],
  "test_roots": ["checks"]
}
```

Without the file, the existing Python defaults apply: `src`, `backend`,
`frontend`, `tests`, and public `api.py`/`contract.md`. The batch builder derives
its module root from the common parent of explicit owners. A configured
module root contains immediate modules with the declared relative public files.
Resolved owning scopes and explicit change paths remain separate; layout does not
provide read or write authorization. Focused test paths must be in the
configured test roots and use supported text source suffixes.

A committed `MODULES.md` at the module root declares direct dependencies using
the first three columns (module, responsibility, direct dependencies); trailing
navigation columns are permitted. Python mode uses a dotted `import_package`
and compares the map to static Python imports. Missing Python maps permit
bounded public-only fallback. Declared mode (`import_package: null`) requires
explicit public entrypoints and a committed acyclic, complete module map;
it does not claim language-level import verification and has no fallback.
Malformed, stale or cyclic maps block archive creation. The archive embeds
the selected task, its plan and workstream-wide constraints without unrelated
task bodies, with a
reproducible ZIP, immutable manifest and Git/source digests.

Additional file or symbol requests require an independent read allowlist,
reason, round and byte budgets; they never enlarge the candidate write scope
or replace the original owner/dependency context.
`verify_batch_archive` requires exact canonical manifest records and ZIP bytes,
including no unlisted payload, trailing data or alternate ZIP metadata. The
transport and controller use this shared verifier; the controller also checks
task, plan and continuation ancestry against its trusted selection.
Archive creation remains read-only and cannot execute a model or `apatch`.
