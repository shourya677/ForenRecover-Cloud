import json

from datetime import datetime, timedelta, timezone
from pathlib import Path

from backend.app.core.config import (
    PROJECT_ROOT,
    SYNTHETIC_CASES,
)
from backend.app.services.forensic_service import (
    ForensicService,
)
from forensics.timeline.engine import TimelineEngine


SCENARIOS = [
    {
        "title": "Synthetic Ransomware Incident",
        "description": (
            "Controlled investigation of fictional "
            "file availability and integrity incidents."
        ),
        "count": 40,
        "source": "LAB-HOST-01",
        "events": [
            ("LOGIN_SUCCESS", "INFO"),
            ("FILE_ACCESS", "LOW"),
            ("UNEXPECTED_FILE_CHANGE", "HIGH"),
            ("FILE_UNAVAILABLE", "CRITICAL"),
            ("RECOVERY_REQUESTED", "HIGH"),
        ],
    },
    {
        "title": "Unauthorized Access Investigation",
        "description": (
            "Fictional authentication and "
            "access-control anomalies."
        ),
        "count": 30,
        "source": "LAB-HOST-02",
        "events": [
            ("LOGIN_FAILED", "MEDIUM"),
            ("LOGIN_SUCCESS", "INFO"),
            ("ACCESS_DENIED", "MEDIUM"),
            ("UNEXPECTED_SESSION", "HIGH"),
            ("SESSION_REVIEW", "INFO"),
        ],
    },
    {
        "title": "Suspicious Data Access Investigation",
        "description": (
            "Fictional abnormal access to "
            "synthetic organizational data."
        ),
        "count": 30,
        "source": "LAB-HOST-03",
        "events": [
            ("FILE_READ", "INFO"),
            ("ACCESS_POLICY_ALERT", "MEDIUM"),
            ("UNUSUAL_ACCESS_VOLUME", "HIGH"),
            ("TRANSFER_POLICY_ALERT", "HIGH"),
            ("ANALYST_REVIEW", "INFO"),
        ],
    },
]


def generate(service, source_root, report_path):
    source_root = Path(source_root)
    report_path = Path(report_path)

    if service.list_cases():
        raise RuntimeError(
            "Database already contains cases. "
            "Generation stopped to prevent duplication."
        )

    if source_root.exists() and any(source_root.iterdir()):
        raise RuntimeError(
            "Synthetic source directory is not empty."
        )

    if report_path.exists():
        raise RuntimeError("Report already exists")

    source_root.mkdir(parents=True, exist_ok=True)

    timeline = TimelineEngine(service)

    summary = {
        "dataset": "FORENRECOVER-SYNTHETIC-V1",
        "synthetic_only": True,
        "cases": [],
        "total_cases": 0,
        "total_evidence": 0,
        "total_timeline_events": 0,
        "total_correlations": 0,
        "integrity_verified": 0,
        "custody_verified": 0,
    }

    base_time = datetime(
        2026, 12, 28, 8, 0,
        tzinfo=timezone.utc
    )

    for case_index, scenario in enumerate(
        SCENARIOS, start=1
    ):
        case = service.create_case(
            scenario["title"],
            "Lab Investigator",
            scenario["description"],
        )

        case_id = case["id"]

        service.update_case_status(
            case_id, "INVESTIGATING"
        )

        case_directory = source_root / case_id

        case_directory.mkdir(exist_ok=False)

        case_summary = {
            "case_id": case_id,
            "title": scenario["title"],
            "evidence_count": 0,
            "timeline_events": 0,
            "correlations": 0,
            "integrity_verified": 0,
            "custody_verified": 0,
            "evidence": [],
        }

        for index in range(scenario["count"]):
            event_type, severity = scenario["events"][
                index % len(scenario["events"])
            ]

            timestamp = base_time + timedelta(
                hours=case_index,
                seconds=index * 45,
            )

            event = {
                "timestamp": timestamp.isoformat(),
                "event_type": event_type,
                "source": scenario["source"],
                "severity": severity,
                "description": (
                    f"Synthetic event {index + 1:03d}: "
                    f"{event_type}. "
                    "Generated for controlled testing."
                ),
            }

            filename = f"evidence_{index + 1:03d}.json"

            content = json.dumps(
                event,
                indent=2,
                sort_keys=True,
            ).encode("utf-8")

            source_file = case_directory / filename

            with source_file.open("xb") as handle:
                handle.write(content)

            evidence = service.acquire_evidence(
                case_id,
                filename,
                content,
                "Lab Investigator",
                source="Synthetic laboratory",
            )

            evidence_id = evidence["id"]

            extraction = timeline.ingest(evidence_id)

            integrity = service.verify_evidence(
                evidence_id,
                "Integrity Verifier",
            )

            custody = service.verify_custody(evidence_id)

            if not integrity["valid"]:
                raise RuntimeError(
                    f"Integrity failure: {evidence_id}"
                )

            if not custody["valid"]:
                raise RuntimeError(
                    f"Custody failure: {evidence_id}"
                )

            case_summary["evidence_count"] += 1

            case_summary["timeline_events"] += (
                extraction["inserted"]
            )

            case_summary["integrity_verified"] += 1
            case_summary["custody_verified"] += 1

            case_summary["evidence"].append({
                "evidence_id": evidence_id,
                "filename": filename,
                "sha256": evidence["sha256"],
                "size_bytes": evidence["size_bytes"],
                "custody_head": custody["head_hash"],
            })

        case_summary["correlations"] = len(
            timeline.correlate(case_id)
        )

        summary["cases"].append(case_summary)

        summary["total_cases"] += 1

        summary["total_evidence"] += (
            case_summary["evidence_count"]
        )

        summary["total_timeline_events"] += (
            case_summary["timeline_events"]
        )

        summary["total_correlations"] += (
            case_summary["correlations"]
        )

        summary["integrity_verified"] += (
            case_summary["integrity_verified"]
        )

        summary["custody_verified"] += (
            case_summary["custody_verified"]
        )

        print(
            f"[PASS] {scenario['title']}: "
            f"{case_summary['evidence_count']} evidence, "
            f"{case_summary['timeline_events']} events, "
            f"{case_summary['correlations']} correlations"
        )

    expected = {
        "total_cases": 3,
        "total_evidence": 100,
        "total_timeline_events": 100,
        "total_correlations": 97,
        "integrity_verified": 100,
        "custody_verified": 100,
    }

    for key, value in expected.items():
        if summary[key] != value:
            raise RuntimeError(
                f"Unexpected {key}: {summary[key]}"
            )

    report_path.parent.mkdir(
        parents=True, exist_ok=True
    )

    with report_path.open(
        "x", encoding="utf-8"
    ) as handle:
        json.dump(summary, handle, indent=2)

    print("\n=== SYNTHETIC DATASET SUMMARY ===")

    for key in expected:
        print(f"{key}: {summary[key]}")

    print(f"Report: {report_path}")

    return summary


if __name__ == "__main__":
    generate(
        ForensicService(),
        SYNTHETIC_CASES,
        PROJECT_ROOT / "lab" / "recovery_workspace" /
        "synthetic_dataset_report.json",
    )
