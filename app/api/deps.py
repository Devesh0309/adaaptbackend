"""
API dependencies for authentication and database access
"""
from typing import Generator, Optional, List
from uuid import UUID

import structlog
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.config import settings
from app.core.database import get_db
from app.core.security import verify_token
from app.models.user import User
from app.models.knowledge_base import KnowledgeDomain

logger = structlog.get_logger()
security = HTTPBearer()


async def get_current_user(
    db: AsyncSession = Depends(get_db),
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> User:
    """Get current authenticated user"""
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        token = credentials.credentials
        token_data = verify_token(token)
        if token_data is None:
            raise credentials_exception
            
        user_id = token_data
    except Exception as e:
        logger.warning("Token validation failed", error=str(e))
        raise credentials_exception
    
    # Get user from database
    try:
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        
        if user is None:
            raise credentials_exception
            
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, 
                detail="Inactive user"
            )
            
        return user
        
    except Exception as e:
        logger.error("Database error during user lookup", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, 
            detail="Inactive user"
        )
    return current_user


async def get_current_superuser(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current superuser"""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    return current_user


async def get_current_verified_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current verified user"""
    if not current_user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User not verified"
        )
    return current_user


async def check_domain_access(
    domain_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> KnowledgeDomain:
    """Check if user has access to a specific knowledge domain"""
    
    # Get domain from database
    try:
        result = await db.execute(
            select(KnowledgeDomain).where(KnowledgeDomain.id == domain_id)
        )
        domain = result.scalar_one_or_none()
        
        if domain is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Knowledge domain not found"
            )
            
        if not domain.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Knowledge domain is not active"
            )
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Database error during domain lookup", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error"
        )
    
    # Check user permissions
    if current_user.is_superuser:
        return domain
    
    # Check if user has access to this domain
    if current_user.allowed_domains:
        try:
            import json
            allowed_domains = json.loads(current_user.allowed_domains)
            if domain.name not in allowed_domains:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Access denied to this knowledge domain"
                )
        except json.JSONDecodeError:
            logger.warning("Invalid allowed_domains JSON for user", user_id=current_user.id)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this knowledge domain"
            )
    
    # Check role-based access if configured
    if domain.allowed_roles and current_user.role:
        if current_user.role not in domain.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User role not authorized for this domain"
            )
    
    return domain


class DomainAccessChecker:
    """Dependency class for checking domain access"""
    
    def __init__(self, domain_id: UUID):
        self.domain_id = domain_id
    
    async def __call__(
        self,
        current_user: User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db)
    ) -> KnowledgeDomain:
        return await check_domain_access(self.domain_id, current_user, db)


# Optional authentication for public endpoints
async def get_current_user_optional(
    db: AsyncSession = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False))
) -> Optional[User]:
    """Get current user if authenticated, None otherwise"""
    
    if credentials is None:
        return None
    
    try:
        token = credentials.credentials
        token_data = verify_token(token)
        if token_data is None:
            return None
            
        user_id = token_data
        result = await db.execute(select(User).where(User.id == UUID(user_id)))
        user = result.scalar_one_or_none()
        
        if user is None or not user.is_active:
            return None
            
        return user
        
    except Exception as e:
        logger.warning("Optional token validation failed", error=str(e))
        return None


async def get_accessible_domain_ids(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
) -> List[UUID]:
    """
    Get list of domain IDs that the current user has access to.
    
    This dependency function extracts domain names from the user's allowed_domains
    field, converts them to UUIDs by querying the KnowledgeDomain table, and
    returns a list of accessible domain IDs for runtime use in endpoints.
    
    For superusers, returns all active domain IDs.
    For regular users, returns only domains listed in their allowed_domains field.
    
    Returns:
        List[UUID]: List of domain IDs the user can access
        
    Raises:
        HTTPException: If user has no accessible domains or database error occurs
    """
    try:
        # Superusers have access to all active domains
        if current_user.is_superuser:
            query = select(KnowledgeDomain.id).where(KnowledgeDomain.is_active == True)
            result = await db.execute(query)
            domain_ids = [row[0] for row in result.fetchall()]
            
            logger.info(
                "Superuser accessing all domains",
                user_id=current_user.id,
                domain_count=len(domain_ids)
            )
            return domain_ids
        
        # Regular users: check allowed_domains field
        if not current_user.allowed_domains:
            logger.warning(
                "User has no allowed domains configured",
                user_id=current_user.id
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No accessible domains configured for user"
            )
        
        # Parse allowed domains from JSON
        try:
            import json
            allowed_domain_names = json.loads(current_user.allowed_domains)
            
            if not allowed_domain_names:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="No accessible domains configured for user"
                )
                
        except (json.JSONDecodeError, TypeError) as e:
            logger.error(
                "Failed to parse allowed_domains JSON",
                user_id=current_user.id,
                allowed_domains=current_user.allowed_domains,
                error=str(e)
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Invalid domain configuration for user"
            )
        
        # Convert domain names to UUIDs
        query = select(KnowledgeDomain.id, KnowledgeDomain.name).where(
            and_(
                KnowledgeDomain.name.in_(allowed_domain_names),
                KnowledgeDomain.is_active == True
            )
        )
        result = await db.execute(query)
        domain_rows = result.fetchall()
        
        if not domain_rows:
            logger.warning(
                "No active domains found for user's allowed domains",
                user_id=current_user.id,
                allowed_domains=allowed_domain_names
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No accessible active domains found"
            )
        
        domain_ids = [row[0] for row in domain_rows]
        found_domain_names = [row[1] for row in domain_rows]
        
        # Log any domains that were requested but not found
        missing_domains = set(allowed_domain_names) - set(found_domain_names)
        if missing_domains:
            logger.warning(
                "Some allowed domains not found or inactive",
                user_id=current_user.id,
                missing_domains=list(missing_domains)
            )
        
        logger.info(
            "User domain access resolved",
            user_id=current_user.id,
            accessible_domains=found_domain_names,
            domain_count=len(domain_ids)
        )
        
        return domain_ids
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(
            "Failed to get accessible domain IDs",
            user_id=current_user.id,
            error=str(e)
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to determine accessible domains"
        )


# Rate limiting dependency (placeholder for future implementation)
async def rate_limit_dependency():
    """Rate limiting dependency - to be implemented with Redis"""
    # This would typically check Redis for rate limiting
    # For now, just pass through
    pass 

