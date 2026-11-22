---
type: Module Contract
title: Event Logging Contract
description: Public module behavior, stable API and integration boundaries for mo_logging.
---
# Event Logging Contract

**Public API:** `sddorchestrator.mo_logging.api`.

`EventSinkProtocol.emit()` accepts a minimal immutable `LogEvent`. The bootstrap JSONL adapter writes one line per event to stderr and flushes. Events contain event type, outcome, and scope only; no prompts, source files, access tokens, or credentials. Durable run correlation, bounded file retention, and richer telemetry are future features, not implied by this interface.
