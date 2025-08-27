"""
RBAC test fixtures and helper functions for comprehensive testing
"""
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from unittest.mock import MagicMock, AsyncMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from httpx import AsyncClient

from app.core.security import create_access_token, get_password_hash
from app.models.knowledge_base import KnowledgeDomain, Document, DocumentChunk
from app.models.user import User


class RBACTestDataFactory:
    """Factory class for creating RBAC test data with various access patterns."""
    
    @staticmethod
    async def create_user_with_domain_access(
        db_session: AsyncSession,
        email: str,
        domain_names: List[str],
        is_superuser: bool = False,
        is_active: bool = True,
        full_name: Optional[str] = None
    ) -> User:
        """Create a user with specific domain access patterns."""
        user = User(
            email=email,
            hashed_password=get_password_hash("testpassword"),
            full_name=full_name or f"Test User {email.split('@')[0]}",
            is_active=is_active,
            is_superuser=is_superuser,
            is_verified=True,
            allowed_domains=json.dumps(domain_names) if domain_names else None
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        return user
    
    @staticmethod
    async def create_domain_with_documents(
        db_session: AsyncSession,
        domain_name: str,
        document_count: int = 3,
        is_active: bool = True
    ) -> Tuple[KnowledgeDomain, List[Document]]:
        """Create a domain with associated documents and chunks."""
        # Create domain
        domain = KnowledgeDomain(
            name=domain_name,
            description=f"{domain_name.title()} domain for testing",
            is_active=is_active
        )
        db_session.add(domain)
        await db_session.commit()
        await db_session.refresh(domain)
        
        # Create documents for this domain
        documents = []
        for i in range(document_count):
            doc = Document(
                filename=f"{domain_name}_document_{i+1}.pdf",
                original_filename=f"{domain_name}_document_{i+1}.pdf",
                file_path=f"/uploads/{domain_name}_document_{i+1}.pdf",
                file_size=1024 * (i + 1),
                mime_type="application/pdf",
                domain_id=domain.id,
                processing_status="completed",
                chunk_count=5,
                metadata_={
                    "title": f"{domain_name.title()} Document {i+1}",
                    "author": f"Test Author {i+1}",
                    "created_date": datetime.utcnow().isoformat()
                }
            )
            db_session.add(doc)
            documents.append(doc)
        
        await db_session.commit()
        
        # Refresh documents to get IDs
        for doc in documents:
            await db_session.refresh(doc)
        
        return domain, documents
    
    @staticmethod
    async def create_document_chunks(
        db_session: AsyncSession,
        document: Document,
        chunk_count: int = 5
    ) -> List[DocumentChunk]:
        """Create document chunks for a document."""
        chunks = []
        for i in range(chunk_count):
            chunk = DocumentChunk(
                document_id=document.id,
                chunk_index=i,
                content=f"This is chunk {i+1} content for {document.filename}. "
                       f"It contains domain-specific information about {document.filename.split('_')[0]}. "
                       f"This chunk discusses important topics related to the domain.",
                chunk_hash=f"hash_{document.id}_{i}",
                token_count=50 + i * 10,
                metadata_={
                    "page": i + 1,
                    "section": f"Section {i+1}",
                    "domain": document.filename.split('_')[0]
                }
            )
            db_session.add(chunk)
            chunks.append(chunk)
        
        await db_session.commit()
        
        # Refresh chunks to get IDs
        for chunk in chunks:
            await db_session.refresh(chunk)
        
        return chunks


class RBACUserProfiles:
    """Predefined user profiles for different RBAC testing scenarios."""
    
    @staticmethod
    async def create_superuser_profile(db_session: AsyncSession) -> User:
        """Create a superuser with full access."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="superuser@rbactest.com",
            domain_names=[],  # Superuser doesn't need specific domains
            is_superuser=True,
            full_name="RBAC Test Superuser"
        )
    
    @staticmethod
    async def create_sales_manager_profile(db_session: AsyncSession) -> User:
        """Create a sales manager with sales and finance access."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="sales.manager@rbactest.com",
            domain_names=["sales", "finance"],
            full_name="Sales Manager"
        )
    
    @staticmethod
    async def create_hr_specialist_profile(db_session: AsyncSession) -> User:
        """Create an HR specialist with HR-only access."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="hr.specialist@rbactest.com",
            domain_names=["hr"],
            full_name="HR Specialist"
        )
    
    @staticmethod
    async def create_finance_analyst_profile(db_session: AsyncSession) -> User:
        """Create a finance analyst with finance-only access."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="finance.analyst@rbactest.com",
            domain_names=["finance"],
            full_name="Finance Analyst"
        )
    
    @staticmethod
    async def create_multi_domain_user_profile(db_session: AsyncSession) -> User:
        """Create a user with access to multiple domains."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="multi.domain@rbactest.com",
            domain_names=["sales", "finance", "operations"],
            full_name="Multi-Domain User"
        )
    
    @staticmethod
    async def create_no_access_user_profile(db_session: AsyncSession) -> User:
        """Create a user with no domain access."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="no.access@rbactest.com",
            domain_names=[],
            full_name="No Access User"
        )
    
    @staticmethod
    async def create_inactive_user_profile(db_session: AsyncSession) -> User:
        """Create an inactive user."""
        return await RBACTestDataFactory.create_user_with_domain_access(
            db_session=db_session,
            email="inactive@rbactest.com",
            domain_names=["sales"],
            is_active=False,
            full_name="Inactive User"
        )
    
    @staticmethod
    async def create_malformed_domains_user_profile(db_session: AsyncSession) -> User:
        """Create a user with malformed allowed_domains JSON."""
        user = User(
            email="malformed@rbactest.com",
            hashed_password=get_password_hash("testpassword"),
            full_name="Malformed Domains User",
            is_active=True,
            is_superuser=False,
            is_verified=True,
            allowed_domains="invalid json string"  # Malformed JSON
        )
        db_session.add(user)
        await db_session.commit()
        await db_session.refresh(user)
        return user


class RBACDomainProfiles:
    """Predefined domain profiles for RBAC testing."""
    
    @staticmethod
    async def create_comprehensive_domain_set(db_session: AsyncSession) -> Dict[str, KnowledgeDomain]:
        """Create a comprehensive set of domains for testing."""
        domain_configs = [
            ("sales", True, 5),
            ("finance", True, 4),
            ("hr", True, 3),
            ("operations", True, 6),
            ("legal", True, 2),
            ("marketing", True, 4),
            ("inactive_domain", False, 1),
        ]
        
        domains = {}
        for domain_name, is_active, doc_count in domain_configs:
            domain, documents = await RBACTestDataFactory.create_domain_with_documents(
                db_session=db_session,
                domain_name=domain_name,
                document_count=doc_count,
                is_active=is_active
            )
            domains[domain_name] = domain
            
            # Create chunks for each document
            for doc in documents:
                await RBACTestDataFactory.create_document_chunks(
                    db_session=db_session,
                    document=doc,
                    chunk_count=5
                )
        
        return domains


class ChromaDBMockFactory:
    """Factory for creating ChromaDB mocks with domain-specific data."""
    
    @staticmethod
    def create_mock_chroma_client_with_domain_data(domains: Dict[str, KnowledgeDomain]) -> MagicMock:
        """Create a mock ChromaDB client with domain-specific collections."""
        mock_client = MagicMock()
        mock_collections = {}
        
        for domain_name, domain in domains.items():
            if not domain.is_active:
                continue
                
            mock_collection = MagicMock()
            mock_collection.count.return_value = 10  # Simulate 10 documents per domain
            
            # Create domain-specific mock data
            mock_collection.query.return_value = {
                "ids": [[f"{domain_name}_doc_{i}" for i in range(3)]],
                "distances": [[0.1, 0.2, 0.3]],
                "metadatas": [[
                    {"source": f"{domain_name}_document_1.pdf", "domain_id": str(domain.id)},
                    {"source": f"{domain_name}_document_2.pdf", "domain_id": str(domain.id)},
                    {"source": f"{domain_name}_document_3.pdf", "domain_id": str(domain.id)}
                ]],
                "documents": [[
                    f"Content from {domain_name} domain document 1",
                    f"Content from {domain_name} domain document 2", 
                    f"Content from {domain_name} domain document 3"
                ]]
            }
            
            mock_collections[f"domain_{domain.id}"] = mock_collection
        
        def get_or_create_collection(name):
            return mock_collections.get(name, MagicMock())
        
        mock_client.get_or_create_collection.side_effect = get_or_create_collection
        mock_client.list_collections.return_value = list(mock_collections.keys())
        
        return mock_client
    
    @staticmethod
    def create_mock_embedding_service_with_rbac(domains: Dict[str, KnowledgeDomain]) -> AsyncMock:
        """Create a mock embedding service with RBAC validation."""
        mock_service = AsyncMock()
        
        async def mock_search_similar_chunks(
            query: str, 
            domain_ids: List[str], 
            limit: int = 10,
            similarity_threshold: float = 0.7,
            allowed_domain_ids: Optional[List[str]] = None
        ):
            # Simulate RBAC validation
            if allowed_domain_ids is not None:
                allowed_set = set(allowed_domain_ids)
                requested_set = set(domain_ids)
                unauthorized_domains = requested_set - allowed_set
                if unauthorized_domains:
                    raise ValueError(f"Access denied to domains: {list(unauthorized_domains)}")
            
            # Return domain-specific results
            results = []
            for domain_id in domain_ids[:limit]:
                # Find domain name from ID
                domain_name = "unknown"
                for name, domain in domains.items():
                    if str(domain.id) == domain_id:
                        domain_name = name
                        break
                
                results.append({
                    "content": f"Test content from {domain_name} domain",
                    "metadata": {
                        "source": f"{domain_name}_test.pdf",
                        "domain_id": domain_id
                    },
                    "similarity_score": 0.9 - len(results) * 0.1
                })
            
            return results
        
        mock_service.search_similar_chunks.side_effect = mock_search_similar_chunks
        return mock_service


class RBACAuthHelpers:
    """Helper functions for authentication and token management in RBAC tests."""
    
    @staticmethod
    def create_auth_token(user: User, expires_delta: Optional[timedelta] = None) -> str:
        """Create an authentication token for a user."""
        return create_access_token(
            data={"sub": str(user.id)},
            expires_delta=expires_delta
        )
    
    @staticmethod
    def create_auth_headers(user: User) -> Dict[str, str]:
        """Create authorization headers for a user."""
        token = RBACAuthHelpers.create_auth_token(user)
        return {"Authorization": f"Bearer {token}"}
    
    @staticmethod
    def create_expired_token(user: User) -> str:
        """Create an expired token for testing."""
        return create_access_token(
            data={"sub": str(user.id)},
            expires_delta=timedelta(seconds=-1)  # Already expired
        )
    
    @staticmethod
    def create_invalid_token() -> str:
        """Create an invalid token for testing."""
        return "invalid.token.here"
    
    @staticmethod
    def create_malformed_token() -> str:
        """Create a malformed token for testing."""
        return "Bearer malformed-token-without-proper-structure"


class RBACAPIHelpers:
    """Helper functions for API testing with RBAC scenarios."""
    
    @staticmethod
    async def make_search_request(
        client: AsyncClient,
        user: User,
        query: str = "test query",
        domain_ids: Optional[List[str]] = None,
        limit: int = 10
    ) -> Dict[str, Any]:
        """Make a search request with user authentication."""
        headers = RBACAuthHelpers.create_auth_headers(user)
        payload = {
            "query": query,
            "domain_ids": domain_ids or [],
            "limit": limit,
            "similarity_threshold": 0.7
        }
        
        response = await client.post(
            "/api/v1/ingestion/search",
            json=payload,
            headers=headers
        )
        
        return {
            "response": response,
            "status_code": response.status_code,
            "data": response.json() if response.status_code != 422 else None,
            "headers": dict(response.headers)
        }
    
    @staticmethod
    async def make_chat_ask_request(
        client: AsyncClient,
        user: User,
        question: str = "What can you tell me?",
        domain_ids: Optional[List[str]] = None,
        include_context: bool = True
    ) -> Dict[str, Any]:
        """Make a chat ask request with user authentication."""
        headers = RBACAuthHelpers.create_auth_headers(user)
        payload = {
            "question": question,
            "domain_ids": domain_ids or [],
            "include_context": include_context
        }
        
        response = await client.post(
            "/api/v1/chat/ask",
            json=payload,
            headers=headers
        )
        
        return {
            "response": response,
            "status_code": response.status_code,
            "data": response.json() if response.status_code != 422 else None,
            "headers": dict(response.headers)
        }
    
    @staticmethod
    async def make_chat_conversation_request(
        client: AsyncClient,
        user: User,
        messages: Optional[List[Dict[str, str]]] = None,
        domain_ids: Optional[List[str]] = None,
        include_context: bool = True
    ) -> Dict[str, Any]:
        """Make a chat conversation request with user authentication."""
        headers = RBACAuthHelpers.create_auth_headers(user)
        payload = {
            "messages": messages or [{"role": "user", "content": "Hello"}],
            "domain_ids": domain_ids or [],
            "include_context": include_context
        }
        
        response = await client.post(
            "/api/v1/chat/conversation",
            json=payload,
            headers=headers
        )
        
        return {
            "response": response,
            "status_code": response.status_code,
            "data": response.json() if response.status_code != 422 else None,
            "headers": dict(response.headers)
        }
    
    @staticmethod
    async def test_endpoint_with_multiple_users(
        client: AsyncClient,
        users: List[User],
        endpoint_func,
        expected_status_codes: Dict[str, int],
        **kwargs
    ) -> Dict[str, Dict[str, Any]]:
        """Test an endpoint with multiple users and return results."""
        results = {}
        
        for user in users:
            user_key = user.email.split('@')[0]  # Use email prefix as key
            result = await endpoint_func(client, user, **kwargs)
            results[user_key] = result
            
            # Validate expected status code if provided
            if user_key in expected_status_codes:
                expected_code = expected_status_codes[user_key]
                assert result["status_code"] == expected_code, \
                    f"User {user_key} got {result['status_code']}, expected {expected_code}"
        
        return results


class RBACTestScenarios:
    """Predefined test scenarios for comprehensive RBAC testing."""
    
    @staticmethod
    def get_domain_access_matrix() -> Dict[str, List[str]]:
        """Get a matrix of user types and their domain access."""
        return {
            "superuser": ["*"],  # All domains
            "sales_manager": ["sales", "finance"],
            "hr_specialist": ["hr"],
            "finance_analyst": ["finance"],
            "multi_domain": ["sales", "finance", "operations"],
            "no_access": [],
            "inactive": [],  # Should be blocked regardless
        }
    
    @staticmethod
    def get_unauthorized_access_scenarios() -> List[Dict[str, Any]]:
        """Get scenarios for testing unauthorized access."""
        return [
            {
                "user_type": "sales_manager",
                "attempted_domains": ["hr", "legal"],
                "expected_status": 403,
                "description": "Sales manager trying to access HR and Legal"
            },
            {
                "user_type": "hr_specialist", 
                "attempted_domains": ["sales", "finance"],
                "expected_status": 403,
                "description": "HR specialist trying to access Sales and Finance"
            },
            {
                "user_type": "no_access",
                "attempted_domains": ["sales"],
                "expected_status": 403,
                "description": "User with no access trying to access any domain"
            },
            {
                "user_type": "inactive",
                "attempted_domains": ["sales"],
                "expected_status": 400,
                "description": "Inactive user trying to access any domain"
            }
        ]
    
    @staticmethod
    def get_cross_domain_test_cases() -> List[Dict[str, Any]]:
        """Get test cases for cross-domain access validation."""
        return [
            {
                "user_domains": ["sales"],
                "request_domains": ["sales", "finance"],
                "expected_accessible": ["sales"],
                "should_fail": True
            },
            {
                "user_domains": ["sales", "finance"],
                "request_domains": ["sales"],
                "expected_accessible": ["sales"],
                "should_fail": False
            },
            {
                "user_domains": ["sales", "finance", "hr"],
                "request_domains": ["finance", "hr"],
                "expected_accessible": ["finance", "hr"],
                "should_fail": False
            }
        ]


# Pytest fixtures using the helper classes
@pytest.fixture
async def rbac_user_profiles(db_session: AsyncSession) -> Dict[str, User]:
    """Create all RBAC user profiles for testing."""
    profiles = {}
    profiles["superuser"] = await RBACUserProfiles.create_superuser_profile(db_session)
    profiles["sales_manager"] = await RBACUserProfiles.create_sales_manager_profile(db_session)
    profiles["hr_specialist"] = await RBACUserProfiles.create_hr_specialist_profile(db_session)
    profiles["finance_analyst"] = await RBACUserProfiles.create_finance_analyst_profile(db_session)
    profiles["multi_domain"] = await RBACUserProfiles.create_multi_domain_user_profile(db_session)
    profiles["no_access"] = await RBACUserProfiles.create_no_access_user_profile(db_session)
    profiles["inactive"] = await RBACUserProfiles.create_inactive_user_profile(db_session)
    profiles["malformed"] = await RBACUserProfiles.create_malformed_domains_user_profile(db_session)
    return profiles


@pytest.fixture
async def rbac_domain_profiles(db_session: AsyncSession) -> Dict[str, KnowledgeDomain]:
    """Create comprehensive domain set for testing."""
    return await RBACDomainProfiles.create_comprehensive_domain_set(db_session)


@pytest.fixture
def rbac_mock_chroma_client(rbac_domain_profiles: Dict[str, KnowledgeDomain]) -> MagicMock:
    """Create mock ChromaDB client with domain-specific data."""
    return ChromaDBMockFactory.create_mock_chroma_client_with_domain_data(rbac_domain_profiles)


@pytest.fixture
def rbac_mock_embedding_service(rbac_domain_profiles: Dict[str, KnowledgeDomain]) -> AsyncMock:
    """Create mock embedding service with RBAC validation."""
    return ChromaDBMockFactory.create_mock_embedding_service_with_rbac(rbac_domain_profiles)


@pytest.fixture
def rbac_auth_helpers() -> RBACAuthHelpers:
    """Provide RBAC authentication helpers."""
    return RBACAuthHelpers()


@pytest.fixture
def rbac_api_helpers() -> RBACAPIHelpers:
    """Provide RBAC API testing helpers."""
    return RBACAPIHelpers()


@pytest.fixture
def rbac_test_scenarios() -> RBACTestScenarios:
    """Provide RBAC test scenarios."""
    return RBACTestScenarios()
