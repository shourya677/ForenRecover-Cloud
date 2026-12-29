import json
import secrets
import sqlite3

import pytest

from backend.app.core.database import Database

from backend.app.core.auth_crypto import (
    verify_password,
)

from backend.app.services.admin_service import (
    AdminService,
    ProvisioningError,
)

from backend.app.services.auth_service import (
    AuthService,
)

from backend.app.services.audit_service import (
    AuditService,
)


@pytest.fixture
def database(tmp_path):

    database = Database(
        tmp_path / "admin.db"
    )

    database.initialize()

    return database


@pytest.fixture
def password():

    return secrets.token_urlsafe(32)


def test_initial_admin_creation(
    database,
    password,
):

    user = AdminService(
        database
    ).provision_initial_admin(
        "Lab-Admin",
        password,
    )

    assert user["username"] == "lab-admin"

    assert user["role"] == "ADMIN"

    assert user["is_active"] is True

    assert user["id"].startswith("USR-")

    assert "password" not in user

    assert "password_hash" not in user

    with database.read() as conn:

        row = conn.execute(
            """
            SELECT *
            FROM auth_users
            WHERE id = ?
            """,
            (user["id"],),
        ).fetchone()

        assert row["role"] == "ADMIN"

        assert row["is_active"] == 1

        assert row["password_hash"].startswith(
            "$argon2id$"
        )

        assert row["password_hash"] != password

        assert verify_password(
            password,
            row["password_hash"],
        )


def test_admin_can_authenticate(
    database,
    password,
):

    user = AdminService(
        database
    ).provision_initial_admin(
        "lab-admin",
        password,
    )

    auth = AuthService(database)

    grant = auth.authenticate(
        "lab-admin",
        password,
        "127.0.0.1",
    )

    assert grant.identity.id == user["id"]

    assert grant.identity.role == "ADMIN"

    identity = auth.resolve_session(
        grant.token
    )

    assert identity.id == user["id"]

    assert identity.role == "ADMIN"


def test_provisioning_audit(
    database,
    password,
):

    user = AdminService(
        database
    ).provision_initial_admin(
        "lab-admin",
        password,
    )

    records = AuditService(
        database
    ).list_records()

    assert records["total"] == 1

    record = records["items"][0]

    assert record["action"] == "USER_CREATED"

    assert record["outcome"] == "SUCCESS"

    assert record["user_id"] is None

    assert record["details"] == {
        "target_user_id": user["id"],
        "role": "ADMIN",
        "is_active": True,
    }

    assert password not in json.dumps(records)


@pytest.mark.parametrize(
    "username",
    [
        "lab-admin",
        "LAB-ADMIN",
        "another-admin",
    ],
)
def test_repeated_provisioning_denied(
    database,
    password,
    username,
):

    service = AdminService(database)

    service.provision_initial_admin(
        "lab-admin",
        password,
    )

    with pytest.raises(ProvisioningError):

        service.provision_initial_admin(
            username,
            password,
        )

    with database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM auth_users"
        ).fetchone()[0] == 1

        assert conn.execute(
            "SELECT COUNT(*) FROM security_audit_logs"
        ).fetchone()[0] == 1


@pytest.mark.parametrize(
    "role",
    ["ANALYST", "VIEWER"],
)
def test_existing_account_blocks_provisioning(
    database,
    password,
    role,
):

    AuthService(database).create_user(
        "existing-user",
        password,
        role,
    )

    with pytest.raises(ProvisioningError):

        AdminService(
            database
        ).provision_initial_admin(
            "lab-admin",
            password,
        )


@pytest.mark.parametrize(
    "username",
    [
        "",
        "ab",
        "../admin",
        "admin user",
        "a" * 65,
    ],
)
def test_invalid_username(
    database,
    password,
    username,
):

    with pytest.raises(ValueError):

        AdminService(
            database
        ).provision_initial_admin(
            username,
            password,
        )

    with database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM auth_users"
        ).fetchone()[0] == 0


@pytest.mark.parametrize(
    "password",
    [
        "",
        "short",
        " " * 12,
        "a" * 129,
    ],
)
def test_invalid_password(
    database,
    password,
):

    with pytest.raises(ValueError):

        AdminService(
            database
        ).provision_initial_admin(
            "lab-admin",
            password,
        )

    with database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM auth_users"
        ).fetchone()[0] == 0


def test_atomic_rollback_on_audit_failure(
    database,
    password,
):

    with database.transaction() as conn:

        conn.execute(
            """
            CREATE TRIGGER test_reject_audit_insert
            BEFORE INSERT ON security_audit_logs
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Synthetic audit failure'
                );
            END
            """
        )

    with pytest.raises(sqlite3.DatabaseError):

        AdminService(
            database
        ).provision_initial_admin(
            "lab-admin",
            password,
        )

    with database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM auth_users"
        ).fetchone()[0] == 0

        assert conn.execute(
            "SELECT COUNT(*) FROM security_audit_logs"
        ).fetchone()[0] == 0


def test_forensic_dataset_unchanged(
    database,
    password,
):

    AdminService(
        database
    ).provision_initial_admin(
        "lab-admin",
        password,
    )

    with database.read() as conn:

        for table in (
            "cases",
            "evidence",
            "custody_records",
            "timeline_events",
            "recovery_drills",
        ):

            assert conn.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0] == 0

        assert conn.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
