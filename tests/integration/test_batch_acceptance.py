"""Exercise real local composition with fake external effects on disposable Git."""

from __future__ import annotations

import hashlib
import json
import shutil
import stat
import zipfile
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast
from unittest import TestCase

from sddorchestrator.bootstrap import compose_batch_cli_service
from sddorchestrator.mo_apatch.api import (
    ApatchStatus,
    BatchApatchPlan,
    BatchApatchPlanEvidence,
    CommandResult,
    GitState,
    StepOutcome,
    StepResult,
)
from sddorchestrator.mo_apatch.batch import BatchApatchRecoveryPlanner, classify_batch_check
from sddorchestrator.mo_cli.api import BatchCliOptions, BatchCliServiceProtocol
from sddorchestrator.mo_models.api import (
    BatchCodexProfile,
    BatchCodexProfilePolicy,
    BatchCodexResolvedProfiles,
    CapabilityEvidence,
    CapabilityState,
    ExecutionMode,
    ExecutorIdentity,
    ModelReply,
    ModelResult,
    ReplyKind,
    RunStatus,
)
from sddorchestrator.mo_orchestration.api import (
    BatchLocalObservation,
    BatchLocalRequest,
    BatchSessionRequest,
    BatchTaskScope,
    BatchWorkerRequest,
)
from sddorchestrator.mo_sdd.api import BatchTaskAuthorization, BatchTaskProgress, GitSnapshot
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader
from sddorchestrator.mo_storage.api import OperationOutcome
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

from .fixture_repo import (
    BATCH_BRANCH,
    BATCH_EXTRA,
    BATCH_OWNER,
    BATCH_TASKS,
    BATCH_WORKSTREAM,
    batch_change_path,
    batch_commit_message,
    fixture_git,
    prepare_batch_repository,
)


class FixtureAuthority:
    def __init__(self, grant: BatchTaskAuthorization) -> None:
        self.grant = grant
        self.completed: set[str] = set()
        self.advance = True

    def assess(
        self, repository: Path, snapshot: GitSnapshot, workstream_id: str
    ) -> BatchTaskAuthorization:
        return replace(self.grant, source_commit=snapshot.head, source_branch=snapshot.branch)

    def inspect(self, repository: Path, workstream_id: str) -> BatchTaskProgress:
        return BatchTaskProgress(frozenset(self.completed))


class FixtureProfiles:
    def resolve(
        self, policy: BatchCodexProfilePolicy, *, work_model: str, retry_model: str
    ) -> BatchCodexResolvedProfiles:
        profiles = {profile.alias: profile for profile in policy.profiles}
        return BatchCodexResolvedProfiles(
            profiles[work_model],
            profiles[retry_model],
            ExecutorIdentity(
                plugin_id="codex_cli",
                version=policy.executable_version,
                installation_fingerprint=policy.installation_fingerprint,
                verification=CapabilityEvidence(CapabilityState.SUPPORTED, "synthetic fixture"),
            ),
        )


class FixtureWorker:
    def __init__(self) -> None:
        self.requests: list[BatchWorkerRequest] = []
        self.replies: list[str] = []

    def execute(self, request: BatchWorkerRequest) -> ModelResult:
        self.requests.append(request)
        transport = request.transport
        context = transport.archive.context
        action = self.replies.pop(0) if self.replies else "patch"
        if action == "fail":
            return ModelResult(
                RunStatus.FAILED,
                "codex-cli",
                transport.profile.model_id,
                error_code="INVALID_MODEL_JSON",
            )
        payload: dict[str, object]
        if action == "context":
            kind = ReplyKind.NEEDS_CONTEXT
            payload = {
                "requested_paths": [BATCH_EXTRA],
                "requested_symbols": [],
                "reason": "Fixture read",
            }
        else:
            kind = ReplyKind.PATCH
            path = BATCH_EXTRA if action == "hostile" else batch_change_path(context.task_id)
            payload = {"changes": [{"action": "add", "path": path, "new_content": "VALUE = 42\n"}]}
        return ModelResult(
            RunStatus.COMPLETED,
            "codex-cli",
            transport.profile.model_id,
            ModelReply(kind, json.dumps(payload), context.base_commit),
        )


class FixtureLocal:
    """Fake apatch observations backed by disposable Git, not installed apatch."""

    def __init__(self, root: Path, authority: FixtureAuthority) -> None:
        self.root = root
        self.authority = authority
        self.git = LocalGitRevisionReader()
        self.planner = BatchApatchRecoveryPlanner()
        self.statuses: dict[str, ApatchStatus] = {}
        self.steps: list[tuple[str, str]] = []
        self.inspections: list[str] = []
        self.interrupt: str | None = None
        self.failed_checks = 0
        self.failed_patches: set[str] = set()
        self.recovered_patches: set[str] = set()

    def inspect(self, repository: Path, patch: str) -> ApatchStatus:
        self.inspections.append(patch)
        return self.statuses[patch]

    def plan(self, request: BatchLocalRequest) -> BatchApatchPlan:
        current = self.git.inspect(self.root)
        return self.planner.plan(
            BatchApatchPlanEvidence(
                request.handoff,
                GitState(current.head, current.branch, current.clean),
                status=self.statuses.get(request.handoff.destination.name),
                predecessor=self.statuses.get(request.previous_patch or ""),
                last_confirmed_operation=request.last_confirmed_operation,
                synchronized_base_verified=True,
                installed_contract_verified=True,
                authorized_operations=request.authorized_operations - {"STS"},
            )
        )

    def execute(
        self, request: BatchLocalRequest, operation: str, *, followup: bool
    ) -> BatchLocalObservation:
        assert request.repository == self.root
        assert operation in {"APL", "BRN", "FMT", "CHK", "CMT"}
        handoff = request.handoff
        patch = handoff.destination.name
        self.steps.append((patch, operation))
        if operation == "APL":
            before = self.git.inspect(self.root)
            assert before.clean and before.head == handoff.base_commit
            with zipfile.ZipFile(handoff.destination) as archive:
                assert archive.testzip() is None
                assert set(archive.namelist()) == {
                    f"{self.root.name}/.apatch/params.json",
                    *(f"{self.root.name}/{p}" for p in handoff.files),
                }
                params = cast(
                    dict[str, object],
                    json.loads(archive.read(f"{self.root.name}/.apatch/params.json")),
                )
                task = next(
                    task for task in BATCH_TASKS if batch_change_path(task) in handoff.files
                )
                assert params["feature_branch"] == BATCH_BRANCH
                assert params["commit_message"] == batch_commit_message(task)
                assert params["base_commit"] == before.head
                assert params["patch_file"] == patch
                assert "patch_sha256" not in params
                assert (
                    hashlib.sha256(handoff.destination.read_bytes()).hexdigest() == handoff.sha256
                )
                for path in handoff.files:
                    assert path in request.approved_change_paths
                    destination = self.root / path
                    assert not destination.exists()
                    destination.write_bytes(archive.read(f"{self.root.name}/{path}"))
        elif operation == "BRN":
            fixture_git(self.root, "switch", "-c", BATCH_BRANCH)
        elif operation == "CMT":
            task = next(task for task in BATCH_TASKS if batch_change_path(task) in handoff.files)
            fixture_git(self.root, "add", "--", *handoff.files)
            fixture_git(self.root, "commit", "-m", batch_commit_message(task))
            if self.authority.advance:
                self.authority.completed.add(task)
        current = self.git.inspect(self.root)
        if (
            operation == "CHK"
            and self.failed_checks > 0
            and batch_change_path(BATCH_TASKS[1]) in handoff.files
        ):
            self.failed_checks -= 1
            self.failed_patches.add(patch)
            status = ApatchStatus(
                patch,
                BATCH_BRANCH,
                current.branch,
                BATCH_BRANCH,
                "patch_applied",
                True,
                False,
                "b" * 64,
            )
            self.statuses[patch] = status
            diagnostics = classify_batch_check(
                CommandResult(1, "==> RESULT 4 [CHK]: ERROR\nF401 fixture-private-marker", ""),
                status,
                GitState(current.head, current.branch, current.clean),
                expected_branch=BATCH_BRANCH,
                expected_base=handoff.base_commit,
                expected_patch=patch,
            )
            return BatchLocalObservation(
                StepResult(operation, StepOutcome.UNKNOWN, 1, "CHECK_FAILED", status), diagnostics
            )
        phase = (
            "committed"
            if operation == "CMT"
            else "verified"
            if operation == "CHK"
            else "patch_applied"
        )
        digest = hashlib.sha256(f"{patch}:{operation}:{current.head}".encode()).hexdigest()
        status = ApatchStatus(
            patch, BATCH_BRANCH, current.branch, BATCH_BRANCH, phase, True, False, digest
        )
        self.statuses[patch] = status
        if operation == self.interrupt:
            raise KeyboardInterrupt
        return BatchLocalObservation(StepResult(operation, StepOutcome.CONFIRMED, 0, None, status))

    def correction_ready(
        self, repository: Path, failed_patch: str, baseline: GitSnapshot, previous_patch: str | None
    ) -> bool:
        return (
            repository == self.root
            and failed_patch in self.recovered_patches
            and self.git.inspect(repository) == baseline
            and previous_patch is not None
            and self.statuses[previous_patch].phase == "committed"
        )


class BatchAcceptanceTests(TestCase):
    def setUp(self) -> None:
        if shutil.which("git") is None:
            self.skipTest("Git is required for disposable repository acceptance")
        private = TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.private = Path(private.name).resolve()
        self.root = self.private / "target"
        prepare_batch_repository(self.root)
        self.git = LocalGitRevisionReader()
        self.downloads = self.private / "downloads"
        self.downloads.mkdir()
        before = self.git.inspect(self.root)
        grant = BatchTaskAuthorization(
            BATCH_WORKSTREAM,
            before.head,
            before.branch,
            BATCH_BRANCH,
            frozenset(BATCH_TASKS[:5]),
            frozenset({"APL", "BRN", "FMT", "CHK", "CMT", "STS"}),
            4,
            2,
            "batch-v1",
            True,
            True,
            True,
            self.root.resolve(),
        )
        self.authority = FixtureAuthority(grant)
        self.worker = FixtureWorker()
        self.local = FixtureLocal(self.root, self.authority)
        policy = BatchCodexProfilePolicy(
            1,
            "fixture",
            "a" * 64,
            tuple(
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
            ),
        )
        self.request = BatchSessionRequest(
            "fixture-session",
            self.root,
            grant,
            tuple(
                BatchTaskScope(
                    task,
                    (BATCH_OWNER,),
                    (batch_change_path(task),),
                    allowed_extra_paths=(BATCH_EXTRA,),
                    approved_read_paths=(
                        BATCH_OWNER + "/",
                        "AGENTS.md",
                        "docs/specs/AGENTS.md",
                        f"docs/specs/active/{BATCH_WORKSTREAM}/subspec.md",
                        f"docs/specs/active/{BATCH_WORKSTREAM}/task_impl_plan_{task[-2:]}_fixture.md",
                        "src/sddorchestrator/MODULES.md",
                        "src/sddorchestrator/mo_dep/api.py",
                        "src/sddorchestrator/mo_dep/contract.md",
                    ),
                )
                for task in BATCH_TASKS[:5]
            ),
            policy,
            4,
            2,
            "luna",
            "sol",
            self.private / "lock",
            self.downloads,
        )
        self.state = (self.root / "docs/specs/STATE.json").read_bytes()

    def service(self) -> BatchCliServiceProtocol:
        return compose_batch_cli_service(
            request_factory=lambda repository, options: self.request,
            authorization=self.authority,
            progress=self.authority,
            local=self.local,
            worker=self.worker,
            profiles=FixtureProfiles(),
        )

    def test_four_tasks_with_real_context_handoffs_and_journal(self) -> None:
        self.worker.replies = ["context", "fail", "patch"]
        result = self.service().execute(self.root, BatchCliOptions())
        self.assertEqual("LIMIT_REACHED", result.status, result)
        self.assertEqual(4, result.committed_tasks)
        self.assertEqual(BATCH_TASKS[:4], tuple(task.task_id for task in result.tasks))
        self.assertEqual((2, 1, 1, 1), tuple(task.attempts for task in result.tasks))
        self.assertEqual(
            ["work", "work", "retry", "work", "work", "work"],
            [request.transport.role for request in self.worker.requests],
        )
        for request in self.worker.requests:
            context = request.transport.archive.context
            paths = {item.path for item in context.files}
            self.assertIn("src/sddorchestrator/mo_dep/api.py", paths)
            self.assertNotIn("src/sddorchestrator/mo_dep/private.py", paths)
            self.assertEqual((batch_change_path(context.task_id),), context.change_paths)
        self.assertIn(
            BATCH_EXTRA,
            {item.path for item in self.worker.requests[1].transport.archive.context.files},
        )
        self.assertEqual(4, len(list(self.downloads.glob("*.zip"))))
        self.assertEqual(
            ["APL", "BRN", "FMT", "CHK", "CMT"] + ["APL", "FMT", "CHK", "CMT"] * 3,
            [operation for _, operation in self.local.steps],
        )
        self.assertEqual(self.state, (self.root / "docs/specs/STATE.json").read_bytes())
        self.assertEqual("NOT_TRACKED", result.developer_acceptance)
        self.assertTrue(self.git.inspect(self.root).clean)
        self.assertEqual(5, int(fixture_git(self.root, "rev-list", "--count", "HEAD")))
        before = list(self.local.steps)
        resumed = self.service().execute(
            self.root, BatchCliOptions(session_id=self.request.session_id)
        )
        self.assertEqual("LIMIT_REACHED", resumed.status, resumed)
        self.assertEqual(before, self.local.steps)
        self.assertEqual(6, len(self.worker.requests))

    def test_hostile_candidate_does_not_reach_local_operations(self) -> None:
        self.worker.replies = ["context", "hostile"]
        result = self.service().execute(self.root, BatchCliOptions())
        self.assertEqual("BLOCKED", result.status, result)
        self.assertEqual(2, len(self.worker.requests))
        self.assertEqual([], self.local.steps)
        self.assertEqual([], list(self.downloads.iterdir()))
        self.assertEqual(self.state, (self.root / "docs/specs/STATE.json").read_bytes())
        self.assertTrue(self.git.inspect(self.root).clean)

    def test_unverified_progress_blocks_second_task(self) -> None:
        self.authority.advance = False
        result = self.service().execute(self.root, BatchCliOptions())
        self.assertEqual("BLOCKED", result.status, result)
        self.assertEqual(1, result.committed_tasks)
        self.assertEqual(1, len(self.worker.requests))
        self.assertEqual(self.state, (self.root / "docs/specs/STATE.json").read_bytes())

    def assert_interrupted_stage(self, stage: str, sequence: int) -> None:
        self.local.interrupt = stage
        with self.assertRaises(KeyboardInterrupt):
            self.service().execute(self.root, BatchCliOptions())
        before = list(self.local.steps)
        self.local.interrupt = None
        result = self.service().execute(
            self.root, BatchCliOptions(session_id=self.request.session_id)
        )
        self.assertEqual("UNKNOWN", result.status, result)
        self.assertEqual(0, result.committed_tasks)
        self.assertEqual(before, self.local.steps)
        self.assertEqual(1, len(self.worker.requests))
        store = SqliteRunStore(self.root / ".sddo/runs.db", read_only=True)
        try:
            attempts = store.list_batch_attempts(self.request.session_id)
            self.assertEqual(1, len(attempts))
            attempt = attempts[0]
            operation = store.get_operation(attempt.run_id, attempt.attempt, sequence)
            assert operation is not None
            self.assertEqual(OperationOutcome.UNKNOWN, operation.outcome)
            self.assertEqual(stage, operation.intent.operation)
            for index in range(1, sequence):
                prior = store.get_operation(attempt.run_id, attempt.attempt, index)
                assert prior is not None
                self.assertEqual(OperationOutcome.CONFIRMED, prior.outcome)
            self.assertIsNone(store.get_operation(attempt.run_id, attempt.attempt, sequence + 1))
        finally:
            store.close()

    def test_interrupted_apl_is_not_replayed_after_reopen(self) -> None:
        self.assert_interrupted_stage("APL", 1)

    def test_interrupted_brn_is_not_replayed_after_reopen(self) -> None:
        self.assert_interrupted_stage("BRN", 2)

    def test_interrupted_fmt_is_not_replayed_after_reopen(self) -> None:
        self.assert_interrupted_stage("FMT", 3)

    def test_interrupted_chk_is_not_replayed_after_reopen(self) -> None:
        self.assert_interrupted_stage("CHK", 4)

    def test_interrupted_cmt_is_not_replayed_after_reopen(self) -> None:
        self.assert_interrupted_stage("CMT", 5)

    def test_failed_check_repairs_are_bounded_across_reopen(self) -> None:
        self.local.failed_checks = 3
        result = self.service().execute(self.root, BatchCliOptions())
        self.assertEqual("BLOCKED", result.status, result)
        self.assertEqual(1, result.committed_tasks)
        self.assertEqual("CHECK_FAILED", result.tasks[-1].status)
        self.assertEqual("FAILED", result.tasks[-1].check)
        self.assertEqual("NOT_RUN", result.tasks[-1].commit)
        resume = BatchCliOptions(session_id=self.request.session_id)
        for attempt in (1, 2):
            before = list(self.local.steps)
            unchanged = self.service().execute(self.root, resume)
            self.assertEqual("BLOCKED", unchanged.status)
            self.assertEqual(before, self.local.steps)
            failed_patch = self.local.steps[-1][0]
            self.assertIn(failed_patch, self.local.failed_patches)
            # This is the independent fixture operator's restoration of one untracked addition.
            (self.root / batch_change_path(BATCH_TASKS[1])).unlink()
            self.assertTrue(self.git.inspect(self.root).clean)
            self.local.recovered_patches.add(failed_patch)
            result = self.service().execute(self.root, resume)
            self.assertEqual(attempt + 1, result.tasks[-1].attempts, result)
        self.assertEqual("FAILED", result.status, result)
        self.assertEqual("BATCH_RETRY_EXHAUSTED", result.error_code)
        self.assertEqual(1, result.committed_tasks)
        self.assertEqual(
            ["work", "work", "retry", "retry"],
            [request.transport.role for request in self.worker.requests],
        )
        self.assertEqual(3, len(self.local.failed_patches))
        for patch in self.local.failed_patches:
            self.assertEqual(1, self.local.steps.count((patch, "APL")))
            self.assertNotIn((patch, "CMT"), self.local.steps)
        self.assertEqual(
            ("BATCH_APATCH_CHECK_FAILED", "F401"), self.worker.requests[-1].diagnostic_codes
        )
        self.assertEqual(self.state, (self.root / "docs/specs/STATE.json").read_bytes())
        report_path = result.report_path
        assert report_path is not None
        report = Path(report_path)
        self.assertEqual(0o600, stat.S_IMODE(report.stat().st_mode))
        self.assertNotIn("fixture-private-marker", report.read_text())
        self.assertEqual("NOT_TRACKED", result.developer_acceptance)
        store = SqliteRunStore(self.root / ".sddo/runs.db", read_only=True)
        try:
            diagnostics = store.list_batch_diagnostics(self.request.session_id)
            self.assertEqual(3, len(diagnostics))
            self.assertTrue(all(item.kind == "check" for item in diagnostics))
        finally:
            store.close()

    def test_recovered_check_resumes_remaining_tasks(self) -> None:
        self.local.failed_checks = 1
        result = self.service().execute(self.root, BatchCliOptions())
        self.assertEqual("BLOCKED", result.status, result)
        self.assertEqual(1, result.committed_tasks)
        first_committed_head = self.git.inspect(self.root).head
        failed_patch = self.local.steps[-1][0]
        (self.root / batch_change_path(BATCH_TASKS[1])).unlink()
        self.assertTrue(self.git.inspect(self.root).clean)
        self.local.recovered_patches.add(failed_patch)
        result = self.service().execute(
            self.root, BatchCliOptions(session_id=self.request.session_id)
        )
        self.assertEqual("LIMIT_REACHED", result.status, result)
        self.assertEqual(4, result.committed_tasks)
        self.assertEqual(BATCH_TASKS[:4], tuple(task.task_id for task in result.tasks))
        self.assertEqual((1, 2, 1, 1), tuple(task.attempts for task in result.tasks))
        self.assertEqual(
            first_committed_head, self.worker.requests[1].transport.archive.context.base_commit
        )
        self.assertEqual(
            first_committed_head, self.worker.requests[2].transport.archive.context.base_commit
        )
        self.assertEqual(1, self.local.steps.count((failed_patch, "APL")))
        self.assertEqual(4, sum(operation == "CMT" for _, operation in self.local.steps))
        self.assertEqual(5, len(list(self.downloads.glob("*.zip"))))
        self.assertEqual(self.state, (self.root / "docs/specs/STATE.json").read_bytes())
        self.assertTrue(self.git.inspect(self.root).clean)
        runtime = self.root / ".sddo"
        before = {
            path.relative_to(runtime): path.read_bytes()
            for path in runtime.rglob("*")
            if path.is_file()
        }
        status = self.service().execute(
            self.root, BatchCliOptions(mode="status", session_id=self.request.session_id)
        )
        self.assertEqual(result, status)
        self.assertEqual(
            before,
            {
                path.relative_to(runtime): path.read_bytes()
                for path in runtime.rglob("*")
                if path.is_file()
            },
        )
