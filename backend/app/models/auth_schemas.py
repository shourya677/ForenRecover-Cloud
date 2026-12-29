from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
)


Role = Literal[
    "ADMIN",
    "ANALYST",
    "VIEWER",
]


class AuthRequestModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        str_strip_whitespace=False,
        hide_input_in_errors=True,
    )


class LoginRequest(AuthRequestModel):

    username: str = Field(
        min_length=1,
        max_length=128,
    )

    password: SecretStr = Field(
        min_length=1,
        max_length=128,
    )


class IdentityResponse(BaseModel):

    id: str
    username: str
    role: Role


class LoginResponse(BaseModel):

    user: IdentityResponse
    csrf_token: str
    expires_at: str


class LogoutResponse(BaseModel):

    message: str


class LogoutAllResponse(BaseModel):

    message: str
    sessions_revoked: int = Field(ge=0)
