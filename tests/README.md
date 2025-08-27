# RBAC Testing Suite

This directory contains a comprehensive test suite for the Role-Based Access Control (RBAC) functionality in the Adaapt AI Knowledge Base system. The tests validate domain-based access control across all layers of the application, from API endpoints to service layer validation.

## 📋 Table of Contents

- [Overview](#overview)
- [Test Categories](#test-categories)
- [Quick Start](#quick-start)
- [Test Database Setup](#test-database-setup)
- [Running Tests](#running-tests)
- [Test Configuration](#test-configuration)
- [Test Data and Fixtures](#test-data-and-fixtures)
- [Coverage Reports](#coverage-reports)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)

## 🔍 Overview

The RBAC testing suite validates that users can only access knowledge base domains they are authorized to access. The system implements domain-based access control where:

- **Superusers** have access to all active domains
- **Regular users** have access only to domains specified in their `allowed_domains` JSON field
- **Inactive users** are blocked from all access
- **Domain validation** occurs at multiple layers (API, service, and data access)

### Key RBAC Components Tested

1. **Domain Access Validation** (`app/api/deps.py`)
   - `get_accessible_domain_ids()` function
   - User permission parsing and validation
   - Domain existence and activity checks

2. **Vector Search Access Control** (`app/services/embedding.py`)
   - `search_similar_chunks()` method with `allowed_domain_ids` parameter
   - ChromaDB collection access restrictions
   - Cross-domain data leakage prevention

3. **API Endpoint Protection**
   - `/api/v1/ingestion/search` - Knowledge base search
   - `/api/v1/chat/ask` - AI question answering
   - `/api/v1/chat/conversation` - Conversational AI

## 🧪 Test Categories

### Unit Tests (`tests/unit/`)

**Purpose**: Test individual functions and components in isolation.

#### `test_deps.py` - RBAC Dependency Function Tests
- **What it tests**: The `get_accessible_domain_ids()` dependency function
- **RBAC functionality validated**:
  - Superuser access to all active domains
  - Regular user access to specified domains only
  - Proper handling of empty/null `allowed_domains`
  - Invalid JSON parsing and error handling
  - Domain existence and activity validation
  - Database error handling

#### `test_embedding.py` - Vector Search Domain Validation Tests
- **What it tests**: The `search_similar_chunks()` method domain validation
- **RBAC functionality validated**:
  - Domain access parameter validation
  - Unauthorized domain access blocking (ValueError)
  - Empty domain list handling
  - Invalid domain ID format filtering
  - Mixed authorized/unauthorized domain detection

### Integration Tests (`tests/integration/`)

**Purpose**: Test API endpoints with full request/response cycles.

#### `test_rbac_endpoints.py` - API Endpoint RBAC Tests
- **What it tests**: All three RBAC-enabled API endpoints
- **RBAC functionality validated**:
  - **Search Endpoint** (`/api/v1/ingestion/search`):
    - Superuser access to all domains
    - Regular user access to authorized domains only
    - 403 Forbidden for unauthorized domains
    - Domain intersection logic
    - Empty accessible domains handling
  - **Chat Ask Endpoint** (`/api/v1/chat/ask`):
    - Context retrieval limited to authorized domains
    - Question answering with domain restrictions
    - Proper error responses for unauthorized access
  - **Chat Conversation Endpoint** (`/api/v1/chat/conversation`):
    - Conversational AI with domain-restricted context
    - Multi-turn conversations with consistent access control
    - Domain switching validation

### Security Tests (`tests/security/`)

**Purpose**: Test security scenarios and prevent unauthorized access attempts.

#### `test_rbac_security.py` - Security and Attack Prevention Tests
- **What it tests**: Security vulnerabilities and attack prevention
- **RBAC functionality validated**:
  - **Unauthorized Access Prevention**:
    - Blocking access to domains not in user's `allowed_domains`
    - Multiple unauthorized domain detection
  - **Parameter Manipulation Prevention**:
    - SQL injection attempts in domain IDs
    - XSS attempts in queries
    - Path traversal attempts
    - JSON injection attempts
    - Header manipulation attempts
  - **User State Security**:
    - Inactive user complete access blocking
    - Malformed `allowed_domains` JSON handling
    - Various JSON attack patterns (prototype pollution, NoSQL injection)
  - **Data Leakage Prevention**:
    - Cross-domain data isolation
    - Chat context isolation to authorized domains
    - Result filtering validation
  - **Information Disclosure Prevention**:
    - Error messages don't leak sensitive information
    - Database error sanitization
    - System information protection
  - **Advanced Security Testing**:
    - Timing attack resistance
    - Concurrent access attempt blocking
    - Session fixation prevention

### End-to-End Tests (`tests/e2e/`)

**Purpose**: Test complete user workflows spanning multiple components.

#### `test_rbac_workflow.py` - Complete RBAC Workflow Tests
- **What it tests**: Real user scenarios from authentication to data access
- **RBAC functionality validated**:
  - **Complete Search Workflow**:
    - User login → domain access validation → vector search → results filtering
    - Step-by-step validation of the entire pipeline
  - **Document Upload and Search Workflow**:
    - Document upload to specific domains
    - Search restricted to user's accessible domains
    - Cross-user access validation
  - **Chat Conversation Workflows**:
    - Context retrieval limited to authorized domains
    - Progressive conversations with domain switching
    - Multi-domain user access patterns
  - **User Type Comparisons**:
    - Superuser vs regular user access differences
    - Cross-endpoint consistency validation
    - Session persistence and domain access
  - **Error Handling and Recovery**:
    - Graceful error handling in workflows
    - System recovery after authorization failures

## 🚀 Quick Start

### Prerequisites

Ensure you have the required dependencies installed:

```bash
pip install pytest pytest-asyncio pytest-cov httpx
```

### Run All Tests

```bash
# Using the test runner script (recommended)
python run_tests.py

# Or using pytest directly
pytest tests/ -v --cov=app
```

### Run Specific Test Categories

```bash
# Unit tests only
python run_tests.py --category unit

# Integration tests only
python run_tests.py --category integration

# Security tests only
python run_tests.py --category security

# End-to-end tests only
python run_tests.py --category e2e
```

## 🗄️ Test Database Setup

The test suite uses SQLite for testing to ensure fast, isolated test execution.

### Automatic Setup

The test runner automatically:
1. Creates a test SQLite database (`test_rbac.db`)
2. Sets up test environment variables
3. Creates test directories for ChromaDB and uploads
4. Cleans up after test execution

### Manual Setup

If you need to set up the test environment manually:

```bash
# Set up test environment only
python run_tests.py --setup-only

# Clean up test data only
python run_tests.py --clean-only
```

### Test Environment Variables

The following environment variables are automatically set during testing:

```bash
ENVIRONMENT=testing
DATABASE_URL=sqlite+aiosqlite:///./test_rbac.db
SECRET_KEY=test-secret-key-for-rbac-testing
CHROMA_PERSIST_DIRECTORY=./test_chroma_db
LOG_LEVEL=WARNING
TESTING=true
```

## 🏃‍♂️ Running Tests

### Using the Test Runner Script

The `run_tests.py` script provides comprehensive test execution with setup and cleanup:

```bash
# Basic usage - run all tests
python run_tests.py

# Run with verbose output
python run_tests.py --verbose

# Run with HTML coverage report
python run_tests.py --html-report

# Run tests in parallel (where supported)
python run_tests.py --parallel

# Stop on first failure
python run_tests.py --fail-fast

# Skip cleanup (for debugging)
python run_tests.py --no-cleanup
```

### Using Pytest Directly

You can also run tests directly with pytest:

```bash
# Run all tests with coverage
pytest tests/ --cov=app --cov-report=html

# Run specific test file
pytest tests/unit/test_deps.py -v

# Run tests with specific marker
pytest -m unit -v

# Run tests matching pattern
pytest -k "test_superuser" -v

# Run with maximum verbosity
pytest tests/ -vvv
```

### Test Markers

Tests are organized using pytest markers:

- `@pytest.mark.unit` - Unit tests
- `@pytest.mark.integration` - Integration tests  
- `@pytest.mark.security` - Security tests
- `@pytest.mark.e2e` - End-to-end tests

## ⚙️ Test Configuration

### pytest.ini

The `pytest.ini` file contains test configuration:

```ini
[tool:pytest]
testpaths = tests
addopts = -v --tb=short --strict-markers --disable-warnings --asyncio-mode=auto
asyncio_mode = auto
markers =
    unit: Unit tests for individual functions
    integration: Integration tests for API endpoints
    security: Security tests for RBAC access control
    e2e: End-to-end workflow tests
```

### conftest.py

The main `conftest.py` provides:

- **Database fixtures**: Test database session management
- **User fixtures**: Various user types for RBAC testing
- **Authentication fixtures**: JWT token generation
- **Mock fixtures**: ChromaDB and service mocking
- **Environment setup**: Test-specific configuration

## 🎭 Test Data and Fixtures

### User Profiles

The test suite includes comprehensive user profiles:

```python
# Available user fixtures
superuser                    # Full access to all domains
regular_user_with_domains   # Access to sales, finance domains
user_no_domains             # No domain access
user_invalid_domains        # Malformed allowed_domains JSON
inactive_user               # Inactive user account
```

### Domain Profiles

Test domains with realistic data:

```python
# Available domain fixtures
test_domains = [
    "sales",           # Active domain with documents
    "finance",         # Active domain with documents  
    "hr",              # Active domain with documents
    "inactive_domain"  # Inactive domain
]
```

### RBAC Fixtures (`tests/fixtures/rbac_fixtures.py`)

Advanced fixtures for comprehensive testing:

- **RBACUserProfiles**: 8 predefined user types
- **RBACDomainProfiles**: Comprehensive domain sets with documents
- **ChromaDBMockFactory**: Mock ChromaDB with domain-specific data
- **RBACAuthHelpers**: Token generation and authentication utilities
- **RBACAPIHelpers**: API testing utilities for all endpoints

## 📊 Coverage Reports

### Generating Coverage Reports

```bash
# Terminal coverage report
python run_tests.py --coverage

# HTML coverage report
python run_tests.py --html-report

# Both terminal and HTML reports
python run_tests.py --coverage --html-report
```

### Coverage Targets

The test suite aims for:
- **Overall coverage**: 80%+ (enforced)
- **RBAC components**: 95%+ coverage
- **Critical security paths**: 100% coverage

### Viewing HTML Reports

After running tests with `--html-report`, open:
```
htmlcov/index.html
```

## 🔧 Troubleshooting

### Common Issues

#### Database Lock Errors
```bash
# Clean up test database files
python run_tests.py --clean-only
```

#### Import Errors
```bash
# Ensure you're in the project root
cd /path/to/adaapt-ai
python run_tests.py
```

#### Permission Errors
```bash
# Ensure test directories are writable
chmod -R 755 tests/
```

#### ChromaDB Errors
```bash
# Clean up ChromaDB test directory
rm -rf test_chroma_db/
python run_tests.py --setup-only
```

### Debug Mode

Run tests with maximum verbosity for debugging:

```bash
python run_tests.py --verbose --no-cleanup --fail-fast
```

### Test Isolation Issues

If tests are interfering with each other:

```bash
# Run tests sequentially (no parallel)
python run_tests.py --category unit --verbose

# Check for test data cleanup
python run_tests.py --clean-only
python run_tests.py --setup-only
```

## 🤝 Contributing

### Adding New Tests

1. **Choose the appropriate category**:
   - `unit/` - Testing individual functions
   - `integration/` - Testing API endpoints
   - `security/` - Testing security scenarios
   - `e2e/` - Testing complete workflows

2. **Use existing fixtures**:
   ```python
   from tests.fixtures.rbac_fixtures import RBACUserProfiles, RBACAPIHelpers
   ```

3. **Follow naming conventions**:
   ```python
   @pytest.mark.unit  # or integration, security, e2e
   async def test_specific_rbac_scenario(self, fixture_name):
       """Test description explaining RBAC functionality being validated."""
   ```

4. **Include proper assertions**:
   ```python
   # Test success cases
   assert response.status_code == 200
   assert "results" in response_data
   
   # Test failure cases  
   assert response.status_code == 403
   assert "Access denied" in response_data["detail"]
   ```

### Test Documentation

Each test should include:
- Clear docstring explaining what RBAC functionality is being tested
- Comments explaining complex test logic
- Assertions that validate both positive and negative cases

### Running New Tests

```bash
# Test your new test file
pytest tests/unit/test_new_feature.py -v

# Run with the full suite
python run_tests.py --category unit
```

## 📚 Additional Resources

- [FastAPI Testing Documentation](https://fastapi.tiangolo.com/tutorial/testing/)
- [Pytest Documentation](https://docs.pytest.org/)
- [SQLAlchemy Testing](https://docs.sqlalchemy.org/en/14/orm/session_transaction.html#joining-a-session-into-an-external-transaction-such-as-for-test-suites)
- [AsyncIO Testing](https://docs.python.org/3/library/asyncio-dev.html#testing)

---

## 🎯 Test Summary

This comprehensive RBAC test suite validates:

- ✅ **Domain-based access control** at all application layers
- ✅ **User permission validation** with various user types
- ✅ **API endpoint security** across all RBAC-enabled endpoints
- ✅ **Data isolation** preventing cross-domain information leakage
- ✅ **Security attack prevention** against common web vulnerabilities
- ✅ **Complete user workflows** from authentication to data access
- ✅ **Error handling and recovery** in authorization scenarios
- ✅ **Consistent behavior** across all system components

The test suite ensures that the RBAC system maintains proper security boundaries and provides reliable domain-based access control for the Adaapt AI Knowledge Base system.
