import json
import secrets
import sqlite3

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from backend.app.core.database import Database

from backend.app.services.admin_service import (
    AdminService,
)

from backend.app.services.auth_service import (
    AuthService,
    AuthenticationError,
)

from backend.app.services.audit_service import (
    AuditService,
)

from backend.app.services.user_management_service import (
    UserManagementService,
    UserConflictError,
    UserPermissionError,
    UserNotFoundError,
)


@pytest.fixture
def environment(tmp_path):

    database = Database(
        tmp_path / "management.db"
    )

    database.initialize()

    password = secrets.token_urlsafe(32)

    admin = AdminService(
        database
    ).provision_initial_admin(
        "primary-admin",
        password,
    )

    service = UserManagementService(database)

    return database, service, admin, password


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_create_user(environment, role):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "new-user",
        password,
        role,
    )

    assert user["role"] == role

    assert user["is_active"] is True

    assert "password_hash" not in user

    assert password not in json.dumps(user)


def test_duplicate_username(environment):

    database, service, admin, password = environment

    service.create_user(
        admin["id"],
        "new-user",
        password,
        "VIEWER",
    )

    with pytest.raises(UserConflictError):

        service.create_user(
            admin["id"],
            "NEW-USER",
            password,
            "ADMIN",
        )


@pytest.mark.parametrize(
    "role",
    ["ANALYST", "VIEWER"],
)
def test_non_admin_operations_denied(
    environment,
    role,
):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "restricted-user",
        password,
        role,
    )

    actor = user["id"]

    operations = [
        lambda: service.list_users(actor),

        lambda: service.create_user(
            actor,
            "illegal-admin",
            password,
            "ADMIN",
        ),

        lambda: service.update_role(
            actor,
            actor,
            "ADMIN",
        ),

        lambda: service.update_status(
            actor,
            admin["id"],
            False,
        ),
    ]

    for operation in operations:

        with pytest.raises(UserPermissionError):

            operation()


def test_disabled_admin_denied(environment):

    database, service, admin, password = environment

    secondary = service.create_user(
        admin["id"],
        "secondary-admin",
        password,
        "ADMIN",
    )

    service.update_status(
        admin["id"],
        secondary["id"],
        False,
    )

    with pytest.raises(UserPermissionError):

        service.list_users(
            secondary["id"]
        )


def test_unknown_actor_denied(environment):

    database, service, admin, password = environment

    with pytest.raises(UserPermissionError):

        service.list_users(
            "USR-" + "0" * 32
        )


def test_role_change_revokes_sessions(environment):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "ANALYST",
    )

    auth = AuthService(database)

    sessions = [
        auth.authenticate(
            "target-user",
            password,
            "127.0.0.1",
        )
        for _ in range(2)
    ]

    result = service.update_role(
        admin["id"],
        user["id"],
        "VIEWER",
    )

    assert result["changed"] is True

    assert result["sessions_revoked"] == 2

    for grant in sessions:

        with pytest.raises(AuthenticationError):

            auth.resolve_session(
                grant.token
            )


def test_deactivation_revokes_sessions(environment):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "ANALYST",
    )

    auth = AuthService(database)

    grant = auth.authenticate(
        "target-user",
        password,
        "127.0.0.1",
    )

    result = service.update_status(
        admin["id"],
        user["id"],
        False,
    )

    assert result["sessions_revoked"] == 1

    assert result["user"]["is_active"] is False

    with pytest.raises(AuthenticationError):

        auth.resolve_session(grant.token)

    with pytest.raises(AuthenticationError):

        auth.authenticate(
            "target-user",
            password,
            "127.0.0.1",
        )


def test_reactivation(environment):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "VIEWER",
    )

    service.update_status(
        admin["id"],
        user["id"],
        False,
    )

    result = service.update_status(
        admin["id"],
        user["id"],
        True,
    )

    assert result["user"]["is_active"] is True

    grant = AuthService(database).authenticate(
        "target-user",
        password,
        "127.0.0.1",
    )

    assert grant.identity.role == "VIEWER"


def test_self_demotion_denied(environment):

    database, service, admin, password = environment

    with pytest.raises(UserConflictError):

        service.update_role(
            admin["id"],
            admin["id"],
            "VIEWER",
        )


def test_self_deactivation_denied(environment):

    database, service, admin, password = environment

    with pytest.raises(UserConflictError):

        service.update_status(
            admin["id"],
            admin["id"],
            False,
        )


@pytest.mark.parametrize(
    "operation",
    ["role", "status"],
)
def test_noop_preserves_session(
    environment,
    operation,
):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "VIEWER",
    )

    auth = AuthService(database)

    grant = auth.authenticate(
        "target-user",
        password,
        "127.0.0.1",
    )

    if operation == "role":

        result = service.update_role(
            admin["id"],
            user["id"],
            "VIEWER",
        )

    else:

        result = service.update_status(
            admin["id"],
            user["id"],
            True,
        )

    assert result["changed"] is False

    assert result["sessions_revoked"] == 0

    assert auth.resolve_session(
        grant.token
    ).id == user["id"]


def test_invalid_role(environment):

    database, service, admin, password = environment

    with pytest.raises(ValueError):

        service.create_user(
            admin["id"],
            "target-user",
            password,
            "SUPERADMIN",
        )


def test_invalid_status(environment):

    database, service, admin, password = environment

    with pytest.raises(ValueError):

        service.update_status(
            admin["id"],
            admin["id"],
            "false",
        )


def test_unknown_target(environment):

    database, service, admin, password = environment

    with pytest.raises(UserNotFoundError):

        service.update_role(
            admin["id"],
            "USR-" + "0" * 32,
            "VIEWER",
        )


@pytest.mark.parametrize(
    "operation",
    ["create", "role", "status"],
)
def test_audit_failure_rolls_back(
    environment,
    operation,
):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "ANALYST",
    )

    auth = AuthService(database)

    grant = auth.authenticate(
        "target-user",
        password,
        "127.0.0.1",
    )

    with database.transaction() as conn:

        conn.execute(
            """
            CREATE TRIGGER reject_test_audit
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

        if operation == "create":

            service.create_user(
                admin["id"],
                "rollback-user",
                password,
                "VIEWER",
            )

        elif operation == "role":

            service.update_role(
                admin["id"],
                user["id"],
                "VIEWER",
            )

        else:

            service.update_status(
                admin["id"],
                user["id"],
                False,
            )

    users = service.list_users(
        admin["id"]
    )

    assert len(users) == 2

    target = next(
        item
        for item in users
        if item["id"] == user["id"]
    )

    assert target["role"] == "ANALYST"

    assert target["is_active"] is True

    assert auth.resolve_session(
        grant.token
    ).id == user["id"]

    assert AuditService(
        database
    ).list_records()["total"] == 2


def test_concurrent_admin_deactivation(environment):

    database, service, admin, password = environment

    secondary = service.create_user(
        admin["id"],
        "secondary-admin",
        password,
        "ADMIN",
    )

    barrier = Barrier(2)

    def deactivate(actor, target):

        barrier.wait(timeout=10)

        try:

            service.update_status(
                actor,
                target,
                False,
            )

            return "SUCCESS"

        except (
            UserPermissionError,
            UserConflictError,
        ):

            return "DENIED"

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        first = executor.submit(
            deactivate,
            admin["id"],
            secondary["id"],
        )

        second = executor.submit(
            deactivate,
            secondary["id"],
            admin["id"],
        )

        results = [
            first.result(timeout=30),
            second.result(timeout=30),
        ]

    assert sorted(results) == [
        "DENIED",
        "SUCCESS",
    ]

    with database.read() as conn:

        count = conn.execute(
            """
            SELECT COUNT(*)
            FROM auth_users
            WHERE role = 'ADMIN'
              AND is_active = 1
            """
        ).fetchone()[0]

        assert count == 1


def test_concurrent_duplicate_creation(environment):

    database, service, admin, password = environment

    barrier = Barrier(2)

    def create():

        barrier.wait(timeout=10)

        try:

            service.create_user(
                admin["id"],
                "concurrent-user",
                password,
                "VIEWER",
            )

            return "SUCCESS"

        except UserConflictError:

            return "CONFLICT"

    with ThreadPoolExecutor(
        max_workers=2
    ) as executor:

        first = executor.submit(create)

        second = executor.submit(create)

        results = [
            first.result(timeout=30),
            second.result(timeout=30),
        ]

    assert sorted(results) == [
        "CONFLICT",
        "SUCCESS",
    ]

    assert len(
        service.list_users(admin["id"])
    ) == 2


def test_audit_metadata(environment):

    database, service, admin, password = environment

    user = service.create_user(
        admin["id"],
        "target-user",
        password,
        "ANALYST",
    )

    service.update_role(
        admin["id"],
        user["id"],
        "VIEWER",
    )

    service.update_status(
        admin["id"],
        user["id"],
        False,
    )

    records = AuditService(
        database
    ).list_records()

    assert records["total"] == 4

    assert password not in json.dumps(records)

    for record in records["items"]:

        assert record["outcome"] == "SUCCESS"

        if record["user_id"] is not None:

            assert record["user_id"] == admin["id"]
