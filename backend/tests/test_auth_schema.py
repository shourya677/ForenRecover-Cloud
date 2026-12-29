import sqlite3
from contextlib import closing

import pytest
from argon2 import PasswordHasher

from backend.app.core.database import Database
from backend.app.core.auth_schema import apply_auth_schema


NOW = "2026-12-29T10:00:00.000000+00:00"
LATER = "2026-12-29T18:00:00.000000+00:00"


@pytest.fixture(scope="module")
def password_hash():
    return PasswordHasher().hash(
        "temporary-schema-test-password"
    )


@pytest.fixture
def connection(tmp_path):
    path = tmp_path / "auth-test.db"

    Database(path).initialize()

    with closing(sqlite3.connect(path)) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        yield conn


def insert_user(
    connection,
    password_hash,
    user_id="user-1",
    username="test-admin",
    role="ADMIN",
    active=1,
):
    connection.execute(
        """
        INSERT INTO auth_users(
            id, username, password_hash, role,
            is_active, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id, username, password_hash,
            role, active, NOW, NOW,
        ),
    )


def insert_session(
    connection,
    token_hash="a" * 64,
    user_id="user-1",
    csrf_hash="b" * 64,
    created_at=NOW,
    expires_at=LATER,
):
    connection.execute(
        """
        INSERT INTO auth_sessions(
            token_hash, user_id, csrf_token_hash,
            created_at, expires_at
        )
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            token_hash, user_id, csrf_hash,
            created_at, expires_at,
        ),
    )


def insert_audit(
    connection,
    outcome="SUCCESS",
    details="{}",
):
    connection.execute(
        """
        INSERT INTO security_audit_logs(
            action, outcome, timestamp, details
        )
        VALUES (?, ?, ?, ?)
        """,
        ("SCHEMA_TEST", outcome, NOW, details),
    )


def test_security_tables_created(connection):
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    assert {
        "auth_users",
        "auth_sessions",
        "security_audit_logs",
        "auth_login_attempts",
        "schema_migrations",
    }.issubset(tables)


def test_original_tables_preserved(connection):
    tables = {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }

    assert {
        "cases", "evidence", "custody_records",
        "timeline_events", "recovery_drills",
    }.issubset(tables)


def test_migration_is_idempotent(connection):
    before = connection.execute(
        "SELECT * FROM schema_migrations"
    ).fetchall()

    connection.execute("BEGIN IMMEDIATE")
    apply_auth_schema(connection)
    connection.commit()

    after = connection.execute(
        "SELECT * FROM schema_migrations"
    ).fetchall()

    assert before == after
    assert len(after) == 1


def test_no_default_accounts(connection):
    assert connection.execute(
        "SELECT COUNT(*) FROM auth_users"
    ).fetchone()[0] == 0


def test_no_default_sessions(connection):
    assert connection.execute(
        "SELECT COUNT(*) FROM auth_sessions"
    ).fetchone()[0] == 0


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_valid_roles(connection, password_hash, role):
    insert_user(connection, password_hash, role=role)

    assert connection.execute(
        "SELECT role FROM auth_users"
    ).fetchone()[0] == role


def test_invalid_role_rejected(connection, password_hash):
    with pytest.raises(sqlite3.IntegrityError):
        insert_user(
            connection, password_hash, role="SUPERUSER"
        )


def test_duplicate_username_rejected(connection, password_hash):
    insert_user(connection, password_hash)

    with pytest.raises(sqlite3.IntegrityError):
        insert_user(
            connection,
            password_hash,
            user_id="user-2",
            username="TEST-ADMIN",
        )


def test_plaintext_password_rejected(connection):
    with pytest.raises(sqlite3.IntegrityError):
        insert_user(connection, "plaintext-password")


def test_invalid_active_flag_rejected(connection, password_hash):
    with pytest.raises(sqlite3.IntegrityError):
        insert_user(connection, password_hash, active=5)


@pytest.mark.parametrize("username", ["ab", "a" * 65])
def test_invalid_username_length(
    connection, password_hash, username
):
    with pytest.raises(sqlite3.IntegrityError):
        insert_user(
            connection,
            password_hash,
            username=username,
        )


def test_session_foreign_key_enforced(connection):
    with pytest.raises(sqlite3.IntegrityError):
        insert_session(
            connection,
            user_id="missing-user",
        )


def test_valid_session(connection, password_hash):
    insert_user(connection, password_hash)
    insert_session(connection)

    assert connection.execute(
        "SELECT COUNT(*) FROM auth_sessions"
    ).fetchone()[0] == 1


@pytest.mark.parametrize(
    "fingerprint",
    ["z" * 64, "a" * 63, "a" * 65],
)
def test_invalid_token_fingerprint(
    connection, password_hash, fingerprint
):
    insert_user(connection, password_hash)

    with pytest.raises(sqlite3.IntegrityError):
        insert_session(
            connection,
            token_hash=fingerprint,
        )


def test_invalid_csrf_fingerprint(connection, password_hash):
    insert_user(connection, password_hash)

    with pytest.raises(sqlite3.IntegrityError):
        insert_session(
            connection,
            csrf_hash="invalid",
        )


def test_invalid_expiry_rejected(connection, password_hash):
    insert_user(connection, password_hash)

    with pytest.raises(sqlite3.IntegrityError):
        insert_session(
            connection,
            created_at=LATER,
            expires_at=NOW,
        )


def test_duplicate_session_rejected(connection, password_hash):
    insert_user(connection, password_hash)
    insert_session(connection)

    with pytest.raises(sqlite3.IntegrityError):
        insert_session(connection)


def test_session_revocation(connection, password_hash):
    insert_user(connection, password_hash)
    insert_session(connection)

    connection.execute(
        """
        UPDATE auth_sessions
        SET revoked_at = ?
        WHERE token_hash = ?
        """,
        (LATER, "a" * 64),
    )

    assert connection.execute(
        "SELECT revoked_at FROM auth_sessions"
    ).fetchone()[0] == LATER


def test_audit_insert(connection):
    insert_audit(connection)

    assert connection.execute(
        "SELECT COUNT(*) FROM security_audit_logs"
    ).fetchone()[0] == 1


def test_audit_update_blocked(connection):
    insert_audit(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            UPDATE security_audit_logs
            SET action = 'ALTERED'
            """
        )


def test_audit_delete_blocked(connection):
    insert_audit(connection)

    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "DELETE FROM security_audit_logs"
        )


def test_invalid_audit_outcome_rejected(connection):
    with pytest.raises(sqlite3.IntegrityError):
        insert_audit(connection, outcome="UNKNOWN")


def test_invalid_audit_json_rejected(connection):
    with pytest.raises(sqlite3.IntegrityError):
        insert_audit(connection, details="not-json")


def test_login_attempt_record(connection):
    connection.execute(
        """
        INSERT INTO auth_login_attempts(
            username_key, source_ip,
            attempted_at, successful
        )
        VALUES (?, ?, ?, ?)
        """,
        ("test-admin", "127.0.0.1", NOW, 0),
    )

    assert connection.execute(
        "SELECT COUNT(*) FROM auth_login_attempts"
    ).fetchone()[0] == 1


def test_invalid_login_attempt_flag(connection):
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            """
            INSERT INTO auth_login_attempts(
                username_key, source_ip,
                attempted_at, successful
            )
            VALUES (?, ?, ?, ?)
            """,
            ("test-admin", "127.0.0.1", NOW, 7),
        )


def test_migration_requires_transaction(connection):
    with pytest.raises(RuntimeError):
        apply_auth_schema(connection)


def test_migration_requires_foreign_keys():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("BEGIN IMMEDIATE")

        with pytest.raises(RuntimeError):
            apply_auth_schema(conn)


def test_migration_rollback():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("BEGIN IMMEDIATE")

        apply_auth_schema(conn)
        conn.rollback()

        assert not conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
            """
        ).fetchall()


def test_database_integrity(connection):
    assert connection.execute(
        "PRAGMA integrity_check"
    ).fetchone()[0] == "ok"

    assert not connection.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()
