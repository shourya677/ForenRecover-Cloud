from pydantic import (
    BaseModel,
    Field,
    SecretStr,
)

from backend.app.models.auth_schemas import (
    AuthRequestModel,
    Role,
)


class UserCreateRequest(AuthRequestModel):

    username: str = Field(
        min_length=3,
        max_length=64,
    )

    password: SecretStr = Field(
        min_length=12,
        max_length=128,
    )

    role: Role


class UserRoleUpdateRequest(AuthRequestModel):

    role: Role


class UserStatusUpdateRequest(AuthRequestModel):

    is_active: bool


class UserResponse(BaseModel):

    id: str

    username: str

    role: Role

    is_active: bool

    created_at: str

    updated_at: str


class UserUpdateResponse(BaseModel):

    user: UserResponse

    changed: bool

    sessions_revoked: int = Field(ge=0)
