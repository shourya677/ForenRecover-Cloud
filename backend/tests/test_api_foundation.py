import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app


@pytest.fixture
def client(tmp_path):

    app = create_app(
        database_path=tmp_path / "test.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as test_client:
        yield test_client


def test_root(client):

    response = client.get("/")

    assert response.status_code == 200

    data = response.json()

    assert data["name"] == "ForenRecover"
    assert data["version"] == "1.0.0"


def test_health(client):

    response = client.get("/api/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "healthy"
    assert data["database"] == "connected"


def test_swagger_documentation(client):

    response = client.get("/docs")

    assert response.status_code == 200


def test_openapi_schema(client):

    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    assert schema["info"]["title"] == "ForenRecover"

    assert "/api/health" in schema["paths"]


def test_unknown_endpoint(client):

    response = client.get("/api/unknown")

    assert response.status_code == 404


def test_invalid_method(client):

    response = client.post("/api/health")

    assert response.status_code == 405


def test_allowed_cors_origin(client):

    response = client.get(
        "/api/health",
        headers={
            "Origin": "http://localhost:5174"
        },
    )

    assert response.status_code == 200

    assert (
        response.headers[
            "access-control-allow-origin"
        ]
        == "http://localhost:5174"
    )


def test_disallowed_cors_origin(client):

    response = client.get(
        "/api/health",
        headers={
            "Origin": "https://untrusted.example"
        },
    )

    assert (
        "access-control-allow-origin"
        not in response.headers
    )


def test_cors_preflight(client):

    response = client.options(
        "/api/health",
        headers={
            "Origin": "http://127.0.0.1:5174",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200


def test_database_failure(client, monkeypatch):

    def unavailable():
        raise RuntimeError("Simulated database failure")

    monkeypatch.setattr(
        client.app.state.database,
        "read",
        unavailable,
    )

    response = client.get("/api/health")

    assert response.status_code == 503

    assert response.json()["status"] == "unhealthy"

    assert "Simulated database failure" not in response.text


def test_application_storage_isolation(tmp_path):

    app = create_app(
        database_path=tmp_path / "isolated.db",
        evidence_vault=tmp_path / "isolated-vault",
    )

    with TestClient(app) as client:

        assert client.get("/api/health").status_code == 200

        with app.state.database.read() as connection:

            for table in (
                "cases",
                "evidence",
                "custody_records",
                "timeline_events",
                "recovery_drills",
            ):

                count = connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                assert count == 0

    assert (tmp_path / "isolated.db").is_file()
    assert (tmp_path / "isolated-vault").is_dir()
