import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, ConfigDict, field_validator

from ..models.user import UserType
from .student import StudentProfileOut

FULL_NAME_PATTERN = re.compile(r"^[A-Za-z]+([ '-][A-Za-z]+)*$")
_LOCAL_PART_PATTERN = re.compile(r"^[a-z0-9.!#$%&'*+/=?^_`{|}~-]+$")
_DOMAIN_LABEL_PATTERN = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
_TLD_PATTERN = re.compile(r"^[a-z]{2,24}$")


def validate_and_normalize_email(value: str) -> str:
    """Normalize email to lowercase and enforce strict local/domain format rules."""
    if not isinstance(value, str):
        raise ValueError("Please enter a valid email address.")
    cleaned = value.strip().lower()
    if not cleaned or " " in cleaned or cleaned.count("@") != 1:
        raise ValueError("Please enter a valid email address.")
    local, domain = cleaned.split("@", 1)
    if (
        not local
        or len(local) > 64
        or local.startswith(".")
        or local.endswith(".")
        or ".." in local
        or not _LOCAL_PART_PATTERN.match(local)
    ):
        raise ValueError("Please enter a valid email address.")
    if not domain or len(domain) > 253 or ".." in domain or "." not in domain:
        raise ValueError("Please enter a valid email address with a real domain (e.g. name@example.com).")
    labels = domain.split(".")
    if any(not _DOMAIN_LABEL_PATTERN.match(label) for label in labels):
        raise ValueError("Please enter a valid email address with a real domain (e.g. name@example.com).")
    if not _TLD_PATTERN.match(labels[-1]) or len(labels[-2]) < 2:
        raise ValueError("Please enter a valid email address with a real domain (e.g. name@example.com).")
    return cleaned


class RegisterRequest(BaseModel):
    username: str
    full_name: str
    email: EmailStr
    password: str
    user_type: UserType = UserType.STUDENT

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_and_normalize_email(value)

    @field_validator("full_name")
    @classmethod
    def full_name_alphabets_only(cls, value: str) -> str:
        value = value.strip()
        if not value or not FULL_NAME_PATTERN.match(value):
            raise ValueError("full name must contain alphabets only")
        return value

    @field_validator("password")
    @classmethod
    def password_min_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("password must be at least 8 characters")
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_and_normalize_email(value)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_and_normalize_email(value)


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def password_min_length(cls, value: str) -> str:
        if len(value) < 8:
            raise ValueError("password must be at least 8 characters")
        return value


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    full_name: str
    email: EmailStr
    user_type: UserType
    user_currency: Optional[str]
    is_active: bool
    created_at: datetime


class UserProfileOut(UserOut):
    student_profile: Optional[StudentProfileOut] = None
