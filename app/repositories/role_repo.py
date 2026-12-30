from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.role import (
    Permission,
    Role,
    RolePermission,
    UserRole,
)
from app.models.user import User


class RoleRepository:
    """Tầng truy vấn dữ liệu cho các thực thể Role, Permission và quan hệ RBAC."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, role_id: int) -> Role | None:
        """Tìm vai trò theo ID (chưa bị xóa mềm), tải kèm danh sách quyền."""
        stmt = (
            select(Role)
            .options(selectinload(Role.permissions))
            .where(Role.id == role_id, Role.delete_flag.is_(False))
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Role | None:
        """Tìm vai trò theo tên chính xác (chưa bị xóa mềm)."""
        stmt = select(Role).where(Role.name == name, Role.delete_flag.is_(False))
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_name_ci(
        self,
        name: str,
        *,
        exclude_id: int | None = None,
        include_deleted: bool = False,
    ) -> Role | None:
        """Tìm vai trò theo tên không phân biệt hoa thường."""
        clean_name = name.strip().lower()
        stmt = (
            select(Role)
            .options(selectinload(Role.permissions))
            .where(func.lower(Role.name) == clean_name)
        )
        if not include_deleted:
            stmt = stmt.where(Role.delete_flag.is_(False))
        if exclude_id is not None:
            stmt = stmt.where(Role.id != exclude_id)
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def list_roles_with_user_counts(
        self, search: str | None = None
    ) -> list[tuple[Role, int]]:
        """Lấy danh sách vai trò kèm tổng số người dùng đang hoạt động (LEFT JOIN user_roles)."""
        user_count_subq = (
            select(
                UserRole.role_id.label("role_id"),
                func.count(User.id).label("user_count"),
            )
            .join(User, User.id == UserRole.user_id)
            .where(User.delete_flag.is_(False))
            .group_by(UserRole.role_id)
            .subquery()
        )

        stmt = (
            select(
                Role,
                func.coalesce(user_count_subq.c.user_count, 0).label("user_count"),
            )
            .outerjoin(user_count_subq, Role.id == user_count_subq.c.role_id)
            .options(selectinload(Role.permissions))
            .where(Role.delete_flag.is_(False))
        )

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Role.name.ilike(pattern),
                    Role.description.ilike(pattern),
                )
            )

        stmt = stmt.order_by(Role.created_at.desc(), Role.id.asc())
        result = await self.db.execute(stmt)
        return [(row[0], int(row[1])) for row in result.all()]

    async def count_active_users_for_role(self, role_id: int) -> int:
        """Đếm số tài khoản đang hoạt động (chưa xóa mềm) được gán vai trò."""
        stmt = (
            select(func.count(User.id))
            .join(UserRole, UserRole.user_id == User.id)
            .where(UserRole.role_id == role_id, User.delete_flag.is_(False))
        )
        result = await self.db.execute(stmt)
        return int(result.scalar_one() or 0)

    async def get_permission_by_code(self, code: str) -> Permission | None:
        """Tìm quyền theo mã code."""
        stmt = select(Permission).where(
            Permission.code == code, Permission.delete_flag.is_(False)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_permissions_by_ids(
        self, permission_ids: list[int]
    ) -> list[Permission]:
        """Lấy danh sách quyền hợp lệ theo mảng ID."""
        if not permission_ids:
            return []
        stmt = (
            select(Permission)
            .where(
                Permission.id.in_(permission_ids),
                Permission.delete_flag.is_(False),
            )
            .order_by(Permission.code.asc())
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_roles_by_user_id(self, user_id: int) -> list[str]:
        """Lấy danh sách tên vai trò của một người dùng."""
        stmt = (
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user_id, Role.delete_flag.is_(False))
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_permissions_by_user_id(self, user_id: int) -> list[str]:
        """Lấy danh sách mã quyền duy nhất (distinct) của một người dùng thông qua các vai trò."""
        stmt = (
            select(Permission.code)
            .distinct()
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .join(UserRole, UserRole.role_id == RolePermission.role_id)
            .join(Role, Role.id == UserRole.role_id)
            .where(
                UserRole.user_id == user_id,
                Role.delete_flag.is_(False),
                Permission.delete_flag.is_(False),
            )
        )
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def get_all_permissions(self, search: str | None = None) -> list[Permission]:
        """Lấy danh sách tất cả quyền đang hoạt động trong hệ thống (sắp xếp theo mã)."""
        stmt = select(Permission).where(Permission.delete_flag.is_(False))
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Permission.code.ilike(pattern),
                    Permission.description.ilike(pattern),
                )
            )
        stmt = stmt.order_by(Permission.code.asc())
        result = await self.db.execute(stmt)
        return list(result.scalars().all())

    async def create_role(
        self,
        name: str,
        description: str | None = None,
        created_by: str | None = None,
    ) -> Role:
        """Tạo vai trò mới."""
        role = Role(
            name=name,
            description=description,
            created_by=created_by,
            updated_by=created_by,
        )
        self.db.add(role)
        await self.db.flush()
        await self.db.refresh(role)
        return role

    async def update_role(
        self,
        role: Role,
        *,
        name: str | None = None,
        description: str | None = None,
        update_description: bool = False,
        updated_by: str | None = None,
    ) -> Role:
        """Cập nhật tên và/hoặc mô tả vai trò."""
        if name is not None:
            role.name = name
        if update_description:
            role.description = description
        role.updated_by = updated_by
        await self.db.flush()
        await self.db.refresh(role)
        return role

    async def soft_delete_role(
        self, role: Role, updated_by: str | None = None
    ) -> None:
        """Xóa mềm vai trò và dọn các liên kết quyền hạn gắn với vai trò đó."""
        role.delete_flag = True
        role.updated_by = updated_by
        await self.db.execute(
            delete(RolePermission).where(RolePermission.role_id == role.id)
        )
        await self.db.flush()

    async def sync_role_permissions(
        self, role_id: int, permission_ids: list[int]
    ) -> None:
        """Đồng bộ toàn bộ danh sách quyền cho vai trò trong cùng transaction."""
        target_ids = set(permission_ids)

        existing_stmt = select(RolePermission.permission_id).where(
            RolePermission.role_id == role_id
        )
        existing_ids = set((await self.db.execute(existing_stmt)).scalars().all())

        ids_to_remove = existing_ids - target_ids
        ids_to_add = target_ids - existing_ids

        if ids_to_remove:
            await self.db.execute(
                delete(RolePermission).where(
                    RolePermission.role_id == role_id,
                    RolePermission.permission_id.in_(ids_to_remove),
                )
            )

        for perm_id in sorted(ids_to_add):
            self.db.add(RolePermission(role_id=role_id, permission_id=perm_id))

        await self.db.flush()

    async def create_permission(
        self, code: str, description: str | None = None
    ) -> Permission:
        """Tạo quyền kỹ thuật mới."""
        permission = Permission(code=code, description=description)
        self.db.add(permission)
        await self.db.flush()
        await self.db.refresh(permission)
        return permission

    async def assign_permission_to_role(
        self, role_id: int, permission_id: int
    ) -> RolePermission | None:
        """Gán quyền cho một vai trò (nếu chưa gán)."""
        stmt = select(RolePermission).where(
            RolePermission.role_id == role_id,
            RolePermission.permission_id == permission_id,
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        if not existing:
            assoc = RolePermission(role_id=role_id, permission_id=permission_id)
            self.db.add(assoc)
            await self.db.flush()
            return assoc
        return existing

    async def assign_role_to_user(
        self, user_id: int, role_id: int
    ) -> UserRole | None:
        """Gán vai trò cho người dùng (nếu chưa gán)."""
        stmt = select(UserRole).where(
            UserRole.user_id == user_id,
            UserRole.role_id == role_id,
        )
        existing = (await self.db.execute(stmt)).scalar_one_or_none()
        if not existing:
            assoc = UserRole(user_id=user_id, role_id=role_id)
            self.db.add(assoc)
            await self.db.flush()
            return assoc
        return existing
