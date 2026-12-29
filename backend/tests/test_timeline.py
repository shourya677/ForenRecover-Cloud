import json

import pytest

from backend.app.core.database import Database
from backend.app.services.forensic_service import (
    ForensicService,
)
from forensics.timeline.engine import (
    TimelineEngine,
    normalize_timestamp,
    parse_events,
)
from scripts.generate_synthetic_cases import generate


@pytest.fixture
def service(tmp_path):
    return ForensicService(
        database=Database(tmp_path / "test.db"),
        vault=tmp_path / "vault",
    )


@pytest.fixture
def case(service):
    return service.create_case(
        "Timeline investigation", "Analyst"
    )


def event(
    timestamp="2026-12-28T10:00:00Z",
    event_type="LOGIN_FAILED",
    source="LAB-HOST",
    severity="MEDIUM",
):
    return {
        "timestamp": timestamp,
        "event_type": event_type,
        "source": source,
        "description": "Synthetic event",
        "severity": severity,
    }


def acquire(service, case, events):
    return service.acquire_evidence(
        case["id"],
        "events.json",
        json.dumps(events).encode("utf-8"),
        "Analyst",
    )


def test_timestamp_utc_conversion():
    result = normalize_timestamp(
        "2026-12-28T15:30:00+05:30"
    )

    assert result == (
        "2026-12-28T10:00:00.000000+00:00"
    )


def test_timestamp_requires_timezone():
    with pytest.raises(ValueError):
        normalize_timestamp("2026-12-28T10:00:00")


def test_invalid_timestamp():
    with pytest.raises(ValueError):
        normalize_timestamp("invalid")


def test_json_parser():
    content = json.dumps([event()]).encode()

    assert len(parse_events("events.json", content)) == 1


def test_csv_parser():
    content = (
        "timestamp,event_type,source,description,severity\n"
        "2026-12-28T10:00:00Z,LOGIN_FAILED,"
        "LAB-HOST,Synthetic event,MEDIUM\n"
    ).encode()

    result = parse_events("events.csv", content)

    assert len(result) == 1
    assert result[0]["event_type"] == "LOGIN_FAILED"


def test_jsonl_parser():
    content = (
        json.dumps(event()) + "\n" +
        json.dumps(event(event_type="LOGIN_SUCCESS"))
    ).encode()

    assert len(parse_events("events.jsonl", content)) == 2


def test_unsupported_format():
    with pytest.raises(ValueError):
        parse_events("events.exe", b"test")


def test_invalid_severity():
    content = json.dumps(
        [event(severity="UNKNOWN")]
    ).encode()

    with pytest.raises(ValueError):
        parse_events("events.json", content)


def test_invalid_json():
    with pytest.raises(ValueError):
        parse_events("events.json", b"{invalid")


def test_timeline_ingestion(service, case):
    evidence = acquire(service, case, [event()])

    engine = TimelineEngine(service)

    result = engine.ingest(evidence["id"])

    assert result["inserted"] == 1
    assert len(engine.get_timeline(case["id"])) == 1


def test_duplicate_ingestion(service, case):
    evidence = acquire(service, case, [event()])

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    result = engine.ingest(evidence["id"])

    assert result["inserted"] == 0
    assert result["duplicates"] == 1
    assert len(engine.get_timeline(case["id"])) == 1


def test_chronological_order(service, case):
    evidence = acquire(
        service,
        case,
        [
            event("2026-12-28T10:05:00Z"),
            event("2026-12-28T10:00:00Z"),
        ],
    )

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    timeline = engine.get_timeline(case["id"])

    assert timeline[0]["event_time"] < (
        timeline[1]["event_time"]
    )


def test_correlation(service, case):
    evidence = acquire(
        service,
        case,
        [
            event(),
            event(
                "2026-12-28T10:01:00Z",
                "LOGIN_SUCCESS",
            ),
        ],
    )

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    result = engine.correlate(case["id"])

    assert len(result) == 1
    assert result[0]["difference_seconds"] == 60


def test_correlation_outside_window(service, case):
    evidence = acquire(
        service,
        case,
        [
            event(),
            event(
                "2026-12-28T11:00:00Z",
                "LOGIN_SUCCESS",
            ),
        ],
    )

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    assert engine.correlate(case["id"]) == []


def test_correlation_different_sources(service, case):
    evidence = acquire(
        service,
        case,
        [
            event(),
            event(
                "2026-12-28T10:01:00Z",
                "LOGIN_SUCCESS",
                source="OTHER-HOST",
            ),
        ],
    )

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    assert engine.correlate(case["id"]) == []


def test_tampered_evidence_rejected(service, case):
    evidence = acquire(service, case, [event()])

    path = service.vault / evidence["stored_name"]

    path.write_bytes(b"Disposable tampered data")

    engine = TimelineEngine(service)

    with pytest.raises(ValueError):
        engine.ingest(evidence["id"])

    assert engine.get_timeline(case["id"]) == []


def test_timeline_case_isolation(service, case):
    evidence = acquire(service, case, [event()])

    second_case = service.create_case(
        "Other investigation", "Analyst"
    )

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    assert engine.get_timeline(second_case["id"]) == []


def test_invalid_correlation_window(service, case):
    engine = TimelineEngine(service)

    with pytest.raises(ValueError):
        engine.correlate(case["id"], 0)


def test_timeline_custody_record(service, case):
    evidence = acquire(service, case, [event()])

    engine = TimelineEngine(service)

    engine.ingest(evidence["id"])

    records = service.get_custody(evidence["id"])

    assert records[-1]["action"] == "TIMELINE_EXTRACTED"

    assert service.verify_custody(
        evidence["id"]
    )["valid"] is True


def test_complete_synthetic_dataset(service, tmp_path):
    result = generate(
        service,
        tmp_path / "synthetic",
        tmp_path / "report.json",
    )

    assert result["total_cases"] == 3
    assert result["total_evidence"] == 100
    assert result["total_timeline_events"] == 100
    assert result["total_correlations"] == 97
    assert result["integrity_verified"] == 100
    assert result["custody_verified"] == 100

    assert (tmp_path / "report.json").is_file()


def test_duplicate_generation_blocked(
    service, case, tmp_path
):
    with pytest.raises(RuntimeError):
        generate(
            service,
            tmp_path / "synthetic",
            tmp_path / "report.json",
        )
