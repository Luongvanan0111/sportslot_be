from pydantic import BaseModel, ConfigDict


class PermissionRead(BaseModel):
    """Schema thông tin quyền hạn kỹ thuật (Read-Only)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    description: str | None = None
