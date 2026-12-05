"""Shared Pydantic schemas."""

from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    """Standard paginated collection response envelope."""

    items: list[T]
    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class ErrorItem(BaseModel):
    """Individual validation or field-level error detail."""

    field: str | None = None
    message: str
    type: str


class ErrorBody(BaseModel):
    """Standard error payload."""

    code: str
    message: str
    details: list[ErrorItem] = Field(default_factory=list)


class ErrorResponse(BaseModel):
    """Consistent top-level API error envelope."""

    error: ErrorBody
    request_id: str | None = None
