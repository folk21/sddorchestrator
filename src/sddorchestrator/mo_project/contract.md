---
type: Module Contract
title: Project Inspection Contract
description: Public module behavior, stable API and integration boundaries for mo_project.
---
# Project Inspection Contract

**Public API:** `sddorchestrator.mo_project.api`.

`ProjectInspectorProtocol.inspect(root)` returns an immutable `ProjectReport` of required scaffold files and optional environment capabilities. `ProjectReport.ok` is false exactly when a required check is missing; optional tools and missing `.git` do not make it fail. The operation reads filesystem metadata and the process executable search path only. It does not execute commands, inspect repository contents, change files, or claim task readiness.
