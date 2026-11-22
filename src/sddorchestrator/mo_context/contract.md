---
type: Module Contract
title: Bounded Context Assembly Contract
description: Read-only task context selection, source boundaries and manual snapshot export.
---
# Bounded Context Assembly Contract

## Public API

`mo_context.api` provides `ContextRequest`, `ContextLimits`, `ContextFile`,
`ContextBundle`, `ContextError`, `ContextBuilderProtocol` and
`ManualContextExporterProtocol`. `ContextBuilder.build(repository, request)`
accepts a `SelectedTask` from `mo_sdd.api`, created only after independent
selection, task authorization and prerequisite verification. The builder is
constructed with an injected `GitRevisionReaderProtocol` from `mo_sdd.api`;
the composition root selects its implementation. It binds source reads to
the selected clean Git HEAD and branch. This module never authorizes
or selects an SDD task itself.

## Selection and scope

The builder includes exactly the selected normative task **section**, its
adjacent advisory plan, root and applicable nested `AGENTS.md`, the complete
files of explicitly scoped owning modules, optional feature-index owners and
focused test files, and **only** `api.py`/`contract.md` from named dependency
modules. CODE owner modules may be under `src/`, `backend/`, or `frontend/`;
this does not introduce new SDD `area` values. DOCS owners are explicit guide
files, and E2E_TESTS owners are scoped under `tests/`. No general repository
walk, unrelated task plans or dependency implementation is included.

Source selection can resolve known owners and tests from the selected
`feature_ids` in `docs/specs/feature-cross-ref.yaml`. An explicitly named
owning module takes precedence over feature-wide owners; ambiguous automatic
multi-module ownership requires an explicit module selection. Missing owner
mappings require an explicit owning module, not a broad fallback.
`extra_read_paths` requires a nonzero bounded round and an explicit read
allowlist; requests cannot expand `change_paths`. `change_paths` must be
independently supplied and validated inside the owning scope (or named focused
CODE tests), never derived from readable dependency code.

## Integrity and budget

Every included file is repository-relative, canonical, regular, text-only
and non-symlinked. Task source paths may use an OS-level alias of an ancestor
of the checkout (for example macOS `/var` and `/private/var`); scope is checked
against the supplied and resolved checkout roots without accepting symlinks
inside the repository. The builder rejects protected directories, credential-like
filenames, binary data, oversized files, missing dependency contracts,
inconsistent task source, Git drift, too many files and a cumulative UTF-8
snapshot budget overflow with stable `ContextError.code` values. It does not
silently truncate mandatory source. Each included fragment has a content
SHA-256, inclusion reason and stable order; the bundle has a deterministic
manifest digest and measured rendered byte count. Git cleanliness is a
selection guard, not an exclusive lock against unrelated writers.

## Manual pre-model export

`ManualContextExporter.render(bundle)` produces a portable concatenated
UTF-8 text snapshot with task metadata, each file/fragment, provenance and
hashes. `export(bundle, destination)` writes a **new** mode-0600 file outside
the source checkout, refuses overwrites and never persists source in normal
logs. The operator chooses whether to share this potentially confidential
snapshot with any third party. The same bundle may later be consumed by
Codex CLI or another independently authorized model provider.

This module does not execute models, apply patches, run tests, invoke
`apatch`, mutate source or perform Git/GitHub operations. The interactive CLI
entrypoint for preparing snapshots remains a later task-loop integration;
this task provides the working provider-neutral formatter and exporter API.
