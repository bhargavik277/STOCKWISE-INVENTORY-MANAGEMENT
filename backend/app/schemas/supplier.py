import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PHONE_PATTERN = re.compile(r"^[0-9+().\-\s]+$")


class SupplierBase(BaseModel):
    """Shared fields for supplier create and update requests."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    contact_person: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Supplier name is required.")
        return cleaned

    @field_validator("contact_person", "address")
    @classmethod
    def clean_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().lower()

    @field_validator("phone")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not PHONE_PATTERN.fullmatch(cleaned) or not any(ch.isdigit() for ch in cleaned):
            raise ValueError("Phone number contains invalid characters.")
        return cleaned


class SupplierCreate(SupplierBase):
    """Input for POST /api/v1/suppliers."""


class SupplierUpdate(SupplierBase):
    """Input for PUT /api/v1/suppliers/{supplier_id}."""


class SupplierRead(BaseModel):
    """Supplier data returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    contact_person: str | None
    email: str | None
    phone: str | None
    address: str | None
    created_at: datetime


class SupplierListRead(BaseModel):
    """Paginated supplier list."""

    items: list[SupplierRead]
    total: int
    page: int
    page_size: int
    pages: int
