import secrets

from backend.app.core.auth_config import (
    SESSION_COOKIE_NAME,
)

TEST_USERNAME = "test-investigator"
TEST_ORIGIN = "http://127.0.0.1:5174"


def authenticate_test_client(
    client,
    role="ADMIN",
    username=TEST_USERNAME,
):

    password = secrets.token_urlsafe(32)

    service = client.app.state.auth_service

    service.create_user(
        username,
        password,
        role,
    )

    response = client.post(
        "/api/auth/login",
        json={
            "username": username,
            "password": password,
        },
        headers={
            "Origin": TEST_ORIGIN,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["user"]["username"] == username
    assert data["user"]["role"] == role

    assert client.cookies.get(
        SESSION_COOKIE_NAME
    )

    client.headers.update({
        "Origin": TEST_ORIGIN,
        "X-CSRF-Token": data["csrf_token"],
    })

    identity = client.get("/api/auth/me")

    assert identity.status_code == 200
    assert identity.json() == data["user"]

    return data["user"]
