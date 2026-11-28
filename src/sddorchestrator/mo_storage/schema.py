"""Versioned SQLite schema; runtime state is never written into repository sources."""

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE run (
    run_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_revision TEXT NOT NULL,
    base_commit TEXT NOT NULL,
    branch TEXT NOT NULL,
    started_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN
        ('RUNNING', 'BLOCKED', 'FAILED', 'INTERRUPTED', 'UNKNOWN', 'REVIEW_REQUIRED')),
    finished_at TEXT
);
CREATE TABLE attempt (
    run_id TEXT NOT NULL REFERENCES run(run_id),
    sequence INTEGER NOT NULL CHECK(sequence > 0),
    started_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN
        ('RUNNING', 'COMPLETED', 'FAILED', 'BLOCKED', 'UNKNOWN', 'INTERRUPTED')),
    finished_at TEXT,
    error_code TEXT,
    PRIMARY KEY (run_id, sequence)
);
CREATE TABLE operation (
    run_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    sequence INTEGER NOT NULL CHECK(sequence > 0),
    operation TEXT NOT NULL,
    patch_name TEXT NOT NULL,
    expected_branch TEXT NOT NULL,
    started_at TEXT NOT NULL,
    outcome TEXT NOT NULL CHECK(outcome IN
        ('UNKNOWN', 'CONFIRMED', 'FAILED', 'BLOCKED', 'INTERRUPTED')),
    exit_code INTEGER,
    status_sha256 TEXT,
    error_code TEXT,
    PRIMARY KEY (run_id, attempt, sequence),
    FOREIGN KEY (run_id, attempt) REFERENCES attempt(run_id, sequence)
);
CREATE UNIQUE INDEX operation_apl_unique ON operation(patch_name) WHERE operation = 'APL';
CREATE TABLE usage (
    run_id TEXT NOT NULL,
    attempt INTEGER NOT NULL,
    source TEXT NOT NULL CHECK(source IN ('measured', 'estimated', 'unknown')),
    input_tokens INTEGER,
    output_tokens INTEGER,
    cached_input_tokens INTEGER,
    reasoning_tokens INTEGER,
    cached_write_tokens INTEGER,
    provider TEXT,
    model TEXT,
    PRIMARY KEY (run_id, attempt),
    FOREIGN KEY (run_id, attempt) REFERENCES attempt(run_id, sequence)
);
CREATE TABLE event (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES run(run_id),
    attempt INTEGER,
    event TEXT NOT NULL,
    outcome TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    error_code TEXT,
    FOREIGN KEY (run_id, attempt) REFERENCES attempt(run_id, sequence)
);
CREATE TABLE change_journal (
    run_id TEXT NOT NULL REFERENCES run(run_id),
    sequence INTEGER NOT NULL CHECK(sequence > 0),
    base_commit TEXT NOT NULL,
    changed_paths_json TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    resulting_commit TEXT,
    diff_artifact_id TEXT,
    PRIMARY KEY (run_id, sequence)
);
CREATE TABLE artifact (
    artifact_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL REFERENCES run(run_id),
    kind TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    size_bytes INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
"""


BATCH_SCHEMA = """
CREATE TABLE batch_session (
    session_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    workstream_id TEXT NOT NULL,
    source_commit TEXT NOT NULL,
    feature_branch TEXT NOT NULL,
    config_sha256 TEXT NOT NULL,
    max_tasks INTEGER NOT NULL CHECK(max_tasks BETWEEN 1 AND 64),
    max_retries INTEGER NOT NULL CHECK(max_retries BETWEEN 0 AND 8),
    started_at TEXT NOT NULL,
    cursor INTEGER NOT NULL DEFAULT 0 CHECK(cursor >= 0),
    status TEXT NOT NULL CHECK(status IN ('RUNNING', 'LIMIT_REACHED', 'BLOCKED', 'FAILED', 'INTERRUPTED', 'UNKNOWN')),
    finished_at TEXT,
    last_confirmed_commit TEXT,
    last_status_sha256 TEXT
);
CREATE TABLE batch_task_attempt (
    session_id TEXT NOT NULL REFERENCES batch_session(session_id),
    task_index INTEGER NOT NULL CHECK(task_index > 0),
    attempt INTEGER NOT NULL CHECK(attempt > 0),
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    plan_revision TEXT NOT NULL,
    source_commit TEXT NOT NULL,
    context_sha256 TEXT NOT NULL,
    profile_sha256 TEXT,
    started_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN
        ('RUNNING', 'COMMITTED', 'CHECK_FAILED', 'FAILED', 'BLOCKED', 'UNKNOWN')),
    finished_at TEXT,
    error_code TEXT,
    resulting_commit TEXT,
    status_sha256 TEXT,
    PRIMARY KEY (session_id, task_index, attempt),
    UNIQUE (run_id, attempt),
    FOREIGN KEY (run_id, attempt) REFERENCES attempt(run_id, sequence)
);
CREATE TABLE batch_diagnostic (
    session_id TEXT NOT NULL,
    task_index INTEGER NOT NULL,
    attempt INTEGER NOT NULL,
    run_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    error_code TEXT NOT NULL,
    artifact_id TEXT NOT NULL UNIQUE REFERENCES artifact(artifact_id),
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (session_id, task_index, attempt, kind),
    FOREIGN KEY (session_id, task_index, attempt)
        REFERENCES batch_task_attempt(session_id, task_index, attempt)
);
"""
