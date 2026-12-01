"""Offline coordinator fixtures; real SQLite and injected non-executing boundaries."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    BatchApatchDiagnostics,
    BatchApatchPlan,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_artifacts.local_store import LocalArtifactStore
from sddorchestrator.mo_context.api import (
    BatchContextArchive,
    BatchContextArchiveRequest,
    ContextBundle,
    ContextFile,
    archive_file_records,
    pack_context_archive,
)
from sddorchestrator.mo_context.archive import parse_context_extension
from sddorchestrator.mo_handoff.api import BatchHandoffRequest, HandoffResult
from sddorchestrator.mo_models.api import (
    BatchCodexProfile,
    BatchCodexProfilePolicy,
    BatchCodexResolvedProfiles,
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorIdentity,
    ModelProtocolError,
    ModelReply,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_models.batch_codex import prepare_batch_codex_request
from sddorchestrator.mo_orchestration.api import (
    BatchLocalObservation,
    BatchLocalRequest,
    BatchSessionRequest,
    BatchTaskScope,
    BatchWorkerRequest,
    LoopError,
)
from sddorchestrator.mo_orchestration.batch import BatchCoordinator
from sddorchestrator.mo_sdd.api import (
    BatchSelectedTask,
    BatchTaskAuthorization,
    GitSnapshot,
    TaskSelectionError,
)
from sddorchestrator.mo_storage.api import OperationOutcome
from sddorchestrator.mo_storage.batch import BatchDiagnosticWriter
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

BASE = "a" * 40
DIGEST = "b" * 64
BRANCH = "feature/batch-fixture"
PREDECESSOR = "sddorchestrator-PATCH-predecessor.zip"
PATH = "src/sddorchestrator/mo_orchestration/api.py"
EXTRA = "tests/test_extra.py"
TASKS = tuple(f"MVP02-BT-T{number:02d}" for number in range(1, 6))


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class FixtureGit:
    def __init__(self) -> None:
        self.snapshot = GitSnapshot(BASE, BRANCH, True)
        self.commits = 0

    def inspect(self, repository: Path) -> GitSnapshot:
        return self.snapshot


class FixtureAuthorization:
    def __init__(self, grant: BatchTaskAuthorization) -> None:
        self.grant = grant
        self.revoked = False

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str
    ) -> BatchTaskAuthorization | None:
        if self.revoked:
            return None
        return replace(self.grant, source_commit=snapshot.head, source_branch=snapshot.branch)


class FixtureTasks:
    def __init__(self, git: FixtureGit) -> None:
        self.git = git
        self.checkpoint_blocked = False
        self.stuck = False

    def select_next(self, repository: Path) -> BatchSelectedTask:
        if self.checkpoint_blocked and self.git.commits:
            raise TaskSelectionError("BATCH_CHECKPOINT_MISMATCH")
        index = 0 if self.stuck else self.git.commits
        snapshot = self.git.snapshot
        return BatchSelectedTask(
            task_id=TASKS[index],
            workstream_id="batch-task-implementation",
            source_commit=snapshot.head,
            source_branch=snapshot.branch,
            feature_branch=BRANCH,
            commit_message="Implement fixture task\n\nKeep the fixture bounded.",
            subspec_path=repository / "subspec.md",
            plan_path=repository / "plan.md",
            task_type="GEN_CODE",
            area="CODE",
            run_type="DEVELOP",
            dependencies=TASKS[:index],
            task_section=f"### {TASKS[index]}",
            plan_text=f"Plan for {TASKS[index]}",
            checkpoint_writes_authorized=False,
        )


class FixtureContexts:
    def __init__(self) -> None:
        self.rounds: list[int] = []
        self.rebind = False
        self.replace_previous = False

    def build(self, repository: Path, request: BatchContextArchiveRequest) -> BatchContextArchive:
        self.rounds.append(request.extra_round)
        task = request.task
        files = (ContextFile(PATH, "owning-area", sha(b"source"), "source"),)
        if request.extra_round:
            if self.replace_previous:
                files = (ContextFile(PATH, "owning-area", sha(b"changed"), "changed"),)
            files += (ContextFile(EXTRA, "approved-extra-read", sha(b"extra"), "extra"),)
        manifest = json.dumps(
            {
                "schema_version": 1,
                "task_id": task.task_id,
                "area": task.area,
                "git_sha": task.source_commit,
                "git_branch": task.source_branch,
                "plan_sha256": sha(task.plan_text.encode()),
                "task_section_sha256": sha(task.task_section.encode()),
                "module_map_sha256": None,
                "dependency_mode": "fallback",
                "change_paths": sorted(request.change_paths),
                "extra_round": request.extra_round,
                "parent_manifest_sha256": request.previous.manifest_sha256
                if request.previous
                else None,
                "files": archive_file_records(files),
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        data = pack_context_archive(manifest, files)
        digest = sha(manifest)
        bundle = ContextBundle(
            repository,
            task.task_id,
            task.source_commit,
            task.source_branch,
            task.area,
            task.task_type,
            task.run_type,
            (),
            files,
            digest,
            sum(len(file.content) for file in files),
            ("unauthorized.py",) if self.rebind else tuple(sorted(request.change_paths)),
        )
        return BatchContextArchive(
            bundle, data, sha(data), digest, None, "fallback", request.extra_round
        )


class FixtureProfiles:
    def __init__(self, policy: BatchCodexProfilePolicy) -> None:
        self.policy = policy
        self.drift = False

    def resolve(
        self, policy: BatchCodexProfilePolicy, *, work_model: str, retry_model: str
    ) -> BatchCodexResolvedProfiles:
        profiles = {profile.alias: profile for profile in policy.profiles}
        identity = ExecutorIdentity(
            plugin_id="codex_cli",
            version=policy.executable_version,
            installation_fingerprint="c" * 64 if self.drift else policy.installation_fingerprint,
            verification=CapabilityEvidence(CapabilityState.SUPPORTED, "fixture"),
        )
        return BatchCodexResolvedProfiles(profiles[work_model], profiles[retry_model], identity)


class FixtureWorker:
    def __init__(self) -> None:
        self.requests: list[BatchWorkerRequest] = []
        self.replies: list[str] = []
        self.interrupt = False

    def execute(self, request: BatchWorkerRequest) -> ModelResult:
        self.requests.append(request)
        if self.interrupt:
            raise KeyboardInterrupt
        action = self.replies.pop(0) if self.replies else "patch"
        model = request.transport.profile.model_id
        base = request.transport.archive.context.base_commit
        if action == "fail":
            return ModelResult(
                RunStatus.FAILED, "codex-cli", model, error_code="INVALID_MODEL_JSON"
            )
        if action == "deny":
            return ModelResult(
                RunStatus.BLOCKED, "codex-cli", model, error_code="TOOL_FREE_ISOLATION_UNVERIFIED"
            )
        if action == "context":
            payload = json.dumps(
                {"requested_paths": [EXTRA], "requested_symbols": [], "reason": "Need fixture"}
            )
            return ModelResult(
                RunStatus.COMPLETED,
                "codex-cli",
                model,
                ModelReply(ReplyKind.NEEDS_CONTEXT, payload, base),
            )
        return ModelResult(
            RunStatus.COMPLETED, "codex-cli", model, ModelReply(ReplyKind.PATCH, "{}", base)
        )


class FixtureHandoffs:
    def __init__(self) -> None:
        self.requests: list[BatchHandoffRequest] = []
        self.invalid_observation = False

    def produce(self, request: BatchHandoffRequest) -> HandoffResult:
        self.requests.append(request)
        return HandoffResult(
            request.destination,
            DIGEST,
            1,
            (PATH,),
            (),
            "b" * 40 if self.invalid_observation else request.task.source_commit,
            BRANCH,
            False,
        )


class FixtureLocal:
    def __init__(self, git: FixtureGit) -> None:
        self.git = git
        self.steps: list[tuple[str, str]] = []
        self.statuses: dict[str, ApatchStatus] = {
            PREDECESSOR: self.status(PREDECESSOR, "committed")
        }
        self.unknown = False
        self.contradictory = False
        self.check_failure = False
        self.recovered = False
        self.inspections: list[str] = []

    def status(self, patch: str, phase: str) -> ApatchStatus:
        return ApatchStatus(
            patch, BRANCH, self.git.snapshot.branch, BRANCH, phase, True, False, DIGEST
        )

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        self.inspections.append(patch)
        return self.statuses[patch]

    def plan(self, request: BatchLocalRequest) -> BatchApatchPlan:
        last = request.last_confirmed_operation
        if last is None:
            new_branch = self.git.snapshot.branch != BRANCH
            return BatchApatchPlan(
                ("APL", "BRN") if new_branch else ("APL",), not new_branch, "READY"
            )
        operation = {"APL": "FMT", "BRN": "FMT", "FMT": "CHK", "CHK": "CMT"}[last]
        return BatchApatchPlan((operation,), True, "READY")

    def execute(
        self, request: BatchLocalRequest, operation: str, *, followup: bool
    ) -> BatchLocalObservation:
        patch = request.handoff.destination.name
        self.steps.append((patch, operation))
        if operation == "CHK" and self.unknown:
            return BatchLocalObservation(
                StepResult(operation, StepOutcome.UNKNOWN, None, "UNKNOWN", None)
            )
        if operation == "CHK" and self.check_failure:
            status = self.status(patch, "patch_applied")
            diagnostic = BatchApatchDiagnostics(
                "CHECK_FAILED", "BATCH_APATCH_CHECK_FAILED", ("F401",), DIGEST, DIGEST, DIGEST, True
            )
            return BatchLocalObservation(
                StepResult(operation, StepOutcome.UNKNOWN, 1, "CHECK_FAILED", status), diagnostic
            )
        if operation == "CMT":
            self.git.commits += 1
            self.git.snapshot = GitSnapshot(f"{self.git.commits:040x}", BRANCH, True)
        elif operation == "BRN":
            self.git.snapshot = replace(self.git.snapshot, branch=BRANCH, clean=False)
        else:
            self.git.snapshot = replace(self.git.snapshot, clean=False)
        phase = (
            "committed"
            if operation == "CMT"
            else "verified"
            if operation == "CHK"
            else "patch_applied"
        )
        status = self.status(patch, phase)
        self.statuses[patch] = status
        observed_operation = "FMT" if self.contradictory and operation == "APL" else operation
        return BatchLocalObservation(
            StepResult(observed_operation, StepOutcome.CONFIRMED, 0, None, status)
        )

    def correction_ready(
        self, repository: Path, failed_patch: str, baseline: GitSnapshot, previous_patch: str | None
    ) -> bool:
        return self.recovered and self.git.snapshot == baseline


class BatchCoordinatorTests(TestCase):
    def setUp(self) -> None:
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        private = Path(scratch.name).resolve()
        self.root = private / "target"
        self.root.mkdir()
        downloads = private / "downloads"
        downloads.mkdir()
        self.artifacts = LocalArtifactStore(private / "artifacts")
        self.db = private / "runs.db"
        self.journal = SqliteRunStore(self.db)
        self.addCleanup(lambda: self.journal.close())
        self.git = FixtureGit()
        grant = BatchTaskAuthorization(
            "batch-task-implementation",
            BASE,
            BRANCH,
            BRANCH,
            frozenset(TASKS),
            frozenset({"STS", "APL", "BRN", "FMT", "CHK", "CMT"}),
            4,
            2,
            "batch-v1",
            True,
            True,
            True,
            self.root.resolve(),
        )
        self.authorization = FixtureAuthorization(grant)
        profiles = tuple(
            BatchCodexProfile(
                alias,
                f"fixture-{alias}",
                ExecutionMode.CONTROLLED_PROPOSAL,
                "codex_jsonl_v1",
                30,
                8192,
                10000,
                1000,
            )
            for alias in ("luna", "sol")
        )
        policy = BatchCodexProfilePolicy(1, "fixture-version", DIGEST, profiles)
        self.tasks = FixtureTasks(self.git)
        self.contexts = FixtureContexts()
        self.profiles = FixtureProfiles(policy)
        self.worker = FixtureWorker()
        self.handoffs = FixtureHandoffs()
        self.local = FixtureLocal(self.git)
        self.request = BatchSessionRequest(
            "session",
            self.root,
            grant,
            tuple(
                BatchTaskScope(
                    task,
                    ("mo_orchestration",),
                    (PATH,),
                    allowed_extra_paths=(EXTRA,),
                    approved_read_paths=(PATH,),
                )
                for task in TASKS
            ),
            policy,
            4,
            2,
            "luna",
            "sol",
            private / "lock",
            downloads,
            previous_patch=PREDECESSOR,
        )

    def coordinator(self) -> BatchCoordinator:
        return BatchCoordinator(
            git=self.git,
            authorization=self.authorization,
            tasks=self.tasks,
            contexts=self.contexts,
            decode_context=parse_context_extension,
            profiles=self.profiles,
            prepare_transport=prepare_batch_codex_request,
            worker=self.worker,
            handoffs=self.handoffs,
            local=self.local,
            journal=self.journal,
            diagnostics=BatchDiagnosticWriter(self.journal, self.artifacts),
        )

    def test_disclosure_scope_cannot_be_inferred_from_archive(self) -> None:
        scope = replace(self.request.scopes[0], approved_read_paths=())
        report = self.coordinator().run(
            replace(self.request, scopes=(scope, *self.request.scopes[1:]))
        )
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("CONTEXT_DISCLOSURE_DENIED", report.error_code)
        self.assertFalse(self.worker.requests)
        self.assertFalse(self.local.steps)

    def test_unlisted_archive_bytes_block_before_worker(self) -> None:
        class ForgedArchive(FixtureContexts):
            def build(
                self, repository: Path, request: BatchContextArchiveRequest
            ) -> BatchContextArchive:
                archive = super().build(repository, request)
                data = archive.zip_bytes + b"unexpected trailing bytes"
                return replace(archive, zip_bytes=data, sha256=sha(data))

        self.contexts = ForgedArchive()
        report = self.coordinator().run(self.request)
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("CONTEXT_ARCHIVE_INVALID", report.error_code)
        self.assertFalse(self.worker.requests)
        self.assertFalse(self.local.steps)

    def test_iterations_count_distinct_tasks_not_retries(self) -> None:
        self.worker.replies = ["fail", "patch"]
        report = self.coordinator().run(self.request)
        self.assertEqual("LIMIT_REACHED", report.status)
        self.assertEqual(4, report.session.cursor)
        self.assertEqual(TASKS[:4], tuple(task.task_id for task in report.tasks))
        self.assertEqual((2, 1, 1, 1), tuple(len(task.attempts) for task in report.tasks))
        self.assertEqual(
            ["work", "retry", "work", "work", "work"],
            [item.transport.role for item in self.worker.requests],
        )
        self.assertEqual(5, report.model_calls)
        self.assertEqual(4, sum(operation == "CMT" for _, operation in self.local.steps))
        self.assertEqual(("INVALID_MODEL_JSON",), self.worker.requests[1].diagnostic_codes)
        self.assertEqual(report, self.coordinator().run(self.request))
        self.assertEqual(5, len(self.worker.requests))

    def test_retry_limit_two_additional_attempts(self) -> None:
        self.worker.replies = ["fail"] * 4
        report = self.coordinator().run(self.request)
        self.assertEqual("FAILED", report.status)
        self.assertEqual("BATCH_RETRY_EXHAUSTED", report.error_code)
        self.assertEqual(0, report.session.cursor)
        self.assertEqual(3, len(report.tasks[0].attempts))
        self.assertEqual(
            ["work", "retry", "retry"], [item.transport.role for item in self.worker.requests]
        )
        self.assertEqual([], self.local.steps)
        self.assertEqual(report, self.coordinator().run(self.request))

    def test_needs_context_budget_separate_from_retry(self) -> None:
        self.worker.replies = ["context", "fail", "context", "patch"]
        report = self.coordinator().run(replace(self.request, iterations=1, max_context_rounds=1))
        self.assertEqual("LIMIT_REACHED", report.status)
        self.assertEqual(2, len(report.tasks[0].attempts))
        self.assertEqual(
            ["work", "work", "retry", "retry"],
            [item.transport.role for item in self.worker.requests],
        )
        self.assertEqual(
            [0, 1, 0, 1], [item.transport.archive.extra_round for item in self.worker.requests]
        )
        self.assertEqual(4, report.model_calls)

    def test_context_exhaustion_does_not_escalate(self) -> None:
        self.worker.replies = ["context", "context", "patch"]
        report = self.coordinator().run(replace(self.request, max_context_rounds=1))
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("BATCH_CONTEXT_BUDGET_EXHAUSTED", report.error_code)
        self.assertEqual(2, report.model_calls)
        self.assertEqual([], self.local.steps)

    def test_context_extension_cannot_replace_previous_source(self) -> None:
        self.contexts.replace_previous = True
        self.worker.replies = ["context", "patch"]
        report = self.coordinator().run(self.request)
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("BATCH_CONTEXT_IDENTITY_INVALID", report.error_code)
        self.assertEqual(1, report.model_calls)
        self.assertEqual([], self.local.steps)
        self.assertEqual([], self.handoffs.requests)

    def test_contradictory_confirmed_stage_is_unknown_and_stops_continuation(self) -> None:
        self.local.contradictory = True
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual(0, report.session.cursor)
        self.assertEqual(["APL"], [operation for _, operation in self.local.steps])
        attempt = report.tasks[0].attempts[0]
        record = self.journal.get_operation(attempt.run_id, attempt.attempt, 1)
        assert record is not None
        self.assertEqual(OperationOutcome.UNKNOWN, record.outcome)
        self.assertEqual(report, self.coordinator().run(self.request))
        self.assertEqual(1, len(self.local.steps))

    def test_unverified_handoff_stops_without_retry_or_local_operations(self) -> None:
        self.handoffs.invalid_observation = True
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual("BATCH_HANDOFF_IDENTITY_INVALID", report.error_code)
        self.assertEqual(0, report.session.cursor)
        self.assertEqual([], self.local.steps)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual(report, self.coordinator().run(self.request))
        self.assertEqual(1, len(self.worker.requests))

    def test_authorization_revoked_during_protocol_failure_prevents_retry(self) -> None:
        authorization = self.authorization

        class RevokingWorker(FixtureWorker):
            def execute(self, request: BatchWorkerRequest) -> ModelResult:
                self.requests.append(request)
                authorization.revoked = True
                raise ModelProtocolError("INVALID_MODEL_JSON")

        self.worker = RevokingWorker()
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual("MODEL_ATTEMPT_UNVERIFIED", report.error_code)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual([], self.handoffs.requests)
        self.assertEqual([], self.local.steps)
        self.assertEqual(0, report.session.cursor)

    def test_authorization_revoked_by_injected_handoff_prevents_local_operations(self) -> None:
        authorization = self.authorization

        class RevokingHandoff(FixtureHandoffs):
            def produce(self, request: BatchHandoffRequest) -> HandoffResult:
                result = super().produce(request)
                authorization.revoked = True
                return result

        self.handoffs = RevokingHandoff()
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual("BATCH_HANDOFF_IDENTITY_INVALID", report.error_code)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual([], self.local.steps)
        self.assertEqual(0, report.session.cursor)

    def test_unknown_apatch_and_unapproved_checkpoint_block(self) -> None:
        self.local.unknown = True
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual(0, report.session.cursor)
        self.assertEqual(["APL", "FMT", "CHK"], [operation for _, operation in self.local.steps])
        attempt = report.tasks[0].attempts[0]
        unknown = self.journal.get_operation(attempt.run_id, attempt.attempt, 3)
        self.assertIsNotNone(unknown)
        assert unknown is not None
        self.assertEqual(OperationOutcome.UNKNOWN, unknown.outcome)
        self.assertEqual(report, self.coordinator().run(self.request))
        self.assertEqual(1, len(self.worker.requests))

    def test_unapproved_checkpoint_stops_next_task(self) -> None:
        self.tasks.checkpoint_blocked = True
        report = self.coordinator().run(self.request)
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("BATCH_CHECKPOINT_MISMATCH", report.error_code)
        self.assertEqual(1, report.session.cursor)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual(report, self.coordinator().run(self.request))

    def test_confirmed_failed_check_waits_for_independent_recovery(self) -> None:
        self.local.check_failure = True
        report = self.coordinator().run(self.request)
        self.assertEqual("BLOCKED", report.status)
        self.assertEqual("RUNNING", report.session.status)
        self.assertEqual("CHECK_FAILED", report.tasks[0].status)
        self.assertEqual("BATCH_CHECK_RECOVERY_REQUIRED", report.error_code)
        diagnostics = self.journal.list_batch_diagnostics(self.request.session_id)
        self.assertEqual(1, len(diagnostics))
        self.assertEqual("check", diagnostics[0].kind)
        self.assertEqual(report, self.coordinator().run(self.request))
        self.assertEqual(1, len(self.worker.requests))
        failed_zip = self.handoffs.requests[0].destination
        self.git.snapshot = GitSnapshot(BASE, BRANCH, True)
        self.local.recovered = True
        self.local.check_failure = False
        # The operator-restored baseline and previous STS are independent fixture evidence.
        report = self.coordinator().run(self.request)
        self.assertEqual("LIMIT_REACHED", report.status)
        self.assertNotEqual(failed_zip, self.handoffs.requests[1].destination)
        self.assertEqual(
            ("BATCH_APATCH_CHECK_FAILED", "F401"), self.worker.requests[1].diagnostic_codes
        )
        self.assertEqual(
            1,
            sum(
                patch == failed_zip.name and operation == "APL"
                for patch, operation in self.local.steps
            ),
        )

    def test_resume_after_process_interrupt_does_not_repeat_model_call(self) -> None:
        self.worker.interrupt = True
        with self.assertRaises(KeyboardInterrupt):
            self.coordinator().run(self.request)
        self.journal.close()
        self.journal = SqliteRunStore(self.db)
        self.worker.interrupt = False
        report = self.coordinator().run(self.request)
        self.assertEqual("UNKNOWN", report.status)
        self.assertEqual(1, report.model_calls)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual([], self.local.steps)

    def test_scope_or_profile_drift_prevents_worker_call(self) -> None:
        self.contexts.rebind = True
        report = self.coordinator().run(self.request)
        self.assertEqual("BATCH_CONTEXT_IDENTITY_INVALID", report.error_code)
        self.contexts.rebind = False
        self.profiles.drift = True
        report = self.coordinator().run(replace(self.request, session_id="other"))
        self.assertEqual("BATCH_PROFILE_CHANGED", report.error_code)
        self.assertEqual([], self.worker.requests)

    def test_session_envelope_cannot_change_on_resume(self) -> None:
        self.worker.replies = ["deny"]
        self.coordinator().run(self.request)
        with self.assertRaisesRegex(LoopError, "BATCH_SESSION_CONFIG_CHANGED"):
            self.coordinator().run(replace(self.request, iterations=1))

    def test_initial_apl_precedes_brn_and_is_not_repeated(self) -> None:
        self.git.snapshot = GitSnapshot(BASE, "main", True)
        grant = replace(self.request.authorization, source_branch="main")
        self.authorization.grant = grant
        report = self.coordinator().run(
            replace(self.request, authorization=grant, previous_patch=None, iterations=2)
        )
        self.assertEqual("LIMIT_REACHED", report.status)
        self.assertEqual(
            ["APL", "BRN", "FMT", "CHK", "CMT", "APL", "FMT", "CHK", "CMT"],
            [operation for _, operation in self.local.steps],
        )

    def test_duplicate_selected_task_cannot_consume_next_iteration(self) -> None:
        self.tasks.stuck = True
        report = self.coordinator().run(self.request)
        self.assertEqual("BATCH_CHECKPOINT_NOT_ADVANCED", report.error_code)
        self.assertEqual(1, report.session.cursor)
        self.assertEqual(1, len(self.worker.requests))
