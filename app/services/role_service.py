from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.messages import RoleMsg
from app.models.role import Permission, Role
from app.repositories.role_repo import RoleRepository
from app.schemas.permission import PermissionRead
from app.schemas.role import (
    RoleCreate,
    RolePermissionsAssign,
    RoleRead,
    RoleUpdate,
    RoleWithPermissionsRead,
)
from app.utils.enums import RoleEnum

SYSTEM_ROLE_NAMES: frozenset[str] = frozenset(
    {
        RoleEnum.ADMIN.value,
        RoleEnum.OWNER.value,
        RoleEnum.USER.value,
    }
)


class RoleService:
    """Tầng xử lý nghiệp vụ quản lý Vai trò & Quyền hạn (RBAC)."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.role_repo = RoleRepository(db)

    @staticmethod
    def _is_system_role(role_name: str) -> bool:
        return role_name.strip().lower() in SYSTEM_ROLE_NAMES

    @staticmethod
    def _active_permissions(permissions: list[Permission]) -> list[PermissionRead]:
        active = [p for p in permissions if not p.delete_flag]
        active.sort(key=lambda p: p.code)
        return [PermissionRead.model_validate(p) for p in active]

    def _to_role_read(
        self,
        role: Role,
        user_count: int,
        all_permissions_count: int | None = None,
    ) -> RoleRead:
        is_admin = role.name.strip().lower() == RoleEnum.ADMIN.value
        if is_admin and all_permissions_count is not None:
            perm_count = all_permissions_count
        else:
            perm_count = len([p for p in role.permissions if not p.delete_flag])

        return RoleRead(
            id=role.id,
            name=role.name,
            description=role.description,
            is_system=self._is_system_role(role.name),
            user_count=user_count,
            permission_count=perm_count,
            created_at=role.created_at,
        )

    async def list_roles(self, search: str | None = None) -> list[RoleRead]:
        """Lấy danh sách toàn bộ vai trò kèm số người dùng và trạng thái hệ thống."""
        rows = await self.role_repo.list_roles_with_user_counts(search=search)
        all_perms = await self.role_repo.get_all_permissions()
        total_perms = len(all_perms)

        return [
            self._to_role_read(role, user_count, all_permissions_count=total_perms)
            for role, user_count in rows
        ]

    async def get_role_detail(self, role_id: int) -> RoleWithPermissionsRead:
        """Lấy thông tin chi tiết một vai trò kèm mảng permissions đã cấp."""
        role = await self.role_repo.get_by_id(role_id)
        if not role:
            raise NotFoundError(RoleMsg.ROLE_NOT_FOUND)

        user_count = await self.role_repo.count_active_users_for_role(role.id)

        if role.name.strip().lower() == RoleEnum.ADMIN.value:
            all_perms = await self.role_repo.get_all_permissions()
            permissions = [PermissionRead.model_validate(p) for p in all_perms]
        else:
            permissions = self._active_permissions(role.permissions)

        return RoleWithPermissionsRead(
            id=role.id,
            name=role.name,
            description=role.description,
            is_system=self._is_system_role(role.name),
            user_count=user_count,
            permission_count=len(permissions),
            created_at=role.created_at,
            permissions=permissions,
        )

    async def create_role(
        self, payload: RoleCreate, actor: str
    ) -> RoleWithPermissionsRead:
        """Tạo mới vai trò tùy biến."""
        clean_name = payload.name.strip().lower()
        if not clean_name:
            raise BadRequestError(RoleMsg.ROLE_NAME_REQUIRED)

        clean_desc = (
            payload.description.strip()
            if payload.description is not None and payload.description.strip()
            else None
        )

        # Kiểm tra trùng tên với vai trò đang hoạt động (delete_flag = False)
        existing_active = await self.role_repo.get_by_name_ci(clean_name)
        if existing_active:
            raise ConflictError(RoleMsg.ROLE_NAME_EXISTS)

        # Luôn tạo bản ghi mới (kể cả khi trước đó có bản ghi cùng tên đã xóa mềm)
        role = await self.role_repo.create_role(
            name=clean_name,
            description=clean_desc,
            created_by=actor,
        )

        await self.db.refresh(role, attribute_names=["permissions"])
        return await self.get_role_detail(role.id)

    async def update_role(
        self, role_id: int, payload: RoleUpdate, actor: str
    ) -> RoleRead:
        """Cập nhật tên và mô tả cho vai trò tùy biến (chặn sửa 3 vai trò lõi)."""
        role = await self.role_repo.get_by_id(role_id)
        if not role:
            raise NotFoundError(RoleMsg.ROLE_NOT_FOUND)

        if self._is_system_role(role.name):
            raise BadRequestError(RoleMsg.SYSTEM_ROLE_PROTECTED)

        new_name: str | None = None
        if "name" in payload.model_fields_set and payload.name is not None:
            cleaned = payload.name.strip().lower()
            if not cleaned:
                raise BadRequestError(RoleMsg.ROLE_NAME_REQUIRED)
            if cleaned != role.name.lower():
                conflict = await self.role_repo.get_by_name_ci(
                    cleaned, exclude_id=role.id
                )
                if conflict:
                    raise ConflictError(RoleMsg.ROLE_NAME_EXISTS)
                new_name = cleaned

        update_desc = "description" in payload.model_fields_set
        new_desc = (
            payload.description.strip()
            if payload.description is not None and payload.description.strip()
            else None
        )

        updated_role = await self.role_repo.update_role(
            role,
            name=new_name,
            description=new_desc,
            update_description=update_desc,
            updated_by=actor,
        )
        user_count = await self.role_repo.count_active_users_for_role(updated_role.id)
        return self._to_role_read(updated_role, user_count)

    async def delete_role(self, role_id: int, actor: str) -> None:
        """Xóa mềm vai trò tùy biến (chặn xóa role lõi hoặc role đang có người dùng)."""
        role = await self.role_repo.get_by_id(role_id)
        if not role:
            raise NotFoundError(RoleMsg.ROLE_NOT_FOUND)

        if self._is_system_role(role.name):
            raise BadRequestError(RoleMsg.SYSTEM_ROLE_PROTECTED)

        user_count = await self.role_repo.count_active_users_for_role(role.id)
        if user_count > 0:
            raise BadRequestError(RoleMsg.CANNOT_DELETE_ROLE_WITH_USERS)

        await self.role_repo.soft_delete_role(role, updated_by=actor)

    async def sync_permissions(
        self, role_id: int, payload: RolePermissionsAssign, actor: str
    ) -> RoleWithPermissionsRead:
        """Đồng bộ danh sách quyền hạn cho vai trò (khóa cứng vai trò admin ở 100%)."""
        role = await self.role_repo.get_by_id(role_id)
        if not role:
            raise NotFoundError(RoleMsg.ROLE_NOT_FOUND)

        if role.name.strip().lower() == RoleEnum.ADMIN.value:
            raise BadRequestError(RoleMsg.SYSTEM_ROLE_PROTECTED)

        unique_perm_ids = list(dict.fromkeys(payload.permission_ids))
        if unique_perm_ids:
            valid_perms = await self.role_repo.get_permissions_by_ids(unique_perm_ids)
            if len(valid_perms) != len(unique_perm_ids):
                raise BadRequestError(RoleMsg.INVALID_PERMISSION_IDS)

        await self.role_repo.sync_role_permissions(role.id, unique_perm_ids)
        role.updated_by = actor
        await self.db.flush()
        await self.db.refresh(role, attribute_names=["permissions"])
        return await self.get_role_detail(role.id)

    async def list_all_permissions(
        self, search: str | None = None
    ) -> list[PermissionRead]:
        """Lấy toàn bộ danh mục quyền kỹ thuật (Read-Only)."""
        perms = await self.role_repo.get_all_permissions(search=search)
        return [PermissionRead.model_validate(p) for p in perms]
