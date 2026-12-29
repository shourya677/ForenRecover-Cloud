from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)

from backend.app.core.audit import record_audit

from backend.app.core.permissions import Permission

from backend.app.core.rbac import require_permission

from backend.app.services.auth_service import Identity


router = APIRouter(
    prefix="/api/security",
    tags=["Security Audit"],
)


@router.get("/audit")
def list_audit_records(
    request: Request,
    identity: Identity = Depends(
        require_permission(Permission.AUDIT_READ)
    ),
    limit: Annotated[
        int,
        Query(ge=1, le=200),
    ] = 50,
    offset: Annotated[
        int,
        Query(ge=0, le=1_000_000_000),
    ] = 0,
    action: Annotated[
        str | None,
        Query(max_length=64),
    ] = None,
    outcome: Annotated[
        str | None,
        Query(max_length=16),
    ] = None,
):

    audit = request.app.state.audit_service

    try:

        result = audit.list_records(
            limit=limit,
            offset=offset,
            action=action,
            outcome=outcome,
        )

    except ValueError:

        raise HTTPException(
            status_code=422,
            detail="Invalid audit filter",
        ) from None

    record_audit(
        request,
        "AUDIT_LOGS_VIEWED",
        "SUCCESS",
        identity=identity,
    )

    return result
