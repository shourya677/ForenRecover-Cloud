import sqlite3

import pytest

from backend.app.core.database import Database

from backend.app.services.audit_service import (
    AuditService,
    sanitize_details,
    sanitize_source_ip,
)


@pytest.fixture
def audit(tmp_path):

    database = Database(
        tmp_path / "audit.db"
    )

    database.initialize()

    return AuditService(database)


def test_record_creation(audit):

    record_id = audit.record(
        "LOGIN",
        "FAILURE",
        source_ip="127.0.0.1",
        details={
            "reason": "invalid_credentials"
        },
    )

    result = audit.list_records()

    assert result["total"] == 1

    record = result["items"][0]

    assert record["id"] == record_id
    assert record["action"] == "LOGIN"
    assert record["outcome"] == "FAILURE"
    assert record["source_ip"] == "127.0.0.1"
    assert record["user_id"] is None

    assert record["details"] == {
        "reason": "invalid_credentials"
    }

    assert record["timestamp"].endswith("+00:00")


def test_record_order(audit):

    first = audit.record("LOGIN", "FAILURE")

    second = audit.record("LOGOUT", "SUCCESS")

    records = audit.list_records()["items"]

    assert [item["id"] for item in records] == [
        second,
        first,
    ]


def test_combined_filters(audit):

    audit.record("LOGIN", "SUCCESS")
    audit.record("LOGIN", "FAILURE")
    audit.record("LOGOUT", "SUCCESS")

    result = audit.list_records(
        action="LOGIN",
        outcome="SUCCESS",
    )

    assert result["total"] == 1

    assert result["items"][0]["action"] == "LOGIN"

    assert result["items"][0]["outcome"] == "SUCCESS"


def test_pagination(audit):

    ids = [
        audit.record("LOGIN", "FAILURE")
        for _ in range(5)
    ]

    result = audit.list_records(
        limit=2,
        offset=1,
    )

    assert result["total"] == 5
    assert result["limit"] == 2
    assert result["offset"] == 1

    assert [
        item["id"]
        for item in result["items"]
    ] == [ids[3], ids[2]]


def test_empty_page(audit):

    audit.record("LOGIN", "FAILURE")

    result = audit.list_records(
        offset=100
    )

    assert result["total"] == 1
    assert result["items"] == []


@pytest.mark.parametrize(
    "field",
    [
        "password",
        "password_hash",
        "session_token",
        "csrf_token",
        "authorization",
        "cookie",
        "request_body",
        "evidence_content",
    ],
)
def test_prohibited_metadata(audit, field):

    with pytest.raises(ValueError):

        audit.record(
            "LOGIN",
            "FAILURE",
            details={
                field: "synthetic-secret"
            },
        )

    assert audit.list_records()["total"] == 0


@pytest.mark.parametrize(
    "action,outcome",
    [
        ("UNKNOWN", "SUCCESS"),
        ("LOGIN", "UNKNOWN"),
        ("", "SUCCESS"),
        ("LOGIN", ""),
    ],
)
def test_invalid_action_outcome(
    audit,
    action,
    outcome,
):

    with pytest.raises(ValueError):

        audit.record(action, outcome)

    assert audit.list_records()["total"] == 0


@pytest.mark.parametrize(
    "parameters",
    [
        {"limit": 0},
        {"limit": 201},
        {"limit": True},
        {"offset": -1},
        {"offset": False},
        {"action": "UNKNOWN"},
        {"outcome": "UNKNOWN"},
    ],
)
def test_invalid_query_parameters(
    audit,
    parameters,
):

    with pytest.raises(ValueError):

        audit.list_records(**parameters)


@pytest.mark.parametrize(
    "details",
    [
        {"role": "SUPERADMIN"},
        {"status": "UNKNOWN"},
        {"reason": "arbitrary text"},
        {"permission": "invalid permission"},
        {"case_id": "../invalid"},
        {"evidence_id": "invalid"},
        {"sessions_revoked": -1},
        {"events_inserted": True},
        {"valid": "true"},
        {"is_active": 1},
        ["invalid"],
    ],
)
def test_invalid_metadata_values(details):

    with pytest.raises(ValueError):

        sanitize_details(details)


@pytest.mark.parametrize(
    "value,expected",
    [
        ("127.0.0.1", "127.0.0.1"),
        ("::1", "::1"),
        ("invalid", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_source_ip_sanitization(
    value,
    expected,
):

    assert sanitize_source_ip(value) == expected


@pytest.mark.parametrize(
    "statement",
    [
        """
        UPDATE security_audit_logs
        SET outcome = 'SUCCESS'
        WHERE id = 1
        """,
        """
        DELETE FROM security_audit_logs
        WHERE id = 1
        """,
    ],
)
def test_append_only_protection(
    audit,
    statement,
):

    audit.record("LOGIN", "FAILURE")

    with pytest.raises(sqlite3.DatabaseError):

        with audit.database.transaction() as conn:

            conn.execute(statement)

    records = audit.list_records()

    assert records["total"] == 1

    assert records["items"][0]["outcome"] == (
        "FAILURE"
    )
