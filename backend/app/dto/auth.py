import re
from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, ConfigDict, field_validator

from ..models.user import UserType
from .student import StudentProfileOut

FULL_NAME_PATTERN = re.compile(r"^[A-Za-z]+([ '-][A-Za-z]+)*$")


class RegisterRequest(BaseModel):
    username: str
    full_name: str
    email: EmailStr
    password: str
    user_type: UserType = UserType.STUDENT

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


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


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
