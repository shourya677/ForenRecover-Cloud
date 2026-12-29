from fastapi import Depends

from backend.app.core.permissions import Permission
from backend.app.core.rbac import require_permission
from backend.app.services.auth_service import Identity

from fastapi import APIRouter, Request

from backend.app.api.recovery import (
    read_drills,
    recovery_statistics,
)


router = APIRouter(
    prefix="/api",
    tags=["Dashboard"],
)


@router.get("/dashboard",
    dependencies=[Depends(require_permission(Permission.DASHBOARD_READ))],
)
def get_dashboard(request: Request):

    database = request.app.state.database

    with database.read() as connection:

        connection.execute("BEGIN")

        tables = (
            "cases",
            "evidence",
            "custody_records",
            "timeline_events",
            "recovery_drills",
        )

        counts = {
            table: connection.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]
            for table in tables
        }

        case_status = {
            "OPEN": 0,
            "INVESTIGATING": 0,
            "CLOSED": 0,
        }

        for row in connection.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM cases
            GROUP BY status
            """
        ):
            case_status[row["status"]] = row["total"]

        severity = {
            "INFO": 0,
            "LOW": 0,
            "MEDIUM": 0,
            "HIGH": 0,
            "CRITICAL": 0,
        }

        for row in connection.execute(
            """
            SELECT severity, COUNT(*) AS total
            FROM timeline_events
            GROUP BY severity
            """
        ):
            severity[row["severity"]] = row["total"]

        recent_cases = [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    id, title, status, investigator,
                    created_at, updated_at
                FROM cases
                ORDER BY created_at DESC, id DESC
                LIMIT 5
                """
            )
        ]

        recent_events = [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    id, case_id, evidence_id,
                    event_time, event_type, source,
                    description, severity
                FROM timeline_events
                ORDER BY event_time DESC, id DESC
                LIMIT 10
                """
            )
        ]

        custody_actions = {
            row["action"]: row["total"]
            for row in connection.execute(
                """
                SELECT action, COUNT(*) AS total
                FROM custody_records
                GROUP BY action
                """
            )
        }

        drills = read_drills(connection)

        statistics = recovery_statistics(drills)

    return {
        "counts": counts,
        "case_status": case_status,
        "timeline_severity": severity,
        "custody_actions": custody_actions,
        "recovery": statistics,
        "recent_cases": recent_cases,
        "recent_events": recent_events,
        "recent_recovery_drills": drills[-5:][::-1],
    }
