import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.app.core.auth_config import (
    SESSION_COOKIE_NAME,
    MAX_USERNAME_FAILURES,
)

from backend.app.core.auth_crypto import (
    token_fingerprint,
)

from backend.app.api.auth import CSRF_COOKIE_NAME


ORIGIN = "http://127.0.0.1:5174"
PASSWORD = "temporary-api-test-password"
USERNAME = "test-admin"


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "auth-api.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:

        app.state.auth_service.create_user(
            USERNAME,
            PASSWORD,
            "ADMIN",
        )

        yield test_client


def login(
    client,
    username=USERNAME,
    password=PASSWORD,
    origin=ORIGIN,
):

    return client.post(
        "/api/auth/login",
        json={
            "username": username,
            "password": password,
        },
        headers={"Origin": origin},
    )


@pytest.fixture
def authenticated(client):

    response = login(client)

    assert response.status_code == 200

    return client, response.json()


def write_headers(data):

    return {
        "Origin": ORIGIN,
        "X-CSRF-Token": data["csrf_token"],
    }


def test_successful_login(client):

    response = login(client)

    assert response.status_code == 200

    data = response.json()

    assert data["user"]["username"] == USERNAME
    assert data["user"]["role"] == "ADMIN"
    assert len(data["csrf_token"]) == 43


def test_login_response_has_no_session_token(client):

    response = login(client)

    token = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    assert token
    assert token not in response.text
    assert PASSWORD not in response.text

    assert set(response.json()) == {
        "user",
        "csrf_token",
        "expires_at",
    }


def test_session_cookie_security(client):

    response = login(client)

    cookies = response.headers.get_list(
        "set-cookie"
    )

    session = next(
        cookie for cookie in cookies
        if cookie.startswith(
            SESSION_COOKIE_NAME + "="
        )
    ).lower()

    assert "httponly" in session
    assert "samesite=strict" in session
    assert "path=/api" in session
    assert "max-age=28800" in session
    assert "domain=" not in session


def test_csrf_cookie_security(client):

    response = login(client)

    cookies = response.headers.get_list(
        "set-cookie"
    )

    csrf = next(
        cookie for cookie in cookies
        if cookie.startswith(
            CSRF_COOKIE_NAME + "="
        )
    ).lower()

    assert "httponly" not in csrf
    assert "samesite=strict" in csrf
    assert "path=/" in csrf

    assert client.cookies.get(
        CSRF_COOKIE_NAME
    ) == response.json()["csrf_token"]


def test_invalid_credentials(client):

    response = login(
        client,
        password="wrong-password",
    )

    assert response.status_code == 401

    assert response.json()["detail"] == (
        "Invalid username or password"
    )


def test_unknown_user(client):

    response = login(
        client,
        username="unknown-user",
    )

    assert response.status_code == 401

    assert response.json()["detail"] == (
        "Invalid username or password"
    )


def test_login_without_origin(client):

    response = client.post(
        "/api/auth/login",
        json={
            "username": USERNAME,
            "password": PASSWORD,
        },
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "origin",
    [
        "https://untrusted.example",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "null",
    ],
)
def test_untrusted_login_origin(client, origin):

    response = login(
        client,
        origin=origin,
    )

    assert response.status_code == 403


def test_validation_error_redaction(client):

    secret = "sensitive-test-value-" * 20

    response = login(
        client,
        password=secret,
    )

    assert response.status_code == 422
    assert secret not in response.text

    assert response.json() == {
        "detail": "Invalid authentication request"
    }


def test_login_extra_fields_rejected(client):

    response = client.post(
        "/api/auth/login",
        json={
            "username": USERNAME,
            "password": PASSWORD,
            "role": "ADMIN",
        },
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 422
    assert PASSWORD not in response.text


def test_me_requires_authentication(client):

    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_authenticated_identity(authenticated):

    client, data = authenticated

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == data["user"]


def test_logout_requires_csrf(authenticated):

    client, data = authenticated

    response = client.post(
        "/api/auth/logout",
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403

    assert client.get(
        "/api/auth/me"
    ).status_code == 200


def test_logout_rejects_wrong_csrf(authenticated):

    client, data = authenticated

    response = client.post(
        "/api/auth/logout",
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": "invalid",
        },
    )

    assert response.status_code == 403


def test_logout_rejects_untrusted_origin(authenticated):

    client, data = authenticated

    response = client.post(
        "/api/auth/logout",
        headers={
            "Origin": "https://untrusted.example",
            "X-CSRF-Token": data["csrf_token"],
        },
    )

    assert response.status_code == 403


def test_logout_revokes_session(authenticated):

    client, data = authenticated

    token = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    response = client.post(
        "/api/auth/logout",
        headers=write_headers(data),
    )

    assert response.status_code == 200

    assert client.get(
        "/api/auth/me"
    ).status_code == 401

    with client.app.state.database.read() as conn:

        row = conn.execute(
            """
            SELECT revoked_at
            FROM auth_sessions
            WHERE token_hash = ?
            """,
            (token_fingerprint(token),),
        ).fetchone()

    assert row["revoked_at"] is not None


def test_logout_clears_cookies(authenticated):

    client, data = authenticated

    response = client.post(
        "/api/auth/logout",
        headers=write_headers(data),
    )

    assert response.status_code == 200

    assert client.cookies.get(
        SESSION_COOKIE_NAME
    ) is None

    assert client.cookies.get(
        CSRF_COOKIE_NAME
    ) is None


def test_logout_all_sessions(authenticated):

    client, data = authenticated

    second = client.app.state.auth_service.authenticate(
        USERNAME,
        PASSWORD,
        "127.0.0.2",
    )

    response = client.post(
        "/api/auth/logout-all",
        headers=write_headers(data),
    )

    assert response.status_code == 200

    assert response.json()["sessions_revoked"] == 2

    from backend.app.services.auth_service import (
        AuthenticationError,
    )

    with pytest.raises(AuthenticationError):

        client.app.state.auth_service.resolve_session(
            second.token
        )


def test_login_rotates_existing_session(authenticated):

    client, data = authenticated

    previous = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    response = login(client)

    assert response.status_code == 200

    current = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    assert current != previous

    from backend.app.services.auth_service import (
        AuthenticationError,
    )

    with pytest.raises(AuthenticationError):

        client.app.state.auth_service.resolve_session(
            previous
        )


def test_login_rate_limit(client):

    for _ in range(MAX_USERNAME_FAILURES):

        response = login(
            client,
            password="wrong-password",
        )

        assert response.status_code == 401

    response = login(client)

    assert response.status_code == 429
    assert response.headers["retry-after"] == "900"


def test_trusted_cors_preflight(client):

    response = client.options(
        "/api/auth/logout",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers":
                "content-type,x-csrf-token",
        },
    )

    assert response.status_code == 200

    assert response.headers[
        "access-control-allow-origin"
    ] == ORIGIN

    assert response.headers[
        "access-control-allow-credentials"
    ] == "true"


def test_mini_soc_cors_rejected(client):

    response = client.options(
        "/api/auth/login",
        headers={
            "Origin": "http://127.0.0.1:5173",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 400

    assert "access-control-allow-origin" not in (
        response.headers
    )


def test_authentication_cache_control(client):

    response = login(client)

    assert response.headers[
        "cache-control"
    ] == "no-store"


def test_revoked_cookie_rejected(authenticated):

    client, data = authenticated

    token = client.cookies.get(
        SESSION_COOKIE_NAME
    )

    client.app.state.auth_service.revoke_session(
        token
    )

    assert client.get(
        "/api/auth/me"
    ).status_code == 401


def test_authentication_openapi_routes(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert {
        "/api/auth/login",
        "/api/auth/me",
        "/api/auth/logout",
        "/api/auth/logout-all",
    }.issubset(paths)
