"""
Authentication endpoints for user login and token management
"""
from datetime import datetime, timedelta
from typing import Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.core.security import (
    create_access_token, create_refresh_token, verify_password, 
    get_password_hash, verify_refresh_token
)
from app.models.user import User
from app.schemas.user import (
    Token, User as UserSchema, UserCreate, 
    RefreshTokenRequest, LoginRequest
)

logger = structlog.get_logger()
router = APIRouter()


@router.post("/login", response_model=Token)
async def login(
    db: AsyncSession = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    """
    OAuth2 compatible token login, get an access token for future requests
    """
    
    try:
        # Get user by email
        result = await db.execute(select(User).where(User.email == form_data.username))
        user = result.scalar_one_or_none()
        
        if not user or not verify_password(form_data.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Inactive user"
            )
        
        # Update last login
        user.last_login = datetime.utcnow()
        await db.commit()
        
        # Create tokens
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            subject=str(user.id), expires_delta=access_token_expires
        )
        refresh_token = create_refresh_token(subject=str(user.id))
        
        logger.info(
            "User logged in successfully",
            user_id=user.id,
            email=user.email
        )
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Login failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )


@router.post("/refresh", response_model=Token)
async def refresh_token(
    request: RefreshTokenRequest,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Refresh access token using refresh token
    """
    
    try:
        # Verify refresh token
        user_id = verify_refresh_token(request.refresh_token)
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
        
        # Get user (convert string user_id to UUID)
        from uuid import UUID
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        
        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid user"
            )
        
        # Create new tokens
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            subject=str(user.id), expires_delta=access_token_expires
        )
        new_refresh_token = create_refresh_token(subject=str(user.id))
        
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Token refresh failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh failed"
        )


@router.post("/register", response_model=UserSchema)
async def register(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Register a new user
    """
    
    try:
        # Check if user already exists
        existing_user = await db.execute(
            select(User).where(User.email == user_data.email)
        )
        if existing_user.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User with this email already exists"
            )
        
        # Create new user
        user = User(
            email=user_data.email,
            hashed_password=get_password_hash(user_data.password),
            full_name=user_data.full_name,
            organization=user_data.organization,
            department=user_data.department,
            role=user_data.role,
            is_active=user_data.is_active,
            is_verified=user_data.is_verified,
            allowed_domains=str(user_data.allowed_domains) if user_data.allowed_domains else None
        )
        
        db.add(user)
        await db.commit()
        await db.refresh(user)
        
        logger.info(
            "New user registered",
            user_id=user.id,
            email=user.email
        )
        
        return user
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("User registration failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )


@router.get("/me", response_model=UserSchema)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get current user information
    """
    return current_user


@router.post("/test-user", response_model=UserSchema)
async def create_test_user(
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Create a test user for development/testing purposes
    """
    
    try:
        # Check if test user already exists
        existing_user = await db.execute(
            select(User).where(User.email == "test@adaapt.ai")
        )
        
        if existing_user.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Test user already exists"
            )
        
        # Create test user
        test_user = User(
            email="test@adaapt.ai",
            hashed_password=get_password_hash("testpassword"),
            full_name="Test User",
            organization="Adaapt AI",
            department="Engineering",
            role="developer",
            is_active=True,
            is_verified=True,
            is_superuser=True,  # Give superuser access for testing
            allowed_domains=None
        )
        
        db.add(test_user)
        await db.commit()
        await db.refresh(test_user)
        
        logger.info("Test user created", user_id=test_user.id)
        
        return test_user
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        logger.error("Test user creation failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Test user creation failed"
        ) 