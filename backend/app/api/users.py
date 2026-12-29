from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)

from backend.app.core.permissions import Permission

from backend.app.core.rbac import require_permission

from backend.app.services.auth_service import Identity

from backend.app.services.user_management_service import (
    UserManagementService,
    UserNotFoundError,
    UserConflictError,
    UserPermissionError,
)

from backend.app.models.user_schemas import (
    UserCreateRequest,
    UserRoleUpdateRequest,
    UserStatusUpdateRequest,
    UserResponse,
    UserUpdateResponse,
)


router = APIRouter(
    prefix="/api/users",
    tags=["User Management"],
)


def get_service(request: Request):

    return UserManagementService(
        request.app.state.database
    )


def translate_error(error):

    if isinstance(error, UserPermissionError):

        return HTTPException(
            status_code=403,
            detail="Active administrator required.",
        )

    if isinstance(error, UserNotFoundError):

        return HTTPException(
            status_code=404,
            detail="User account not found.",
        )

    if isinstance(error, UserConflictError):

        return HTTPException(
            status_code=409,
            detail=str(error),
        )

    return HTTPException(
        status_code=422,
        detail="Invalid account management request.",
    )


@router.get(
    "",
    response_model=list[UserResponse],
)
def list_users(
    request: Request,
    identity: Identity = Depends(
        require_permission(
            Permission.USER_MANAGE
        )
    ),
):

    try:

        return get_service(
            request
        ).list_users(
            identity.id
        )

    except UserPermissionError as error:

        raise translate_error(error) from None


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    identity: Identity = Depends(
        require_permission(
            Permission.USER_MANAGE
        )
    ),
):

    try:

        return get_service(
            request
        ).create_user(
            identity.id,
            payload.username,
            payload.password.get_secret_value(),
            payload.role,
        )

    except (
        ValueError,
        UserConflictError,
        UserPermissionError,
    ) as error:

        raise translate_error(error) from None


@router.patch(
    "/{user_id}/role",
    response_model=UserUpdateResponse,
)
def update_user_role(
    user_id: str,
    payload: UserRoleUpdateRequest,
    request: Request,
    identity: Identity = Depends(
        require_permission(
            Permission.USER_MANAGE
        )
    ),
):

    try:

        return get_service(
            request
        ).update_role(
            identity.id,
            user_id,
            payload.role,
        )

    except (
        ValueError,
        UserNotFoundError,
        UserConflictError,
        UserPermissionError,
    ) as error:

        raise translate_error(error) from None


@router.patch(
    "/{user_id}/status",
    response_model=UserUpdateResponse,
)
def update_user_status(
    user_id: str,
    payload: UserStatusUpdateRequest,
    request: Request,
    identity: Identity = Depends(
        require_permission(
            Permission.USER_MANAGE
        )
    ),
):

    try:

        return get_service(
            request
        ).update_status(
            identity.id,
            user_id,
            payload.is_active,
        )

    except (
        ValueError,
        UserNotFoundError,
        UserConflictError,
        UserPermissionError,
    ) as error:

        raise translate_error(error) from None
