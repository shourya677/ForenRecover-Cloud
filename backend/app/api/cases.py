from backend.app.core.audit import record_audit

from fastapi import Depends

from backend.app.core.permissions import Permission
from backend.app.core.rbac import require_permission
from backend.app.services.auth_service import Identity

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    status,
)

from backend.app.models.schemas import (
    CaseCreate,
    CaseListItem,
    CaseResponse,
    CaseStatusUpdate,
)


router = APIRouter(
    prefix="/api/cases",
    tags=["Cases"],
)


def get_service(request: Request):

    return request.app.state.forensic_service


def require_case(request: Request, case_id: str):

    database = request.app.state.database

    with database.read() as connection:

        exists = connection.execute(
            "SELECT 1 FROM cases WHERE id = ?",
            (case_id,),
        ).fetchone()

    if exists is None:

        raise HTTPException(
            status_code=404,
            detail="Case not found",
        )


@router.get(
    "",
    response_model=list[CaseListItem],
    dependencies=[Depends(require_permission(Permission.CASE_READ))],
)
def list_cases(request: Request):

    return get_service(request).list_cases()


@router.post(
    "",
    response_model=CaseResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_case(
    payload: CaseCreate,
    request: Request,
    identity: Identity = Depends(require_permission(Permission.CASE_CREATE)),
):

    service = get_service(request)

    try:

        result = service.create_case(
            title=payload.title,
            investigator=identity.username,
            description=payload.description,
        )

        record_audit(
            request,
            "CASE_CREATED",
            "SUCCESS",
            identity=getattr(request.state, "audit_identity", None),
            details={"case_id": result["id"]},
        )
        return result

    except ValueError:

        record_audit(
            request,
            "CASE_CREATED",
            "FAILURE",
            identity=getattr(request.state, "audit_identity", None),
            details={"reason": "operation_failed"},
        )

        raise HTTPException(
            status_code=422,
            detail="Invalid case information",
        ) from None


@router.get(
    "/{case_id}",
    response_model=CaseResponse,
    dependencies=[Depends(require_permission(Permission.CASE_READ))],
)
def get_case(
    case_id: str,
    request: Request,
):

    require_case(request, case_id)

    return get_service(request).get_case(
        case_id
    )


@router.patch(
    "/{case_id}/status",
    response_model=CaseResponse,
    dependencies=[Depends(require_permission(Permission.CASE_UPDATE))],
)
def update_case_status(
    case_id: str,
    payload: CaseStatusUpdate,
    request: Request,
):

    require_case(request, case_id)

    service = get_service(request)

    try:

        service.update_case_status(
            case_id,
            payload.status,
        )

    except ValueError:

        record_audit(
            request,
            "CASE_STATUS_UPDATED",
            "FAILURE",
            identity=getattr(request.state, "audit_identity", None),
            details={"reason": "operation_failed"},
        )

        raise HTTPException(
            status_code=409,
            detail="Invalid case status transition",
        ) from None

    result = service.get_case(case_id)

    record_audit(
        request,
        "CASE_STATUS_UPDATED",
        "SUCCESS",
        identity=getattr(request.state, "audit_identity", None),
        details={"case_id": result["id"], "status": result["status"]},
    )
    return result
