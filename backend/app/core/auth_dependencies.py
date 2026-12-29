from backend.app.core.audit import record_audit

from fastapi import HTTPException, Request

from backend.app.core.auth_config import (
    SESSION_COOKIE_NAME,
    CSRF_HEADER_NAME,
    TRUSTED_ORIGINS,
)

from backend.app.services.auth_service import (
    AuthService,
    Identity,
    AuthenticationError,
)


def get_auth_service(request: Request) -> AuthService:

    return request.app.state.auth_service


def require_trusted_origin(
    request: Request,
) -> None:

    origins = request.headers.getlist("origin")

    if (
        len(origins) != 1
        or origins[0] not in TRUSTED_ORIGINS
    ):
        record_audit(
            request,
            "CSRF_DENIED",
            "DENIED",
            identity=getattr(
                request.state,
                "audit_identity",
                None,
            ),
            details={"reason": "untrusted_origin"},
        )

        raise HTTPException(
            status_code=403,
            detail="Untrusted request origin",
        )


def get_session_token(request: Request) -> str:

    token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if not token:

        record_audit(
            request,
            "AUTHENTICATION_DENIED",
            "DENIED",
            details={"reason": "missing_session"},
        )

        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )

    return token


def require_identity(request: Request) -> Identity:

    service = get_auth_service(request)

    token = get_session_token(request)

    try:

        identity = service.resolve_session(token)

        request.state.audit_identity = identity

        return identity

    except AuthenticationError:

        record_audit(
            request,
            "AUTHENTICATION_DENIED",
            "DENIED",
            details={"reason": "invalid_session"},
        )

        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        ) from None


def require_csrf(request: Request) -> None:

    require_trusted_origin(request)

    token = get_session_token(request)

    service = get_auth_service(request)

    csrf_headers = request.headers.getlist(
        CSRF_HEADER_NAME
    )

    if (
        len(csrf_headers) != 1
        or not service.validate_csrf(
            token,
            csrf_headers[0],
        )
    ):
        record_audit(
            request,
            "CSRF_DENIED",
            "DENIED",
            identity=getattr(
                request.state,
                "audit_identity",
                None,
            ),
            details={"reason": "invalid_csrf"},
        )

        raise HTTPException(
            status_code=403,
            detail="CSRF verification failed",
        )


def require_authenticated_write(
    request: Request,
) -> Identity:

    identity = require_identity(request)

    require_csrf(request)

    return identity
