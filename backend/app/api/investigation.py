from backend.app.core.audit import record_audit

from fastapi import Depends

from backend.app.core.permissions import Permission
from backend.app.core.rbac import require_permission
from backend.app.services.auth_service import Identity

from typing import Annotated

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Request,
)

from backend.app.api.cases import (
    get_service,
    require_case,
)

from backend.app.api.evidence import (
    require_evidence,
)

from backend.app.models.schemas import (
    TimelineExtractionRequest,
)


router = APIRouter(
    prefix="/api",
    tags=["Investigation"],
)


@router.get(
    "/evidence/{evidence_id}/custody",
    dependencies=[Depends(require_permission(Permission.CUSTODY_READ))],
)
def get_custody(
    evidence_id: str,
    request: Request,
):

    require_evidence(request, evidence_id)

    return get_service(request).get_custody(
        evidence_id
    )


@router.get(
    "/evidence/{evidence_id}/custody/verify",
    dependencies=[Depends(require_permission(Permission.CUSTODY_VERIFY))],
)
def verify_custody(
    evidence_id: str,
    request: Request,
):

    require_evidence(request, evidence_id)

    return get_service(request).verify_custody(
        evidence_id
    )


@router.post(
    "/evidence/{evidence_id}/timeline",
)
def extract_timeline(
    evidence_id: str,
    payload: TimelineExtractionRequest,
    request: Request,
    identity: Identity = Depends(require_permission(Permission.TIMELINE_EXTRACT)),
):

    require_evidence(request, evidence_id)

    service = get_service(request)

    evidence = service.get_evidence(evidence_id)

    case = service.get_case(evidence["case_id"])

    if case["status"] == "CLOSED":

        raise HTTPException(
            status_code=409,
            detail="Closed case cannot extract new events",
        )

    engine = request.app.state.timeline_engine

    try:

        result = engine.ingest(
            evidence_id,
            actor=identity.username,
        )

        record_audit(
            request,
            "TIMELINE_EXTRACTED",
            "SUCCESS",
            identity=getattr(request.state, "audit_identity", None),
            details={"evidence_id": evidence_id, "events_parsed": result["parsed"], "events_inserted": result["inserted"], "duplicates": result["duplicates"]},
        )
        return result

    except (ValueError, UnicodeError):

        record_audit(
            request,
            "TIMELINE_EXTRACTED",
            "FAILURE",
            identity=getattr(request.state, "audit_identity", None),
            details={"reason": "operation_failed"},
        )

        raise HTTPException(
            status_code=422,
            detail="Timeline extraction rejected",
        ) from None


@router.get(
    "/cases/{case_id}/timeline",
    dependencies=[Depends(require_permission(Permission.TIMELINE_READ))],
)
def get_timeline(
    case_id: str,
    request: Request,
):

    require_case(request, case_id)

    engine = request.app.state.timeline_engine

    return engine.get_timeline(case_id)


@router.get(
    "/cases/{case_id}/correlations",
    dependencies=[Depends(require_permission(Permission.CORRELATION_READ))],
)
def get_correlations(
    case_id: str,
    request: Request,
    window_seconds: Annotated[
        int,
        Query(ge=1, le=86400),
    ] = 300,
):

    require_case(request, case_id)

    engine = request.app.state.timeline_engine

    return engine.correlate(
        case_id,
        window_seconds=window_seconds,
    )
