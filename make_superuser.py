#!/usr/bin/env python3
"""
Script to make a user a superuser for testing purposes
"""
import asyncio
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from app.core.database import AsyncSessionLocal
from app.models.user import User
from sqlalchemy import select, update

async def make_user_superuser(email: str):
    """Make a user a superuser"""
    async with AsyncSessionLocal() as db:
        try:
            # Find user by email
            result = await db.execute(select(User).where(User.email == email))
            user = result.scalar_one_or_none()
            
            if not user:
                print(f"❌ User with email {email} not found")
                return False
            
            # Update user to be superuser
            await db.execute(
                update(User)
                .where(User.email == email)
                .values(is_superuser=True, is_verified=True)
            )
            await db.commit()
            
            print(f"✅ User {email} is now a superuser!")
            return True
            
        except Exception as e:
            print(f"❌ Error making user superuser: {e}")
            await db.rollback()
            return False

if __name__ == "__main__":
    email = "upload_test@adaapt.ai"
    if len(sys.argv) > 1:
        email = sys.argv[1]
    
    success = asyncio.run(make_user_superuser(email))
    sys.exit(0 if success else 1) 