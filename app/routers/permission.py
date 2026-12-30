from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession, require_permission
from app.core.messages import CommonMsg
from app.models.user import User
from app.schemas.permission import PermissionRead
from app.schemas.response import ApiResponse, ok
from app.services.role_service import RoleService

router = APIRouter(prefix="/api/v1/permissions", tags=["Permissions"])


@router.get(
    "",
    response_model=ApiResponse[list[PermissionRead]],
    status_code=status.HTTP_200_OK,
    summary="List all system permissions (Read-Only)",
)
async def list_permissions(
    db: DbSession,
    _current_user: Annotated[User, Depends(require_permission("permission:list"))],
    q: Annotated[
        str | None,
        Query(description="Search permissions by code or description"),
    ] = None,
) -> ApiResponse[list[PermissionRead]]:
    service = RoleService(db)
    permissions = await service.list_all_permissions(search=q)
    return ok(data=permissions, message=CommonMsg.SUCCESS)
