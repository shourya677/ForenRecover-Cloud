from backend.tests.auth_helpers import authenticate_test_client

import json

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.app.api import recovery


@pytest.fixture
def client(tmp_path, monkeypatch):

    reports = tmp_path / "reports"
    reports.mkdir()

    monkeypatch.setattr(
        recovery,
        "REPORTS_DIRECTORY",
        reports,
    )

    app = create_app(
        database_path=tmp_path / "reporting.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        authenticate_test_client(test_client)
        yield test_client


def create_case(client):

    response = client.post(
        "/api/cases",
        json={
            "title": "Synthetic recovery case",
            "investigator": "Lab Investigator",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def insert_drill(
    client,
    drill_id="TEST-DRILL-001",
    expected=10,
    verified=10,
    status="VERIFIED",
):

    case_id = create_case(client)

    details = {
        "synthetic_only": True,
        "repository_integrity": True,
        "network_isolated": True,
        "restore_and_verify_seconds": 0.8,
        "guest_recovery_seconds": 1.7,
        "rto_clock_uncertainty": True,
        "guest_report_imported": False,
        "guest_report_hash_verified_on_host": False,
        "measurement_source": "Synthetic test fixture",
        "internal_password": "TEST-SECRET-NOT-EXPOSED",
    }

    database = client.app.state.database

    with database.transaction() as connection:

        connection.execute(
            """
            INSERT INTO recovery_drills (
                id,
                case_id,
                snapshot_id,
                started_at,
                completed_at,
                rpo_seconds,
                rto_seconds,
                files_expected,
                files_verified,
                status,
                details
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                drill_id,
                case_id,
                "a" * 64,
                "2026-12-29T08:00:00+00:00",
                "2026-12-29T08:02:00+00:00",
                2.5,
                120.0,
                expected,
                verified,
                status,
                json.dumps(details),
            ),
        )

    return drill_id


def test_empty_recovery_drills(client):

    response = client.get("/api/recovery/drills")

    assert response.status_code == 200
    assert response.json() == []


def test_empty_recovery_statistics(client):

    result = client.get(
        "/api/recovery/statistics"
    ).json()

    assert result["total_drills"] == 0
    assert result["files_expected"] == 0
    assert result["files_verified"] == 0
    assert result["success_rate"] is None
    assert result["average_rpo_seconds"] is None


def test_recovery_drill_listing(client):

    drill_id = insert_drill(client)

    response = client.get("/api/recovery/drills")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == drill_id


def test_recovery_drill_details(client):

    drill_id = insert_drill(client)

    response = client.get(
        f"/api/recovery/drills/{drill_id}"
    )

    assert response.status_code == 200

    result = response.json()

    assert result["files_expected"] == 10
    assert result["files_verified"] == 10
    assert result["success_rate"] == 100
    assert result["status"] == "VERIFIED"


def test_recovery_drill_missing(client):

    response = client.get(
        "/api/recovery/drills/nonexistent"
    )

    assert response.status_code == 404


def test_recovery_sql_injection_identifier(client):

    insert_drill(client)

    response = client.get(
        "/api/recovery/drills/' OR 1=1 --"
    )

    assert response.status_code == 404


def test_internal_details_not_exposed(client):

    drill_id = insert_drill(client)

    response = client.get(
        f"/api/recovery/drills/{drill_id}"
    )

    assert response.status_code == 200
    assert "internal_password" not in response.text
    assert "TEST-SECRET-NOT-EXPOSED" not in response.text


def test_recovery_statistics(client):

    insert_drill(client, "TEST-DRILL-001", 40, 40)
    insert_drill(client, "TEST-DRILL-002", 30, 30)
    insert_drill(client, "TEST-DRILL-003", 30, 30)

    result = client.get(
        "/api/recovery/statistics"
    ).json()

    assert result["total_drills"] == 3
    assert result["successful_drills"] == 3
    assert result["files_expected"] == 100
    assert result["files_verified"] == 100
    assert result["success_rate"] == 100


def test_partial_recovery_statistics(client):

    insert_drill(
        client,
        expected=10,
        verified=8,
        status="FAILED",
    )

    result = client.get(
        "/api/recovery/statistics"
    ).json()

    assert result["success_rate"] == 80
    assert result["successful_drills"] == 0
    assert result["unsuccessful_drills"] == 1


def test_recovery_metrics(client):

    insert_drill(client)

    result = client.get(
        "/api/recovery/statistics"
    ).json()

    assert result["average_rpo_seconds"] == 2.5
    assert result["average_nominal_rto_seconds"] == 120
    assert result["average_restore_and_verify_seconds"] == 0.8
    assert result["average_guest_recovery_seconds"] == 1.7


def test_measurement_uncertainty_preserved(client):

    drill_id = insert_drill(client)

    result = client.get(
        f"/api/recovery/drills/{drill_id}"
    ).json()

    assert result["details"]["rto_clock_uncertainty"] is True
    assert result["details"]["guest_report_imported"] is False

    statistics = client.get(
        "/api/recovery/statistics"
    ).json()

    assert statistics["rto_clock_uncertainty"] is True


def test_acceptance_report_missing(client):

    response = client.get("/api/reports/acceptance")

    assert response.status_code == 404


def test_acceptance_report(client):

    path = (
        recovery.REPORTS_DIRECTORY
        / "recovery_acceptance_report.json"
    )

    path.write_text(
        json.dumps({
            "status": "PASSED",
            "checks_passed": 40,
            "synthetic_only": True,
            "evidence_verified": 100,
            "internal_path": "private-test-path",
        }),
        encoding="utf-8",
    )

    response = client.get("/api/reports/acceptance")

    assert response.status_code == 200

    result = response.json()

    assert result["status"] == "PASSED"
    assert result["checks_passed"] == 40
    assert result["report_type"] == "HISTORICAL_ACCEPTANCE"
    assert "internal_path" not in result


def test_invalid_acceptance_report(client):

    path = (
        recovery.REPORTS_DIRECTORY
        / "recovery_acceptance_report.json"
    )

    path.write_text("{invalid", encoding="utf-8")

    response = client.get("/api/reports/acceptance")

    assert response.status_code == 500


def test_empty_dashboard(client):

    response = client.get("/api/dashboard")

    assert response.status_code == 200

    result = response.json()

    assert all(
        count == 0
        for count in result["counts"].values()
    )

    assert result["recent_cases"] == []
    assert result["recent_events"] == []


def test_dashboard_dynamic_counts(client):

    case_id = create_case(client)

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "sample.txt",
                b"Synthetic evidence",
                "text/plain",
            )
        },
        data={"actor": "Lab Investigator"},
    )

    assert response.status_code == 201

    result = client.get("/api/dashboard").json()

    assert result["counts"]["cases"] == 1
    assert result["counts"]["evidence"] == 1
    assert result["counts"]["custody_records"] == 1


def test_dashboard_case_status(client):

    case_id = create_case(client)

    response = client.patch(
        f"/api/cases/{case_id}/status",
        json={"status": "INVESTIGATING"},
    )

    assert response.status_code == 200

    result = client.get("/api/dashboard").json()

    assert result["case_status"]["OPEN"] == 0
    assert result["case_status"]["INVESTIGATING"] == 1


def test_dashboard_timeline_statistics(client):

    case_id = create_case(client)

    events = [{
        "timestamp": "2026-12-29T08:00:00+00:00",
        "event_type": "LOGIN",
        "source": "LAB-HOST-01",
        "description": "Synthetic event",
        "severity": "HIGH",
    }]

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                "events.json",
                json.dumps(events).encode("utf-8"),
                "application/json",
            )
        },
        data={"actor": "Lab Investigator"},
    )

    assert response.status_code == 201

    evidence_id = response.json()["id"]

    response = client.post(
        f"/api/evidence/{evidence_id}/timeline",
        json={"actor": "Lab Investigator"},
    )

    assert response.status_code == 200

    result = client.get("/api/dashboard").json()

    assert result["counts"]["timeline_events"] == 1
    assert result["timeline_severity"]["HIGH"] == 1
    assert len(result["recent_events"]) == 1


def test_dashboard_recovery_integration(client):

    insert_drill(client)

    result = client.get("/api/dashboard").json()

    assert result["counts"]["recovery_drills"] == 1
    assert result["recovery"]["success_rate"] == 100
    assert len(result["recent_recovery_drills"]) == 1


def test_dashboard_recent_cases_limit(client):

    for _ in range(7):
        create_case(client)

    result = client.get("/api/dashboard").json()

    assert result["counts"]["cases"] == 7
    assert len(result["recent_cases"]) == 5


def test_reporting_read_only(client):

    insert_drill(client)

    before = client.get("/api/dashboard").json()

    for endpoint in (
        "/api/recovery/drills",
        "/api/recovery/statistics",
        "/api/recovery/drills/TEST-DRILL-001",
        "/api/dashboard",
    ):
        assert client.get(endpoint).status_code == 200

    after = client.get("/api/dashboard").json()

    assert before == after


def test_reporting_openapi_contract(client):

    paths = client.get("/openapi.json").json()["paths"]

    for endpoint in (
        "/api/recovery/drills",
        "/api/recovery/drills/{drill_id}",
        "/api/recovery/statistics",
        "/api/reports/acceptance",
        "/api/dashboard",
    ):
        assert "get" in paths[endpoint]
