from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.permission import PermissionRead


class RoleCreate(BaseModel):
    """Schema dữ liệu đầu vào để tạo vai trò mới."""

    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique role name (e.g., cashier, staff, moderator)",
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="Brief description of the role's purpose",
    )


class RoleUpdate(BaseModel):
    """Schema dữ liệu đầu vào để cập nhật thông tin vai trò."""

    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description="New role name",
    )
    description: str | None = Field(
        default=None,
        max_length=500,
        description="New role description",
    )


class RolePermissionsAssign(BaseModel):
    """Schema đồng bộ toàn bộ danh sách quyền hạn cho vai trò."""

    permission_ids: list[int] = Field(
        default_factory=list,
        description="List of permission IDs assigned to the role",
    )


class RoleRead(BaseModel):
    """Schema thông tin vai trò trả về trong danh sách."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None = None
    is_system: bool = False
    user_count: int = 0
    permission_count: int = 0
    created_at: datetime


class RoleWithPermissionsRead(RoleRead):
    """Schema chi tiết vai trò kèm danh sách quyền hạn đã cấp."""

    permissions: list[PermissionRead] = []
