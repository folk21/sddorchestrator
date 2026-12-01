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

`PinnedSource` enumerates tracked paths at one Git revision and checks exact
blob identities before returning source text or confirming candidate bytes.
Untracked, nonregular, symlinked or mismatched source is refused. These checks
are read-only, not a filesystem lock, confidentiality classifier or sandbox.
