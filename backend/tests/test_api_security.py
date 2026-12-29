from backend.tests.auth_helpers import authenticate_test_client

import asyncio

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.app.core import security

from backend.app.core.security import (
    RequestSizeLimitMiddleware,
)


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "security.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        authenticate_test_client(test_client)
        yield test_client


@pytest.mark.parametrize(
    "endpoint",
    [
        "/",
        "/api/health",
        "/api/dashboard",
        "/api/cases",
        "/nonexistent",
    ],
)
def test_security_headers(client, endpoint):

    response = client.get(endpoint)

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"

    assert response.headers[
        "x-frame-options"
    ] == "DENY"

    assert response.headers[
        "referrer-policy"
    ] == "no-referrer"

    assert response.headers[
        "cache-control"
    ] == "no-store"

    assert "camera=()" in response.headers[
        "permissions-policy"
    ]


def test_invalid_host_rejected(client):

    response = client.get(
        "/api/health",
        headers={"Host": "untrusted.example"},
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "host",
    [
        "localhost",
        "127.0.0.1",
        "localhost:8000",
        "testserver",
    ],
)
def test_allowed_hosts(client, host):

    response = client.get(
        "/api/health",
        headers={"Host": host},
    )

    assert response.status_code == 200


def test_allowed_browser_origin(client):

    response = client.get(
        "/api/health",
        headers={
            "Origin": "http://localhost:5174",
        },
    )

    assert response.headers.get(
        "access-control-allow-origin"
    ) == "http://localhost:5174"


def test_unapproved_browser_origin(client):

    response = client.get(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example",
        },
    )

    assert "access-control-allow-origin" not in (
        response.headers
    )


def test_malformed_json(client):

    response = client.post(
        "/api/cases",
        content=b"{invalid",
        headers={
            "Content-Type": "application/json",
        },
    )

    assert response.status_code == 422


def test_oversized_request(client):

    response = client.post(
        "/api/cases",
        content=b"small",
        headers={
            "Content-Length": str(
                security.MAX_REQUEST_BODY_BYTES + 1
            ),
        },
    )

    assert response.status_code == 413


@pytest.mark.parametrize(
    "value",
    ["invalid", "-1", "+12"],
)
def test_invalid_content_length(client, value):

    response = client.post(
        "/api/cases",
        content=b"small",
        headers={"Content-Length": value},
    )

    assert response.status_code == 400


def test_content_length_mismatch(client):

    response = client.post(
        "/api/cases",
        content=b"small",
        headers={"Content-Length": "1"},
    )

    assert response.status_code == 400


def test_normal_case_creation(client):

    response = client.post(
        "/api/cases",
        json={
            "title": "Security test case",
            "investigator": "Lab Investigator",
        },
    )

    assert response.status_code == 201


def test_normal_multipart_upload(client):

    case = client.post(
        "/api/cases",
        json={
            "title": "Upload test",
            "investigator": "Lab Investigator",
        },
    )

    assert case.status_code == 201

    case_id = case.json()["id"]

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "sample.txt",
                b"Synthetic evidence",
                "text/plain",
            ),
        },
        data={"actor": "Lab Investigator"},
    )

    assert response.status_code == 201


def test_streamed_body_limit():

    async def run():

        messages = iter([
            {
                "type": "http.request",
                "body": b"123456",
                "more_body": True,
            },
            {
                "type": "http.request",
                "body": b"789012",
                "more_body": False,
            },
        ])

        sent = []

        async def receive():
            return next(messages)

        async def send(message):
            sent.append(message)

        async def application(scope, receive, send):
            raise AssertionError(
                "Oversized body reached application"
            )

        middleware = RequestSizeLimitMiddleware(
            application,
            max_bytes=10,
        )

        await middleware(
            {
                "type": "http",
                "method": "POST",
                "headers": [],
            },
            receive,
            send,
        )

        assert sent[0]["status"] == 413

    asyncio.run(run())


def test_streamed_body_replay():

    async def run():

        messages = iter([
            {
                "type": "http.request",
                "body": b"123",
                "more_body": True,
            },
            {
                "type": "http.request",
                "body": b"456",
                "more_body": False,
            },
        ])

        received = []

        async def receive():
            return next(messages)

        async def send(message):
            pass

        async def application(scope, receive, send):

            while True:

                message = await receive()

                received.append(
                    message.get("body", b"")
                )

                if not message.get(
                    "more_body", False
                ):
                    break

        middleware = RequestSizeLimitMiddleware(
            application,
            max_bytes=6,
        )

        await middleware(
            {
                "type": "http",
                "method": "POST",
                "headers": [],
            },
            receive,
            send,
        )

        assert b"".join(received) == b"123456"

    asyncio.run(run())


def test_invalid_limit_configuration():

    with pytest.raises(ValueError):

        RequestSizeLimitMiddleware(
            None,
            max_bytes=0,
        )


def test_duplicate_content_length():

    async def run():

        sent = []

        async def receive():
            raise AssertionError(
                "Invalid headers should be rejected first"
            )

        async def send(message):
            sent.append(message)

        async def application(scope, receive, send):
            raise AssertionError(
                "Invalid request reached application"
            )

        middleware = RequestSizeLimitMiddleware(
            application
        )

        await middleware(
            {
                "type": "http",
                "method": "POST",
                "headers": [
                    (b"content-length", b"5"),
                    (b"content-length", b"6"),
                ],
            },
            receive,
            send,
        )

        assert sent[0]["status"] == 400

    asyncio.run(run())


def test_rejected_request_preserves_database(client):

    before = client.get("/api/dashboard").json()

    response = client.post(
        "/api/cases",
        content=b"invalid",
        headers={
            "Content-Length": str(
                security.MAX_REQUEST_BODY_BYTES + 1
            ),
        },
    )

    assert response.status_code == 413

    after = client.get("/api/dashboard").json()

    assert before == after
