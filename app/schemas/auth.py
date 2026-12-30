from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class SignInRequest(BaseModel):
    """Schema dữ liệu đầu vào cho yêu cầu đăng nhập."""

    identifier: str = Field(
        ...,
        min_length=1,
        description="Email address or username",
    )
    password: str = Field(
        ...,
        min_length=6,
        description="Account password",
    )


class RefreshTokenRequest(BaseModel):
    """Schema dữ liệu đầu vào cho yêu cầu làm mới access token."""

    refresh_token: str = Field(
        ...,
        min_length=1,
        description="Refresh token to exchange for a new token pair",
    )


class LogoutRequest(BaseModel):
    """Schema dữ liệu đầu vào tùy chọn khi đăng xuất."""

    refresh_token: str | None = Field(
        default=None,
        description="Specific refresh token to revoke (optional)",
    )


class UserProfileResponse(BaseModel):
    """Schema thông tin hồ sơ rút gọn trả về kèm User."""

    model_config = ConfigDict(from_attributes=True)

    full_name: str | None = None
    avatar_url: str | None = None
    phone_number: str | None = None
    gender: str | None = None
    date_of_birth: date | None = None
    address: str | None = None


class UserAuthResponse(BaseModel):
    """Schema dữ liệu chi tiết User trả về sau khi xác thực thành công."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    username: str
    status: str
    verified_at: datetime | None = None
    last_login_at: datetime | None = None
    profile: UserProfileResponse | None = None
    roles: list[str] = []
    permissions: list[str] = []


class SignInResponseData(BaseModel):
    """Cấu trúc dữ liệu trường data trong phản hồi đăng nhập và làm mới token."""

    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    user: UserAuthResponse
