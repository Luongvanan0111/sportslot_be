from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession, require_permission
from app.core.messages import CommonMsg, RoleMsg
from app.models.user import User
from app.schemas.response import ApiResponse, ok
from app.schemas.role import (
    RoleCreate,
    RolePermissionsAssign,
    RoleRead,
    RoleUpdate,
    RoleWithPermissionsRead,
)
from app.services.role_service import RoleService

router = APIRouter(prefix="/api/v1/roles", tags=["Roles"])


@router.get(
    "",
    response_model=ApiResponse[list[RoleRead]],
    status_code=status.HTTP_200_OK,
    summary="List roles with active user counts",
)
async def list_roles(
    db: DbSession,
    _current_user: Annotated[User, Depends(require_permission("role:list"))],
    q: Annotated[
        str | None,
        Query(description="Search roles by name or description"),
    ] = None,
) -> ApiResponse[list[RoleRead]]:
    service = RoleService(db)
    roles = await service.list_roles(search=q)
    return ok(data=roles, message=CommonMsg.SUCCESS)


@router.get(
    "/{role_id}",
    response_model=ApiResponse[RoleWithPermissionsRead],
    status_code=status.HTTP_200_OK,
    summary="Get role details with assigned permissions",
)
async def get_role_detail(
    role_id: int,
    db: DbSession,
    _current_user: Annotated[User, Depends(require_permission("role:list"))],
) -> ApiResponse[RoleWithPermissionsRead]:
    service = RoleService(db)
    role = await service.get_role_detail(role_id)
    return ok(data=role, message=CommonMsg.SUCCESS)


@router.post(
    "",
    response_model=ApiResponse[RoleWithPermissionsRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new custom role",
)
async def create_role(
    payload: RoleCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role:create"))],
) -> ApiResponse[RoleWithPermissionsRead]:
    service = RoleService(db)
    role = await service.create_role(payload, actor=current_user.username)
    return ok(
        data=role,
        message=RoleMsg.ROLE_CREATED,
        status_code=status.HTTP_201_CREATED,
    )


@router.put(
    "/{role_id}",
    response_model=ApiResponse[RoleRead],
    status_code=status.HTTP_200_OK,
    summary="Update custom role name and description",
)
async def update_role(
    role_id: int,
    payload: RoleUpdate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role:update"))],
) -> ApiResponse[RoleRead]:
    service = RoleService(db)
    role = await service.update_role(role_id, payload, actor=current_user.username)
    return ok(data=role, message=RoleMsg.ROLE_UPDATED)


@router.delete(
    "/{role_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Soft delete a custom role",
)
async def delete_role(
    role_id: int,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role:delete"))],
) -> ApiResponse[None]:
    service = RoleService(db)
    await service.delete_role(role_id, actor=current_user.username)
    return ok(data=None, message=RoleMsg.ROLE_DELETED)


@router.put(
    "/{role_id}/permissions",
    response_model=ApiResponse[RoleWithPermissionsRead],
    status_code=status.HTTP_200_OK,
    summary="Sync permissions assigned to a role",
)
async def update_role_permissions(
    role_id: int,
    payload: RolePermissionsAssign,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("role:update"))],
) -> ApiResponse[RoleWithPermissionsRead]:
    service = RoleService(db)
    role = await service.sync_permissions(role_id, payload, actor=current_user.username)
    return ok(data=role, message=RoleMsg.ROLE_PERMISSIONS_UPDATED)
