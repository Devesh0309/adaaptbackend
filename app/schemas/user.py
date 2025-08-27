"""
Pydantic schemas for user authentication and management
"""
import json
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class UserBase(BaseModel):
    """Base user schema with common fields"""
    email: EmailStr
    full_name: Optional[str] = None
    organization: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    is_active: bool = True
    is_verified: bool = False


class UserCreate(UserBase):
    """Schema for creating a new user"""
    password: str = Field(..., min_length=8, description="Password must be at least 8 characters")
    allowed_domains: Optional[List[str]] = None


class UserUpdate(BaseModel):
    """Schema for updating user information"""
    full_name: Optional[str] = None
    organization: Optional[str] = None
    department: Optional[str] = None
    role: Optional[str] = None
    is_active: Optional[bool] = None
    is_verified: Optional[bool] = None
    allowed_domains: Optional[List[str]] = None


class UserPasswordUpdate(BaseModel):
    """Schema for password updates"""
    current_password: str
    new_password: str = Field(..., min_length=8, description="Password must be at least 8 characters")


class UserInDBBase(UserBase):
    """Base schema for user data from database"""
    id: UUID
    is_superuser: bool
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None
    allowed_domains: Optional[List[str]] = None

    @field_validator('allowed_domains', mode='before')
    @classmethod
    def parse_allowed_domains(cls, v):
        """Parse allowed_domains from JSON string if needed"""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, ValueError):
                return None
        return v

    class Config:
        from_attributes = True


class User(UserInDBBase):
    """Schema for user responses (public info)"""
    pass


class UserInDB(UserInDBBase):
    """Schema for user data with hashed password"""
    hashed_password: str


# Authentication schemas
class Token(BaseModel):
    """JWT token response"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenPayload(BaseModel):
    """JWT token payload"""
    sub: Optional[str] = None


class LoginRequest(BaseModel):
    """Login request schema"""
    email: EmailStr
    password: str


class RefreshTokenRequest(BaseModel):
    """Refresh token request"""
    refresh_token: str


class PasswordResetRequest(BaseModel):
    """Password reset request"""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Password reset confirmation"""
    token: str
    new_password: str = Field(..., min_length=8) 