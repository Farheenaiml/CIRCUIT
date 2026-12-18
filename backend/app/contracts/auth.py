from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class SignUpRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    mode: Literal["account", "demo"]


class AuthStatus(BaseModel):
    enabled: bool
    demo_available: bool


class AuthenticatedUser(BaseModel):
    email: EmailStr | None
    mode: Literal["account", "demo"]
