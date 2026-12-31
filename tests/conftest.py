from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import BigInteger
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.ext.compiler import compiles

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, hash_password
from app.db.seed import seed_all_data
from app.main import app
from app.models.profile import Profile
from app.models.user import User
from app.repositories.role_repo import RoleRepository
from app.repositories.user_repo import UserRepository
from app.utils.enums import RoleEnum, UserStatus
from app.utils.timezone import now_vn


@compiles(BigInteger, "sqlite")
def _compile_bigint_sqlite(type_, compiler, **kw):
    """Cho phép khóa chính BigInteger tự tăng trên SQLite in-memory khi chạy pytest."""
    return "INTEGER"


@pytest_asyncio.fixture
async def test_session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        future=True,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    async with factory() as session:
        await seed_all_data(session)
        role_repo = RoleRepository(session)
        admin_role = await role_repo.get_by_name(RoleEnum.ADMIN.value)
        assert admin_role is not None

        user_repo = UserRepository(session)
        test_admin = await user_repo.get_by_username("testadmin")
        if not test_admin:
            test_admin = User(
                email="testadmin@sportslot.local",
                username="testadmin",
                password_hash=hash_password("Admin@123456"),
                status=UserStatus.ACTIVATED.value,
                verified_at=now_vn(),
            )
            await user_repo.create(test_admin)
            await role_repo.assign_role_to_user(test_admin.id, admin_role.id)
            session.add(
                Profile(
                    user_id=test_admin.id,
                    full_name="Test Admin",
                    full_name_no_uni="test admin",
                )
            )
            await session.commit()

    yield factory
    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(test_session_factory) -> AsyncGenerator[AsyncSession]:
    async with test_session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(test_session_factory) -> AsyncGenerator[AsyncClient]:
    async def _override_get_db() -> AsyncGenerator[AsyncSession]:
        async with test_session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    if not settings.secret_key:
        settings.secret_key = "test-secret-key-for-pytest-only"

    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def admin_headers(db_session: AsyncSession) -> dict[str, str]:
    user = await UserRepository(db_session).get_by_username("testadmin")
    assert user is not None
    token = create_access_token(data={"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}
