"""
Pytest configuration and fixtures for RBAC testing
"""
import asyncio
import json
import os
import uuid
from typing import AsyncGenerator, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import create_access_token, get_password_hash
from app.main import app
from app.models.knowledge_base import KnowledgeDomain
from app.models.user import User


# Test database configuration
TEST_DATABASE_URL = "sqlite+aiosqlite:///./test_rbac.db"
TEST_SYNC_DATABASE_URL = "sqlite:///./test_rbac.db"

# Create test async engine
test_async_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False
)

# Create test session factory
TestAsyncSessionLocal = sessionmaker(
    test_async_engine, class_=AsyncSession, expire_on_commit=False
)


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    # Create all tables
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session
    async with TestAsyncSessionLocal() as session:
        yield session
    
    # Clean up - drop all tables
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
def override_get_db(db_session: AsyncSession):
    """Override the get_db dependency for testing."""
    async def _override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = _override_get_db
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def test_client(override_get_db) -> TestClient:
    """Create a test client for the FastAPI app."""
    return TestClient(app)


@pytest_asyncio.fixture
async def async_client(override_get_db) -> AsyncGenerator[AsyncClient, None]:
    """Create an async test client for the FastAPI app."""
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client


# Test domain fixtures
@pytest_asyncio.fixture
async def test_domains(db_session: AsyncSession) -> List[KnowledgeDomain]:
    """Create test knowledge domains."""
    domains_data = [
        {"name": "sales", "description": "Sales domain", "is_active": True},
        {"name": "finance", "description": "Finance domain", "is_active": True},
        {"name": "hr", "description": "HR domain", "is_active": True},
        {"name": "inactive_domain", "description": "Inactive domain", "is_active": False},
    ]
    
    domains = []
    for domain_data in domains_data:
        domain = KnowledgeDomain(**domain_data)
        db_session.add(domain)
        domains.append(domain)
    
    await db_session.commit()
    
    # Refresh to get IDs
    for domain in domains:
        await db_session.refresh(domain)
    
    return domains


# User fixtures
@pytest_asyncio.fixture
async def superuser(db_session: AsyncSession) -> User:
    """Create a test superuser."""
    user = User(
        email="superuser@test.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="Super User",
        is_active=True,
        is_superuser=True,
        is_verified=True,
        allowed_domains=None  # Superuser has access to all domains
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def regular_user_with_domains(db_session: AsyncSession, test_domains: List[KnowledgeDomain]) -> User:
    """Create a regular user with access to specific domains."""
    allowed_domains = ["sales", "finance"]  # Has access to first two domains
    user = User(
        email="user@test.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="Regular User",
        is_active=True,
        is_superuser=False,
        is_verified=True,
        allowed_domains=json.dumps(allowed_domains)
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def user_no_domains(db_session: AsyncSession) -> User:
    """Create a user with no domain access."""
    user = User(
        email="nodomains@test.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="No Domains User",
        is_active=True,
        is_superuser=False,
        is_verified=True,
        allowed_domains=json.dumps([])  # Empty domain list
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def user_invalid_domains(db_session: AsyncSession) -> User:
    """Create a user with invalid domain JSON."""
    user = User(
        email="invalid@test.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="Invalid Domains User",
        is_active=True,
        is_superuser=False,
        is_verified=True,
        allowed_domains="invalid json"  # Invalid JSON
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


@pytest_asyncio.fixture
async def inactive_user(db_session: AsyncSession) -> User:
    """Create an inactive user."""
    user = User(
        email="inactive@test.com",
        hashed_password=get_password_hash("testpassword"),
        full_name="Inactive User",
        is_active=False,  # Inactive user
        is_superuser=False,
        is_verified=True,
        allowed_domains=json.dumps(["sales"])
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# Authentication fixtures
@pytest.fixture
def superuser_token(superuser: User) -> str:
    """Create an access token for the superuser."""
    return create_access_token(data={"sub": str(superuser.id)})


@pytest.fixture
def regular_user_token(regular_user_with_domains: User) -> str:
    """Create an access token for the regular user."""
    return create_access_token(data={"sub": str(regular_user_with_domains.id)})


@pytest.fixture
def no_domains_user_token(user_no_domains: User) -> str:
    """Create an access token for the user with no domains."""
    return create_access_token(data={"sub": str(user_no_domains.id)})


@pytest.fixture
def invalid_domains_user_token(user_invalid_domains: User) -> str:
    """Create an access token for the user with invalid domains."""
    return create_access_token(data={"sub": str(user_invalid_domains.id)})


@pytest.fixture
def inactive_user_token(inactive_user: User) -> str:
    """Create an access token for the inactive user."""
    return create_access_token(data={"sub": str(inactive_user.id)})


# Helper fixtures for API testing
@pytest.fixture
def auth_headers_superuser(superuser_token: str) -> Dict[str, str]:
    """Create authorization headers for superuser."""
    return {"Authorization": f"Bearer {superuser_token}"}


@pytest.fixture
def auth_headers_regular(regular_user_token: str) -> Dict[str, str]:
    """Create authorization headers for regular user."""
    return {"Authorization": f"Bearer {regular_user_token}"}


@pytest.fixture
def auth_headers_no_domains(no_domains_user_token: str) -> Dict[str, str]:
    """Create authorization headers for user with no domains."""
    return {"Authorization": f"Bearer {no_domains_user_token}"}


@pytest.fixture
def auth_headers_invalid_domains(invalid_domains_user_token: str) -> Dict[str, str]:
    """Create authorization headers for user with invalid domains."""
    return {"Authorization": f"Bearer {invalid_domains_user_token}"}


@pytest.fixture
def auth_headers_inactive(inactive_user_token: str) -> Dict[str, str]:
    """Create authorization headers for inactive user."""
    return {"Authorization": f"Bearer {inactive_user_token}"}


# Mock ChromaDB fixtures
@pytest.fixture
def mock_chroma_client():
    """Mock ChromaDB client for testing."""
    mock_client = MagicMock()
    mock_collection = MagicMock()
    
    # Mock collection methods
    mock_collection.query.return_value = {
        "ids": [["doc1", "doc2"]],
        "distances": [[0.1, 0.2]],
        "metadatas": [[{"source": "test1.pdf"}, {"source": "test2.pdf"}]],
        "documents": [["Test document 1", "Test document 2"]]
    }
    
    mock_client.get_or_create_collection.return_value = mock_collection
    mock_client.list_collections.return_value = []
    
    return mock_client


@pytest.fixture
def mock_embedding_service(mock_chroma_client):
    """Mock embedding service for testing."""
    mock_service = MagicMock()
    mock_service.client = mock_chroma_client
    
    # Mock search method
    async def mock_search_similar_chunks(query, domain_ids, limit=10, similarity_threshold=0.7, allowed_domain_ids=None):
        if allowed_domain_ids is not None:
            # Validate domain access
            allowed_set = set(allowed_domain_ids)
            requested_set = set(domain_ids)
            unauthorized_domains = requested_set - allowed_set
            if unauthorized_domains:
                raise ValueError(f"Access denied to domains: {list(unauthorized_domains)}")
        
        return [
            {
                "content": f"Test content for domain {domain_id}",
                "metadata": {"source": f"test_{domain_id}.pdf", "domain_id": domain_id},
                "similarity_score": 0.9
            }
            for domain_id in domain_ids[:limit]
        ]
    
    mock_service.search_similar_chunks = mock_search_similar_chunks
    return mock_service


# Test data fixtures
@pytest.fixture
def sample_search_request():
    """Sample search request data."""
    return {
        "query": "test query",
        "domain_ids": [],
        "limit": 10,
        "similarity_threshold": 0.7
    }


@pytest.fixture
def sample_chat_request():
    """Sample chat request data."""
    return {
        "question": "What is the test about?",
        "domain_ids": [],
        "include_context": True
    }


# Cleanup fixtures
@pytest.fixture(autouse=True)
def cleanup_test_files():
    """Clean up test database files after each test."""
    yield
    # Clean up test database files
    for file_path in ["./test_rbac.db", "./test_rbac.db-shm", "./test_rbac.db-wal"]:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except OSError:
                pass  # File might be in use, ignore


# Environment setup
@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    """Set up test environment variables."""
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("SECRET_KEY", "test-secret-key")
    monkeypatch.setenv("CHROMA_PERSIST_DIRECTORY", "./test_chroma_db")
