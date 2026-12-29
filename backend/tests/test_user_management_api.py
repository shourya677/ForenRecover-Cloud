import secrets

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.app.services.admin_service import (
    AdminService,
)

from backend.app.services.user_management_service import (
    UserManagementService,
)


ORIGIN = "http://127.0.0.1:5174"


def login(client, username, password):

    response = client.post(
        "/api/auth/login",
        json={
            "username": username,
            "password": password,
        },
        headers={
            "Origin": ORIGIN,
        },
    )

    assert response.status_code == 200

    result = response.json()

    client.headers.update({
        "Origin": ORIGIN,
        "X-CSRF-Token": result["csrf_token"],
    })

    return result["user"]


@pytest.fixture
def environment(tmp_path):

    application = create_app(
        database_path=tmp_path / "api.db",
        evidence_vault=tmp_path / "vault",
    )

    password = secrets.token_urlsafe(32)

    with TestClient(
        application,
        raise_server_exceptions=False,
    ) as client:

        database = application.state.database

        admin = AdminService(
            database
        ).provision_initial_admin(
            "primary-admin",
            password,
        )

        assert not application.dependency_overrides

        yield application, client, admin, password


@pytest.mark.parametrize(
    "method,operation",
    [
        ("GET", "list"),
        ("POST", "create"),
        ("PATCH", "role"),
        ("PATCH", "status"),
    ],
)
def test_anonymous_denied(
    environment,
    method,
    operation,
):

    application, client, admin, password = environment

    if operation == "list":

        response = client.get("/api/users")

    elif operation == "create":

        response = client.post(
            "/api/users",
            json={
                "username": "new-user",
                "password": password,
                "role": "ADMIN",
            },
        )

    else:

        payload = (
            {"role": "VIEWER"}
            if operation == "role"
            else {"is_active": False}
        )

        response = client.request(
            method,
            f'/api/users/{admin["id"]}/{operation}',
            json=payload,
        )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "role",
    ["ANALYST", "VIEWER"],
)
def test_non_admin_denied(environment, role):

    application, client, admin, password = environment

    UserManagementService(
        application.state.database
    ).create_user(
        admin["id"],
        "restricted-user",
        password,
        role,
    )

    login(
        client,
        "restricted-user",
        password,
    )

    responses = [
        client.get("/api/users"),

        client.post(
            "/api/users",
            json={
                "username": "illegal-admin",
                "password": password,
                "role": "ADMIN",
            },
        ),

        client.patch(
            f'/api/users/{admin["id"]}/role',
            json={"role": "VIEWER"},
        ),

        client.patch(
            f'/api/users/{admin["id"]}/status',
            json={"is_active": False},
        ),
    ]

    assert all(
        response.status_code == 403
        for response in responses
    )


def test_admin_list(environment):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.get("/api/users")

    assert response.status_code == 200

    users = response.json()

    assert len(users) == 1

    assert users[0]["id"] == admin["id"]

    assert "password_hash" not in users[0]


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_admin_create(environment, role):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.post(
        "/api/users",
        json={
            "username": "new-user",
            "password": password,
            "role": role,
        },
    )

    assert response.status_code == 201

    assert response.json()["role"] == role

    assert password not in response.text

    assert "password_hash" not in response.json()


@pytest.mark.parametrize(
    "condition",
    ["missing", "invalid", "origin"],
)
def test_csrf_protection(environment, condition):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    if condition == "missing":

        del client.headers["X-CSRF-Token"]

    elif condition == "invalid":

        client.headers["X-CSRF-Token"] = "invalid"

    else:

        client.headers["Origin"] = (
            "https://untrusted.example"
        )

    response = client.post(
        "/api/users",
        json={
            "username": "new-user",
            "password": password,
            "role": "VIEWER",
        },
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "condition",
    [
        "invalid_role",
        "invalid_username",
        "short_password",
        "invalid_password_type",
        "extra_field",
    ],
)
def test_validation_no_secret_leak(
    environment,
    condition,
):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    marker = secrets.token_urlsafe(48)

    payload = {
        "username": "new-user",
        "password": marker,
        "role": "VIEWER",
    }

    if condition == "invalid_role":

        payload["role"] = "SUPERADMIN"

    elif condition == "invalid_username":

        payload["username"] = "../invalid"

    elif condition == "short_password":

        payload["password"] = marker[:8]

    elif condition == "invalid_password_type":

        payload["password"] = {
            "secret": marker,
        }

    else:

        payload["unexpected"] = marker

    response = client.post(
        "/api/users",
        json=payload,
    )

    assert response.status_code == 422

    assert marker not in response.text

    assert marker[:8] not in response.text


def test_duplicate_conflict(environment):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.post(
        "/api/users",
        json={
            "username": "PRIMARY-ADMIN",
            "password": password,
            "role": "VIEWER",
        },
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "operation,payload",
    [
        ("role", {"role": "VIEWER"}),
        ("status", {"is_active": False}),
    ],
)
def test_self_management_denied(
    environment,
    operation,
    payload,
):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.patch(
        f'/api/users/{admin["id"]}/{operation}',
        json=payload,
    )

    assert response.status_code == 409


def test_unknown_user(environment):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.patch(
        "/api/users/USR-" + "0" * 32 + "/role",
        json={"role": "VIEWER"},
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "operation",
    ["role", "status"],
)
def test_mutation_revokes_session(
    environment,
    operation,
):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    target = UserManagementService(
        application.state.database
    ).create_user(
        admin["id"],
        "target-user",
        password,
        "ANALYST",
    )

    target_client = TestClient(application)

    try:

        login(
            target_client,
            "target-user",
            password,
        )

        payload = (
            {"role": "VIEWER"}
            if operation == "role"
            else {"is_active": False}
        )

        response = client.patch(
            f'/api/users/{target["id"]}/{operation}',
            json=payload,
        )

        assert response.status_code == 200

        assert response.json()["sessions_revoked"] == 1

        assert target_client.get(
            "/api/auth/me"
        ).status_code == 401

    finally:

        target_client.close()


def test_strict_status_validation(environment):

    application, client, admin, password = environment

    login(client, "primary-admin", password)

    response = client.patch(
        f'/api/users/{admin["id"]}/status',
        json={"is_active": "false"},
    )

    assert response.status_code == 422


def test_openapi_operations(environment):

    application, client, admin, password = environment

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "get" in paths["/api/users"]

    assert "post" in paths["/api/users"]

    assert "patch" in paths[
        "/api/users/{user_id}/role"
    ]

    assert "patch" in paths[
        "/api/users/{user_id}/status"
    ]
