import hashlib
import json

import pytest

from fastapi.testclient import TestClient

from backend.app.main import create_app

from backend.tests.auth_helpers import (
    authenticate_test_client,
)


ORIGIN = "http://127.0.0.1:5174"

FAKE_ACTOR = "Impersonated Investigator"

TABLES = (
    "cases",
    "evidence",
    "custody_records",
    "timeline_events",
    "recovery_drills",
)


@pytest.fixture
def application(tmp_path, monkeypatch):

    from backend.app.api import recovery

    reports = tmp_path / "reports"
    reports.mkdir()

    (reports / "recovery_acceptance_report.json").write_text(
        json.dumps({
            "status": "PASSED",
            "synthetic_only": True,
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        recovery,
        "REPORTS_DIRECTORY",
        reports,
    )

    app = create_app(
        database_path=tmp_path / "rbac.db",
        evidence_vault=tmp_path / "vault",
    )

    with TestClient(app) as client:

        authenticate_test_client(
            client,
            role="ADMIN",
            username="fixture-admin",
        )

        case = client.post(
            "/api/cases",
            json={
                "title": "RBAC synthetic investigation",
                "investigator": FAKE_ACTOR,
            },
        )

        assert case.status_code == 201

        case_id = case.json()["id"]

        content = json.dumps([{
            "timestamp": "2026-12-29T08:00:00+00:00",
            "event_type": "LOGIN",
            "source": "LAB-HOST",
            "description": "Synthetic RBAC event",
            "severity": "INFO",
        }]).encode("utf-8")

        evidence = client.post(
            f"/api/cases/{case_id}/evidence",
            files={
                "file": (
                    "events.json",
                    content,
                    "application/json",
                ),
            },
            data={"actor": FAKE_ACTOR},
        )

        assert evidence.status_code == 201

        evidence_id = evidence.json()["id"]

        with app.state.database.transaction() as conn:

            conn.execute(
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
                    "RBAC-DRILL",
                    case_id,
                    "a" * 64,
                    "2026-12-29T08:00:00+00:00",
                    "2026-12-29T08:00:10+00:00",
                    2.0,
                    10.0,
                    1,
                    1,
                    "VERIFIED",
                    "{}",
                ),
            )

        yield app, case_id, evidence_id, tmp_path / "vault"


def fingerprint(app, vault):

    records = {}

    with app.state.database.read() as conn:

        for table in TABLES:

            records[table] = [

                tuple(row)

                for row in conn.execute(
                    f"SELECT * FROM {table} ORDER BY rowid"
                ).fetchall()
            ]

    files = {

        path.name: hashlib.sha256(
            path.read_bytes()
        ).hexdigest()

        for path in vault.iterdir()

        if path.is_file()
    }

    return records, files


def read_paths(case_id, evidence_id):

    return [

        "/api/dashboard",

        "/api/cases",

        f"/api/cases/{case_id}",

        f"/api/cases/{case_id}/evidence",

        f"/api/evidence/{evidence_id}",

        f"/api/evidence/{evidence_id}/custody",

        f"/api/evidence/{evidence_id}/custody/verify",

        f"/api/cases/{case_id}/timeline",

        f"/api/cases/{case_id}/correlations",

        "/api/recovery/drills",

        "/api/recovery/drills/RBAC-DRILL",

        "/api/recovery/statistics",

        "/api/reports/acceptance",
    ]


def write_requests(case_id, evidence_id):

    return [

        (
            "POST",
            "/api/cases",
            {
                "json": {
                    "title": "RBAC write test",
                    "investigator": FAKE_ACTOR,
                }
            },
            201,
        ),

        (
            "PATCH",
            f"/api/cases/{case_id}/status",
            {
                "json": {
                    "status": "INVESTIGATING",
                }
            },
            200,
        ),

        (
            "POST",
            f"/api/cases/{case_id}/evidence",
            {
                "files": {
                    "file": (
                        "sample.txt",
                        b"Synthetic evidence",
                        "text/plain",
                    )
                },
                "data": {"actor": FAKE_ACTOR},
            },
            201,
        ),

        (
            "POST",
            f"/api/evidence/{evidence_id}/verify",
            {
                "json": {"actor": FAKE_ACTOR}
            },
            200,
        ),

        (
            "POST",
            f"/api/evidence/{evidence_id}/timeline",
            {
                "json": {"actor": FAKE_ACTOR}
            },
            200,
        ),
    ]


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_all_read_permissions(application, role):

    app, case_id, evidence_id, vault = application

    before = fingerprint(app, vault)

    client = TestClient(app)

    try:

        authenticate_test_client(
            client,
            role=role,
            username=f"read-{role.lower()}",
        )

        for path in read_paths(
            case_id,
            evidence_id,
        ):

            response = client.get(path)

            assert response.status_code == 200, (
                role,
                path,
                response.text,
            )

        assert fingerprint(app, vault) == before

    finally:

        client.close()


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST"],
)
def test_authorized_writes_and_attribution(
    application,
    role,
):

    app, case_id, evidence_id, vault = application

    username = f"write-{role.lower()}"

    client = TestClient(app)

    try:

        authenticate_test_client(
            client,
            role=role,
            username=username,
        )

        for method, path, kwargs, expected in (
            write_requests(case_id, evidence_id)
        ):

            response = client.request(
                method,
                path,
                **kwargs,
            )

            assert response.status_code == expected, (
                role,
                path,
                response.text,
            )

            if path == "/api/cases":

                assert (
                    response.json()["investigator"]
                    == username
                )

            if expected == 201 and path.endswith(
                "/evidence"
            ):

                assert (
                    response.json()["acquired_by"]
                    == username
                )

                uploaded_id = response.json()["id"]

                uploaded_custody = client.get(
                    f"/api/evidence/{uploaded_id}/custody"
                )

                assert uploaded_custody.status_code == 200

                assert (
                    uploaded_custody.json()[0]["actor"]
                    == username
                )

        custody = client.get(
            f"/api/evidence/{evidence_id}/custody"
        )

        assert custody.status_code == 200

        records = custody.json()

        assert any(
            record["action"] == "VERIFIED"
            and record["actor"] == username
            for record in records
        )

        assert any(
            record["action"] == "TIMELINE_EXTRACTED"
            and record["actor"] == username
            for record in records
        )

        assert all(
            record["actor"] != FAKE_ACTOR
            for record in records
        )

        verified = client.get(
            f"/api/evidence/{evidence_id}/custody/verify"
        )

        assert verified.status_code == 200
        assert verified.json()["valid"] is True

    finally:

        client.close()


def test_viewer_cannot_mutate(application):

    app, case_id, evidence_id, vault = application

    client = TestClient(app)

    try:

        authenticate_test_client(
            client,
            role="VIEWER",
            username="restricted-viewer",
        )

        before = fingerprint(app, vault)

        for method, path, kwargs, _ in (
            write_requests(case_id, evidence_id)
        ):

            response = client.request(
                method,
                path,
                **kwargs,
            )

            assert response.status_code == 403, (
                path,
                response.text,
            )

            assert fingerprint(app, vault) == before

    finally:

        client.close()


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST"],
)
@pytest.mark.parametrize(
    "failure",
    [
        "missing_csrf",
        "invalid_csrf",
        "missing_origin",
        "untrusted_origin",
    ],
)
def test_write_security(
    application,
    role,
    failure,
):

    app, case_id, evidence_id, vault = application

    client = TestClient(app)

    try:

        authenticate_test_client(
            client,
            role=role,
            username=f"csrf-{role.lower()}",
        )

        if failure == "missing_csrf":

            client.headers.pop(
                "X-CSRF-Token",
                None,
            )

        elif failure == "invalid_csrf":

            client.headers[
                "X-CSRF-Token"
            ] = "invalid-token"

        elif failure == "missing_origin":

            client.headers.pop(
                "Origin",
                None,
            )

        else:

            client.headers[
                "Origin"
            ] = "https://untrusted.example"

        before = fingerprint(app, vault)

        for method, path, kwargs, _ in (
            write_requests(case_id, evidence_id)
        ):

            response = client.request(
                method,
                path,
                **kwargs,
            )

            assert response.status_code == 403, (
                role,
                failure,
                path,
                response.text,
            )

            assert fingerprint(app, vault) == before

    finally:

        client.close()


def test_anonymous_access(application):

    app, case_id, evidence_id, vault = application

    before = fingerprint(app, vault)

    with_client = TestClient(app)

    try:

        for path in read_paths(
            case_id,
            evidence_id,
        ):

            assert with_client.get(
                path
            ).status_code == 401

        for method, path, kwargs, _ in (
            write_requests(case_id, evidence_id)
        ):

            response = with_client.request(
                method,
                path,
                **kwargs,
            )

            assert response.status_code == 401

        assert fingerprint(app, vault) == before

    finally:

        with_client.close()


def test_revoked_session_cannot_access(application):

    from backend.app.core.auth_config import (
        SESSION_COOKIE_NAME,
    )

    app, case_id, evidence_id, vault = application

    client = TestClient(app)

    try:

        authenticate_test_client(
            client,
            role="ADMIN",
            username="revoked-admin",
        )

        token = client.cookies.get(
            SESSION_COOKIE_NAME
        )

        assert token

        assert app.state.auth_service.revoke_session(
            token
        )

        before = fingerprint(app, vault)

        for path in read_paths(
            case_id,
            evidence_id,
        ):

            assert client.get(path).status_code == 401

        for method, path, kwargs, _ in (
            write_requests(case_id, evidence_id)
        ):

            assert client.request(
                method,
                path,
                **kwargs,
            ).status_code == 401

        assert fingerprint(app, vault) == before

    finally:

        client.close()
