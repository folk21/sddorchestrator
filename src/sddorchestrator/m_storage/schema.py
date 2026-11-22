"""Versioned SQLite schema; runtime state is never written into repository sources."""

SCHEMA_VERSION = 1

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
