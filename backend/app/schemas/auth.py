from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, StringConstraints

from app.enums.users import UserRole
from app.schemas.common import InputSchema

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Password = Annotated[SecretStr, Field(min_length=12, max_length=128)]


class RegisterInput(InputSchema):
    full_name: Name
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Password


class LoginInput(InputSchema):
    email: Annotated[EmailStr, Field(max_length=254)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class ChangePasswordInput(InputSchema):
    current_password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    new_password: Password


class UserOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    email_verified: bool
    created_at: datetime


class AuthCookies(InputSchema):
    access: Annotated[str | None, Field(max_length=2048)] = None
    refresh: Annotated[str | None, Field(max_length=256)] = None
    csrf: Annotated[str | None, Field(max_length=300)] = None


class CsrfOutput(BaseModel):
    csrf_token: str
