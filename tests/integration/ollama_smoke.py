"""Explicit, disposable Ollama-to-TaskLoop smoke test; never auto-discovered."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, cast

from fixture_repo import CHANGE, FIXTURE_READ_PATHS, OWNER, FixtureApproval, prepare_repository

from sddorchestrator.mo_changes.source import LocalGitIndexReader
from sddorchestrator.mo_changes.validate import ChangeSetValidator
from sddorchestrator.mo_context.builder import ContextBuilder
from sddorchestrator.mo_context.exporter import ManualContextExporter
from sddorchestrator.mo_handoff.zip_producer import ChangeSetZipProducer
from sddorchestrator.mo_models.api import (
    ModelReply,
    ModelRequest,
    ModelResult,
    ReplyKind,
    RunStatus,
    TokenUsage,
)
from sddorchestrator.mo_orchestration.api import LoopStatus, TaskContextScope, TaskRunRequest
from sddorchestrator.mo_orchestration.runner import TaskContextService, TaskLoop
from sddorchestrator.mo_sdd.selection import LocalGitRevisionReader, TaskSelector
from sddorchestrator.mo_storage.sqlite_store import SqliteRunStore

_MAX_RESPONSE_BYTES = 65536
_MAX_MODEL_REPLY_BYTES = 16384
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}\Z")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse redirects that might reach a nonlocal destination."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> None:
        return None


def validate_local_url(value: str) -> str:
    """Only accept a loopback HTTP origin without credentials or URL parameters."""
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise ValueError("OLLAMA_URL_INVALID") from exc
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "::1", "localhost"}
        or port is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("OLLAMA_URL_NOT_LOOPBACK")
    return value.rstrip("/")


def reported_usage(record: dict[str, object]) -> TokenUsage:
    """Treat missing or malformed counters as unknown, not zero."""
    prompt_tokens = record.get("prompt_eval_count")
    output_tokens = record.get("eval_count")
    if (
        type(prompt_tokens) is int
        and prompt_tokens >= 0
        and type(output_tokens) is int
        and output_tokens >= 0
    ):
        return TokenUsage(prompt_tokens, output_tokens, source="reported")
    return TokenUsage()


class OllamaFixtureModel:
    """Send only a fixed synthetic task, without tools or checkout contents."""

    def __init__(self, origin: str, timeout_seconds: int) -> None:
        self.origin = validate_local_url(origin)
        if not 5 <= timeout_seconds <= 180:
            raise ValueError("OLLAMA_TIMEOUT_INVALID")
        self.timeout_seconds = timeout_seconds
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def execute(self, request: ModelRequest) -> ModelResult:
        if (
            request.context.task_id != "MVP01-T02"
            or request.context.change_paths != (CHANGE,)
            or request.context.repository.name != "repo"
        ):
            return ModelResult(
                RunStatus.BLOCKED,
                "ollama-local-fixture",
                request.model,
                error_code="FIXTURE_IDENTITY_INVALID",
            )
        instructions = (
            "Return exactly one JSON object with the key 'changes' and one array item. "
            "The array item must have exactly these keys: action, path, new_content. "
            "The action must be 'add', the path must be '"
            + CHANGE
            + "', and new_content must be the string "
            "'def generated() -> int:\\n    return 42\\n'. "
            "Do not add commentary, code fences, explanations, other paths, or keys. "
            "The only existing fixture source is src/sample/mo_owner/api.py "
            "containing 'def answer() -> int:\\n    return 1\\n'."
        )
        payload = {
            "model": request.model,
            "prompt": instructions,
            "format": "json",
            "stream": False,
            "options": {"temperature": 0, "num_predict": 320, "num_ctx": 2048},
        }
        outbound = urllib.request.Request(
            self.origin + "/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self.opener.open(
                outbound, timeout=min(self.timeout_seconds, request.timeout_seconds)
            ) as incoming:
                body = incoming.read(_MAX_RESPONSE_BYTES + 1)
        except TimeoutError:
            return ModelResult(
                RunStatus.TIMED_OUT,
                "ollama-local-fixture",
                request.model,
                error_code="OLLAMA_TIMEOUT",
            )
        except (OSError, urllib.error.URLError, urllib.error.HTTPError):
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                error_code="OLLAMA_REQUEST_FAILED",
            )
        if len(body) > _MAX_RESPONSE_BYTES:
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                error_code="OLLAMA_RESPONSE_TOO_LARGE",
            )
        try:
            envelope: object = json.loads(body)
        except (ValueError, UnicodeError):
            envelope = None
        if not isinstance(envelope, dict):
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                error_code="OLLAMA_RESPONSE_INVALID",
            )
        record = cast(dict[str, object], envelope)
        reply_text = record.get("response")
        usage = reported_usage(record)
        if (
            record.get("done") is not True
            or record.get("done_reason") not in (None, "stop")
            or type(reply_text) is not str
        ):
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                usage=usage,
                error_code="OLLAMA_RESPONSE_INCOMPLETE",
            )
        if len(reply_text.encode("utf-8")) > min(request.max_output_bytes, _MAX_MODEL_REPLY_BYTES):
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                usage=usage,
                error_code="OLLAMA_MODEL_OUTPUT_TOO_LARGE",
            )
        try:
            parsed_reply = json.loads(reply_text)
        except (ValueError, UnicodeError):
            parsed_reply = None
        if not isinstance(parsed_reply, dict):
            return ModelResult(
                RunStatus.FAILED,
                "ollama-local-fixture",
                request.model,
                usage=usage,
                error_code="OLLAMA_MODEL_JSON_INVALID",
            )
        return ModelResult(
            RunStatus.COMPLETED,
            "ollama-local-fixture",
            request.model,
            reply=ModelReply(ReplyKind.PATCH, reply_text, request.context.base_commit),
            usage=usage,
        )


def smoke(model: str, url: str, timeout: int) -> int:
    """Use a private throwaway repository and discard the ZIP after verification."""
    if shutil.which("git") is None:
        print("BLOCKED: GIT_UNAVAILABLE")
        return 2
    if not _MODEL_NAME.fullmatch(model):
        print("BLOCKED: OLLAMA_MODEL_INVALID")
        return 2
    try:
        adapter = OllamaFixtureModel(url, timeout)
    except ValueError as exc:
        print(f"BLOCKED: {exc}")
        return 2

    with TemporaryDirectory(prefix="sdd-ollama-smoke-") as work:
        private = Path(work)
        source = private / "repo"
        prepare_repository(source)
        original_state = (source / "docs/specs/STATE.json").read_bytes()
        git = LocalGitRevisionReader()
        original_git = git.inspect(source)
        scope = TaskContextScope(
            owning_modules=(OWNER,),
            approved_read_paths=FIXTURE_READ_PATHS,
            change_paths=(CHANGE,),
            discover_feature_owners=False,
        )
        contexts = TaskContextService(
            TaskSelector(FixtureApproval(), git),
            ContextBuilder(git),
            ManualContextExporter(),
        )
        index = LocalGitIndexReader()
        destination = private / "sddorchestrator-PATCH-ollama-fixture.zip"
        with closing(SqliteRunStore(private / "evidence.sqlite3")) as store:
            loop = TaskLoop(
                contexts,
                adapter,
                ChangeSetValidator(git, index),
                ChangeSetZipProducer(git, index),
                store,
            )
            outcome = loop.run(
                TaskRunRequest(
                    repository=source,
                    scope=scope,
                    model=model,
                    handoff_destination=destination,
                    commit_message="Review synthetic Ollama fixture\n\nDo not apply automatically.",
                    runtime_lock=private / "run.lock",
                    max_model_calls=1,
                    max_context_rounds=0,
                    authorize_local_apatch=False,
                )
            )
        source_intact = (
            git.inspect(source) == original_git
            and (source / "docs/specs/STATE.json").read_bytes() == original_state
            and not (source / CHANGE).exists()
            and not (source / ".apatch").exists()
        )
        if not source_intact:
            print("FAIL: FIXTURE_SOURCE_MUTATED")
            return 1
        if outcome.status is LoopStatus.REVIEW_REQUIRED and destination.is_file():
            with zipfile.ZipFile(destination) as archive:
                valid = (
                    archive.testzip() is None
                    and f"repo/{CHANGE}" in archive.namelist()
                    and "repo/.apatch/params.json" in archive.namelist()
                )
            if (
                valid
                and outcome.handoff_sha256 == hashlib.sha256(destination.read_bytes()).hexdigest()
            ):
                print("PASS: REVIEW_REQUIRED (disposable ZIP verified and discarded)")
                print(f"model={model} changed_paths={outcome.changed_paths}")
                return 0
            print("FAIL: HANDOFF_UNVERIFIED")
            return 1
        print(f"FAIL: status={outcome.status.value} code={outcome.error_code or 'NONE'}")
        print("No model output was applied. No ZIP was exported.")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Explicit Ollama smoke test against a disposable SDD fixture (never apatch)."
    )
    parser.add_argument("--model", default=os.environ.get("SDD_OLLAMA_MODEL", "qwen2.5:1.5b"))
    parser.add_argument("--url", default=os.environ.get("SDD_OLLAMA_URL", "http://127.0.0.1:11434"))
    parser.add_argument("--timeout", type=int, default=os.environ.get("SDD_OLLAMA_TIMEOUT", "90"))
    options = parser.parse_args()
    return smoke(options.model, options.url, options.timeout)


if __name__ == "__main__":
    sys.exit(main())
