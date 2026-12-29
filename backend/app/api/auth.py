from backend.app.core.audit import record_audit

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)

from backend.app.core.auth_config import (
    SESSION_COOKIE_NAME,
    SESSION_LIFETIME,
    LOGIN_ATTEMPT_WINDOW,
)

from backend.app.core.auth_dependencies import (
    get_auth_service,
    get_session_token,
    require_trusted_origin,
    require_identity,
    require_authenticated_write,
)

from backend.app.models.auth_schemas import (
    LoginRequest,
    IdentityResponse,
    LoginResponse,
    LogoutResponse,
    LogoutAllResponse,
)

from backend.app.services.auth_service import (
    AuthenticationError,
    RateLimitError,
    Identity,
)

from backend.app.core.deployment_config import load_settings


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)

CSRF_COOKIE_NAME = "forenrecover_csrf"

COOKIE_MAX_AGE = int(
    SESSION_LIFETIME.total_seconds()
)

# Local HTTP research environment only.
COOKIE_SECURE = load_settings().cookie_secure


def identity_response(identity: Identity):

    return IdentityResponse(
        id=identity.id,
        username=identity.username,
        role=identity.role,
    )


def set_auth_cookies(response: Response, grant):

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=grant.token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/api",
    )

    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=grant.csrf_token,
        max_age=COOKIE_MAX_AGE,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="strict",
        path="/",
    )

    response.headers["Cache-Control"] = "no-store"


def clear_auth_cookies(response: Response):

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/api",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
    )

    response.delete_cookie(
        key=CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="strict",
    )

    response.headers["Cache-Control"] = "no-store"


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(require_trusted_origin)],
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
):

    service = get_auth_service(request)

    source_ip = (
        request.client.host
        if request.client is not None
        else "unknown"
    )

    try:

        grant = service.authenticate(
            username=payload.username,
            password=payload.password.get_secret_value(),
            source_ip=source_ip,
        )

    except RateLimitError:

        record_audit(
            request,
            "LOGIN_RATE_LIMIT",
            "DENIED",
            details={"reason": "rate_limit"},
        )

        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again later.",
            headers={
                "Retry-After": str(
                    int(
                        LOGIN_ATTEMPT_WINDOW.total_seconds()
                    )
                )
            },
        ) from None

    except AuthenticationError:

        record_audit(
            request,
            "LOGIN",
            "FAILURE",
            details={
                "reason": "invalid_credentials"
            },
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
        ) from None

    previous_token = request.cookies.get(
        SESSION_COOKIE_NAME
    )

    if previous_token:
        service.revoke_session(previous_token)

    set_auth_cookies(response, grant)

    record_audit(
        request,
        "LOGIN",
        "SUCCESS",
        identity=grant.identity,
        details={"role": grant.identity.role},
    )

    return LoginResponse(
        user=identity_response(grant.identity),
        csrf_token=grant.csrf_token,
        expires_at=grant.expires_at,
    )


@router.get(
    "/me",
    response_model=IdentityResponse,
)
def me(
    identity: Identity = Depends(require_identity),
):

    return identity_response(identity)


@router.post(
    "/logout",
    response_model=LogoutResponse,
)
def logout(
    request: Request,
    response: Response,
    identity: Identity = Depends(
        require_authenticated_write
    ),
):

    service = get_auth_service(request)

    service.revoke_session(
        get_session_token(request)
    )

    clear_auth_cookies(response)

    record_audit(
        request,
        "LOGOUT",
        "SUCCESS",
        identity=identity,
    )

    return LogoutResponse(
        message="Logged out successfully"
    )


@router.post(
    "/logout-all",
    response_model=LogoutAllResponse,
)
def logout_all(
    request: Request,
    response: Response,
    identity: Identity = Depends(
        require_authenticated_write
    ),
):

    service = get_auth_service(request)

    revoked = service.revoke_user_sessions(
        identity.id
    )

    clear_auth_cookies(response)

    record_audit(
        request,
        "LOGOUT_ALL",
        "SUCCESS",
        identity=identity,
        details={"sessions_revoked": revoked},
    )

    return LogoutAllResponse(
        message="All sessions revoked",
        sessions_revoked=revoked,
    )
