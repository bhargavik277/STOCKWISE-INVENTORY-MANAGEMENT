from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

from app.models.user import UserRole


def _clean_full_name(value: str) -> str:
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("Full name is required.")
    return cleaned


def _normalize_email(value: str) -> str:
    return value.strip().lower()


def _strong_enough_password(value: str) -> str:
    if not any(char.isalpha() for char in value) or not any(
        char.isdigit() for char in value
    ):
        raise ValueError("Password must contain at least one letter and one number.")
    return value


class _UserAccountInput(BaseModel):
    """Shared account fields for public registration and admin user creation.

    extra="forbid" rejects unknown fields, including role, is_active and
    hashed_password. Those values are always set by the server.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=1, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        return _clean_full_name(value)

    @field_validator("password")
    @classmethod
    def strong_enough_password(cls, value: str) -> str:
        return _strong_enough_password(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _normalize_email(value)


class UserRegister(_UserAccountInput):
    """Public registration input.

    extra="forbid" rejects unknown fields, so a public request cannot send
    a role (or any other extra field). The role is always set by the server.
    """


class UserCreate(_UserAccountInput):
    """Admin user creation input.

    Admin-created accounts always get the STAFF role. Role changes use the
    dedicated role endpoint.
    """


class UserUpdate(BaseModel):
    """Partial user update. Only full_name and email can be changed here."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    email: EmailStr | None = None

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _clean_full_name(value)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_email(value)

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> "UserUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided.")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class UserStatusUpdate(BaseModel):
    """Activate or deactivate a user account."""

    model_config = ConfigDict(extra="forbid")

    is_active: StrictBool


class UserRoleUpdate(BaseModel):
    """Change a user role. Only ADMIN and STAFF are valid values."""

    model_config = ConfigDict(extra="forbid")

    role: UserRole


class UserRead(BaseModel):
    """Public user data. Never includes the password hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    created_at: datetime


class UserListRead(BaseModel):
    """Paginated user list."""

    items: list[UserRead]
    total: int
    page: int
    page_size: int
    pages: int
