import sqlite3
from contextlib import contextmanager
from pathlib import Path

from backend.app.core.config import DATABASE_PATH


SCHEMA = """
CREATE TABLE IF NOT EXISTS cases (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    investigator TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK(status IN ('OPEN', 'INVESTIGATING', 'CLOSED')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evidence (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL UNIQUE,
    sha256 TEXT NOT NULL CHECK(length(sha256) = 64),
    size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0),
    source TEXT NOT NULL,
    acquired_by TEXT NOT NULL,
    acquired_at TEXT NOT NULL,
    FOREIGN KEY(case_id) REFERENCES cases(id)
);

CREATE TABLE IF NOT EXISTS custody_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    evidence_id TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK(sequence >= 1),
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    details TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    record_hash TEXT NOT NULL,
    UNIQUE(evidence_id, sequence),
    FOREIGN KEY(evidence_id) REFERENCES evidence(id)
);

CREATE TABLE IF NOT EXISTS timeline_events (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    evidence_id TEXT,
    event_time TEXT NOT NULL,
    event_type TEXT NOT NULL,
    source TEXT NOT NULL,
    description TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'INFO',
    FOREIGN KEY(case_id) REFERENCES cases(id),
    FOREIGN KEY(evidence_id) REFERENCES evidence(id)
);

CREATE TABLE IF NOT EXISTS recovery_drills (
    id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL,
    snapshot_id TEXT,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    rpo_seconds REAL,
    rto_seconds REAL,
    files_expected INTEGER NOT NULL DEFAULT 0,
    files_verified INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'PENDING',
    details TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(case_id) REFERENCES cases(id)
);

CREATE INDEX IF NOT EXISTS idx_evidence_case
ON evidence(case_id);

CREATE INDEX IF NOT EXISTS idx_custody_evidence
ON custody_records(evidence_id, sequence);

CREATE INDEX IF NOT EXISTS idx_timeline_case_time
ON timeline_events(case_id, event_time);

CREATE TRIGGER IF NOT EXISTS custody_no_update
BEFORE UPDATE ON custody_records
BEGIN
    SELECT RAISE(ABORT, 'Custody records are append-only');
END;

CREATE TRIGGER IF NOT EXISTS custody_no_delete
BEFORE DELETE ON custody_records
BEGIN
    SELECT RAISE(ABORT, 'Custody records are append-only');
END;

CREATE TRIGGER IF NOT EXISTS evidence_no_update
BEFORE UPDATE ON evidence
BEGIN
    SELECT RAISE(ABORT, 'Evidence metadata is immutable');
END;

CREATE TRIGGER IF NOT EXISTS evidence_no_delete
BEFORE DELETE ON evidence
BEGIN
    SELECT RAISE(ABORT, 'Evidence records cannot be deleted');
END;
"""


class Database:
    def __init__(self, path: Path = DATABASE_PATH):
        self.path = Path(path)

    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)

        connection = sqlite3.connect(
            self.path,
            timeout=15
        )

        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 15000")

        return connection

    @contextmanager
    def transaction(self):
        connection = self.connect()

        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()

    @contextmanager
    def read(self):
        connection = self.connect()

        try:
            yield connection
        finally:
            connection.close()

    def initialize(self):
        with self.read() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(SCHEMA)
            from backend.app.core.auth_schema import apply_auth_schema
            connection.execute("BEGIN IMMEDIATE")
            try:
                apply_auth_schema(connection)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
            connection.commit()

