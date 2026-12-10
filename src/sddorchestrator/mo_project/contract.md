---
type: Module Contract
title: Project Inspection Contract
description: Read-only project inspection, path classification and committed source integrity.
---
# Project Inspection Contract

`ProjectInspectorProtocol.inspect(root)` returns an immutable `ProjectReport`
of required scaffold files and optional environment capabilities. `ok` is false
exactly when a required check is missing. Inspection reads filesystem metadata
and the executable search path; it does not execute commands or claim readiness.

`validate_read_path` and `validate_write_path` classify canonical repository-
relative paths. Hidden, runtime, secret and ambiguous names are refused.
Canonical operator metadata and `AGENTS.md` may be read within authorized read
scope, never changed by candidates. Case/Unicode-equivalent aliases, conflicting
parent spellings and hardlinked regular files are refused. Directory spelling
checks fail closed above 16384 entries per directory. Classification grants no
scope or execution authority.

`parse_target_layout` validates bounded committed layout metadata (maximum 4096
UTF-8 bytes): `source_roots`, `module_root`, and `import_package` are required;
`public_entrypoints` and `test_roots` are optional except that declared-only
mode (`import_package: null`) requires explicit public entrypoints. Source and
test roots are disjoint canonical top-level names, independent of Python or
repository identity. Roots cannot reclassify `docs`, and `tests` is reserved
for test scope. Hidden, secret, runtime and operator paths remain protected.
Public entrypoints are relative supported text paths within each module.
Without committed metadata, the existing Python defaults apply. All write
classification consumes the validated layout and still requires independent
exact task authorization. Layout alone is not permission to disclose source.

`PinnedSource` enumerates tracked paths at one Git revision and checks exact
blob identities before returning source text or confirming candidate bytes.
Untracked, nonregular, symlinked or mismatched source is refused. The public
`GIT_REGULAR_MODES` set identifies the admitted regular Git modes (`100644`,
`100755`); `GIT_EXECUTABLE_MODE` identifies the executable variant. These checks
are read-only, not a filesystem lock, confidentiality classifier or sandbox.
