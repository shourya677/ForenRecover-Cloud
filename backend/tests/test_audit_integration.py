import json
import secrets

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.tests.auth_helpers import (
    authenticate_test_client,
)


ENDPOINT = "/api/security/audit"

ORIGIN = "http://127.0.0.1:5174"


@pytest.fixture
def application(tmp_path):

    return create_app(
        database_path=tmp_path / "audit.db",
        evidence_vault=tmp_path / "vault",
    )


@pytest.fixture
def client(application):

    with TestClient(application) as test_client:

        yield test_client


def latest(
    application,
    action,
    outcome,
):

    records = application.state.audit_service.list_records(
        action=action,
        outcome=outcome,
        limit=1,
    )

    assert records["items"]

    return records["items"][0]


def test_anonymous_audit_denial(
    client,
    application,
):

    assert client.get(ENDPOINT).status_code == 401

    record = latest(
        application,
        "AUTHENTICATION_DENIED",
        "DENIED",
    )

    assert record["user_id"] is None

    assert record["details"]["reason"] == (
        "missing_session"
    )


@pytest.mark.parametrize(
    "role",
    ["VIEWER", "ANALYST"],
)
def test_non_admin_audit_denial(
    client,
    application,
    role,
):

    user = authenticate_test_client(
        client,
        role=role,
        username=f"audit-{role.lower()}",
    )

    assert client.get(ENDPOINT).status_code == 403

    record = latest(
        application,
        "PERMISSION_DENIED",
        "DENIED",
    )

    assert record["user_id"] == user["id"]

    assert record["details"]["role"] == role

    assert record["details"]["permission"] == (
        "audit:read"
    )


def test_admin_audit_access(
    client,
    application,
):

    user = authenticate_test_client(
        client,
        role="ADMIN",
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 1

    assert result["items"][0]["action"] == "LOGIN"

    record = latest(
        application,
        "AUDIT_LOGS_VIEWED",
        "SUCCESS",
    )

    assert record["user_id"] == user["id"]


def test_audit_filtering(client):

    authenticate_test_client(
        client,
        role="ADMIN",
    )

    response = client.get(
        ENDPOINT,
        params={
            "action": "LOGIN",
            "outcome": "SUCCESS",
            "limit": 1,
            "offset": 0,
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 1

    assert result["limit"] == 1

    assert result["offset"] == 0

    assert result["items"][0]["action"] == "LOGIN"


@pytest.mark.parametrize(
    "parameters",
    [
        {"limit": 0},
        {"limit": 201},
        {"offset": -1},
        {"offset": 1000000001},
        {"action": "UNKNOWN"},
        {"outcome": "UNKNOWN"},
    ],
)
def test_invalid_audit_filters(
    client,
    application,
    parameters,
):

    authenticate_test_client(
        client,
        role="ADMIN",
    )

    response = client.get(
        ENDPOINT,
        params=parameters,
    )

    assert response.status_code == 422

    records = application.state.audit_service.list_records(
        action="AUDIT_LOGS_VIEWED"
    )

    assert records["total"] == 0


def test_failed_login_audit(
    client,
    application,
):

    password = secrets.token_urlsafe(32)

    response = client.post(
        "/api/auth/login",
        headers={"Origin": ORIGIN},
        json={
            "username": "unknown-user",
            "password": password,
        },
    )

    assert response.status_code == 401

    record = latest(
        application,
        "LOGIN",
        "FAILURE",
    )

    assert record["user_id"] is None

    assert password not in json.dumps(record)


def test_logout_audit(
    client,
    application,
):

    user = authenticate_test_client(
        client,
        role="ADMIN",
    )

    assert client.post(
        "/api/auth/logout"
    ).status_code == 200

    record = latest(
        application,
        "LOGOUT",
        "SUCCESS",
    )

    assert record["user_id"] == user["id"]


def test_logout_all_audit(
    client,
    application,
):

    user = authenticate_test_client(
        client,
        role="ADMIN",
    )

    assert client.post(
        "/api/auth/logout-all"
    ).status_code == 200

    record = latest(
        application,
        "LOGOUT_ALL",
        "SUCCESS",
    )

    assert record["user_id"] == user["id"]

    assert record["details"]["sessions_revoked"] >= 1


@pytest.mark.parametrize(
    "header,value,reason",
    [
        (
            "X-CSRF-Token",
            "invalid-token",
            "invalid_csrf",
        ),
        (
            "Origin",
            "https://untrusted.example",
            "untrusted_origin",
        ),
    ],
)
def test_csrf_denial_audit(
    client,
    application,
    header,
    value,
    reason,
):

    user = authenticate_test_client(
        client,
        role="ANALYST",
    )

    client.headers[header] = value

    response = client.post(
        "/api/cases",
        json={
            "title": "Denied case",
            "investigator": "Synthetic Actor",
        },
    )

    assert response.status_code == 403

    record = latest(
        application,
        "CSRF_DENIED",
        "DENIED",
    )

    assert record["user_id"] == user["id"]

    assert record["details"]["reason"] == reason

    with application.state.database.read() as conn:

        assert conn.execute(
            "SELECT COUNT(*) FROM cases"
        ).fetchone()[0] == 0


def test_forensic_audit_workflow(
    client,
    application,
    tmp_path,
):

    user = authenticate_test_client(
        client,
        role="ANALYST",
    )

    response = client.post(
        "/api/cases",
        json={
            "title": "Synthetic audit case",
            "investigator": "Untrusted Actor",
        },
    )

    assert response.status_code == 201

    case_id = response.json()["id"]

    record = latest(
        application,
        "CASE_CREATED",
        "SUCCESS",
    )

    assert record["details"]["case_id"] == case_id

    response = client.patch(
        f"/api/cases/{case_id}/status",
        json={"status": "INVESTIGATING"},
    )

    assert response.status_code == 200

    record = latest(
        application,
        "CASE_STATUS_UPDATED",
        "SUCCESS",
    )

    assert record["details"]["status"] == (
        "INVESTIGATING"
    )

    content = json.dumps([{
        "timestamp": "2026-12-29T08:00:00+00:00",
        "event_type": "LOGIN",
        "source": "SYNTHETIC-HOST",
        "description": "Synthetic audit content",
        "severity": "INFO",
    }]).encode("utf-8")

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "events.json",
                content,
                "application/json",
            )
        },
        data={"actor": "Untrusted Actor"},
    )

    assert response.status_code == 201

    evidence_id = response.json()["id"]

    record = latest(
        application,
        "EVIDENCE_ACQUIRED",
        "SUCCESS",
    )

    assert record["details"]["evidence_id"] == (
        evidence_id
    )

    response = client.post(
        f"/api/evidence/{evidence_id}/verify",
        json={"actor": "Untrusted Actor"},
    )

    assert response.status_code == 200

    assert response.json()["valid"] is True

    record = latest(
        application,
        "EVIDENCE_VERIFIED",
        "SUCCESS",
    )

    assert record["details"]["valid"] is True

    response = client.post(
        f"/api/evidence/{evidence_id}/timeline",
        json={"actor": "Untrusted Actor"},
    )

    assert response.status_code == 200

    record = latest(
        application,
        "TIMELINE_EXTRACTED",
        "SUCCESS",
    )

    assert record["details"]["events_inserted"] == 1

    with application.state.database.read() as conn:

        row = conn.execute(
            """
            SELECT stored_name
            FROM evidence
            WHERE id = ?
            """,
            (evidence_id,),
        ).fetchone()

    vault = (tmp_path / "vault").resolve()

    disposable = (
        vault / row["stored_name"]
    ).resolve()

    assert disposable.parent == vault

    assert disposable.read_bytes() == content

    disposable.write_bytes(
        b"Synthetic tamper test"
    )

    response = client.post(
        f"/api/evidence/{evidence_id}/verify",
        json={"actor": "Untrusted Actor"},
    )

    assert response.status_code == 200

    assert response.json()["valid"] is False

    record = latest(
        application,
        "EVIDENCE_VERIFIED",
        "FAILURE",
    )

    assert record["details"]["status"] == "TAMPERED"

    response = client.patch(
        f"/api/cases/{case_id}/status",
        json={"status": "OPEN"},
    )

    assert response.status_code == 409

    latest(
        application,
        "CASE_STATUS_UPDATED",
        "FAILURE",
    )

    response = client.get(
        f"/api/evidence/{evidence_id}/custody/verify"
    )

    assert response.status_code == 200

    assert response.json()["valid"] is True

    records = application.state.audit_service.list_records()

    assert records["total"] == 8

    assert all(
        record["user_id"] == user["id"]
        for record in records["items"]
    )

    serialized = json.dumps(records)

    assert "Untrusted Actor" not in serialized

    assert "Synthetic audit content" not in serialized

    assert "Synthetic tamper test" not in serialized


def test_audit_persistence_failure(
    client,
    application,
    monkeypatch,
    caplog,
):

    user = authenticate_test_client(
        client,
        role="ANALYST",
    )

    def fail(*args, **kwargs):

        raise RuntimeError(
            "synthetic-sensitive-error"
        )

    monkeypatch.setattr(
        application.state.audit_service,
        "record",
        fail,
    )

    response = client.post(
        "/api/cases",
        json={
            "title": "Synthetic failure test",
            "investigator": "Synthetic Actor",
        },
    )

    assert response.status_code == 201

    assert response.json()["investigator"] == (
        user["username"]
    )

    assert "Security audit persistence failed" in (
        caplog.text
    )

    assert "synthetic-sensitive-error" not in (
        caplog.text
    )

    assert "synthetic-sensitive-error" not in (
        response.text
    )
