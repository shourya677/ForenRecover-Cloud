from backend.tests.auth_helpers import authenticate_test_client

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "cases.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        authenticate_test_client(test_client)
        yield test_client


def create_case(client, title="Synthetic case"):

    response = client.post(
        "/api/cases",
        json={
            "title": title,
            "investigator": "Lab Investigator",
            "description": "Synthetic API test",
        },
    )

    assert response.status_code == 201, response.text

    return response.json()


def test_empty_case_list(client):

    response = client.get("/api/cases")

    assert response.status_code == 200
    assert response.json() == []


def test_create_case(client):

    case = create_case(client)

    assert case["id"]
    assert case["title"] == "Synthetic case"
    assert case["status"] == "OPEN"
    assert case["investigator"] == "test-investigator"
    assert case["description"] == "Synthetic API test"
    assert case["created_at"]
    assert case["updated_at"]


def test_list_cases(client):

    create_case(client, "Case A")
    create_case(client, "Case B")

    response = client.get("/api/cases")

    assert response.status_code == 200

    cases = response.json()

    assert len(cases) == 2

    assert {
        case["title"] for case in cases
    } == {"Case A", "Case B"}

    assert all(
        case["evidence_count"] == 0
        for case in cases
    )


def test_get_case(client):

    case = create_case(client)

    response = client.get(
        f"/api/cases/{case['id']}"
    )

    assert response.status_code == 200
    assert response.json() == case


def test_case_not_found(client):

    response = client.get(
        "/api/cases/nonexistent"
    )

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": "", "investigator": "Lab"},
        {"title": "   ", "investigator": "Lab"},
        {"title": "Case", "investigator": ""},
        {"title": "Case", "investigator": "   "},
        {"title": 123, "investigator": "Lab"},
        {"title": "x" * 256, "investigator": "Lab"},
        {
            "title": "Case",
            "investigator": "Lab",
            "description": "x" * 2001,
        },
        {
            "title": "Case",
            "investigator": "Lab",
            "status": "CLOSED",
        },
    ],
)
def test_invalid_case_payload(client, payload):

    response = client.post(
        "/api/cases",
        json=payload,
    )

    assert response.status_code == 422

    assert client.get(
        "/api/cases"
    ).json() == []


def test_default_description(client):

    response = client.post(
        "/api/cases",
        json={
            "title": "Case",
            "investigator": "Lab",
        },
    )

    assert response.status_code == 201
    assert response.json()["description"] == ""


def test_whitespace_normalization(client):

    response = client.post(
        "/api/cases",
        json={
            "title": "  Case  ",
            "investigator": "  Lab  ",
        },
    )

    assert response.status_code == 201
    assert response.json()["title"] == "Case"
    assert response.json()["investigator"] == "test-investigator"


def test_case_lifecycle(client):

    case = create_case(client)

    endpoint = f"/api/cases/{case['id']}/status"

    for state in ("INVESTIGATING", "CLOSED"):

        response = client.patch(
            endpoint,
            json={"status": state},
        )

        assert response.status_code == 200, response.text
        assert response.json()["status"] == state

    response = client.get(
        f"/api/cases/{case['id']}"
    )

    assert response.json()["status"] == "CLOSED"


def test_invalid_status_transition(client):

    case = create_case(client)

    response = client.patch(
        f"/api/cases/{case['id']}/status",
        json={"status": "CLOSED"},
    )

    assert response.status_code == 409

    assert client.get(
        f"/api/cases/{case['id']}"
    ).json()["status"] == "OPEN"


def test_closed_case_cannot_reopen(client):

    case = create_case(client)

    endpoint = f"/api/cases/{case['id']}/status"

    for state in ("INVESTIGATING", "CLOSED"):

        assert client.patch(
            endpoint,
            json={"status": state},
        ).status_code == 200

    response = client.patch(
        endpoint,
        json={"status": "OPEN"},
    )

    assert response.status_code == 409


def test_invalid_status_value(client):

    case = create_case(client)

    response = client.patch(
        f"/api/cases/{case['id']}/status",
        json={"status": "UNKNOWN"},
    )

    assert response.status_code == 422


def test_status_update_missing_case(client):

    response = client.patch(
        "/api/cases/nonexistent/status",
        json={"status": "INVESTIGATING"},
    )

    assert response.status_code == 404


def test_sql_injection_like_identifier(client):

    case = create_case(client)

    response = client.get(
        "/api/cases/'%20OR%201=1--"
    )

    assert response.status_code == 404

    assert len(
        client.get("/api/cases").json()
    ) == 1


def test_case_isolation(client):

    first = create_case(client, "Case A")
    second = create_case(client, "Case B")

    response = client.patch(
        f"/api/cases/{first['id']}/status",
        json={"status": "INVESTIGATING"},
    )

    assert response.status_code == 200

    response = client.get(
        f"/api/cases/{second['id']}"
    )

    assert response.json()["status"] == "OPEN"


def test_case_openapi_contract(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    paths = response.json()["paths"]

    assert "get" in paths["/api/cases"]
    assert "post" in paths["/api/cases"]
    assert "get" in paths["/api/cases/{case_id}"]

    assert "patch" in paths[
        "/api/cases/{case_id}/status"
    ]
