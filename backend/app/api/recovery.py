from fastapi import Depends

from backend.app.core.permissions import Permission
from backend.app.core.rbac import require_permission
from backend.app.services.auth_service import Identity

import json
import math

from fastapi import APIRouter, HTTPException, Request

from backend.app.core.config import PROJECT_ROOT


router = APIRouter(
    prefix="/api",
    tags=["Recovery"],
)

REPORTS_DIRECTORY = PROJECT_ROOT / "reports"

PUBLIC_DETAIL_FIELDS = (
    "synthetic_only",
    "repository_integrity",
    "network_isolated",
    "temporary_password_cleanup",
    "missing_files",
    "modified_files",
    "unexpected_files",
    "success_rate",
    "simulation",
    "repository_check_seconds",
    "restore_and_verify_seconds",
    "guest_recovery_seconds",
    "measurement_source",
    "guest_report_imported",
    "guest_report_hash_verified_on_host",
    "rto_clock_uncertainty",
)


def serialize_drill(row):

    item = dict(row)

    try:
        details = json.loads(item["details"])

        if not isinstance(details, dict):
            raise ValueError("Invalid details")

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=500,
            detail="Invalid recovery record",
        ) from None

    expected = item["files_expected"]

    return {
        "id": item["id"],
        "case_id": item["case_id"],
        "case_title": item["case_title"],
        "snapshot_id": item["snapshot_id"],
        "started_at": item["started_at"],
        "completed_at": item["completed_at"],
        "status": item["status"],
        "files_expected": expected,
        "files_verified": item["files_verified"],
        "rpo_seconds": item["rpo_seconds"],
        "rto_seconds": item["rto_seconds"],
        "rpo_definition": "Recovery point age",
        "rto_definition": (
            "Nominal incident-to-verification duration"
        ),
        "success_rate": (
            round(item["files_verified"] / expected * 100, 4)
            if expected > 0
            else None
        ),
        "details": {
            key: details[key]
            for key in PUBLIC_DETAIL_FIELDS
            if key in details
        },
    }


def read_drills(connection):

    rows = connection.execute(
        """
        SELECT
            recovery_drills.*,
            cases.title AS case_title
        FROM recovery_drills
        JOIN cases
            ON cases.id = recovery_drills.case_id
        ORDER BY recovery_drills.started_at,
                 recovery_drills.id
        """
    ).fetchall()

    return [serialize_drill(row) for row in rows]


def average(values):

    numbers = [
        value
        for value in values
        if isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    ]

    return (
        round(sum(numbers) / len(numbers), 6)
        if numbers
        else None
    )


def recovery_statistics(drills):

    verified = [
        drill for drill in drills
        if drill["status"] == "VERIFIED"
    ]

    expected = sum(
        drill["files_expected"] for drill in drills
    )

    restored = sum(
        drill["files_verified"] for drill in drills
    )

    return {
        "total_drills": len(drills),
        "successful_drills": len(verified),
        "unsuccessful_drills": sum(
            drill["status"] == "FAILED"
            for drill in drills
        ),
        "files_expected": expected,
        "files_verified": restored,
        "success_rate": (
            round(restored / expected * 100, 4)
            if expected > 0
            else None
        ),
        "average_rpo_seconds": average([
            drill["rpo_seconds"]
            for drill in verified
        ]),
        "average_nominal_rto_seconds": average([
            drill["rto_seconds"]
            for drill in verified
        ]),
        "average_restore_and_verify_seconds": average([
            drill["details"].get(
                "restore_and_verify_seconds"
            )
            for drill in verified
        ]),
        "average_guest_recovery_seconds": average([
            drill["details"].get(
                "guest_recovery_seconds"
            )
            for drill in verified
        ]),
        "rto_clock_uncertainty": any(
            drill["details"].get(
                "rto_clock_uncertainty"
            ) is True
            for drill in verified
        ),
        "measurement_notes": [
            "RPO represents recovery point age.",
            "RTO is a nominal cross-system duration.",
            "Guest recovery duration is distinct from RTO.",
            "Historical guest results were operator-transcribed.",
        ],
    }


@router.get("/recovery/drills",
    dependencies=[Depends(require_permission(Permission.RECOVERY_READ))],
)
def list_drills(request: Request):

    with request.app.state.database.read() as connection:
        return read_drills(connection)


@router.get("/recovery/statistics",
    dependencies=[Depends(require_permission(Permission.RECOVERY_READ))],
)
def get_statistics(request: Request):

    with request.app.state.database.read() as connection:
        return recovery_statistics(
            read_drills(connection)
        )


@router.get("/recovery/drills/{drill_id}",
    dependencies=[Depends(require_permission(Permission.RECOVERY_READ))],
)
def get_drill(drill_id: str, request: Request):

    with request.app.state.database.read() as connection:

        row = connection.execute(
            """
            SELECT
                recovery_drills.*,
                cases.title AS case_title
            FROM recovery_drills
            JOIN cases
                ON cases.id = recovery_drills.case_id
            WHERE recovery_drills.id = ?
            """,
            (drill_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail="Recovery drill not found",
        )

    return serialize_drill(row)


@router.get("/reports/acceptance",
    dependencies=[Depends(require_permission(Permission.REPORT_READ))],
)
def get_acceptance_report():

    path = (
        REPORTS_DIRECTORY
        / "recovery_acceptance_report.json"
    )

    if not path.is_file():
        raise HTTPException(
            status_code=404,
            detail="Acceptance report not available",
        )

    try:
        report = json.loads(
            path.read_text(encoding="utf-8-sig")
        )

        if not isinstance(report, dict):
            raise ValueError("Invalid report")

    except (OSError, ValueError):
        raise HTTPException(
            status_code=500,
            detail="Acceptance report unavailable",
        ) from None

    allowed = (
        "project",
        "phase",
        "generated_at",
        "status",
        "synthetic_only",
        "checks_passed",
        "database_counts",
        "evidence_verified",
        "custody_chains_verified",
        "custody_records_verified",
        "recovery_drills_verified",
        "recovery_files_verified",
        "recovery_success_rate",
        "incident_impact",
        "formal_recovery_report_sha256",
        "limitations",
    )

    return {
        "report_type": "HISTORICAL_ACCEPTANCE",
        **{
            key: report[key]
            for key in allowed
            if key in report
        },
    }
