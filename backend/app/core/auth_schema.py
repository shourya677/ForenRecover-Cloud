import sqlite3
from datetime import datetime, timezone


MIGRATION_VERSION = "001_authentication"


STATEMENTS = (
    """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version TEXT PRIMARY KEY,
        applied_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_users (
        id TEXT PRIMARY KEY,
        username TEXT NOT NULL COLLATE NOCASE UNIQUE
            CHECK(length(username) BETWEEN 3 AND 64),
        password_hash TEXT NOT NULL
            CHECK(password_hash LIKE '$argon2id$%'),
        role TEXT NOT NULL
            CHECK(role IN ('ADMIN', 'ANALYST', 'VIEWER')),
        is_active INTEGER NOT NULL DEFAULT 1
            CHECK(is_active IN (0, 1)),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_sessions (
        token_hash TEXT PRIMARY KEY
            CHECK(length(token_hash) = 64)
            CHECK(token_hash NOT GLOB '*[^0-9a-f]*'),
        user_id TEXT NOT NULL
            REFERENCES auth_users(id) ON DELETE CASCADE,
        csrf_token_hash TEXT NOT NULL
            CHECK(length(csrf_token_hash) = 64)
            CHECK(csrf_token_hash NOT GLOB '*[^0-9a-f]*'),
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        revoked_at TEXT,
        CHECK(expires_at > created_at),
        CHECK(revoked_at IS NULL OR revoked_at >= created_at)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS security_audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id TEXT REFERENCES auth_users(id),
        action TEXT NOT NULL,
        outcome TEXT NOT NULL
            CHECK(outcome IN ('SUCCESS', 'FAILURE', 'DENIED')),
        timestamp TEXT NOT NULL,
        source_ip TEXT NOT NULL DEFAULT '',
        details TEXT NOT NULL DEFAULT '{}'
            CHECK(json_valid(details))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_login_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username_key TEXT NOT NULL,
        source_ip TEXT NOT NULL,
        attempted_at TEXT NOT NULL,
        successful INTEGER NOT NULL
            CHECK(successful IN (0, 1))
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_auth_sessions_user
    ON auth_sessions(user_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry
    ON auth_sessions(expires_at)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_security_audit_timestamp
    ON security_audit_logs(timestamp)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_security_audit_user
    ON security_audit_logs(user_id)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_login_attempts_identity
    ON auth_login_attempts(username_key, attempted_at)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_login_attempts_ip
    ON auth_login_attempts(source_ip, attempted_at)
    """,
    """
    CREATE TRIGGER IF NOT EXISTS security_audit_no_update
    BEFORE UPDATE ON security_audit_logs
    BEGIN
        SELECT RAISE(ABORT, 'Security audit records are immutable');
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS security_audit_no_delete
    BEFORE DELETE ON security_audit_logs
    BEGIN
        SELECT RAISE(ABORT, 'Security audit records are immutable');
    END
    """,
)


def apply_auth_schema(connection: sqlite3.Connection) -> None:
    """Apply authentication schema in a caller-owned transaction."""

    if not connection.in_transaction:
        raise RuntimeError(
            "Authentication migration requires an active transaction."
        )

    if connection.execute(
        "PRAGMA foreign_keys"
    ).fetchone()[0] != 1:
        raise RuntimeError(
            "Foreign key enforcement must be enabled."
        )

    for statement in STATEMENTS:
        connection.execute(statement)

    connection.execute(
        """
        INSERT INTO schema_migrations(version, applied_at)
        VALUES (?, ?)
        ON CONFLICT(version) DO NOTHING
        """,
        (
            MIGRATION_VERSION,
            datetime.now(timezone.utc).isoformat(
                timespec="microseconds"
            ),
        ),
    )
