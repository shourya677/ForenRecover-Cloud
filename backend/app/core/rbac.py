from backend.app.core.audit import record_audit

from fastapi import (
    Depends,
    HTTPException,
    Request,
)

from backend.app.core.auth_dependencies import (
    require_identity,
    require_csrf,
)

from backend.app.core.permissions import (
    Permission,
    has_permission,
)

from backend.app.services.auth_service import (
    Identity,
)


SAFE_METHODS = frozenset({
    "GET",
    "HEAD",
    "OPTIONS",
})


def require_permission(permission: Permission):

    if not isinstance(permission, Permission):
        raise ValueError(
            "Invalid permission configuration"
        )

    def dependency(
        request: Request,
        identity: Identity = Depends(
            require_identity
        ),
    ) -> Identity:

        if not has_permission(
            identity.role,
            permission,
        ):

            record_audit(
                request,
                "PERMISSION_DENIED",
                "DENIED",
                identity=identity,
                details={
                    "permission": permission.value,
                    "role": identity.role,
                    "reason": "insufficient_permission",
                },
            )

            raise HTTPException(
                status_code=403,
                detail="Insufficient permissions",
            )

        if request.method.upper() not in SAFE_METHODS:

            require_csrf(request)

        return identity

    return dependency
