# External apatch Integration

`apatch` is an external, developer-controlled tool. This repository does not vendor it and does not replace its safety, check, or Git/GitHub lifecycle.

**The starter ZIP is a complete initial project archive, not an incremental `apatch` PATCH.** Do not pass the starter archive to `apatch APL`.

For future incremental repository changes, a compatible ZIP includes new and changed complete regular files under a single `sddorchestrator/` archive root plus reserved `sddorchestrator/.apatch/params.json` metadata. Removals are declared through metadata rather than placeholder files. The exact installed `apatch` version is authoritative for member validation, operation ordering, registry and follow-up behavior.

A local `.apatch/config.yaml` is operational state and is ignored by Git. Configure checks and formatting against actual repository scripts and preserve any existing keys. `scripts/enable-apatch-fmt.py` can add a formatter entry to an already validated local configuration; it never creates or replaces an unknown config.

Future programmatic integration must distinguish confirmed `APL`, `BRN`, `FMT`, `CHK`, `REV`, `CMT`, `PSH`, `PR`, `MRG`, `SYN` and `STS` outcomes, with no blind retry following failure or unknown external effects. Remote operations require separately authorized policy. The complete integration contract will be approved in a dedicated implementation task.
