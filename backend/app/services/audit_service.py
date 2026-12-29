import ipaddress
import json
import re

from datetime import datetime, timezone


ACTIONS = frozenset({
    "LOGIN",
    "LOGIN_RATE_LIMIT",
    "LOGOUT",
    "LOGOUT_ALL",
    "AUTHENTICATION_DENIED",
    "PERMISSION_DENIED",
    "CSRF_DENIED",
    "CASE_CREATED",
    "CASE_STATUS_UPDATED",
    "EVIDENCE_ACQUIRED",
    "EVIDENCE_VERIFIED",
    "TIMELINE_EXTRACTED",
    "USER_CREATED",
    "USER_ROLE_UPDATED",
    "USER_STATUS_UPDATED",
    "AUDIT_LOGS_VIEWED",
})

OUTCOMES = frozenset({
    "SUCCESS",
    "FAILURE",
    "DENIED",
})

ROLES = frozenset({
    "ADMIN",
    "ANALYST",
    "VIEWER",
})

STATUSES = frozenset({
    "OPEN",
    "INVESTIGATING",
    "CLOSED",
    "VERIFIED",
    "TAMPERED",
})

REASONS = frozenset({
    "invalid_credentials",
    "rate_limit",
    "missing_session",
    "invalid_session",
    "insufficient_permission",
    "invalid_csrf",
    "untrusted_origin",
    "invalid_request",
    "integrity_failure",
    "operation_failed",
})

IDENTIFIER = re.compile(
    r"^(?:CASE|EVD|EVID|EVT|USR)-[a-f0-9]{32,64}$"
)

PERMISSION = re.compile(
    r"^[a-z_]+:[a-z_]+$"
)


def sanitize_source_ip(value):

    if not isinstance(value, str):
        return ""

    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return ""


def sanitize_details(details):

    if details is None:
        return {}

    if not isinstance(details, dict):
        raise ValueError(
            "Audit details must be a dictionary"
        )

    sanitized = {}

    for key, value in details.items():

        if key in {
            "case_id",
            "evidence_id",
            "target_user_id",
        }:

            if not (
                isinstance(value, str)
                and IDENTIFIER.fullmatch(value)
            ):
                raise ValueError(
                    "Invalid audit identifier"
                )

        elif key in {
            "role",
            "previous_role",
            "new_role",
        }:

            if not (
                isinstance(value, str)
                and value in ROLES
            ):
                raise ValueError(
                    "Invalid audit role"
                )

        elif key in {
            "status",
            "previous_status",
            "new_status",
        }:

            if not (
                isinstance(value, str)
                and value in STATUSES
            ):
                raise ValueError(
                    "Invalid audit status"
                )

        elif key == "reason":

            if not (
                isinstance(value, str)
                and value in REASONS
            ):
                raise ValueError(
                    "Invalid audit reason"
                )

        elif key == "permission":

            if not (
                isinstance(value, str)
                and len(value) <= 64
                and PERMISSION.fullmatch(value)
            ):
                raise ValueError(
                    "Invalid audit permission"
                )

        elif key in {
            "sessions_revoked",
            "events_inserted",
            "events_parsed",
            "duplicates",
        }:

            if (
                type(value) is not int
                or value < 0
                or value > 1_000_000_000
            ):
                raise ValueError(
                    "Invalid audit count"
                )

        elif key in {
            "valid",
            "is_active",
        }:

            if type(value) is not bool:
                raise ValueError(
                    "Invalid audit boolean"
                )

        else:

            raise ValueError(
                "Unsupported audit metadata field"
            )

        sanitized[key] = value

    return sanitized


class AuditService:

    def __init__(self, database):

        self.database = database

    def record(
        self,
        action,
        outcome,
        *,
        user_id=None,
        source_ip="",
        details=None,
    ):

        if not (
            isinstance(action, str)
            and action in ACTIONS
        ):
            raise ValueError(
                "Unsupported audit action"
            )

        if not (
            isinstance(outcome, str)
            and outcome in OUTCOMES
        ):
            raise ValueError(
                "Unsupported audit outcome"
            )

        if user_id is not None:

            if not (
                isinstance(user_id, str)
                and IDENTIFIER.fullmatch(user_id)
                and user_id.startswith("USR-")
            ):
                raise ValueError(
                    "Invalid audit user identifier"
                )

        metadata = sanitize_details(details)

        timestamp = datetime.now(
            timezone.utc
        ).isoformat(timespec="microseconds")

        encoded = json.dumps(
            metadata,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

        with self.database.transaction() as conn:

            cursor = conn.execute(
                """
                INSERT INTO security_audit_logs (
                    user_id,
                    action,
                    outcome,
                    timestamp,
                    source_ip,
                    details
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    action,
                    outcome,
                    timestamp,
                    sanitize_source_ip(source_ip),
                    encoded,
                ),
            )

            return cursor.lastrowid

    def list_records(
        self,
        *,
        limit=50,
        offset=0,
        action=None,
        outcome=None,
    ):

        if type(limit) is not int or not (
            1 <= limit <= 200
        ):
            raise ValueError(
                "Limit must be between 1 and 200"
            )

        if type(offset) is not int or offset < 0:
            raise ValueError(
                "Offset must be non-negative"
            )

        conditions = []
        parameters = []

        if action is not None:

            if not (
                isinstance(action, str)
                and action in ACTIONS
            ):
                raise ValueError(
                    "Unsupported audit action"
                )

            conditions.append("action = ?")
            parameters.append(action)

        if outcome is not None:

            if not (
                isinstance(outcome, str)
                and outcome in OUTCOMES
            ):
                raise ValueError(
                    "Unsupported audit outcome"
                )

            conditions.append("outcome = ?")
            parameters.append(outcome)

        where = (
            " WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        with self.database.read() as conn:

            conn.execute("BEGIN")

            total = conn.execute(
                "SELECT COUNT(*) "
                "FROM security_audit_logs" + where,
                parameters,
            ).fetchone()[0]

            rows = conn.execute(
                """
                SELECT
                    id,
                    user_id,
                    action,
                    outcome,
                    timestamp,
                    source_ip,
                    details
                FROM security_audit_logs
                """
                + where
                + " ORDER BY id DESC LIMIT ? OFFSET ?",
                [*parameters, limit, offset],
            ).fetchall()

        records = []

        for row in rows:

            item = dict(row)

            item["details"] = json.loads(
                item["details"]
            )

            records.append(item)

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": records,
        }
