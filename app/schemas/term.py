from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _ensure_aware_datetime(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


class TermCreate(BaseModel):
    """Input schema for creating a new terms of service document."""

    title: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Terms document title",
    )
    content: str = Field(
        ...,
        min_length=1,
        description="Full terms of service document text",
    )
    effective_at: datetime = Field(
        ...,
        description="Effective timestamp (ISO 8601 with timezone)",
    )
    is_active: bool = Field(
        default=False,
        description="Whether this term should immediately become the active term",
    )

    @field_validator("effective_at")
    @classmethod
    def validate_effective_at(cls, value: datetime) -> datetime:
        result = _ensure_aware_datetime(value)
        assert result is not None
        return result


class TermUpdate(BaseModel):
    """Input schema for updating an existing terms of service document."""

    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="Updated terms document title",
    )
    content: str | None = Field(
        default=None,
        min_length=1,
        description="Updated full document text",
    )
    effective_at: datetime | None = Field(
        default=None,
        description="Updated effective timestamp (ISO 8601 with timezone)",
    )
    is_active: bool | None = Field(
        default=None,
        description="Updated active flag (setting true replaces the current active term; active term cannot be switched to false directly)",
    )

    @field_validator("effective_at")
    @classmethod
    def validate_effective_at(cls, value: datetime | None) -> datetime | None:
        return _ensure_aware_datetime(value)


class TermRead(BaseModel):
    """Output schema representing a terms of service document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str | None = None
    effective_at: datetime
    is_active: bool
    acceptances_count: int = 0
    created_at: datetime
    updated_at: datetime
    created_by: str | None = None
    updated_by: str | None = None
