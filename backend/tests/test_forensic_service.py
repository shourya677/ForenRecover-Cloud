import hashlib
import sqlite3

import pytest

from backend.app.core.database import Database
from backend.app.services.forensic_service import (
    ForensicService,
)


@pytest.fixture
def service(tmp_path):
    return ForensicService(
        database=Database(tmp_path / "test.db"),
        vault=tmp_path / "vault",
    )


@pytest.fixture
def case(service):
    return service.create_case(
        "Synthetic ransomware investigation",
        "Test Investigator",
        "Controlled forensic laboratory",
    )


@pytest.fixture
def evidence(service, case):
    return service.acquire_evidence(
        case["id"],
        "security.log",
        b"Synthetic login event",
        "Test Investigator",
    )


def test_create_case(service, case):
    assert case["id"].startswith("CASE-")
    assert case["status"] == "OPEN"


def test_list_cases(service, case):
    cases = service.list_cases()
    assert len(cases) == 1
    assert cases[0]["id"] == case["id"]


def test_case_not_found(service):
    with pytest.raises(KeyError):
        service.get_case("missing")


def test_empty_title_rejected(service):
    with pytest.raises(ValueError):
        service.create_case("", "Investigator")


def test_case_status_transition(service, case):
    result = service.update_case_status(
        case["id"], "INVESTIGATING"
    )
    assert result["status"] == "INVESTIGATING"

    result = service.update_case_status(
        case["id"], "CLOSED"
    )
    assert result["status"] == "CLOSED"


def test_invalid_status_transition(service, case):
    with pytest.raises(ValueError):
        service.update_case_status(
            case["id"], "CLOSED"
        )


def test_evidence_acquisition(service, evidence):
    assert evidence["id"].startswith("EVD-")
    assert (
        service.vault / evidence["stored_name"]
    ).is_file()


def test_sha256_correctness(evidence):
    expected = hashlib.sha256(
        b"Synthetic login event"
    ).hexdigest()

    assert evidence["sha256"] == expected


def test_evidence_size(evidence):
    assert evidence["size_bytes"] == len(
        b"Synthetic login event"
    )


def test_list_evidence(service, case, evidence):
    items = service.list_evidence(case["id"])

    assert len(items) == 1
    assert items[0]["id"] == evidence["id"]


def test_evidence_not_found(service):
    with pytest.raises(KeyError):
        service.get_evidence("missing")


def test_invalid_case_acquisition(service):
    with pytest.raises(KeyError):
        service.acquire_evidence(
            "missing", "test.txt", b"test", "Analyst"
        )

    assert list(service.vault.iterdir()) == []


@pytest.mark.parametrize(
    "filename",
    [
        "../test.txt",
        "..\\test.txt",
        "C:\\test.txt",
        "/test.txt",
        "",
    ],
)
def test_unsafe_filename_rejected(
    service, case, filename
):
    with pytest.raises(ValueError):
        service.acquire_evidence(
            case["id"], filename, b"test", "Analyst"
        )


def test_closed_case_rejects_evidence(service, case):
    service.update_case_status(
        case["id"], "INVESTIGATING"
    )
    service.update_case_status(
        case["id"], "CLOSED"
    )

    with pytest.raises(ValueError):
        service.acquire_evidence(
            case["id"], "test.txt", b"test", "Analyst"
        )


def test_evidence_integrity(service, evidence):
    result = service.verify_evidence(
        evidence["id"], "Verifier"
    )

    assert result["valid"] is True
    assert result["status"] == "VERIFIED"


def test_evidence_tampering(service, evidence):
    path = service.vault / evidence["stored_name"]
    path.write_bytes(b"Disposable modified evidence")

    result = service.verify_evidence(
        evidence["id"], "Verifier"
    )

    assert result["valid"] is False
    assert result["status"] == "TAMPERED"


def test_missing_evidence_file(service, evidence):
    path = service.vault / evidence["stored_name"]
    path.unlink()

    result = service.verify_evidence(
        evidence["id"], "Verifier"
    )

    assert result["valid"] is False
    assert result["actual_sha256"] is None


def test_initial_custody_record(service, evidence):
    records = service.get_custody(evidence["id"])

    assert len(records) == 1
    assert records[0]["action"] == "ACQUIRED"
    assert records[0]["sequence"] == 1


def test_custody_chain(service, evidence):
    service.verify_evidence(
        evidence["id"], "Verifier"
    )

    result = service.verify_custody(evidence["id"])

    assert result["valid"] is True
    assert result["records_checked"] == 2


def test_custody_update_blocked(service, evidence):
    with pytest.raises(sqlite3.IntegrityError):
        with service.database.transaction() as conn:
            conn.execute(
                """
                UPDATE custody_records
                SET actor = 'Unauthorized'
                WHERE evidence_id = ?
                """,
                (evidence["id"],),
            )


def test_custody_delete_blocked(service, evidence):
    with pytest.raises(sqlite3.IntegrityError):
        with service.database.transaction() as conn:
            conn.execute(
                """
                DELETE FROM custody_records
                WHERE evidence_id = ?
                """,
                (evidence["id"],),
            )


def test_evidence_metadata_immutable(service, evidence):
    with pytest.raises(sqlite3.IntegrityError):
        with service.database.transaction() as conn:
            conn.execute(
                """
                UPDATE evidence
                SET sha256 = ?
                WHERE id = ?
                """,
                ("0" * 64, evidence["id"]),
            )


def test_custody_tamper_detection(service, evidence):
    # Simulate privileged database tampering in test DB.
    with service.database.transaction() as conn:
        conn.execute(
            "DROP TRIGGER custody_no_update"
        )
        conn.execute(
            """
            UPDATE custody_records
            SET actor = 'Tampered actor'
            WHERE evidence_id = ?
            """,
            (evidence["id"],),
        )

    result = service.verify_custody(evidence["id"])

    assert result["valid"] is False
    assert result["errors"]


def test_multiple_evidence_items(service, case):
    first = service.acquire_evidence(
        case["id"], "same.txt", b"first", "Analyst"
    )

    second = service.acquire_evidence(
        case["id"], "same.txt", b"second", "Analyst"
    )

    assert first["id"] != second["id"]
    assert first["stored_name"] != second["stored_name"]
    assert len(service.list_evidence(case["id"])) == 2


def test_case_evidence_isolation(service, case, evidence):
    second_case = service.create_case(
        "Second investigation", "Analyst"
    )

    assert service.list_evidence(
        second_case["id"]
    ) == []

    assert len(
        service.list_evidence(case["id"])
    ) == 1


def test_evidence_size_limit(service, case, monkeypatch):
    monkeypatch.setattr(
        "backend.app.services.forensic_service.MAX_EVIDENCE_SIZE",
        4,
    )

    with pytest.raises(ValueError):
        service.acquire_evidence(
            case["id"], "test.txt", b"12345", "Analyst"
        )

    assert list(service.vault.iterdir()) == []


def test_tamper_event_recorded(service, evidence):
    path = service.vault / evidence["stored_name"]
    path.write_bytes(b"Modified test data")

    service.verify_evidence(
        evidence["id"], "Verifier"
    )

    records = service.get_custody(evidence["id"])

    assert records[-1]["action"] == "TAMPER_DETECTED"

    assert service.verify_custody(
        evidence["id"]
    )["valid"] is True
