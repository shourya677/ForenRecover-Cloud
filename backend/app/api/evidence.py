from backend.app.core.audit import record_audit

from fastapi import Depends

from backend.app.core.permissions import Permission
from backend.app.core.rbac import require_permission
from backend.app.services.auth_service import Identity

from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)

from pydantic import BaseModel

from backend.app.core.config import MAX_EVIDENCE_SIZE

from backend.app.api.cases import (
    get_service,
    require_case,
)

from backend.app.models.schemas import (
    EvidenceVerificationRequest,
)


router = APIRouter(
    prefix="/api",
    tags=["Evidence"],
)


class EvidenceResponse(BaseModel):

    id: str
    case_id: str
    original_name: str
    sha256: str
    size_bytes: int
    source: str
    acquired_by: str
    acquired_at: str


class EvidenceIntegrityResponse(BaseModel):

    evidence_id: str
    valid: bool
    expected_sha256: str
    actual_sha256: str | None
    expected_size: int
    actual_size: int | None
    status: Literal["VERIFIED", "TAMPERED"]


def require_evidence(
    request: Request,
    evidence_id: str,
):

    database = request.app.state.database

    with database.read() as connection:

        exists = connection.execute(
            "SELECT 1 FROM evidence WHERE id = ?",
            (evidence_id,),
        ).fetchone()

    if exists is None:

        raise HTTPException(
            status_code=404,
            detail="Evidence not found",
        )


def validate_text(value, field):

    value = value.strip()

    if not value or len(value) > 255:

        raise HTTPException(
            status_code=422,
            detail=f"Invalid {field}",
        )

    return value


@router.get(
    "/cases/{case_id}/evidence",
    response_model=list[EvidenceResponse],
    dependencies=[Depends(require_permission(Permission.EVIDENCE_READ))],
)
def list_evidence(
    case_id: str,
    request: Request,
):

    require_case(request, case_id)

    return get_service(request).list_evidence(
        case_id
    )


@router.post(
    "/cases/{case_id}/evidence",
    response_model=EvidenceResponse,
    status_code=201,
)
def acquire_evidence(
    case_id: str,
    request: Request,
    file: Annotated[UploadFile, File()],
    actor: Annotated[
        str,
        Form(min_length=1, max_length=255),
    ],
    source: Annotated[
        str,
        Form(min_length=1, max_length=255),
    ] = "Synthetic laboratory",
    identity: Identity = Depends(require_permission(Permission.EVIDENCE_ACQUIRE)),
):

    try:

        require_case(request, case_id)

        service = get_service(request)

        case = service.get_case(case_id)

        if case["status"] == "CLOSED":

            raise HTTPException(
                status_code=409,
                detail="Closed cases cannot acquire evidence",
            )

        actor = validate_text(actor, "actor")
        source = validate_text(source, "source")

        if not file.filename:

            raise HTTPException(
                status_code=422,
                detail="Evidence filename is required",
            )

        if (
            file.size is not None
            and file.size > MAX_EVIDENCE_SIZE
        ):

            raise HTTPException(
                status_code=413,
                detail="Evidence exceeds maximum size",
            )

        content = file.file.read(
            MAX_EVIDENCE_SIZE + 1
        )

        if len(content) > MAX_EVIDENCE_SIZE:

            raise HTTPException(
                status_code=413,
                detail="Evidence exceeds maximum size",
            )

        if not content:

            raise HTTPException(
                status_code=422,
                detail="Empty evidence upload",
            )

        try:

            result = service.acquire_evidence(
                case_id=case_id,
                original_name=file.filename,
                content=content,
                actor=identity.username,
                source=source,
            )

            record_audit(
                request,
                "EVIDENCE_ACQUIRED",
                "SUCCESS",
                identity=getattr(request.state, "audit_identity", None),
                details={"case_id": result["case_id"], "evidence_id": result["id"]},
            )
            return result

        except ValueError:

            record_audit(
                request,
                "EVIDENCE_ACQUIRED",
                "FAILURE",
                identity=getattr(request.state, "audit_identity", None),
                details={"reason": "operation_failed"},
            )

            raise HTTPException(
                status_code=422,
                detail="Evidence acquisition rejected",
            ) from None

    finally:

        file.file.close()


@router.get(
    "/evidence/{evidence_id}",
    response_model=EvidenceResponse,
    dependencies=[Depends(require_permission(Permission.EVIDENCE_READ))],
)
def get_evidence(
    evidence_id: str,
    request: Request,
):

    require_evidence(request, evidence_id)

    return get_service(request).get_evidence(
        evidence_id
    )


@router.post(
    "/evidence/{evidence_id}/verify",
    response_model=EvidenceIntegrityResponse,
)
def verify_evidence(
    evidence_id: str,
    payload: EvidenceVerificationRequest,
    request: Request,
    identity: Identity = Depends(require_permission(Permission.EVIDENCE_VERIFY)),
):

    require_evidence(request, evidence_id)

    try:

        result = get_service(request).verify_evidence(
            evidence_id,
            identity.username,
        )

        record_audit(
            request,
            "EVIDENCE_VERIFIED",
            "SUCCESS" if result["valid"] else "FAILURE",
            identity=getattr(request.state, "audit_identity", None),
            details={"evidence_id": result["evidence_id"], "valid": result["valid"], "status": result["status"]},
        )
        return result

    except ValueError:

        record_audit(
            request,
            "EVIDENCE_VERIFIED",
            "FAILURE",
            identity=getattr(request.state, "audit_identity", None),
            details={"reason": "operation_failed"},
        )

        raise HTTPException(
            status_code=422,
            detail="Evidence verification rejected",
        ) from None
