import logging

from fastapi import Request

from backend.app.services.auth_service import Identity


logger = logging.getLogger(
    "forenrecover.security.audit"
)


def record_audit(
    request: Request,
    action: str,
    outcome: str,
    *,
    identity: Identity | None = None,
    details: dict | None = None,
) -> bool:

    source_ip = (
        request.client.host
        if request.client is not None
        else ""
    )

    user_id = (
        identity.id
        if identity is not None
        else None
    )

    try:

        request.app.state.audit_service.record(
            action,
            outcome,
            user_id=user_id,
            source_ip=source_ip,
            details=details,
        )

    except Exception:

        logger.error(
            "Security audit persistence failed"
        )

        return False

    return True
