from backend.tests.auth_helpers import authenticate_test_client

import json

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "investigation.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        authenticate_test_client(test_client)
        yield test_client


def create_case(client, title="Synthetic investigation"):

    response = client.post(
        "/api/cases",
        json={
            "title": title,
            "investigator": "Lab Investigator",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def event(
    timestamp="2026-12-29T08:00:00+00:00",
    event_type="LOGIN",
    source="LAB-HOST-01",
):

    return {
        "timestamp": timestamp,
        "event_type": event_type,
        "source": source,
        "description": "Synthetic security event",
        "severity": "INFO",
    }


def upload(
    client,
    case_id,
    events=None,
    filename="events.json",
    content=None,
):

    if content is None:

        if events is None:
            events = [event()]

        content = json.dumps(events).encode("utf-8")

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                filename,
                content,
                "application/octet-stream",
            ),
        },
        data={
            "actor": "Lab Investigator",
            "source": "Synthetic laboratory",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def extract(client, evidence_id):

    return client.post(
        f"/api/evidence/{evidence_id}/timeline",
        json={"actor": "Lab Investigator"},
    )


def test_initial_custody(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    response = client.get(
        f"/api/evidence/{evidence_id}/custody"
    )

    assert response.status_code == 200

    records = response.json()

    assert len(records) == 1
    assert records[0]["action"] == "ACQUIRED"
    assert records[0]["sequence"] == 1
    assert records[0]["previous_hash"] == "0" * 64


def test_valid_custody_chain(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    response = client.get(
        f"/api/evidence/{evidence_id}/custody/verify"
    )

    assert response.status_code == 200
    assert response.json()["valid"] is True
    assert response.json()["records_checked"] == 1


def test_custody_verification_is_read_only(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    endpoint = f"/api/evidence/{evidence_id}/custody"

    before = client.get(endpoint).json()

    assert client.get(
        endpoint + "/verify"
    ).status_code == 200

    after = client.get(endpoint).json()

    assert before == after


def test_custody_missing_evidence(client):

    response = client.get(
        "/api/evidence/nonexistent/custody"
    )

    assert response.status_code == 404


def test_verify_missing_custody(client):

    response = client.get(
        "/api/evidence/nonexistent/custody/verify"
    )

    assert response.status_code == 404


def test_empty_timeline(client):

    case_id = create_case(client)

    response = client.get(
        f"/api/cases/{case_id}/timeline"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_json_timeline_extraction(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    response = extract(client, evidence_id)

    assert response.status_code == 200, response.text

    result = response.json()

    assert result["parsed"] == 1
    assert result["inserted"] == 1
    assert result["duplicates"] == 0


def test_csv_timeline_extraction(client):

    case_id = create_case(client)

    content = (
        "timestamp,event_type,source,description,severity\n"
        "2026-12-29T08:00:00+00:00,LOGIN,"
        "LAB-HOST-01,Synthetic event,INFO\n"
    ).encode("utf-8")

    evidence_id = upload(
        client,
        case_id,
        filename="events.csv",
        content=content,
    )

    response = extract(client, evidence_id)

    assert response.status_code == 200, response.text
    assert response.json()["inserted"] == 1


def test_jsonl_timeline_extraction(client):

    case_id = create_case(client)

    content = (
        json.dumps(event()) + "\n"
    ).encode("utf-8")

    evidence_id = upload(
        client,
        case_id,
        filename="events.jsonl",
        content=content,
    )

    response = extract(client, evidence_id)

    assert response.status_code == 200, response.text
    assert response.json()["inserted"] == 1


def test_duplicate_extraction(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    assert extract(
        client, evidence_id
    ).json()["inserted"] == 1

    response = extract(client, evidence_id)

    assert response.status_code == 200
    assert response.json()["inserted"] == 0
    assert response.json()["duplicates"] == 1

    timeline = client.get(
        f"/api/cases/{case_id}/timeline"
    ).json()

    assert len(timeline) == 1


def test_chronological_timeline(client):

    case_id = create_case(client)

    events = [
        event(
            "2026-12-29T08:02:00+00:00",
            "FILE_ACCESS",
        ),
        event(
            "2026-12-29T08:00:00+00:00",
            "LOGIN",
        ),
    ]

    evidence_id = upload(
        client, case_id, events=events
    )

    assert extract(
        client, evidence_id
    ).status_code == 200

    timeline = client.get(
        f"/api/cases/{case_id}/timeline"
    ).json()

    assert len(timeline) == 2

    assert timeline[0]["event_type"] == "LOGIN"
    assert timeline[1]["event_type"] == "FILE_ACCESS"

    assert (
        timeline[0]["event_time"]
        < timeline[1]["event_time"]
    )


def test_timeline_case_isolation(client):

    first = create_case(client, "Case A")
    second = create_case(client, "Case B")

    evidence_id = upload(client, first)

    assert extract(
        client, evidence_id
    ).status_code == 200

    assert client.get(
        f"/api/cases/{second}/timeline"
    ).json() == []


def test_timeline_missing_case(client):

    response = client.get(
        "/api/cases/nonexistent/timeline"
    )

    assert response.status_code == 404


def test_extraction_missing_evidence(client):

    response = extract(client, "nonexistent")

    assert response.status_code == 404


def test_invalid_extraction_actor(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    response = client.post(
        f"/api/evidence/{evidence_id}/timeline",
        json={"actor": "   "},
    )

    assert response.status_code == 422


def test_invalid_json_rejected(client):

    case_id = create_case(client)

    evidence_id = upload(
        client,
        case_id,
        content=b"{invalid json",
    )

    response = extract(client, evidence_id)

    assert response.status_code == 422

    assert client.get(
        f"/api/cases/{case_id}/timeline"
    ).json() == []


def test_tampered_evidence_rejected(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    service = client.app.state.forensic_service

    metadata = service.get_evidence(evidence_id)

    # Modify temporary synthetic test evidence only.
    path = service.vault / metadata["stored_name"]

    path.write_bytes(b"Modified synthetic evidence")

    response = extract(client, evidence_id)

    assert response.status_code == 422

    assert client.get(
        f"/api/cases/{case_id}/timeline"
    ).json() == []


def test_extraction_creates_custody_record(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    assert extract(
        client, evidence_id
    ).status_code == 200

    endpoint = f"/api/evidence/{evidence_id}/custody"

    records = client.get(endpoint).json()

    assert records[0]["action"] == "ACQUIRED"

    assert records[-1]["action"] == (
        "TIMELINE_EXTRACTED"
    )

    result = client.get(
        endpoint + "/verify"
    ).json()

    assert result["valid"] is True


def test_closed_case_extraction_rejected(client):

    case_id = create_case(client)
    evidence_id = upload(client, case_id)

    for state in ("INVESTIGATING", "CLOSED"):

        response = client.patch(
            f"/api/cases/{case_id}/status",
            json={"status": state},
        )

        assert response.status_code == 200

    response = extract(client, evidence_id)

    assert response.status_code == 409


def test_temporal_correlation(client):

    case_id = create_case(client)

    events = [
        event(
            "2026-12-29T08:00:00+00:00",
            "LOGIN",
        ),
        event(
            "2026-12-29T08:01:00+00:00",
            "FILE_ACCESS",
        ),
    ]

    evidence_id = upload(
        client, case_id, events=events
    )

    assert extract(
        client, evidence_id
    ).status_code == 200

    response = client.get(
        f"/api/cases/{case_id}/correlations"
    )

    assert response.status_code == 200

    correlations = response.json()

    assert len(correlations) == 1

    assert correlations[0]["difference_seconds"] == 60

    assert correlations[0]["classification"] == (
        "TEMPORAL_ASSOCIATION"
    )


def test_correlation_outside_window(client):

    case_id = create_case(client)

    events = [
        event(
            "2026-12-29T08:00:00+00:00",
            "LOGIN",
        ),
        event(
            "2026-12-29T08:01:00+00:00",
            "FILE_ACCESS",
        ),
    ]

    evidence_id = upload(
        client, case_id, events=events
    )

    assert extract(
        client, evidence_id
    ).status_code == 200

    response = client.get(
        f"/api/cases/{case_id}/correlations",
        params={"window_seconds": 30},
    )

    assert response.status_code == 200
    assert response.json() == []


def test_correlation_different_sources(client):

    case_id = create_case(client)

    events = [
        event(
            "2026-12-29T08:00:00+00:00",
            "LOGIN",
            "LAB-HOST-01",
        ),
        event(
            "2026-12-29T08:01:00+00:00",
            "FILE_ACCESS",
            "LAB-HOST-02",
        ),
    ]

    evidence_id = upload(
        client, case_id, events=events
    )

    assert extract(
        client, evidence_id
    ).status_code == 200

    response = client.get(
        f"/api/cases/{case_id}/correlations"
    )

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "window",
    [0, -1, 86401, "invalid"],
)
def test_invalid_correlation_window(client, window):

    case_id = create_case(client)

    response = client.get(
        f"/api/cases/{case_id}/correlations",
        params={"window_seconds": window},
    )

    assert response.status_code == 422


def test_correlation_missing_case(client):

    response = client.get(
        "/api/cases/nonexistent/correlations"
    )

    assert response.status_code == 404


def test_empty_correlations(client):

    case_id = create_case(client)

    response = client.get(
        f"/api/cases/{case_id}/correlations"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_investigation_openapi_contract(client):

    paths = client.get("/openapi.json").json()["paths"]

    expected = {
        "/api/evidence/{evidence_id}/custody": "get",
        "/api/evidence/{evidence_id}/custody/verify": "get",
        "/api/evidence/{evidence_id}/timeline": "post",
        "/api/cases/{case_id}/timeline": "get",
        "/api/cases/{case_id}/correlations": "get",
    }

    for path, method in expected.items():

        assert method in paths[path]
