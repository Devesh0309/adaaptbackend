#!/usr/bin/env python3
"""
Script to set up the database and create initial data
"""
import asyncio
import json
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import AsyncSessionLocal, create_tables, engine
from app.core.security import get_password_hash
from app.models.user import User
from app.models.knowledge_base import KnowledgeDomain
from app.core.config import settings

async def create_superuser():
    """Create the initial superuser"""
    async with AsyncSessionLocal() as db:
        # Check if superuser already exists
        result = await db.execute(
            select(User).where(User.email == settings.FIRST_SUPERUSER_EMAIL)
        )
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            print(f"✅ Superuser already exists: {settings.FIRST_SUPERUSER_EMAIL}")
            return existing_user
        
        # Create superuser
        hashed_password = get_password_hash(settings.FIRST_SUPERUSER_PASSWORD)
        superuser = User(
            email=settings.FIRST_SUPERUSER_EMAIL,
            hashed_password=hashed_password,
            full_name="Administrator",
            is_active=True,
            is_superuser=True,
            is_verified=True,
            allowed_domains=json.dumps(settings.SUPPORTED_DOMAINS)
        )
        
        db.add(superuser)
        await db.commit()
        await db.refresh(superuser)
        
        print(f"✅ Superuser created: {settings.FIRST_SUPERUSER_EMAIL}")
        return superuser

async def create_default_domains():
    """Create default knowledge domains"""
    async with AsyncSessionLocal() as db:
        created_count = 0
        
        for domain_name in settings.SUPPORTED_DOMAINS:
            # Check if domain exists
            result = await db.execute(
                select(KnowledgeDomain).where(KnowledgeDomain.name == domain_name)
            )
            existing_domain = result.scalar_one_or_none()
            
            if existing_domain:
                continue
            
            # Create domain
            domain = KnowledgeDomain(
                name=domain_name,
                display_name=domain_name.title(),
                description=f"Knowledge domain for {domain_name} information",
                is_active=True,
                chunk_size=settings.DEFAULT_CHUNK_SIZE,
                chunk_overlap=settings.DEFAULT_CHUNK_OVERLAP
            )
            
            db.add(domain)
            created_count += 1
        
        if created_count > 0:
            await db.commit()
            print(f"✅ Created {created_count} default domains")
        else:
            print("✅ All default domains already exist")

async def setup_database():
    """Set up the database and initial data"""
    print("🗄️ Setting up database...")
    
    try:
        # Create tables
        await create_tables()
        print("✅ Database tables created")
        
        # Create superuser
        await create_superuser()
        
        # Create default domains
        await create_default_domains()
        
        print("🎉 Database setup completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Database setup failed: {e}")
        return False

async def main():
    """Main function"""
    success = await setup_database()
    return success

if __name__ == "__main__":
    try:
        success = asyncio.run(main())
        exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Setup failed: {e}")
        exit(1)