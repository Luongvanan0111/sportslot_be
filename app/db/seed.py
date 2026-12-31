from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.core.security import hash_password
from app.models.profile import Profile
from app.models.user import User
from app.repositories.role_repo import RoleRepository
from app.repositories.user_repo import UserRepository
from app.utils.enums import RoleEnum, UserStatus
from app.utils.text import normalize_text
from app.utils.timezone import now_vn

# Danh mục mô tả cho toàn bộ 16 permissions hạt nhân (Quản trị)
_PERMISSION_CATALOG: dict[str, tuple[str, list[RoleEnum]]] = {
    # Nhóm Role
    "role:list": ("View roles list and role details", []),
    "role:create": ("Create new custom roles", []),
    "role:update": ("Update role details and assign permissions", []),
    "role:delete": ("Delete custom roles", []),
    # Nhóm Permission
    "permission:list": ("View system permissions catalog", []),
    "permission:create": ("Create new system permissions", []),
    "permission:update": ("Update system permissions", []),
    "permission:delete": ("Delete system permissions", []),
    # Nhóm Term
    "term:list": ("View terms of service list and details", []),
    "term:create": ("Create new terms of service", []),
    "term:update": ("Edit and activate terms of service", []),
    "term:delete": ("Delete draft or archived terms of service", []),
    # Nhóm User
    "user:list": ("View users list and user details", []),
    "user:create": ("Create new user accounts", []),
    "user:update": ("Update user status, profile, and role assignments", []),
    "user:delete": ("Delete or deactivate user accounts", []),
}

_SYSTEM_ROLE_DESCRIPTIONS: dict[str, str] = {
    RoleEnum.ADMIN.value: "System administrator with full access to all modules and permissions",
    RoleEnum.OWNER.value: "Sports venue owner managing venues, courts, schedules, and venue bookings",
    RoleEnum.USER.value: "Standard customer searching venues, booking courts, and managing personal reservations",
}


async def seed_all_data(db: AsyncSession) -> None:
    """Khởi tạo dữ liệu mẫu ban đầu: Roles, Permissions, Admin account & Profile (Idempotent)."""
    logger.info("[SEED] Starting system data seeding...")
    role_repo = RoleRepository(db)
    user_repo = UserRepository(db)

    # 1. Seed danh mục 3 Roles hệ thống
    role_entities: dict[str, int] = {}
    for role_enum in RoleEnum:
        role_name = role_enum.value
        default_desc = _SYSTEM_ROLE_DESCRIPTIONS.get(
            role_name, f"System role: {role_name}"
        )
        existing_role = await role_repo.get_by_name(role_name)
        if not existing_role:
            created_role = await role_repo.create_role(
                name=role_name,
                description=default_desc,
                created_by="system",
            )
            role_entities[role_name] = created_role.id
        else:
            if (
                not existing_role.description
                or existing_role.description == f"System role: {role_name}"
            ):
                existing_role.description = default_desc
            if not existing_role.created_by:
                existing_role.created_by = "system"
            role_entities[role_name] = existing_role.id

    admin_role_id = role_entities[RoleEnum.ADMIN.value]

    # 2. Seed danh mục Permissions kỹ thuật & nghiệp vụ và gán quyền mặc định
    for perm_code, (perm_desc, assigned_roles) in _PERMISSION_CATALOG.items():
        existing_perm = await role_repo.get_permission_by_code(perm_code)
        if not existing_perm:
            perm = await role_repo.create_permission(
                code=perm_code,
                description=perm_desc,
            )
            perm_id = perm.id
        else:
            if (
                not existing_perm.description
                or existing_perm.description == f"Permission for {perm_code}"
            ):
                existing_perm.description = perm_desc
            perm_id = existing_perm.id

        # Admin luôn nhận toàn bộ 100% permissions
        await role_repo.assign_permission_to_role(admin_role_id, perm_id)

        # Gán cho các roles khác nếu được định nghĩa trong ma trận
        for r_enum in assigned_roles:
            r_id = role_entities.get(r_enum.value)
            if r_id:
                await role_repo.assign_permission_to_role(r_id, perm_id)

    # 3. Seed tài khoản Admin mặc định & Profile nếu có cấu hình trong .env
    if not settings.admin_email or not settings.admin_password:
        logger.warning(
            "  [SEED] Skipping Admin account seed: ADMIN_EMAIL or ADMIN_PASSWORD is not configured in .env"
        )
        await db.commit()
        logger.info("[SEED] Completed system data seeding (Roles & Permissions) successfully.")
        return

    admin_user = await user_repo.get_by_identifier(settings.admin_email)
    if not admin_user:
        admin_user = await user_repo.get_by_identifier(settings.admin_username)

    if not admin_user:
        hashed_pwd = hash_password(settings.admin_password)
        admin_user = User(
            email=settings.admin_email.lower(),
            username=settings.admin_username.lower(),
            password_hash=hashed_pwd,
            status=UserStatus.ACTIVATED.value,
            verified_at=now_vn(),
            failed_login_attempts=0,
        )
        await user_repo.create(admin_user)

        # Gán vai trò admin
        await role_repo.assign_role_to_user(admin_user.id, admin_role_id)

        # Tạo hồ sơ cá nhân (Profile) gắn liền với Admin
        admin_profile = Profile(
            user_id=admin_user.id,
            full_name=settings.admin_full_name,
            full_name_no_uni=normalize_text(settings.admin_full_name),
        )
        db.add(admin_profile)
        await db.flush()
    else:
        # Đảm bảo admin có vai trò admin
        await role_repo.assign_role_to_user(admin_user.id, admin_role_id)

    await db.commit()
    logger.info("[SEED] Completed system data seeding successfully.")
