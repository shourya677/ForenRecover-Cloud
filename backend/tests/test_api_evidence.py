from backend.tests.auth_helpers import authenticate_test_client

import hashlib

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.app.api import evidence as evidence_api


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "evidence.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        authenticate_test_client(test_client)
        yield test_client


def create_case(client, title="Evidence investigation"):

    response = client.post(
        "/api/cases",
        json={
            "title": title,
            "investigator": "Lab Investigator",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()["id"]


def upload(
    client,
    case_id,
    filename="sample.txt",
    content=b"Synthetic forensic evidence",
    actor="Lab Investigator",
    source="Synthetic laboratory",
):

    return client.post(
        f"/api/cases/{case_id}/evidence",
        files={
            "file": (
                filename,
                content,
                "application/octet-stream",
            )
        },
        data={
            "actor": actor,
            "source": source,
        },
    )


def acquire(client, case_id):

    response = upload(client, case_id)

    assert response.status_code == 201, response.text

    return response.json()


def verify(client, evidence_id):

    return client.post(
        f"/api/evidence/{evidence_id}/verify",
        json={"actor": "Lab Investigator"},
    )


def test_empty_evidence_list(client):

    case_id = create_case(client)

    response = client.get(
        f"/api/cases/{case_id}/evidence"
    )

    assert response.status_code == 200
    assert response.json() == []


def test_evidence_acquisition(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    assert item["id"]
    assert item["case_id"] == case_id
    assert item["original_name"] == "sample.txt"
    assert item["acquired_by"] == "test-investigator"
    assert item["source"] == "Synthetic laboratory"
    assert item["acquired_at"]


def test_sha256_correctness(client):

    case_id = create_case(client)

    content = b"Synthetic hash verification"

    response = upload(
        client,
        case_id,
        content=content,
    )

    assert response.status_code == 201

    assert response.json()["sha256"] == (
        hashlib.sha256(content).hexdigest()
    )


def test_evidence_size_correctness(client):

    case_id = create_case(client)

    content = b"1234567890"

    response = upload(
        client,
        case_id,
        content=content,
    )

    assert response.status_code == 201

    assert response.json()["size_bytes"] == 10


def test_evidence_metadata_retrieval(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    response = client.get(
        f"/api/evidence/{item['id']}"
    )

    assert response.status_code == 200
    assert response.json() == item


def test_storage_filename_not_exposed(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    assert "stored_name" not in item
    assert "storage_path" not in item


def test_evidence_list(client):

    case_id = create_case(client)

    first = acquire(client, case_id)
    second = acquire(client, case_id)

    response = client.get(
        f"/api/cases/{case_id}/evidence"
    )

    assert response.status_code == 200

    assert {
        item["id"]
        for item in response.json()
    } == {first["id"], second["id"]}


def test_case_evidence_isolation(client):

    first = create_case(client, "Case A")
    second = create_case(client, "Case B")

    acquire(client, first)

    response = client.get(
        f"/api/cases/{second}/evidence"
    )

    assert response.json() == []


def test_case_evidence_count(client):

    case_id = create_case(client)

    acquire(client, case_id)

    response = client.get("/api/cases")

    assert response.json()[0]["evidence_count"] == 1


def test_upload_missing_case(client):

    response = upload(client, "nonexistent")

    assert response.status_code == 404


def test_list_missing_case(client):

    response = client.get(
        "/api/cases/nonexistent/evidence"
    )

    assert response.status_code == 404


def test_get_missing_evidence(client):

    response = client.get(
        "/api/evidence/nonexistent"
    )

    assert response.status_code == 404


def test_verify_missing_evidence(client):

    response = verify(client, "nonexistent")

    assert response.status_code == 404


def test_empty_upload_rejected(client):

    case_id = create_case(client)

    response = upload(
        client,
        case_id,
        content=b"",
    )

    assert response.status_code == 422

    assert client.get(
        f"/api/cases/{case_id}/evidence"
    ).json() == []


def test_oversized_upload_rejected(
    client,
    monkeypatch,
):

    case_id = create_case(client)

    monkeypatch.setattr(
        evidence_api,
        "MAX_EVIDENCE_SIZE",
        32,
    )

    response = upload(
        client,
        case_id,
        content=b"x" * 33,
    )

    assert response.status_code == 413

    assert client.get(
        f"/api/cases/{case_id}/evidence"
    ).json() == []


def test_exact_upload_limit(client, monkeypatch):

    case_id = create_case(client)

    monkeypatch.setattr(
        evidence_api,
        "MAX_EVIDENCE_SIZE",
        32,
    )

    response = upload(
        client,
        case_id,
        content=b"x" * 32,
    )

    assert response.status_code == 201


def test_missing_upload_file(client):

    case_id = create_case(client)

    response = client.post(
        f"/api/cases/{case_id}/evidence",
        data={"actor": "Lab Investigator"},
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    "actor",
    ["", "   ", "x" * 256],
)
def test_invalid_actor(client, actor):

    case_id = create_case(client)

    response = upload(
        client,
        case_id,
        actor=actor,
    )

    assert response.status_code == 422


def test_invalid_source(client):

    case_id = create_case(client)

    response = upload(
        client,
        case_id,
        source="   ",
    )

    assert response.status_code == 422


def test_unsafe_filename(client):

    case_id = create_case(client)

    response = upload(
        client,
        case_id,
        filename="../outside.txt",
    )

    assert response.status_code == 422


def test_closed_case_rejects_upload(client):

    case_id = create_case(client)

    for state in ("INVESTIGATING", "CLOSED"):

        response = client.patch(
            f"/api/cases/{case_id}/status",
            json={"status": state},
        )

        assert response.status_code == 200

    response = upload(client, case_id)

    assert response.status_code == 409


def test_integrity_verification(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    response = verify(client, item["id"])

    assert response.status_code == 200

    result = response.json()

    assert result["valid"] is True
    assert result["status"] == "VERIFIED"

    assert (
        result["actual_sha256"]
        == result["expected_sha256"]
        == item["sha256"]
    )


def test_tamper_detection(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    service = client.app.state.forensic_service

    metadata = service.get_evidence(item["id"])

    # Deliberately modify only temporary test evidence.
    path = service.vault / metadata["stored_name"]

    path.write_bytes(b"Modified synthetic test evidence")

    response = verify(client, item["id"])

    assert response.status_code == 200

    result = response.json()

    assert result["valid"] is False
    assert result["status"] == "TAMPERED"

    assert (
        result["actual_sha256"]
        != result["expected_sha256"]
    )


def test_missing_evidence_file_detection(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    service = client.app.state.forensic_service

    metadata = service.get_evidence(item["id"])

    # Remove only temporary test evidence.
    path = service.vault / metadata["stored_name"]

    path.unlink()

    response = verify(client, item["id"])

    assert response.status_code == 200

    assert response.json()["valid"] is False
    assert response.json()["status"] == "TAMPERED"


def test_verification_creates_custody_record(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    response = verify(client, item["id"])

    assert response.status_code == 200

    service = client.app.state.forensic_service

    records = service.get_custody(item["id"])

    assert len(records) == 2

    assert records[0]["action"] == "ACQUIRED"
    assert records[1]["action"] == "VERIFIED"

    result = service.verify_custody(item["id"])

    assert result["valid"] is True


def test_invalid_verification_actor(client):

    case_id = create_case(client)

    item = acquire(client, case_id)

    response = client.post(
        f"/api/evidence/{item['id']}/verify",
        json={"actor": "   "},
    )

    assert response.status_code == 422


def test_evidence_openapi_contract(client):

    paths = client.get("/openapi.json").json()["paths"]

    assert "get" in paths[
        "/api/cases/{case_id}/evidence"
    ]

    assert "post" in paths[
        "/api/cases/{case_id}/evidence"
    ]

    assert "get" in paths[
        "/api/evidence/{evidence_id}"
    ]

    assert "post" in paths[
        "/api/evidence/{evidence_id}/verify"
    ]
