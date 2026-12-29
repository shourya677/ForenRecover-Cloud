from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


CaseStatus = Literal[
    "OPEN",
    "INVESTIGATING",
    "CLOSED",
]


class RequestModel(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        strict=True,
    )


class CaseCreate(RequestModel):

    title: str = Field(
        min_length=1,
        max_length=255,
    )

    investigator: str = Field(
        min_length=1,
        max_length=255,
    )

    description: str = Field(
        default="",
        max_length=2000,
    )


class CaseStatusUpdate(RequestModel):

    status: CaseStatus


class CaseResponse(BaseModel):

    id: str
    title: str
    description: str
    investigator: str
    status: CaseStatus
    created_at: str
    updated_at: str


class CaseListItem(CaseResponse):

    evidence_count: int = Field(ge=0)


class EvidenceVerificationRequest(RequestModel):

    actor: str = Field(
        min_length=1,
        max_length=255,
    )


class TimelineExtractionRequest(RequestModel):

    actor: str = Field(
        default="Timeline Engine",
        min_length=1,
        max_length=255,
    )
