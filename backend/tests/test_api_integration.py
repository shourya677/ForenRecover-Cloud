from backend.tests.auth_helpers import authenticate_test_client

import hashlib
import json

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "integration.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(
        app,
        raise_server_exceptions=False,
    ) as test_client:

        authenticate_test_client(test_client)
        yield test_client


def create_case(client, title="Integration investigation"):

    response = client.post(
        "/api/cases",
        json={
            "title": title,
            "investigator": "Integration Investigator",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def upload_evidence(client, case_id, content):

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "events.json",
                content,
                "application/json",
            ),
        },
        data={
            "actor": "Integration Investigator",
            "source": "Synthetic laboratory",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_complete_investigation_workflow(client):

    case_id = create_case(client)

    response = client.patch(
        f"/api/cases/{case_id}/status",
        json={"status": "INVESTIGATING"},
    )

    assert response.status_code == 200

    events = [
        {
            "timestamp": "2026-12-29T08:00:00+00:00",
            "event_type": "LOGIN",
            "source": "LAB-HOST-01",
            "description": "Synthetic login",
            "severity": "INFO",
        },
        {
            "timestamp": "2026-12-29T08:01:00+00:00",
            "event_type": "FILE_ACCESS",
            "source": "LAB-HOST-01",
            "description": "Synthetic file access",
            "severity": "HIGH",
        },
    ]

    content = json.dumps(events).encode("utf-8")

    evidence = upload_evidence(
        client,
        case_id,
        content,
    )

    evidence_id = evidence["id"]

    assert evidence["sha256"] == hashlib.sha256(
        content
    ).hexdigest()

    response = client.post(
        f"/api/evidence/{evidence_id}/verify",
        json={"actor": "Integration Investigator"},
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True

    response = client.post(
        f"/api/evidence/{evidence_id}/timeline",
        json={"actor": "Integration Investigator"},
    )

    assert response.status_code == 200
    assert response.json()["inserted"] == 2

    response = client.get(
        f"/api/cases/{case_id}/timeline"
    )

    assert response.status_code == 200

    response = client.get(
        f"/api/cases/{case_id}/correlations"
        "?window_seconds=300"
    )

    assert response.status_code == 200

    response = client.get(
        f"/api/evidence/{evidence_id}/custody/verify"
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True

    dashboard = client.get("/api/dashboard").json()

    assert dashboard["counts"]["cases"] == 1
    assert dashboard["counts"]["evidence"] == 1
    assert dashboard["counts"]["timeline_events"] == 2

    assert dashboard["timeline_severity"]["INFO"] == 1
    assert dashboard["timeline_severity"]["HIGH"] == 1

    response = client.patch(
        f"/api/cases/{case_id}/status",
        json={"status": "CLOSED"},
    )

    assert response.status_code == 200

    dashboard = client.get("/api/dashboard").json()

    assert dashboard["case_status"]["CLOSED"] == 1


def test_cross_case_evidence_isolation(client):

    first = create_case(client, "First investigation")
    second = create_case(client, "Second investigation")

    evidence = upload_evidence(
        client,
        first,
        b'{"synthetic": true}',
    )

    response = client.get(
        f"/api/cases/{first}/evidence"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == evidence["id"]

    response = client.get(
        f"/api/cases/{second}/evidence"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_rejected_upload_preserves_state(client):

    case_id = create_case(client)

    before = client.get("/api/dashboard").json()

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "../outside.txt",
                b"Synthetic evidence",
                "text/plain",
            ),
        },
        data={"actor": "Integration Investigator"},
    )

    assert response.status_code == 422

    after = client.get("/api/dashboard").json()

    assert before == after


def test_security_controls_work_together(client):

    response = client.get(
        "/api/dashboard",
        headers={
            "Host": "localhost",
            "Origin": "http://localhost:5174",
        },
    )

    assert response.status_code == 200

    assert response.headers[
        "access-control-allow-origin"
    ] == "http://localhost:5174"

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"

    assert response.headers[
        "cache-control"
    ] == "no-store"

    response = client.get(
        "/api/dashboard",
        headers={"Host": "untrusted.example"},
    )

    assert response.status_code == 400

    assert response.headers[
        "x-content-type-options"
    ] == "nosniff"


def test_internal_error_is_sanitized(
    client,
    monkeypatch,
):

    database = client.app.state.database

    def fail():
        raise RuntimeError(
            "PRIVATE-INTERNAL-ERROR-TEST"
        )

    monkeypatch.setattr(
        database,
        "read",
        fail,
    )

    response = client.get("/api/dashboard")

    assert response.status_code == 500

    assert response.json() == {
        "detail": "Internal server error"
    }

    assert (
        "PRIVATE-INTERNAL-ERROR-TEST"
        not in response.text
    )


def test_complete_openapi_contract(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    expected = {
        "/": {"get"},
        "/api/health": {"get"},
        "/api/dashboard": {"get"},
        "/api/cases": {"get", "post"},
        "/api/cases/{case_id}": {"get"},
        "/api/cases/{case_id}/status": {"patch"},
        "/api/cases/{case_id}/evidence": {
            "get", "post"
        },
        "/api/evidence/{evidence_id}": {"get"},
        "/api/evidence/{evidence_id}/verify": {"post"},
        "/api/evidence/{evidence_id}/custody": {"get"},
        "/api/evidence/{evidence_id}/custody/verify": {
            "get"
        },
        "/api/evidence/{evidence_id}/timeline": {"post"},
        "/api/cases/{case_id}/timeline": {"get"},
        "/api/cases/{case_id}/correlations": {"get"},
        "/api/recovery/drills": {"get"},
        "/api/recovery/drills/{drill_id}": {"get"},
        "/api/recovery/statistics": {"get"},
        "/api/reports/acceptance": {"get"},
    }

    for path, methods in expected.items():

        assert path in paths, path

        assert methods.issubset(
            paths[path].keys()
        ), path

    response = client.get("/docs")

    assert response.status_code == 200
    assert "Swagger UI" in response.text
